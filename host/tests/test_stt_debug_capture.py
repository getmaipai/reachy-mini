from __future__ import annotations

import json
import os
import wave
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from maipai_bot_host.speech.local_speech import LocalSttClient


class Capture:
    def __init__(self, samples):
        self.blocks = [samples[i:i + 512] for i in range(0, len(samples) - 511, 512)]
        self.closed = False

    def poll_blocks(self):
        if not self.blocks:
            self.closed = True
            return [np.zeros(512, dtype=np.float32)]
        blocks, self.blocks = self.blocks[:8], self.blocks[8:]
        return blocks


def voice(text="heard"):
    t = np.arange(16000 * 2) / 16000
    sound = (0.12 * np.sin(2 * np.pi * 180 * t)).astype(np.float32)
    quiet = np.zeros(16000, dtype=np.float32)
    return np.concatenate((quiet, sound, quiet)), SimpleNamespace(transcribe=lambda samples, rate: text)


def run_capture(monkeypatch, folder, text="heard"):
    monkeypatch.setenv("MAIPAI_DEV_AUDIO_CAPTURE", "1")
    monkeypatch.setenv("MAIPAI_DEV_AUDIO_DIR", str(folder))
    samples, engine = voice(text)
    client = LocalSttClient(None, engine=lambda: engine, wait=lambda: "quick")
    result = client.run(Capture(samples), patience_s=3)
    return result, samples


def test_capture_writes_audio_stats_and_private_modes(tmp_path, monkeypatch):
    folder = tmp_path / "audio-debug"
    result, _ = run_capture(monkeypatch, folder)
    wav_path, json_path = next(folder.glob("*.wav")), next(folder.glob("*.json"))
    info = json.loads(json_path.read_text())
    with wave.open(str(wav_path), "rb") as wav:
        assert (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) == (16000, 1, 2)
        frames = wav.readframes(wav.getnframes())
    assert result.kind == "final" and info["text"] == "heard"
    assert info["sample_rate"] == 16000 and info["channels"] == 1
    assert info["sample_count"] == len(frames) // 2
    assert info["seconds"] == info["sample_count"] / 16000
    assert info["peak"] > 0 and info["rms"] > 0 and info["nonzero_samples"] > 0
    assert info["outcome_kind"] == "final"
    assert (os.stat(folder).st_mode & 0o777) == 0o700
    assert (os.stat(wav_path).st_mode & 0o777) == 0o600
    assert (os.stat(json_path).st_mode & 0o777) == 0o600


def test_capture_off_creates_nothing(tmp_path, monkeypatch):
    folder = tmp_path / "audio-debug"
    monkeypatch.delenv("MAIPAI_DEV_AUDIO_CAPTURE", raising=False)
    monkeypatch.setenv("MAIPAI_DEV_AUDIO_DIR", str(folder))
    samples, engine = voice()
    LocalSttClient(None, engine=lambda: engine, wait=lambda: "quick").run(Capture(samples), patience_s=3)
    assert not folder.exists()


def test_empty_transcript_still_saves(tmp_path, monkeypatch):
    folder = tmp_path / "audio-debug"
    result, _ = run_capture(monkeypatch, folder, "")
    info = json.loads(next(folder.glob("*.json")).read_text())
    assert result.kind == "no_speech"
    assert info["text"] == "" and info["outcome_kind"] in ("no_speech", "no_speech_window")


def test_only_newest_twenty_pairs_remain(tmp_path, monkeypatch):
    folder = tmp_path / "audio-debug"
    folder.mkdir()
    for index in range(22):
        (folder / f"turn-old-{index:02}.wav").write_bytes(b"x")
        (folder / f"turn-old-{index:02}.json").write_text("{}")
        os.utime(folder / f"turn-old-{index:02}.wav", (index, index))
    run_capture(monkeypatch, folder)
    assert len(list(folder.glob("*.wav"))) == 20
    assert len(list(folder.glob("*.json"))) == 20
    assert not (folder / "turn-old-00.wav").exists()
    assert not (folder / "turn-old-01.json").exists()


def test_repo_folder_is_refused(tmp_path, monkeypatch):
    repo = Path(__file__).resolve().parents[2]
    folder = repo / ".runs" / "should-not-be-created"
    monkeypatch.setenv("MAIPAI_DEV_AUDIO_CAPTURE", "1")
    monkeypatch.setenv("MAIPAI_DEV_AUDIO_DIR", str(folder))
    samples, engine = voice()
    LocalSttClient(None, engine=lambda: engine, wait=lambda: "quick").run(Capture(samples), patience_s=3)
    assert not folder.exists()
