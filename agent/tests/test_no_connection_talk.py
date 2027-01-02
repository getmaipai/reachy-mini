"""Owner rule (2027-01-01): never unprompted. "I cannot connect" only when someone tries to talk; never "I'm back"."""
import pytest

import agent_service


def _robot(monkeypatch):
    service = agent_service.Companion.__new__(agent_service.Companion)
    service.last_line, service.said = {}, []
    monkeypatch.setattr(agent_service, "play", service.said.append)
    monkeypatch.setattr(agent_service, "play_async", service.said.append)
    return service


@pytest.mark.parametrize("line", ["brain.back", "brain.back.2", "brain.back.3"])
def test_the_back_line_is_never_played(monkeypatch, line):
    robot = _robot(monkeypatch)
    robot.say_clip(line)
    robot.say_clips([line])
    assert robot.said == []


@pytest.mark.parametrize("asked, first, expected", [
    (False, True, []), (False, False, []), (True, True, ["brain.lost"]), (True, False, ["brain.retry"])])
def test_cannot_connect_is_only_said_to_a_person(monkeypatch, asked, first, expected):
    robot = _robot(monkeypatch)
    robot.told_away = not first
    said = []
    robot.say_clips = said.extend
    robot.local = type("Local", (), {"listen": lambda self: "", "handle": lambda self, heard: None})()
    robot.person_asked = asked
    robot._local_command()
    assert said == expected


def test_eyes_show_that_home_cannot_be_reached():
    assert agent_service.look_kind(False, 0, None, None, False, None, offline=True) == "offline"
    assert agent_service.look_kind(True, 0, None, None, False, None, offline=True) == "asleep"
    step = agent_service.OFFLINE_SWAP_S
    assert [agent_service.offline_look(i * step)["c"] for i in range(3)] == ["AMBER", "BLUE", "AMBER"]


def test_every_sleep_move_plays_the_sleep_sound_quietly():
    source = open(agent_service.__file__).read()
    assert 'post("/api/move/play/goto_sleep")' not in source


def test_antennas_wave_again_every_few_seconds_while_home_is_away(monkeypatch):
    robot = _robot(monkeypatch)
    clock = [100.0]
    monkeypatch.setattr(agent_service.time, "monotonic", lambda: clock[0])
    waves = []
    robot._search_wave = lambda: waves.append(clock[0])
    robot.reconnect_until, robot.retry_at = 1000.0, 1000.0
    for step in range(100, 110):
        clock[0] = float(step)
        robot.reconnect_tick(False)
    assert waves == [100.0, 103.0, 106.0, 109.0]
