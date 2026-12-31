"""Slice 6, offline: every hook does root work only through the helper; the helper refuses what it should; the grant is removed only after the proof."""
import os
import pathlib
import re
import subprocess

SYSTEM = pathlib.Path(__file__).resolve().parents[1] / "system"
HOOKS = ["15-user-audio-off.sh", "20-ports.sh", "30-journal.sh", "40-wifi-powersave.sh"]


def helper(*args, dry=True):
    env = dict(os.environ, **({"MAIPAI_SYSTEM_DRY": "1"} if dry else {}))
    return subprocess.run(["bash", str(SYSTEM / "maipai-system"), *args], capture_output=True, text=True, env=env)


def fake_sudo(tmp_path):
    """A sudo that records its arguments and runs nothing; plus a kit with the system folder, as the robot has it."""
    bindir = tmp_path / "bin"
    bindir.mkdir()
    log = tmp_path / "sudo.log"
    (bindir / "sudo").write_text('#!/bin/bash\nprintf "%s\\n" "$*" >> ' + str(log) + "\nexit 0\n")
    (bindir / "sudo").chmod(0o755)
    kit = tmp_path / "kit"
    (kit / "system").mkdir(parents=True)
    for f in SYSTEM.iterdir():
        (kit / "system" / f.name).write_text(f.read_text())
    return bindir, log, kit


def run_hook(tmp_path, hook, action, helper_path="/nonexistent/helper", **env):
    bindir, log, kit = fake_sudo(tmp_path)
    full = dict(os.environ, KIT=str(kit), PATH=f"{bindir}:{os.environ['PATH']}", MAIPAI_HELPER_PATH=helper_path, **env)
    r = subprocess.run(["bash", str(kit / "system" / hook), action], capture_output=True, text=True, env=full)
    return r, (log.read_text().splitlines() if log.exists() else [])


def test_no_hook_runs_a_raw_sudo_command():
    for name in HOOKS:
        for line in (SYSTEM / name).read_text().splitlines():
            code = line.split("#")[0]
            if "sudo -n" in code:
                assert "$HELPER" in code, f"{name}: raw sudo outside the helper: {line.strip()}"


def test_hooks_use_the_kit_copy_until_the_helper_exists(tmp_path):
    r, calls = run_hook(tmp_path, "30-journal.sh", "apply")
    assert r.returncode == 0, r.stderr
    assert calls and all(c.startswith("-n bash ") and c.endswith("maipai-system journal apply") for c in calls)


def test_hooks_use_only_the_helper_once_it_is_installed(tmp_path):
    fake_helper = tmp_path / "maipai-system"
    fake_helper.write_text("#!/bin/bash\nexit 0\n")
    fake_helper.chmod(0o755)
    for hook, action, want in [("30-journal.sh", "apply", "journal apply"), ("30-journal.sh", "undo", "journal undo"), ("15-user-audio-off.sh", "apply", "audio apply"), ("15-user-audio-off.sh", "undo", "audio undo"), ("40-wifi-powersave.sh", "apply", "wifi-powersave apply"), ("40-wifi-powersave.sh", "undo", "wifi-powersave undo")]:
        sub = tmp_path / f"{hook}-{action}"
        sub.mkdir()
        r, calls = run_hook(sub, hook, action, helper_path=str(fake_helper))
        assert calls, f"{hook} {action}: no sudo call at all"
        assert all(c == f"-n {fake_helper} {want}" for c in calls), (hook, action, calls)


def test_helper_dry_run_commands():
    assert "would run: systemctl daemon-reload" in helper("units-reload").stdout
    out = helper("wifi-powersave", "apply").stdout
    assert "nmcli general reload conf" in out and "zz-maipai-wifi-powersave.conf" in out
    assert "would run: nft list ruleset" in helper("nft-list").stdout


def test_helper_refuses_bad_input():
    assert helper("bogus").returncode == 2
    assert helper("nft-load").returncode == 2
    assert helper("nft-load", "/etc/passwd").returncode == 2
    assert helper("nft-load", "/home/pollen/maipai-agent/sub/x").returncode == 2
    assert helper("wifi-powersave", "maybe").returncode == 2
    assert helper("journal", "x").returncode == 2


def test_finalize_is_refused_without_the_proof(tmp_path):
    r, calls = run_hook(tmp_path, "90-root-helper.sh", "finalize")
    assert r.returncode != 0 and "robot-root" in r.stderr
    assert calls == []


