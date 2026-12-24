"""verify-robot-egress.sh must judge a closed robot by what got through, and a restored one by whether Stock reaches Pollen again.

Seen 2026-12-20 on a robot in Home mode: closed_blocks=0 (a dropped connection attempt sits in SYN-SENT and was counted as a connection)
and restored=0 (the check wanted volume=100 and hf_connection_mode=deployed in agent.env, which Home mode does not have).
"""
import pathlib

SCRIPT = (pathlib.Path(__file__).resolve().parents[2] / "scripts" / "verify-robot-egress.sh").read_text()


def test_closed_is_judged_by_traffic_that_got_through_not_by_listed_sockets():
    # Seen 2026-12-24: the daemon's connections opened before the rules loaded stay ESTAB for minutes while their packets are dropped.
    assert 'EGRESS_ACKED' in SCRIPT and 'EGRESS_ESTAB_ONLY' not in SCRIPT


def test_restored_does_not_depend_on_settings_a_home_mode_robot_lacks():
    assert "volume=100" not in SCRIPT and "hf_connection_mode=deployed" not in SCRIPT
