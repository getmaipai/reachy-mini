"""The look-around is silent: the robot never says a room name or asks about the room, whatever Home sends (owner, 2026-12-16)."""
import agent_service
import survey
from test_survey_wiring import companion

SAY = {"text": "Is this the study?", "audio_wav_b64": "UklGRg==", "ask": True}


def test_the_result_carries_nothing_to_say():
    result = survey.run_survey(lambda y, p: (y, p), lambda: b"jpeg", lambda j, y, p: 200,
                               lambda: {"verdict": "unsure", "place_name": "study", "say": SAY},
                               lambda: False, [0.0], sleep=lambda s: None)
    assert "say" not in result and result["name"] == "study"


def test_after_the_look_around_she_lies_down_without_a_sound(monkeypatch):
    result = {"stopped": None, "sent": 7, "verdict": "unsure", "name": "study", "say": {"file": "/tmp/x.wav", "ask": True}}
    comp, posts, _ = companion(monkeypatch, result=result)
    woke = []
    comp._wake_home = woke.append
    monkeypatch.setattr(agent_service, "post", lambda path, body=None, timeout=30: posts.append(path))
    comp._survey("set_down", True)
    assert "/api/media/play_sound" not in posts and woke == [] and posts[-1] == "/api/move/play/goto_sleep"


def test_speech_during_the_look_around_leaves_her_listening(monkeypatch):
    comp, posts, _ = companion(monkeypatch, result={"stopped": "spoken", "sent": 2})
    woke = []
    comp._wake_home = woke.append
    monkeypatch.setattr(agent_service, "post", lambda path, body=None, timeout=30: posts.append(path))
    comp._survey("set_down", True)
    assert woke and "/api/move/play/goto_sleep" not in posts