def test_finalize_runs_only_with_the_proof_marker(tmp_path):
    bindir, log, kit = fake_sudo(tmp_path)
    (kit / ".helper-proven").write_text("ok\n")
    env = dict(os.environ, KIT=str(kit), PATH=f"{bindir}:{os.environ['PATH']}", MAIPAI_HELPER_PATH="/usr/local/sbin/maipai-system")
    r = subprocess.run(["bash", str(kit / "system" / "90-root-helper.sh"), "finalize"], capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    assert log.read_text().splitlines()[-1].endswith("detach-grant")


def test_apply_checks_the_sudoers_file_before_keeping_it(tmp_path):
    r, calls = run_hook(tmp_path, "90-root-helper.sh", "apply", helper_path="/usr/local/sbin/maipai-system")
    assert r.returncode == 0, r.stderr
    visudo = [i for i, c in enumerate(calls) if "visudo -cf" in c]
    keep = [i for i, c in enumerate(calls) if "install -m 0440" in c and "/etc/sudoers.d/maipai" in c]
    assert visudo and keep and visudo[0] < keep[0]
    assert not any(re.search(r"pollen-nopasswd", c) for c in calls)


def test_detach_grant_dry_run_refuses_without_the_helper_sudoers(tmp_path):
    err = helper("detach-grant").stderr
    assert "already gone" in err or "missing" in err or "cannot detach" in err   # version 2 drops it, as the design lessons promised


def test_apply_is_a_no_op_when_the_installed_helper_is_identical(tmp_path):
    bindir, log, kit = fake_sudo(tmp_path)
    same = tmp_path / "helper-copy"
    same.write_text((kit / "system" / "maipai-system").read_text())
    (bindir / "sudo").write_text('#!/bin/bash\nprintf "%s\\n" "$*" >> ' + str(log) + '\n[ "$3" = version ] && echo 1\nexit 0\n')
    env = dict(os.environ, KIT=str(kit), PATH=f"{bindir}:{os.environ['PATH']}", MAIPAI_HELPER_PATH=str(same))
    r = subprocess.run(["bash", str(kit / "system" / "90-root-helper.sh"), "apply"], capture_output=True, text=True, env=env)
    assert r.returncode == 0 and "already installed" in r.stdout
    assert all("install" not in c and "visudo" not in c for c in log.read_text().splitlines())


def test_helper_v2_tailscale_dry_run(tmp_path):
    assert helper("version").stdout.strip() == "6"
    r = helper("tailscale-install")
    assert r.returncode == 0, r.stderr
    assert "apt-get install -y tailscale" in r.stdout
    assert "MemoryMax=64M" in r.stdout
    assert "GOMEMLIMIT=40MiB" in (SYSTEM / "maipai-system").read_text()
    assert "pkgs.tailscale.com/stable/debian/trixie" in r.stdout


def test_guest_install_does_not_copy_a_dispatcher_from_the_writable_kit():
    text = (SYSTEM / "maipai-system").read_text()
    assert "$KITDIR/maipai-guest-dispatch" not in text
    assert "NetworkManager/dispatcher.d/90-maipai-guest" in text


def test_nft_load_refuses_flush_ruleset_and_non_maipai_tables(tmp_path):
    kit = tmp_path / "kit"; kit.mkdir()
    rules = kit / "maipai-input.rules"
    rules.write_text("flush ruleset\ntable inet maipai_input { }\n")
    bindir = tmp_path / "bin"; bindir.mkdir()
    nft = bindir / "nft"
    nft.write_text('#!/bin/bash\necho "$*" >> "$NFT_LOG"\nexit 0\n'); nft.chmod(0o755)
    env = dict(os.environ, MAIPAI_SYSTEM_DRY="", MAIPAI_SYSTEM_KITDIR=str(kit), NFT_LOG=str(tmp_path / "nft.log"), PATH=f"{bindir}:{os.environ['PATH']}")
    r = subprocess.run(["bash", str(SYSTEM / "maipai-system"), "nft-load", str(rules)], capture_output=True, text=True, env=env)
    assert r.returncode == 2 and "flush ruleset" in r.stderr
    rules.write_text("table inet unrelated { }\n")
    r = subprocess.run(["bash", str(SYSTEM / "maipai-system"), "nft-load", str(rules)], capture_output=True, text=True, env=env)
    assert r.returncode == 2 and "only loads MaiPai tables" in r.stderr
    assert not (tmp_path / "nft.log").exists()


def test_helper_v2_tailscale_up_reads_only_a_kit_key_file_and_never_prints_it(tmp_path):
    assert helper("tailscale-up").returncode == 2
    assert helper("tailscale-up", "/etc/shadow").returncode == 2
    assert helper("tailscale-up", "/home/pollen/maipai-kit/../x").returncode == 2
    r = helper("tailscale-up", "/home/pollen/maipai-kit/ts.key")
    assert r.returncode == 0 and "--auth-key=file:/home/pollen/maipai-kit/ts.key" in r.stdout
    text = (SYSTEM / "maipai-system").read_text()
    assert "--auth-key=file:" in text and "--ssh=false" in text and "--accept-dns=false" in text and "--accept-routes=false" in text


def test_egress_rules_let_only_the_tailscaled_service_out():
    t = (SYSTEM / "maipai-egress.nft").read_text()
    assert 'socket cgroupv2 level 2 "system.slice/tailscaled.service" accept' in t
    assert 'oifname "tailscale0" accept' in t


def test_helper_v3_stop_and_start_keep_the_login():
    stop = helper("tailscale-stop")
    assert stop.returncode == 0, stop.stderr
    assert stop.stdout.strip() == "would run: tailscale down"
    assert "logout" not in stop.stdout
    start = helper("tailscale-start")
    assert start.returncode == 0, start.stderr
    out = start.stdout
    assert "tailscale up" in out and "--auth-key" not in out and "logout" not in out
    for flag in ("--ssh=false", "--accept-dns=false", "--accept-routes=false", "--advertise-tags=tag:robot", "--hostname=reachy-mini", "--operator=pollen"):
        assert flag in out
    # start takes no argument, so nothing a caller passes can change what runs
    assert "would run:" in helper("tailscale-start", "--auth-key=tskey-x").stdout
    assert "tskey-x" not in helper("tailscale-start", "--auth-key=tskey-x").stdout


def test_helper_v3_install_restarts_the_daemon_so_the_drop_in_applies():
    r = helper("tailscale-install")
    lines = [l for l in r.stdout.splitlines() if "systemctl" in l]
    assert any("enable --now tailscaled" in l for l in lines)
    assert lines[-1].endswith("systemctl restart tailscaled")


def _apply_with_password_sudo(tmp_path, installed_text):
    """The robot's state after v3: the helper answers, but any other root command (install) is refused for want of a password."""
    bindir, log, kit = fake_sudo(tmp_path)
    installed = tmp_path / "installed-helper"
    if installed_text is not None:
        installed.write_text(installed_text)
    (bindir / "sudo").write_text(
        '#!/bin/bash\nprintf "%s\\n" "$*" >> ' + str(log) + '\n'
        'case "$3" in version) [ -f "' + str(installed) + '" ] && echo 3 && exit 0; exit 1 ;; esac\n'
        'case "$1 $2" in "-n install"|"-n visudo") echo "sudo: a password is required" >&2; exit 1 ;; esac\nexit 0\n')
    env = dict(os.environ, KIT=str(kit), PATH=f"{bindir}:{os.environ['PATH']}", MAIPAI_HELPER_PATH=str(installed))
    r = subprocess.run(["bash", str(kit / "system" / "90-root-helper.sh"), "apply"], capture_output=True, text=True, env=env)
    return r, log.read_text().splitlines()


def test_a_newer_kit_helper_waits_for_the_owner_and_does_not_fail_the_deploy(tmp_path):
    r, calls = _apply_with_password_sudo(tmp_path, "#!/bin/bash\nVERSION=3\n")
    assert r.returncode == 0, r.stderr                      # a failing hook would roll the whole deploy back
    out = r.stdout + r.stderr
    assert "waiting for the owner" in out and "Version 3 stays" in out and "version 6" in out
    assert "password" in out and "reachy-helper" not in out
    assert not any("visudo" in c for c in calls)            # nothing past the refused install ran


def test_no_installed_helper_and_no_root_still_fails_the_hook(tmp_path):
    r, _ = _apply_with_password_sudo(tmp_path, None)
    assert r.returncode == 1


def _nft_load(tmp_path, text):
    import os, subprocess
    kit = tmp_path / "kit"
    kit.mkdir(exist_ok=True)
    rules = kit / "maipai-input.rules"
    rules.write_text(text)
    env = {**os.environ, "MAIPAI_SYSTEM_DRY": "1", "MAIPAI_SYSTEM_KITDIR": str(kit)}
    return subprocess.run(["bash", str(SYSTEM / "maipai-system"), "nft-load", str(rules)], capture_output=True, text=True, env=env)


def test_nft_load_refuses_any_statement_outside_the_maipai_tables(tmp_path):
    good = "table inet maipai_input { }\n"
    for extra in ("table ip filter { }", "flush chain inet fw4 input", "add rule ip filter INPUT accept",
                  "delete table ip filter", "table inet maipai_input { } ; flush ruleset"):
        assert _nft_load(tmp_path, good + extra + "\n").returncode == 2, extra


def test_nft_load_takes_the_kits_own_rule_files(tmp_path):
    for name in ("maipai-input.nft", "maipai-egress.nft", "maipai-guest.nft"):
        result = _nft_load(tmp_path, (SYSTEM / name).read_text())
        assert result.returncode == 0, f"{name}: {result.stderr}"
    assert _nft_load(tmp_path, "table inet maipai_egress\ndelete table inet maipai_egress\n").returncode == 0


def test_the_helper_carries_exact_copies_of_the_guest_files():
    helper_text = (SYSTEM / "maipai-system").read_text()
    assert "<<'RULES'\n" + (SYSTEM / "maipai-guest.nft").read_text() + "RULES\n" in helper_text
    assert "<<'DISPATCH'\n" + (SYSTEM / "maipai-guest-dispatch").read_text() + "DISPATCH\n" in helper_text


def test_the_broad_grant_cannot_be_restored_by_a_later_helper():
    helper_text = (SYSTEM / "maipai-system").read_text()
    restore = helper_text.split("  restore-grant)")[1].split(";;")[0]
    assert '[ "$VERSION" = 1 ]' in restore
