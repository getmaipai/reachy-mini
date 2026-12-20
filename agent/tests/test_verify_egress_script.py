"""verify-robot-egress.sh must judge a closed robot by what got through, and a restored one by whether Stock reaches Pollen again.

Seen 2026-12-20 on a robot in Home mode: closed_blocks=0 (a dropped connection attempt sits in SYN-SENT and was counted as a connection)
and restored=0 (the check wanted volume=100 and hf_connection_mode=deployed in agent.env, which Home mode does not have).
"""
import pathlib

SCRIPT = (pathlib.Path(__file__).resolve().parents[2] / "scripts" / "verify-robot-egress.sh").read_text()


def test_dropped_attempts_do_not_count_as_connections_when_judging_closed():
    assert 'EGRESS_ESTAB_ONLY' in SCRIPT


def test_restored_does_not_depend_on_settings_a_home_mode_robot_lacks():
    assert "volume=100" not in SCRIPT and "hf_connection_mode=deployed" not in SCRIPT
