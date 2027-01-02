"""The robot dashboard's copy of the room numbers: one current value in the robot's memory (/dev/shm), never on its disk."""
import json
import os
import queue
import stat

import pytest

import agent_service
import home_client
import room_file

BLOCK = {"talk_share": 0.4, "talk_through_wake": 1, "directions_deg": None, "background_dbfs": -52.5}


@pytest.fixture
def shm(tmp_path, monkeypatch):
    folder = tmp_path / "shm"
    monkeypatch.setattr(room_file, "ROOM_DIR", str(folder))
    room_file.remove()
    yield folder
    room_file.remove()


def kit():
    service = agent_service.Companion.__new__(agent_service.Companion)
    service.wake_q, service.listener = queue.Queue(), None
    return service


def held(folder):
    return json.loads((folder / "room.json").read_text())


def test_the_real_folder_is_in_memory():
    assert room_file.ROOM_DIR == "/dev/shm/maipai-mind"


def test_one_private_file_with_only_the_block_its_time_and_hearing_help(shm, tmp_path, monkeypatch):
    logged = []
    monkeypatch.setattr(agent_service, "log", logged.append)
    service = kit()
    service.room_talk(True)
    service.show_room(dict(BLOCK, extra="words"))
    service.hearing_help("on screen")
    got = held(shm)
    assert set(got) == {"block", "t", "hearing"} and got["block"] == BLOCK and got["hearing"] == [True, "screen"]
    assert stat.S_IMODE(os.stat(shm / "room.json").st_mode) == 0o600
    first = got["t"]
    service.hearing_help("off quiet")
    assert held(shm)["t"] == first          # the time is the block's
    service.show_room(dict(BLOCK, talk_share=0.1))
    assert held(shm)["block"]["talk_share"] == 0.1
    assert [p.name for p in shm.iterdir()] == ["room.json"]                      # no history, no temp file left
    assert [p.name for p in tmp_path.rglob("*") if p.is_file() and p.parent != shm and p.stat().st_size and "talk_share" in p.read_text(errors="ignore")] == []
    assert not any("talk_share" in str(line) or "screen" in str(line) for line in logged)


def test_nothing_is_kept_unless_the_hub_asked_and_it_goes_when_the_hub_stops(shm):
    service = kit()
    service.hearing_help("on screen")
    assert not (shm / "room.json").exists()
    service.room_talk(True)
    service.show_room(BLOCK)
    service.room_talk(False)
    assert not (shm / "room.json").exists()
    service.room_talk(True)
    service.hearing_help("on screen")
    assert held(shm)["block"] is None       # the old block did not come back


def test_a_stale_file_is_removed_when_the_service_starts(shm, monkeypatch):
    shm.mkdir()
    (shm / "room.json").write_text("{}")
    monkeypatch.setenv("AGENT_BRAIN_MODE", "stock")
    monkeypatch.setattr(room_file.signal, "signal", lambda *a: None)
    agent_service.main()
    assert not (shm / "room.json").exists()


def test_the_file_is_removed_when_the_service_stops(shm, monkeypatch):
    handlers, exits, sent = {}, [], []
    monkeypatch.setattr(room_file.signal, "signal", lambda number, call: handlers.__setitem__(number, call))
    monkeypatch.setattr(room_file.atexit, "register", exits.append)
    monkeypatch.setattr(room_file.os, "kill", lambda pid, number: sent.append(number))
    room_file.start()
    for stop in (lambda: handlers[room_file.signal.SIGTERM](room_file.signal.SIGTERM, None), lambda: exits[0]()):
        room_file.allow(True)
        room_file.block(BLOCK)
        assert (shm / "room.json").exists()
        stop()
        assert not (shm / "room.json").exists()
    assert sent == [room_file.signal.SIGTERM]            # the service still ends as it was asked to


def test_the_client_hands_hearing_help_to_the_service(monkeypatch, capsys):
    from maipai_bot_host.presence import room_talk_view
    monkeypatch.setattr(room_talk_view, "hub_said", room_talk_view.hub_said)
    home_client.forward_hearing_help()
    room_talk_view.hub_said(True, "screen")
    room_talk_view.hub_said(False, "odd\nSLEEP")
    assert capsys.readouterr().out.splitlines() == ["HEARINGHELP on screen", "HEARINGHELP off"]


def test_the_numbers_are_shown_on_the_robots_own_dashboard_as_shipped():
    assert room_file.SHOW_ROOM_NUMBERS is True       # the owner's amendment to Home rule A1: shown live, from memory, never stored


def test_without_the_flag_only_hearing_help_and_its_time_are_kept(shm, monkeypatch):
    monkeypatch.setattr(room_file, "SHOW_ROOM_NUMBERS", False)
    clock = [1000.0]
    monkeypatch.setattr(room_file.time, "time", lambda: clock[0])
    service = kit()
    service.room_talk(True)
    service.show_room(BLOCK)
    assert not (shm / "room.json").exists()              # nothing to show yet
    service.hearing_help("on screen")
    assert held(shm) == {"t": 1000.0, "hearing": [True, "screen"]}
    clock[0] = 1010.0
    service.show_room(BLOCK)                             # the tracker still runs and the hub still asks: the value is still current
    assert held(shm) == {"t": 1010.0, "hearing": [True, "screen"]}
