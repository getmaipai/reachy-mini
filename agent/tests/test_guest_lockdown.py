"""The guest lockdown: the ruleset drops by default and opens only the tailnet, the dispatcher picks guest or trusted by connection name, the hook arms a revert."""
import os
import pathlib
import re
import shutil
import subprocess

AGENT_DIR = pathlib.Path(__file__).resolve().parents[1]
SYSTEM = AGENT_DIR / "system"
RULES = (SYSTEM / "maipai-guest.nft").read_text()


def chain(name):
    m = re.search(r"chain %s \{(.*?)\n  \}" % name, RULES, re.S)
    assert m, name
    return m.group(1)


def test_input_drops_by_default_and_only_the_tailnet_may_connect():
    inp = chain("input")
    assert "hook input priority -20; policy drop" in inp
    assert inp.rstrip().endswith("counter drop")
    for line in inp.splitlines():
        if "dport" in line and "accept" in line and "sport 67" not in line:
            assert 'iifname "tailscale0"' in line, "a port opens to the guest LAN: " + line
    assert "62900-62999" in inp and "22" in inp


def test_nothing_listens_to_the_lan_and_nothing_is_forwarded():
    assert "hook forward priority -20; policy drop" in chain("forward")
    assert "5353" not in RULES and "iifname \"wlan0\" accept" not in RULES
    assert not re.search(r"^\s*accept\s*$", chain("input"), re.M)


def test_output_is_default_drop_and_allows_only_the_named_services():
    out = chain("output")
    assert "hook output priority -20; policy drop" in out
    assert out.rstrip().endswith("counter drop")
    assert 'socket cgroupv2 level 2 "system.slice/tailscaled.service" accept' in out
    allowed = {"lo", "tailscale0"}
    assert set(re.findall(r'oifname "(\w+)" accept', out)) == allowed
    assert not re.search(r"daddr\s+\S+\s+accept", out), "an address is allowed out: use the tailnet"


def test_the_file_replaces_an_older_copy_atomically():
    lines = [l for l in RULES.splitlines() if not l.startswith("#")]
    assert lines[0] == "table inet maipai_guest" and lines[1] == "delete table inet maipai_guest"


