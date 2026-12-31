"""The opt-in chirps, antenna gestures and surroundings mood, driven through the agent's own loops and methods."""
import math

import pytest

import agent_service
import lively_extras


class Stop(Exception):
    pass


@pytest.fixture
def comp(monkeypatch, tmp_path):
    played, logs = [], []
    monkeypatch.setattr(agent_service, "log", logs.append)
    monkeypatch.setattr(agent_service, "play", played.append)
    monkeypatch.setattr(agent_service, "play_async", played.append)
    monkeypatch.setattr(agent_service, "SOUNDS", str(tmp_path / "sounds"))
    monkeypatch.setattr(agent_service, "KIT", str(tmp_path))
    monkeypatch.setattr(agent_service, "SURROUNDINGS", None)
    monkeypatch.setattr(agent_service, "SOFT_WAKE", 1)
    for name in ("AGENT_CHIRPS", "AGENT_ANTENNA_GESTURES", "AGENT_SURROUNDINGS_MOOD"):
        monkeypatch.delenv(name, raising=False)
    agent_service.MOOD_LOOK.look = None
    c = agent_service.Companion()
    c.played, c.logs = played, logs
    yield c
    agent_service.MOOD_LOOK.look = None


def test_every_extra_is_off_by_default(comp):
    agent_service.start_extras(comp)
    assert comp.chirps is None and agent_service.SURROUNDINGS is None
    comp.chirp("petted")
    assert comp.home_hearing() is True and comp.played == ["ready.wav"]


def test_plan_p72_a_wake_and_a_pat_chirp_and_quiet_hours_and_a_dark_room_silence_them(comp, monkeypatch, tmp_path):
    import shared_look_runner

    monkeypatch.setenv("AGENT_CHIRPS", "1")
    agent_service.start_extras(comp)
    comp.home_hearing()
    comp.antenna_gesture(type("G", (), {"kind": "push", "side": "left"})())
    assert comp.played == ["chirp-hello.wav", "chirp-purr.wav"]
    assert (tmp_path / "sounds" / "chirp-purr.wav").stat().st_size > 1000
    comp.home_hearing()                       # inside the gap: the usual chime still says it can hear you
    assert comp.played[-1] == "ready.wav"
    assert comp.chirp_wav("face_found") is None          # the robot's own notice never makes a sound

    for dark, quiet in ((True, False), (False, True)):
        agent_service.start_extras(comp)    # a fresh gate
        agent_service.surroundings_tick(comp, 0.0, 17.0 if dark else 10.0)
        comp.quiet_values = {"household.quiet_hours.enabled": True}
        monkeypatch.setattr(shared_look_runner, "quiet_now", lambda values, q=quiet: q)
        assert comp.chirp_wav("petted") is None


def antennas(present_right=0.0, present_left=0.0, goal=0.0, mode="enabled"):
    return {"antennas_position": [present_right, present_left], "target_antennas_position": [goal, goal], "control_mode": mode}


def test_p30_part_a_push_while_the_antennas_move_counts_and_following_a_command_does_not(comp, monkeypatch):
    """Missing: the thresholds and the daemon's real lag are unmeasured on a robot."""
    monkeypatch.setenv("AGENT_ANTENNA_GESTURES", "1")
    clock, step, pats = [1000.0], [0], []
    swing = [0.6 * math.sin(i / 3) for i in range(60)]     # the robot moving both antennas itself
    reads = [antennas(g, g, goal=g) for g in swing]
    reads += [antennas(g, g + 1.0, goal=g) for g in swing[:8]]      # a hand holds the left one away from the command
    reads += [antennas(g, g, goal=g) for g in swing[:12]]

    def get_json(path, timeout=1):
        assert path == lively_extras.GESTURE_PATH
        return reads[step[0]]

    def sleep(seconds):
        clock[0] += seconds
        step[0] += 1
        if step[0] >= len(reads):
            raise Stop

    monkeypatch.setattr(agent_service, "get_json", get_json)
    monkeypatch.setattr(agent_service, "lock_out_stock_startup", lambda: None)
    monkeypatch.setattr(agent_service, "note_pat", lambda: pats.append(clock[0]))
    monkeypatch.setattr(agent_service.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(agent_service.time, "sleep", sleep)
    monkeypatch.setitem(agent_service.AGENT_STATE, "asleep", False)
    with pytest.raises(Stop):
        agent_service.touch_watch(comp)
    assert [m for m in comp.logs if m.startswith("antenna gesture")] == ["antenna gesture: push (left)"]
    assert len(pats) == 1


def test_p30_limp_antennas_are_never_a_gesture():
    gestures = lively_extras.Gestures()
    assert all(gestures.update(antennas(1.0, 1.0, mode="disabled"), i / 10) is None for i in range(30))


def test_plan_p57_a_dark_room_noise_and_a_low_battery_move_the_mood_the_eyes_show(comp, monkeypatch):
    monkeypatch.setenv("AGENT_SURROUNDINGS_MOOD", "1")
    monkeypatch.setattr(agent_service.care_mood_unit.DEFAULT, "record", lambda: {})
    agent_service.start_extras(comp)
    mood = agent_service.SURROUNDINGS.mood
    agent_service.surroundings_tick(comp, 0.0, 10.0)
    assert mood.read() == (0, 0, 0)                      # a bright room says nothing
    comp.power_state = "low"
    agent_service.surroundings_tick(comp, 0.0, None)
    assert mood.read()[0] < 0
    comp.power_state = None
    comp.rest_sound("SHORT 0.10 9000", 100.0)            # the wake listener heard a bang
    agent_service.surroundings_tick(comp, 110.0, 17.0)
    assert mood.read()[1] > 0 and agent_service.idle_look(5000.0) == agent_service.IDLE
    agent_service.surroundings_tick(comp, 500.0, 17.0)   # the noise is long over and the room is dark
    assert agent_service.idle_look(6000.0) == agent_service.IDLE_SLEEPY
