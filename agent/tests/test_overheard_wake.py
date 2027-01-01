"""Overheard: a held look hands what was said just before it to the Home voice connection."""
import asyncio
import json
from types import SimpleNamespace


import home_client
import overheard_keeper as ok
from test_stare_rest import look_on, rig  # noqa: F401  (the fixture and the rig)


class Alive:
    pid = 4242

    def poll(self):
        return None


def serve_with(monkeypatch, tmp_path, meta, pcm):
    for name, value in (("REQUEST", tmp_path / "req.json"), ("CLIP", tmp_path / "clip.pcm"), ("META", tmp_path / "meta.json")):
        monkeypatch.setattr(ok, name, str(value))

    def kill(pid, sig):
        (tmp_path / "meta.json").write_text(json.dumps(meta))
        if pcm:
            (tmp_path / "clip.pcm").write_bytes(pcm)

    monkeypatch.setattr("agent_service.os.kill", kill)


def test_a_look_takes_the_clip_and_the_wake_hands_it_to_home(monkeypatch, tmp_path):
    service, events = rig(monkeypatch)
    service.listener = Alive()
    pcm = b"\x01\x00" * 32000
    serve_with(monkeypatch, tmp_path, {"ok": True, "started_ms_ago": 3000, "ended_ms_ago": 1200}, pcm)
    service._quiet("no one talked", 0.3)
    service.stare_seen()
    assert service.home.overheard == ({"ok": True, "started_ms_ago": 3000, "ended_ms_ago": 1200}, pcm)
    assert service.pending_overheard is None


def test_nothing_said_wakes_as_before(monkeypatch, tmp_path):
    service, events = rig(monkeypatch)
    service.listener = Alive()
    serve_with(monkeypatch, tmp_path, {"ok": False}, b"")
    service._quiet("no one talked", 0.3)
    service.stare_seen()
    assert service.home.overheard is None and service.home.woke_by == "stare"


def test_off_takes_nothing(monkeypatch, tmp_path):
    service, events = rig(monkeypatch)
    service.listener = Alive()
    serve_with(monkeypatch, tmp_path, {"ok": True, "started_ms_ago": 3000, "ended_ms_ago": 1200}, b"\x01\x00" * 100)
    service.overheard_settings({"robot.overheard.enabled": False})
    service._quiet("no one talked", 0.3)
    service.stare_seen()
    assert service.home.overheard is None


def test_listener_clip_answer_after_eight_tenths_second_is_accepted(monkeypatch, tmp_path):
    import agent_service
    service, _ = __import__("test_stare_rest").rig(monkeypatch)
    logged = []
    monkeypatch.setattr(agent_service, "log", logged.append)
    service.listener = Alive()
    pcm = b"\x01\x00" * 32000
    for name, value in (("REQUEST", tmp_path / "req.json"), ("CLIP", tmp_path / "clip.pcm"), ("META", tmp_path / "meta.json")):
        monkeypatch.setattr(ok, name, str(value))
    clock = [100.0]                                 # a fake clock, so a busy machine cannot push the answer past the wait
    asked = []

    def sleep(seconds):
        clock[0] += seconds
        if asked and clock[0] - asked[0] >= 0.8 and not (tmp_path / "meta.json").exists():
            (tmp_path / "clip.pcm").write_bytes(pcm)
            (tmp_path / "meta.json").write_text(json.dumps({"ok": True, "started_ms_ago": 1000, "ended_ms_ago": 200}))

    monkeypatch.setattr(agent_service, "time", SimpleNamespace(monotonic=lambda: clock[0], sleep=sleep))
    monkeypatch.setattr("agent_service.os.kill", lambda pid, sig: asked.append(clock[0]))
    clip = service.take_overheard()
    assert asked
    assert clip == ({"ok": True, "started_ms_ago": 1000, "ended_ms_ago": 200}, pcm), logged


def test_it_is_on_until_home_says_off(monkeypatch):
    service, events = rig(monkeypatch)
    assert service.overheard_on is True and service.overheard_window == 4.0


def test_the_window_setting_is_kept_within_one_to_ten(monkeypatch):
    service, events = rig(monkeypatch)
    service.overheard_settings({"robot.overheard.window_seconds": 6})
    assert service.overheard_window == 6.0
    service.overheard_settings({"robot.overheard.window_seconds": 60})
    assert service.overheard_window == 6.0


def test_the_wire_sends_the_message_then_the_clip_in_microphone_blocks():
    sent = []

    class Socket:
        async def send(self, data):
            sent.append(data)

    voice = home_client.HomeVoice()
    voice.overheard = ({"started_ms_ago": 60, "ended_ms_ago": 0}, b"\x01\x00" * 2000)   # 60 ms is 960 samples, three blocks
    asyncio.run(voice.send_overheard(Socket()))
    assert json.loads(sent[0]) == {"type": "overheard", "started_ms_ago": 60, "ended_ms_ago": 0}
    assert [len(b) for b in sent[1:]] == [home_client.FRAMES * 2] * 3
    assert sum(len(b) for b in sent[1:]) == 960 * 2        # exactly the samples the two times say
    assert voice.overheard is None


def test_without_a_clip_nothing_is_sent():
    sent = []

    class Socket:
        async def send(self, data):
            sent.append(data)

    voice = home_client.HomeVoice()
    asyncio.run(voice.send_overheard(Socket()))
    assert sent == []


def test_the_idle_tick_cannot_stop_the_listener_while_the_clip_is_taken(monkeypatch, tmp_path):
    """The look runs on the busy thread, so the tick saw busy, took its 'stop the listener' branch and killed the
    listener while take_overheard still waited for its answer (6 lost clips in 9 minutes on 2026-12-26)."""
    service, events = rig(monkeypatch)
    service.listener = Alive()
    serve_with(monkeypatch, tmp_path, {"ok": True, "started_ms_ago": 3000, "ended_ms_ago": 1200}, b"\x01\x00" * 32000)
    allowed_during_wait = []
    answer = __import__("agent_service").os.kill

    def kill(pid, sig):
        allowed_during_wait.append(service.listener_may_stop())    # what the tick asks while the clip is awaited
        answer(pid, sig)

    monkeypatch.setattr("agent_service.os.kill", kill)
    service.looking = False
    service.soft_until = 0.0
    service.home.active = False                       # no conversation is open: an open one keeps the listener by itself
    assert service.listener_may_stop() is True
    assert service.take_overheard() is not None
    assert allowed_during_wait == [False]
    assert service.listener_may_stop() is True


def test_a_wake_waits_for_a_busy_worker_without_being_recounted():
    text = (__import__("pathlib").Path(__file__).parents[1] / "agent_service.py").read_text()
    loop = text.split("while not self.wake_q.empty():")[-1].split("# Auto-sleep")[0]
    assert loop.index("self.wake_q.put(heard)") < loop.rindex("self.stats().wake()")
