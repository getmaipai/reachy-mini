"""The eyes are off on a sleeping robot, also when its limp head is outside the sleep pose (owner, 2027-01-02)."""
import inspect

import agent_service


def test_the_sleep_pose_turns_the_eyes_off():
    assert agent_service.eyes_resting(True, "enabled", None, None, None)


def test_motors_off_with_nothing_going_on_turns_the_eyes_off():
    assert agent_service.eyes_resting(False, "disabled", None, None, None)


def test_the_eyes_stay_lit_while_awake_talking_or_held():
    assert not agent_service.eyes_resting(False, "enabled", None, None, None)
    assert not agent_service.eyes_resting(False, None, None, None, None)
    assert not agent_service.eyes_resting(False, "disabled", 12.0, None, None)
    assert not agent_service.eyes_resting(False, "disabled", None, ("speak", 12.0), None)
    assert not agent_service.eyes_resting(False, "disabled", None, None, "held")


def test_the_main_loop_uses_it():
    source = inspect.getsource(agent_service.main)
    assert "eyes_resting(asleep" in source
    assert 'if asleep or ctx == "asleep":' in source
