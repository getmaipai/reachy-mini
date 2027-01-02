"""Room readings about talk (bot-host presence/room_talk): the listener counts per block, only once the hub asked."""
import io
import json
import sys

import numpy as np
import pytest

import agent_service
import wake_listener

LOUD, QUIET = 16384, 33      # int16 levels: -6 dBFS and about -60 dBFS


class Spy:
    """Stands in for commons RoomTalk and remembers what it was fed."""

    made = []

    def __init__(self):
        self.fed, self.woke = [], 0
        Spy.made.append(self)

    def feed(self, voiced, level_dbfs, bearing_deg=None):
        self.fed.append((voiced, level_dbfs, bearing_deg))

    def wake(self):
        self.woke += 1

    def block(self):
        return {"talk_share": 0.5, "talk_through_wake": 1, "directions_deg": None, "background_dbfs": -60.0}


@pytest.fixture
def spy(monkeypatch):
    from maipai_bot_host.presence import room_talk
    Spy.made = []
    monkeypatch.setattr(room_talk, "RoomTalk", Spy)
    return Spy


def test_nothing_is_computed_before_the_hub_has_asked(spy):
    room = wake_listener.Room()
    room.feed(True, 5000.0)
    assert room.line() is None and spy.made == []
    room.command("room on\n")
    room.feed(True, 5000.0)
    assert len(spy.made) == 1
    room.command("room off\n")
    room.feed(True, 5000.0)
    assert room.line() is None and room.talk is None and len(spy.made) == 1


def test_levels_are_dbfs_and_clamped(spy):
    room = wake_listener.Room()
    room.command("room on")
    for rms in (32768.0, 327.68, 0.0, 65536.0):
        room.feed(False, rms)
    assert [level for _, level, _ in spy.made[0].fed] == [0.0, -40.0, -120.0, 0.0]
    assert {bearing for _, _, bearing in spy.made[0].fed} == {None}      # this process cannot tell where a voice came from


def test_main_feeds_every_block_and_prints_one_room_line_before_the_wake(spy, monkeypatch, tmp_path, capsys):
    import overheard_keeper
    blocks = [np.full(wake_listener.FRAME, level, dtype=np.int16).tobytes() for level in (LOUD, QUIET, LOUD)]

    class Mic:
        stdout = io.BytesIO(b"".join(blocks[1:]))

        def terminate(self):
            pass

    class Detector:
        embs = None
        scores = iter([0.0, 0.0, 0.9])

        def __init__(self, models):
            pass

        def feed(self, block):
            return next(self.scores)

        def reset(self):
            pass

    class Done(Exception):
        pass

    opened = []

    def open_mic(*args):
        if opened:
            raise Done
        opened.append(1)
        return Mic(), blocks[0]

    for name in ("melspectrogram.onnx", "embedding_model.onnx", "hey_reachy.onnx"):
        (tmp_path / name).write_bytes(b"")

    def no_keeper():
        raise RuntimeError("not in this test")

    monkeypatch.setattr(overheard_keeper, "Keeper", no_keeper)
    monkeypatch.setattr(wake_listener, "Detector", Detector)
    monkeypatch.setattr(wake_listener, "open_mic", open_mic)
    monkeypatch.setattr(wake_listener.signal, "signal", lambda *a: None)
    monkeypatch.setattr(wake_listener, "follow_service", lambda room, stream=None: room.command("room on"))
    monkeypatch.setattr(sys, "argv", ["wake_listener.py", "--models", str(tmp_path)])
    with pytest.raises(Done):
        wake_listener.main()
    lines = [line for line in capsys.readouterr().out.splitlines() if line.startswith(("ROOM", "WAKE"))]
    assert [line.split()[0] for line in lines] == ["ROOM", "WAKE"]
    assert json.loads(lines[0][5:])["talk_share"] == 0.5
    assert len(spy.made[0].fed) == 3 and spy.made[0].woke == 1
    assert spy.made[0].fed[0][:2] == (True, pytest.approx(-6.02, abs=0.01))


