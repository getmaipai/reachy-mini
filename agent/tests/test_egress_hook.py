"""The egress hook renders per-family sets, refuses a closed deploy without a router address, and undo removes the table."""
import os
import pathlib
import re
import subprocess

AGENT_DIR = pathlib.Path(__file__).resolve().parents[1]
SYSTEM = AGENT_DIR / "system"


def hook(tmp_path, action, **env):
    """Run 50-egress.sh against a scratch kit. A fake sudo records its arguments and runs nothing."""
    (tmp_path / "system").mkdir(exist_ok=True)
    for name in ("maipai-egress.nft", "lib-root.sh", "maipai-system"):
        (tmp_path / "system" / name).write_text((SYSTEM / name).read_text())
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    log = tmp_path / "sudo.log"
    (bindir / "sudo").write_text('#!/bin/bash\nprintf "%s\\n" "$*" >> ' + str(log) + "\nexit 0\n")
    (bindir / "sudo").chmod(0o755)
    # and a fake crontab, so a test never writes this computer's own: macOS blocks that write until someone answers a prompt
    (bindir / "crontab").write_text('#!/bin/bash\n[ "$1" = -l ] && cat ' + str(tmp_path / "cron") + ' 2>/dev/null || cat > ' + str(tmp_path / "cron") + '\n')
    (bindir / "crontab").chmod(0o755)
    base = {k: v for k, v in os.environ.items() if not k.startswith(("MAIPAI_REACHY_", "AGENT_EGRESS"))}   # a deploy exports these; a test sets its own
    full = dict(base, KIT=str(tmp_path), PATH=f"{bindir}:{os.environ['PATH']}", MAIPAI_SYSTEM_DRY="1", **env)
    r = subprocess.run(["bash", str(SYSTEM / "50-egress.sh"), action], capture_output=True, text=True, env=full)
    calls = log.read_text().splitlines() if log.exists() else []
    return r, calls


def render(tmp_path, **env):
    r, _ = hook(tmp_path, "render", **env)
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_render_fills_a_set_for_each_family(tmp_path):
    out = render(tmp_path, MAIPAI_REACHY_HUB_ADDRESS="192.0.2.20 fe80::20", MAIPAI_REACHY_ROUTER_ADDRESS="192.0.2.1")
    assert "@SETS@" not in out.split("\n")[3]
    assert "set brain4 { type ipv4_addr;     elements = { 192.0.2.20 } }" in out
    assert "set brain6 { type ipv6_addr;     elements = { fe80::20 } }" in out
    assert "set dns4 { type ipv4_addr;     elements = { 192.0.2.1 } }" in out
    assert "set ntp4 { type ipv4_addr;     elements = { 192.0.2.1 } }" in out
    assert "hook output priority -10" in out and "policy accept" in out


def test_closed_mode_without_a_router_address_refuses(tmp_path):
    r, _ = hook(tmp_path, "pre-deploy", MAIPAI_REACHY_HUB_ADDRESS="192.0.2.20", MAIPAI_REACHY_ROUTER_ADDRESS="", AGENT_EGRESS_MODE="closed")
    assert r.returncode == 1
    assert "MAIPAI_REACHY_ROUTER_ADDRESS" in r.stderr


def test_stock_mode_renders_no_drop_rule(tmp_path):
    r, _ = hook(tmp_path, "render", MAIPAI_REACHY_HUB_ADDRESS="192.0.2.20", MAIPAI_REACHY_ROUTER_ADDRESS="192.0.2.1", AGENT_EGRESS_MODE="stock")
    assert r.returncode == 0, r.stderr
    out = r.stdout
    body = "\n".join(line for line in out.splitlines() if not line.lstrip().startswith("#"))
    assert not re.search(r"\bdrop\b", body)
    assert "hf.space" in r.stderr and "huggingface.co" in r.stderr


def test_stock_render_stdout_is_only_rules(tmp_path):
    r, _ = hook(tmp_path, "render", AGENT_EGRESS_MODE="stock", MAIPAI_REACHY_HUB_ADDRESS="192.0.2.20", MAIPAI_REACHY_ROUTER_ADDRESS="192.0.2.1")
    assert r.returncode == 0, r.stderr
    assert not any(line.startswith("egress:") for line in r.stdout.splitlines())
    assert "table inet" in r.stdout
    assert "egress: Stock reaches Pollen's hosted service names through huggingface.co and hf.space" in r.stderr


def test_junk_addresses_are_dropped(tmp_path):
    out = render(tmp_path, MAIPAI_REACHY_HUB_ADDRESS="192.0.2.20 ;rm -rf bad fe80::20", MAIPAI_REACHY_ROUTER_ADDRESS="192.0.2.1 not-an-ip")
    assert "rm -rf" not in out and "not-an-ip" not in out
    assert "set brain4 { type ipv4_addr;     elements = { 192.0.2.20 } }" in out
    assert "set brain6 { type ipv6_addr;     elements = { fe80::20 } }" in out


