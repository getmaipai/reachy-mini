"""Home's command messages: volume, turn, look_direction, face_front, hold_still. The robot performs; Home speaks the confirmation."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import home_body  # noqa: E402
import home_client  # noqa: E402
import owner_volume  # noqa: E402


class Sink:
    def write(self, data):
        pass

    def flush(self):
        pass


class FakeProc:
    stdin = Sink()

    def poll(self):
        return None


def voice():
    v = home_client.HomeVoice()
    v.body = home_client.BodyFeatures(enabled=True)
    v.body.proc = FakeProc()
    return v


def sent(v):
    out = []
    while not v.body.lines.empty():
        out.append(json.loads(v.body.lines.get_nowait()))
    return out


def test_volume_is_clamped_stored_and_reported_to_the_kit(capsys):
    v = voice()
    assert v.perform_command({"type": "command", "name": "volume", "command_id": "volume_set", "level": 70}) is True
    assert "VOLUME 70" in capsys.readouterr().out.split("\n")
    v.perform_command({"type": "command", "name": "volume", "level": 5})
    assert "VOLUME 20" in capsys.readouterr().out.split("\n")            # the floor is 20
    v.perform_command({"type": "command", "name": "volume", "level": 500})
    assert "VOLUME 100" in capsys.readouterr().out.split("\n")
    v.perform_command({"type": "command", "name": "volume", "level": "loud"})
    assert capsys.readouterr().out == ""                                  # nonsense is ignored


def test_the_owner_volume_is_stored_in_the_kit_settings(tmp_path):
    env = tmp_path / "agent.env"
    env.write_text("AGENT_BRAIN_MODE=home\nAGENT_VOLUME=100\nAGENT_SCAN=0\n")
    owner_volume.store(str(env), 60)
    assert env.read_text() == "AGENT_BRAIN_MODE=home\nAGENT_VOLUME=60\nAGENT_SCAN=0\n"
    other = tmp_path / "new.env"
    owner_volume.store(str(other), 40)
    assert other.read_text() == "AGENT_VOLUME=40\n"
    assert owner_volume.clamp_level(33) == 35 and owner_volume.clamp_level(None) is None


def test_the_motion_commands_go_to_the_body_with_capped_numbers():
    v = voice()
    assert v.perform_command({"type": "command", "name": "turn", "yaw_deg": 180, "max_deg_per_s": 90}) is True
    assert v.perform_command({"type": "command", "name": "look_direction", "yaw_deg": 30, "pitch_deg": -15, "max_deg_per_s": 30}) is True
    assert v.perform_command({"type": "command", "name": "face_front", "max_deg_per_s": 30}) is True
    assert v.perform_command({"type": "command", "name": "hold_still", "seconds": 120}) is True
    lines = sent(v)
    assert lines[0] == {"command": "turn_by", "yaw_deg": 180.0, "max_deg_per_s": 30.0}       # never faster than 30
    assert lines[1] == {"command": "look_by", "yaw_deg": 30.0, "pitch_deg": -15.0, "max_deg_per_s": 30.0}
    assert lines[2] == {"command": "face_front", "max_deg_per_s": 30.0}
    assert lines[3] == {"command": "hold_still", "seconds": 120.0}


def test_unknown_names_and_bad_numbers_do_nothing():
    v = voice()
    assert v.perform_command({"type": "command", "name": "dance_wildly"}) is False
    assert v.perform_command({"type": "command", "name": "turn", "yaw_deg": "round"}) is False
    assert v.perform_command({"type": "command", "name": "look_direction", "yaw_deg": 900, "pitch_deg": 900}) is True
    look = sent(v)[0]
    assert abs(look["yaw_deg"]) <= 60.0 and abs(look["pitch_deg"]) <= 30.0     # a look is small
    assert v.perform_command({"type": "command", "name": "sleep"}) is False       # sleep keeps its own path


def test_turning_around_is_slow_segments_inside_the_limits():
    plan = home_body.CommandPlan()
    plan.turn_by(0.0, 180.0, 30.0, now=100.0)
    yaws, last = [], 0.0
    while (step := plan.next(100.0)) is not None:
        yaws.append(step[0])
        assert abs(step[0] - last) <= home_body.FREE_MOVE_MAX_DEG + 1e-9         # no move bigger than 60 degrees
        assert step[2] >= abs(step[0] - last) / 30.0 - 1e-9                      # at most 30 degrees a second
        last = step[0]
    assert yaws[-1] == pytest.approx(home_body.YAW_LIMIT_DEG)                    # 180 from the front stops at the limit
    other = home_body.CommandPlan()
    other.turn_by(100.0, 180.0, 30.0, now=0.0)
    ends = []
    while (step := other.next(0.0)) is not None:
        ends.append(step[0])
    assert ends[-1] == pytest.approx(-80.0)                                      # turns the way that stays inside the limits


def test_a_look_is_small_slow_and_returns_after_ten_seconds():
    plan = home_body.CommandPlan()
    plan.look_by((10.0, -8.0), 30.0, -10.0, 30.0, now=100.0)
    first = plan.next(100.0)
    assert first[0] == 40.0 and first[1] == -18.0 and first[2] >= 1.0
    assert plan.next(105.0) is None                                              # held about ten seconds
    back = plan.next(110.5)
    assert back[0] == 10.0 and back[1] == -8.0                                   # then back to where it was
    assert plan.next(120.0) is None


def test_face_front_goes_home_in_capped_segments():
    plan = home_body.CommandPlan()
    plan.face_front((150.0, 5.0), 30.0, now=0.0)
    last, ends = 150.0, []
    while (step := plan.next(0.0)) is not None:
        assert abs(step[0] - last) <= 60.0 + 1e-9
        last = step[0]
        ends.append((step[0], step[1]))
    assert ends[-1] == (0.0, home_body.HOME_PITCH_DEG)


def test_hold_still_stops_everything_until_it_times_out_or_a_move_command_comes():
    plan = home_body.CommandPlan()
    plan.turn_by(0.0, 180.0, 30.0, now=100.0)
    plan.hold_still(100.0, 120.0)
    assert plan.next(100.5) is None                                              # the planned turn is dropped
    assert plan.holding(100.5) and plan.holding(219.0) and not plan.holding(221.0)
    plan.face_front((20.0, 0.0), 30.0, now=150.0)                                # the next move command ends the hold
    assert not plan.holding(151.0) and plan.next(151.0) is not None
    plan.hold_still(300.0, 9999.0)
    assert plan.holding(300.0 + 119.0) and not plan.holding(300.0 + 121.0)       # never more than 120 s


def test_the_kit_stores_a_spoken_volume(tmp_path, monkeypatch):
    import agent_service
    posted = []
    monkeypatch.setattr(agent_service, "post", lambda path, body=None, timeout=5: posted.append((path, body)))
    monkeypatch.setattr(agent_service, "KIT", str(tmp_path))
    monkeypatch.setattr(agent_service, "log", lambda *args, **kw: None)
    agent_service.set_owner_volume("70")
    assert posted == [("/api/volume/set", {"volume": 70})]
    assert (tmp_path / "agent.env").read_text() == "AGENT_VOLUME=70\n"
    assert agent_service.VOLUME == 70 and agent_service.VOICE_VOLUME["at"] > 0
    agent_service.set_owner_volume("loud")
    assert len(posted) == 1
