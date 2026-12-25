"""The handling pool arrives with the clip bundle, and a live line travels from Home through the helper to the kit."""
import hashlib
import json

import home_clips
import agent_service


def _bundle(clips):
    sha = hashlib.sha256("".join(c["sha256"] for c in sorted(clips, key=lambda c: c["id"])).encode()).hexdigest()
    return {"bundle_sha256": sha, "clips": clips}


def _entry(cid, data):
    return {"id": cid, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "text": cid, "voice_id": "v", "file": f"{cid}.wav"}


def test_sync_fetches_the_handling_pool_and_refreshes_it_when_it_changes(tmp_path):
    bundled = tmp_path / "clips"
    bundled.mkdir()
    (bundled / "manifest.json").write_text(json.dumps({"clips": [{"id": "brain.lost", "file": "brain_lost.wav", "text": "x"}]}))
    audio = {"brain-lost": b"a", "move-held-01": b"b", "move-down-01": b"c", "greeting-01": b"d"}  # a line this robot has no use for

    def get(path):
        if path == home_clips.BUNDLE_PATH:
            return json.dumps(_bundle([_entry(k, v) for k, v in audio.items()])).encode()
        return audio[path[len(home_clips.CLIP_PATH):]]

    home = tmp_path / "home-clips"
    assert home_clips.sync(get, str(bundled), str(home)) == "updated"
    assert (home / "move-held-01.wav").read_bytes() == b"b" and (home / "move-down-01.wav").exists()
    assert not (home / "greeting-01.wav").exists()
    assert home_clips.sync(get, str(bundled), str(home)) == "same"
    audio["move-held-01"] = b"fresh"
    assert home_clips.sync(get, str(bundled), str(home)) == "updated"
    assert (home / "move-held-01.wav").read_bytes() == b"fresh"


def test_the_kit_waits_about_a_second_for_a_live_line(monkeypatch):
    voice = agent_service.HomeVoice(events=None)
    sent = []

    def say(word):
        sent.append(word)
        seq = word.split()[1]
        voice.line_arrived(f"{seq} /tmp/move-held-live.wav")

    monkeypatch.setattr(voice, "_say", say)
    assert voice.live_line("held", timeout=0.5) == "/tmp/move-held-live.wav"
    assert sent[0].split()[0] == "handling" and sent[0].split()[2] == "held"
    monkeypatch.setattr(voice, "_say", lambda word: None)
    assert voice.live_line("held", timeout=0.05) is None
    voice.line_arrived("999 /tmp/late.wav")      # a late answer is dropped, not said at the next event
    assert voice.live_line("held", timeout=0.05) is None


def test_an_empty_live_answer_is_none(monkeypatch):
    voice = agent_service.HomeVoice(events=None)
    monkeypatch.setattr(voice, "_say", lambda word: voice.line_arrived(word.split()[1] + " "))
    assert voice.live_line("down", timeout=0.5) is None