def test_the_drop_rule_is_last_in_closed_mode(tmp_path):
    lines = [line.strip() for line in render(tmp_path, MAIPAI_REACHY_HUB_ADDRESS="192.0.2.20", MAIPAI_REACHY_ROUTER_ADDRESS="192.0.2.1", AGENT_EGRESS_MODE="closed").splitlines()]
    rules = [line for line in lines if line and not set(line) <= set("}")]
    assert rules[-1] == 'counter log prefix "maipai-egress-drop " drop'
    assert len([line for line in rules if re.search(r"\bdrop\b", line)]) == 1


def test_undo_removes_the_table_and_the_cron_line(tmp_path):
    r, calls = hook(tmp_path, "apply", MAIPAI_REACHY_HUB_ADDRESS="192.0.2.20", MAIPAI_REACHY_ROUTER_ADDRESS="192.0.2.1")
    assert r.returncode == 0, r.stderr
    assert any(c.endswith("nft-load %s/maipai-egress.rules" % tmp_path.name) or c.endswith("nft-load %s" % (tmp_path / "maipai-egress.rules")) for c in calls), calls
    u, undo_calls = hook(tmp_path, "undo", MAIPAI_REACHY_HUB_ADDRESS="192.0.2.20", MAIPAI_REACHY_ROUTER_ADDRESS="192.0.2.1")
    assert u.returncode == 0, u.stderr
    assert any("nft-load" in c for c in undo_calls), undo_calls
    assert "delete table inet maipai_egress" in (tmp_path / "maipai-egress-off.rules").read_text()
    assert not (tmp_path / ".egress-confirmed").exists()


def test_apply_arms_the_self_lift_timer_until_it_is_confirmed(tmp_path):
    r, _ = hook(tmp_path, "apply", MAIPAI_REACHY_HUB_ADDRESS="192.0.2.20", MAIPAI_REACHY_ROUTER_ADDRESS="192.0.2.1")
    assert "sleep 180" in r.stdout or "180 s" in r.stdout
    (tmp_path / ".egress-confirmed").write_text("ok\n")
    again, _ = hook(tmp_path, "apply", MAIPAI_REACHY_HUB_ADDRESS="192.0.2.20", MAIPAI_REACHY_ROUTER_ADDRESS="192.0.2.1")
    assert "180 s" not in again.stdout

def test_default_mode_is_stock_so_a_deploy_cuts_nothing(tmp_path):
    out = render(tmp_path, MAIPAI_REACHY_HUB_ADDRESS="192.0.2.20", MAIPAI_REACHY_ROUTER_ADDRESS="192.0.2.1")
    body = "\n".join(line for line in out.splitlines() if not line.lstrip().startswith("#"))
    assert not re.search(r"\bdrop\b", body)


def test_no_blanket_established_rule(tmp_path):
    out = render(tmp_path, MAIPAI_REACHY_HUB_ADDRESS="192.0.2.20", MAIPAI_REACHY_ROUTER_ADDRESS="192.0.2.1", AGENT_EGRESS_MODE="closed")
    assert "established" not in "\n".join(line for line in out.splitlines() if not line.lstrip().startswith("#"))


def test_template_has_no_meta_l4proto_dport(tmp_path):
    settings = {
        "MAIPAI_REACHY_HUB_ADDRESS": "192.0.2.20",
        "MAIPAI_REACHY_ROUTER_ADDRESS": "192.0.2.1",
    }
    for mode in ("stock", "closed"):
        out = render(tmp_path, **settings, AGENT_EGRESS_MODE=mode)
        lines = out.splitlines()
        assert not any(re.search(r"meta l4proto (udp|tcp) dport", line) for line in lines)
        for line in lines:
            if re.search(r"\bdport (53|123)\b", line):
                assert line.lstrip().startswith(("udp dport", "tcp dport")), line
        assert any(re.match(r"\s*set dns4\b", line) for line in lines)
        assert any(re.match(r"\s*set ntp4\b", line) for line in lines)



def test_the_self_lift_delay_can_be_lengthened_for_the_outbound_check_and_falls_back_to_180(tmp_path):
    # Seen 2026-12-24: a closed deploy takes about 140 s, so a 180 s timer lifted the rules while the check was still testing.
    long, _ = hook(tmp_path, "apply", MAIPAI_REACHY_HUB_ADDRESS="192.0.2.20", MAIPAI_REACHY_ROUTER_ADDRESS="192.0.2.1", AGENT_EGRESS_LIFT_S="420")
    assert "420 s" in long.stdout and "180 s" not in long.stdout
    odd, _ = hook(tmp_path, "apply", MAIPAI_REACHY_HUB_ADDRESS="192.0.2.20", MAIPAI_REACHY_ROUTER_ADDRESS="192.0.2.1", AGENT_EGRESS_LIFT_S="soon")
    assert "180 s" in odd.stdout
