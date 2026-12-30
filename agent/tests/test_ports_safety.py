"""The port rules cannot take the robot off the LAN: they touch only TCP 22, 7860 and 8000, and the timer and reboot path are bounded."""
import os
import pathlib
import re
import subprocess

SYSTEM = pathlib.Path(__file__).resolve().parents[1] / "system"
HOOK = (SYSTEM / "20-ports.sh").read_text()


def rules(tmp_path):
    (tmp_path / "system").mkdir(exist_ok=True)
    (tmp_path / "system" / "maipai-input.nft").write_text((SYSTEM / "maipai-input.nft").read_text())
    env = dict(os.environ, KIT=str(tmp_path), MAIPAI_REACHY_ADMIN_ADDRESSES="192.0.2.10", MAIPAI_REACHY_HUB_ADDRESS="")
    return subprocess.run(["bash", str(SYSTEM / "20-ports.sh"), "render"], capture_output=True, text=True, env=env).stdout


def test_only_three_tcp_ports_are_ever_dropped(tmp_path):
    text = rules(tmp_path)
    drops = [line.strip() for line in text.splitlines() if re.search(r"\bdrop\b|\breject\b", line)]
    assert drops == ["tcp dport { 22, 7860, 8000 } counter drop"]


def test_no_rule_mentions_dhcp_mdns_arp_icmp_or_other_udp(tmp_path):
    body = "\n".join(line for line in rules(tmp_path).splitlines() if not line.lstrip().startswith("#"))
    for word in ("udp", "icmp", "icmpv6", "arp", "ether", "67", "68", "5353", "546", "547"):
        assert not re.search(r"\b%s\b" % word, body), word
    assert "policy accept" in body and "hook input" in body and "hook output" not in body and "forward" not in body


def test_rules_load_at_boot_only_when_confirmed():
    assert "@reboot [ -f $KIT/.ports-confirmed ] && $(helper_cmd) nft-load $RULES" in HOOK


def test_unconfirmed_rules_lift_by_timer_and_the_timer_dies_with_a_reboot():
    # the timer is a background shell (setsid, sleep 180): a reboot kills it, and the boot-time load needs the confirmation file,
    # so unconfirmed rules are gone after either 180 s or the next boot, never both loaded and unconfirmed
    assert "sleep 180" in HOOK and "$(helper_cmd) nft-drop" in HOOK
    assert "[ ! -f \"$KIT/.ports-confirmed\" ]" in HOOK


def test_undo_removes_the_confirmation_and_the_cron_line():
    undo = HOOK.split("undo)")[1]
    assert ".ports-confirmed" in undo and "grep -v 'maipai-input.rules'" in undo
