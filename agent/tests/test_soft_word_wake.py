"""Soft wake word on Reachy: the name heard while asleep wakes it quietly; Home decides; a drop goes back to sleep with no sound."""
import asyncio

import home_client
from test_stare_rest import look_on, rig  # noqa: F401  (the fixture and the rig)


def on(service, level="medium"):
    service.soft_settings({"robot.wake.soft_word": True, "robot.wake.soft_word_sensitivity": level})


def asleep(service):
    service.home.active = False
    service.app_running = False
    service.pending_overheard = None


def test_a_name_heard_asleep_wakes_quietly_with_the_clip_and_no_head_lift(monkeypatch):
    service, events = rig(monkeypatch)
    asleep(service)
    on(service)
    monkeypatch.setattr(service, "take_overheard", lambda: ({"ok": True, "started_ms_ago": 3000, "ended_ms_ago": 900}, b"\x01\x00" * 10))
    assert service.name_heard("NAME 0.90") is True
    assert service.home.woke_by == "soft_word" and service.quiet_ready
    assert service.home.overheard == ({"ok": True, "started_ms_ago": 3000, "ended_ms_ago": 900}, b"\x01\x00" * 10)
    assert ("post", "/api/move/play/wake_up") not in events and ("post", "/api/motors/set_mode/enabled") not in events


def test_it_is_off_until_home_turns_it_on(monkeypatch):
    service, _ = rig(monkeypatch)
    asleep(service)
    assert service.name_heard("NAME 0.99") is False and getattr(service.home, "woke_by", None) is None


def test_a_weak_hit_is_ignored(monkeypatch):
    service, _ = rig(monkeypatch)
    asleep(service)
    on(service, "low")
    assert service.name_heard("NAME 0.60") is False


def test_a_name_heard_while_awake_does_nothing(monkeypatch):
    service, _ = rig(monkeypatch)
    on(service)
    service.home.active = True
    assert service.name_heard("NAME 0.95") is False


def test_a_drop_goes_back_to_sleep_with_no_sound_and_no_move(monkeypatch):
    service, events = rig(monkeypatch)
    asleep(service)
    on(service)
    service.name_heard("NAME 0.95")
    del events[:]
    service.soft_dropped()
    assert not service.home.active and "sleep" in service.home.said
    assert not any(e[0] == "post" for e in events)


def test_home_taking_it_up_lifts_the_head(monkeypatch):
    service, events = rig(monkeypatch)
    asleep(service)
    on(service)
    service.name_heard("NAME 0.95")
    del events[:]
    service.soft_engaged()
    assert ("post", "/api/move/play/wake_up") in events


def _voice():
    voice = home_client.HomeVoice.__new__(home_client.HomeVoice)
    voice.sleep_requested, voice.sleep_reason = asyncio.Event(), "quiet"
    return voice


def test_the_client_tells_the_service_when_home_engages_and_when_it_drops(capsys):
    voice = _voice()
    voice.begin_soft()
    voice.engage({"type": "audio", "generation": 1})
    assert "ENGAGED" in capsys.readouterr().out and voice.engagement is None
    voice = _voice()
    voice.begin_soft()
    voice.engage({"type": "cue", "cue": "relax"})
    assert voice.sleep_requested.is_set() and voice.sleep_reason == "soft_drop"


def test_a_normal_wake_has_no_engagement_to_track():
    voice = _voice()
    voice.engage({"type": "cue", "cue": "relax"})
    assert not voice.sleep_requested.is_set()


def test_the_name_head_scores_the_newest_embeddings_and_a_missing_model_is_a_clean_off(tmp_path):
    import numpy as np
    import wake_listener

    class Head:
        def __init__(self):
            self.seen = None

        def get_inputs(self):
            return [type("I", (), {"name": "x", "shape": [1, 3, 96]})()]

        def run(self, _out, feed):
            self.seen = feed["x"]
            return [np.array([[0.8]])]

    head = Head()
    named = wake_listener.NameHead.__new__(wake_listener.NameHead)
    named.head, named.n_emb = head, 3
    embs = np.arange(5 * 96, dtype=np.float32).reshape(5, 96)
    assert named.score(embs) == np.float32(0.8).item() or abs(named.score(embs) - 0.8) < 1e-6
    assert head.seen.shape == (1, 3, 96) and (head.seen[0] == embs[-3:]).all()
    try:
        wake_listener.NameHead(str(tmp_path))
        raise AssertionError("no model, no head")
    except Exception as exc:
        assert not isinstance(exc, AssertionError)