def test_nft_accepts_the_syntax_when_nft_is_here():
    nft = shutil.which("nft")
    if not nft:
        return
    r = subprocess.run([nft, "-c", "-f", str(SYSTEM / "maipai-guest.nft")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def dispatch(tmp_path, iface, event, conn, trusted="HomeWifi\nMyPhone\n", nft_ok=True):
    d = tmp_path / "etc"
    d.mkdir(exist_ok=True)
    if trusted is not None:
        (d / "trusted").write_text(trusted)
        (d / "guest.nft").write_text(RULES)
    log = tmp_path / "nft.log"
    fake = tmp_path / "nft"
    fake.write_text('#!/bin/bash\nprintf "%s|" "$*" >> ' + str(log) + '\n[ "$1" = -f ] && [ "$2" = - ] && cat >> ' + str(log) + "\n" + ("exit 0\n" if nft_ok else "exit 1\n"))
    fake.chmod(0o755)
    env = dict(os.environ, MAIPAI_GUEST_DIR=str(d), MAIPAI_NFT=str(fake))
    env.pop("CONNECTION_ID", None)
    if conn is not None:
        env["CONNECTION_ID"] = conn
    r = subprocess.run(["bash", str(SYSTEM / "maipai-guest-dispatch"), iface, event], capture_output=True, text=True, env=env)
    return r, (log.read_text() if log.exists() else "")


def test_trusted_wifi_removes_the_guest_table(tmp_path):
    r, log = dispatch(tmp_path, "wlan0", "up", "HomeWifi")
    assert r.returncode == 0 and "delete table inet maipai_guest" in log and "guest.nft" not in log


def test_unknown_wifi_loads_the_guest_rules(tmp_path):
    r, log = dispatch(tmp_path, "wlan0", "up", "CoffeeShop")
    assert r.returncode == 0 and "guest.nft" in log


def test_a_name_that_only_contains_a_trusted_name_is_a_guest(tmp_path):
    for name in ("HomeWifi-guest", "HomeWif", "Home", "homewifi", "MyPhone 2"):
        _, log = dispatch(tmp_path, "wlan0", "up", name)
        assert "guest.nft" in log, name


def test_missing_connection_name_is_a_guest(tmp_path):
    for conn in (None, ""):
        _, log = dispatch(tmp_path, "wlan0", "up", conn)
        assert "guest.nft" in log


def test_a_failed_load_reports_failure(tmp_path):
    r, _ = dispatch(tmp_path, "wlan0", "up", "CoffeeShop", nft_ok=False)
    assert r.returncode == 1


def test_only_wifi_up_events_change_anything(tmp_path):
    for iface, event in (("tailscale0", "up"), ("lo", "up"), ("eth0", "up"), ("wlan0", "down"), ("wlan0", "pre-up"), ("wlan0", "connectivity-change")):
        r, log = dispatch(tmp_path, iface, event, "CoffeeShop")
        assert r.returncode == 0 and log == "", (iface, event)


def test_not_set_up_changes_nothing(tmp_path):
    _, log = dispatch(tmp_path, "wlan0", "up", "CoffeeShop", trusted=None)
    assert log == ""
    _, log = dispatch(tmp_path, "wlan0", "up", "CoffeeShop", trusted="")
    assert log == ""


def hook(tmp_path, action, *args, **env):
    kit = tmp_path / "kit"
    (kit / "system").mkdir(parents=True, exist_ok=True)
    for name in ("maipai-guest.nft", "maipai-guest-dispatch", "lib-root.sh", "maipai-system"):
        (kit / "system" / name).write_text((SYSTEM / name).read_text())
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    log = tmp_path / "sudo.log"
    (bindir / "sudo").write_text('#!/bin/bash\nprintf "%s\\n" "$*" >> ' + str(log) + "\nexit 0\n")
    (bindir / "sudo").chmod(0o755)
    base = {k: v for k, v in os.environ.items() if not k.startswith("AGENT_")}
    full = dict(base, KIT=str(kit), HOME=str(tmp_path), PATH=f"{bindir}:{os.environ['PATH']}", MAIPAI_SYSTEM_DRY="1", **env)
    r = subprocess.run(["bash", str(SYSTEM / "55-guest.sh"), action, *args], capture_output=True, text=True, env=full)
    return r, (log.read_text().splitlines() if log.exists() else []), kit


def test_hook_is_off_without_a_trusted_list(tmp_path):
    r, calls, _ = hook(tmp_path, "apply")
    assert r.returncode == 0 and "off" in r.stdout and calls == []


def test_apply_writes_the_trusted_list_and_installs_through_the_helper(tmp_path):
    r, calls, kit = hook(tmp_path, "apply", AGENT_TRUSTED_NETWORKS="HomeWifi MyPhone")
    assert r.returncode == 0, r.stderr
    assert (kit / "maipai-guest-trusted").read_text() == "HomeWifi\nMyPhone\n"
    assert (kit / "maipai-guest.nft").read_text() == RULES
    assert any(c.endswith("guest-install") for c in calls)


def test_apply_refuses_odd_characters_in_a_name(tmp_path):
    r, calls, _ = hook(tmp_path, "apply", AGENT_TRUSTED_NETWORKS="Home;rm")
    assert r.returncode == 1 and "AGENT_TRUSTED_NETWORKS" in r.stderr and calls == []


def test_try_loads_the_rules_and_arms_a_revert(tmp_path):
    r, calls, kit = hook(tmp_path, "try", "0")
    assert r.returncode == 0, r.stderr
    assert any("nft-load" in c and "maipai-guest.nft" in c for c in calls)
    assert "lift themselves" in r.stdout
    assert (kit / "maipai-guest-off.rules").read_text() == "table inet maipai_guest\ndelete table inet maipai_guest\n"


def test_confirm_cancels_the_revert_marker(tmp_path):
    r, _, kit = hook(tmp_path, "confirm")
    assert r.returncode == 0 and (kit / ".guest-confirmed").exists()


def test_helper_installs_guest_files_as_root_owned_and_removes_them():
    env = dict(os.environ, MAIPAI_SYSTEM_DRY="1")
    r = subprocess.run(["bash", str(SYSTEM / "maipai-system"), "guest-install"], capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    assert "/etc/NetworkManager/dispatcher.d/90-maipai-guest" in r.stdout and "-o root" in r.stdout
    r = subprocess.run(["bash", str(SYSTEM / "maipai-system"), "guest-remove"], capture_output=True, text=True, env=env)
    assert r.returncode == 0 and "delete table inet maipai_guest" in r.stdout


def test_plan_jw11_revert_timers_work_without_an_installed_helper(tmp_path):
    """A timer that calls the installed helper's path cannot lift the rules on a robot where only the kit's copy exists."""
    env = dict(os.environ, MAIPAI_HELPER_PATH=str(tmp_path / "absent"))
    run = subprocess.run(["bash", "-c", f'. "{SYSTEM}/lib-root.sh"; helper_cmd'], capture_output=True, text=True, env=env)
    assert run.stdout.strip() == f"sudo -n bash {SYSTEM}/maipai-system"
    for name in ("20-ports.sh", "50-egress.sh", "55-guest.sh"):
        assert "sudo -n $HELPER" not in (SYSTEM / name).read_text(), name


def test_plan_jw11_status_says_when_it_could_not_read_the_rules(tmp_path):
    bindir = tmp_path / "fail"
    bindir.mkdir()
    (bindir / "sudo").write_text("#!/bin/bash\necho 'sudo: a password is required' >&2\nexit 1\n")
    (bindir / "sudo").chmod(0o755)
    env = dict(os.environ, KIT=str(tmp_path), PATH=f"{bindir}:{os.environ['PATH']}")
    run = subprocess.run(["bash", str(SYSTEM / "55-guest.sh"), "status"], capture_output=True, text=True, env=env)
    assert run.returncode != 0 and "could not read" in run.stdout + run.stderr
    assert "no guest table loaded" not in run.stdout
