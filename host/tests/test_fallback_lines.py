# Placement: host (speech path)
"""The canned lines the robot says when its speech engines are down."""

from __future__ import annotations

import wave

import numpy as np
from maipai_bot_host.speech.fallback_lines import LINES, FallbackLines, fallback_dir


def _write_wav(path, n=2400, rate=24000):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((np.ones(n, dtype="<i2") * 1000).tobytes())


class Playback:
    def __init__(self):
        self.pushed = []

    def output_samplerate(self):
        return 16000

    def push(self, chunk):
        self.pushed.append(chunk)


def test_lines_load_and_play_through_the_playback_path(tmp_path):
    for stem in LINES:
        _write_wav(tmp_path / f"{stem}.wav")
    lines = FallbackLines.load(tmp_path)
    assert lines
    playback = Playback()
    text = lines.say(playback, "stt-down-1")
    assert text == LINES["stt-down-1"] and len(playback.pushed) == 1
    assert len(playback.pushed[0]) == 1600  # 2400 samples at 24 kHz, resampled to 16 kHz


def test_missing_and_corrupt_files_are_skipped_and_an_empty_folder_is_falsy(tmp_path, caplog):
    (tmp_path / "stt-down-1.wav").write_bytes(b"not a wav")
    _write_wav(tmp_path / "stt-down-2.wav")
    lines = FallbackLines.load(tmp_path)
    assert lines.choose() == "stt-down-2"
    assert "render-fallback-lines.sh" in caplog.text
    empty = FallbackLines.load(tmp_path / "nothing")
    assert not empty and empty.say(Playback()) is None


def test_the_texts_are_plain_and_say_to_try_again():
    for text in LINES.values():
        assert chr(0x2014) not in text and "!" not in text and "again" in text


def test_the_folder_follows_the_env(monkeypatch, tmp_path):
    monkeypatch.delenv("MAIPAI_FALLBACK_LINES_DIR", raising=False)
    monkeypatch.setenv("MAIPAI_BOT_DATA_DIR", str(tmp_path))
    assert fallback_dir() == tmp_path / "fallback-lines"
    monkeypatch.setenv("MAIPAI_FALLBACK_LINES_DIR", str(tmp_path / "x"))
    assert fallback_dir() == tmp_path / "x"


