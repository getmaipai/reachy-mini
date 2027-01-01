"""Plan row C8: code with no caller is gone."""
import pathlib

import agent_service
import announce
import motion_gate


def test_plan_c8_the_names_nothing_calls_are_gone():
    assert not hasattr(announce, "start")
    assert not hasattr(motion_gate, "SCAN_DEG_PER_S")
    source = pathlib.Path(agent_service.__file__).read_text()
    assert "[0.0] * 0" not in source and "def activity(self, now)" not in source