def test_the_listener_reads_the_service_lines():
    room = wake_listener.Room()
    thread = wake_listener.follow_service(room, io.StringIO("something else\nroom on\n"))
    thread.join(5)
    assert room.wanted


# The service side of the pipe.

BLOCK = {"talk_share": 0.4, "talk_through_wake": 1, "directions_deg": None, "background_dbfs": -52.5}


class Proc:
    def __init__(self, *lines):
        self.stdout = iter(lines)
        self.stdin = io.StringIO()

    def poll(self):
        return None


def kit():
    import queue
    service = agent_service.Companion.__new__(agent_service.Companion)
    service.wake_q, service.name_q = queue.Queue(), queue.Queue()
    return service


def test_the_service_keeps_the_block_of_this_wake_only_and_never_logs_it(monkeypatch):
    logged = []
    monkeypatch.setattr(agent_service, "log", logged.append)
    monkeypatch.setattr(agent_service, "AGENT_OBJ", None)
    service = kit()
    service.room_wanted = True
    service._read_listener(Proc("ROOM " + json.dumps(dict(BLOCK, extra="x")) + "\n", "WAKE 0.90\n"))
    assert service.heard_room == BLOCK and service.wake_q.get_nowait() == "WAKE 0.90"
    service._read_listener(Proc("WAKE 0.90\n"))          # a wake with no block never carries an older one
    assert service.heard_room is None
    service._read_listener(Proc("ROOM not json\n", "WAKE 0.90\n"))
    assert service.heard_room is None
    assert not any("talk_share" in str(line) for line in logged)


def test_the_listener_is_told_only_after_a_hub_asked(monkeypatch):
    service = kit()
    service.listener = Proc()
    service.tell_listener()
    assert service.listener.stdin.getvalue() == ""
    service.room_talk(True)
    assert service.listener.stdin.getvalue() == "room on\n"
    service.heard_room = dict(BLOCK)
    service.room_talk(False)
    assert service.listener.stdin.getvalue() == "room on\nroom off\n" and service.heard_room is None


def test_the_block_goes_to_the_client_with_a_wake_word_and_is_dropped():
    said = []
    voice = agent_service.HomeVoice(None)
    voice._say, voice.stop_listener = said.append, None
    voice.room, voice.woke_by = dict(BLOCK), "wake_word"
    voice.wake()
    word = [w for w in said[-1].split() if w.startswith("room=")]
    assert json.loads(word[0][5:]) == BLOCK and voice.room is None
    voice.room, voice.woke_by = dict(BLOCK), "antenna"
    voice.wake()
    assert "room=" not in said[-1] and voice.room is None


def test_the_listener_hands_the_service_a_reading_about_every_ten_seconds_without_a_wake(spy):
    room = wake_listener.Room()
    assert room.now() is None
    room.command("room on")
    lines = []
    for _ in range(250):          # 20 s of 80 ms blocks
        room.feed(False, 100.0)
        lines += [line for line in [room.now()] if line]
    assert len(lines) == 2 and all(line.startswith("ROOM now ") for line in lines)
    assert spy.made[0].woke == 0


def test_a_room_line_updates_the_panel_and_a_periodic_one_never_reaches_the_hub(monkeypatch):
    from maipai_bot_host.presence import room_talk_view
    shown, logged = [], []
    monkeypatch.setattr(room_talk_view, "update", shown.append)
    monkeypatch.setattr(agent_service, "log", logged.append)
    monkeypatch.setattr(agent_service, "AGENT_OBJ", None)
    service = kit()
    service.room_wanted = True
    service._read_listener(Proc("ROOM now " + json.dumps(BLOCK) + "\n"))
    assert shown == [BLOCK] and service.heard_room is None
    service._read_listener(Proc("ROOM now " + json.dumps(BLOCK) + "\n", "WAKE 0.90\n"))
    assert service.heard_room is None
    service._read_listener(Proc("ROOM " + json.dumps(BLOCK) + "\n", "WAKE 0.90\n"))
    assert shown == [BLOCK] * 3 and service.heard_room == BLOCK
    assert not any("talk_share" in str(line) for line in logged)
