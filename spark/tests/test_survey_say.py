"""The robot says the room name Home returns, and listens without a wake word when Home asked a question."""
import base64
import os

import kit_service
import survey
from test_survey_wiring import companion

WAV = b"RIFF-test-bytes"


def test_the_survey_passes_say_through():
    say = {"text": "Is this the study?", "audio_wav_b64": "UklGRg==", "ask": True}
    result = survey.run_survey(lambda y, p: (y, p), lambda: b"jpeg", lambda j, y, p: 200,
                               lambda: {"verdict": "unsure", "place_name": "study", "say": say},
                               lambda: False, [0.0], sleep=lambda s: None)
    assert result["say"] == say


def test_save_say_writes_the_sound_and_drops_the_words(tmp_path):
    result = {"say": {"text": "secret words", "audio_wav_b64": base64.b64encode(WAV).decode(), "ask": True}}
    survey.save_say(result, str(tmp_path / "say.wav"))
    assert result["say"] == {"file": str(tmp_path / "say.wav"), "ask": True}
    assert (tmp_path / "say.wav").read_bytes() == WAV


def test_save_say_without_sound_leaves_nothing_to_say(tmp_path):
    for say in (None, {"text": "x", "audio_wav_b64": None, "ask": True}, {"audio_wav_b64": "%%%"}):
        result = {"say": say}
        survey.save_say(result, str(tmp_path / "say.wav"))
        assert "say" not in result and not (tmp_path / "say.wav").exists()


def run(monkeypatch, tmp_path, ask):
    wav = tmp_path / "say.wav"
    wav.write_bytes(WAV)
    result = {"stopped": None, "sent": 7, "verdict": "new", "name": "x", "say": {"file": str(wav), "ask": ask}}
    comp, posts, _ = companion(monkeypatch, result=result)
    woke = []
    comp._wake_home = woke.append
    monkeypatch.setattr(kit_service, "post", lambda path, body=None, timeout=30: posts.append((path, body) if body else path))
    comp._survey("set_down", True)
    return wav, posts, woke


def test_the_name_is_played_then_the_file_removed(monkeypatch, tmp_path):
    wav, posts, woke = run(monkeypatch, tmp_path, False)
    assert ("/api/media/play_sound", {"file": str(wav)}) in posts
    assert not os.path.exists(wav) and woke == [] and posts[-1] == "/api/move/play/goto_sleep"


def test_a_question_keeps_listening_instead_of_lying_down(monkeypatch, tmp_path):
    wav, posts, woke = run(monkeypatch, tmp_path, True)
    assert woke == ["the room question"] and "/api/move/play/goto_sleep" not in posts
