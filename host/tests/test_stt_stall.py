"""A listening window ends even when the robot stops sending audio in the middle of what the host took for speech.

Captured on the unit 2026-11-22 (turn 00:55): a loud burst at the start counted as speech, the room noise (about 0.013 rms) stayed above the quiet
limit of 1.5 x the early floor (0.0074 -> 0.011), so the host never saw 0.65 s of quiet; the robot's own 8 s silence guard ended its listening and it
stopped sending, and the host waited for audio that never came for 255 s. No reply was spoken."""
from __future__ import annotations

import threading
from types import SimpleNamespace

import numpy as np
from maipai_bot_host.speech import local_speech as ls
from maipai_bot_host.speech.local_speech import LocalSttClient

RATE = 16000
BLOCK = 512


class StoppedStream:
    """Blocks arrive, then the robot stops sending: poll_blocks answers nothing for ever and the capture is not marked closed."""

    def __init__(self, samples):
        self.blocks = [samples[i : i + BLOCK] for i in range(0, len(samples) - BLOCK + 1, BLOCK)]
        self.closed = False

    def poll_blocks(self):
        out, self.blocks = self.blocks[:8], self.blocks[8:]
        return out


def _tone(seconds, rms, hz=180.0):
    t = np.arange(int(RATE * seconds)) / RATE
    envelope = 0.65 + 0.35 * np.sin(2 * np.pi * 4.0 * t)
    carrier = np.sin(2 * np.pi * hz * t)
    return (rms / float(np.sqrt(np.mean((envelope * carrier) ** 2))) * envelope * carrier).astype(np.float32)


def _noise(seconds, rms, seed):
    return (np.random.default_rng(seed).standard_normal(int(RATE * seconds)) * rms).astype(np.float32)


def test_audio_that_stops_while_speech_is_open_still_ends_the_turn_with_the_words(monkeypatch):
    monkeypatch.setattr(ls, "_STALL_S", 0.3, raising=False)  # the real wait is a couple of seconds; the test only needs the rule
    # a calm start (floor 0.0074), a question, then room noise above 1.5 x floor (0.013 rms) until the robot stops sending
    samples = np.concatenate((_noise(0.5, 0.0074, 1), _tone(1.5, 0.06), _noise(8.0, 0.013, 2)))
    engine = SimpleNamespace(transcribe=lambda s, rate: "what is two plus two" if s.size > RATE else "")
    client = LocalSttClient(None, engine=lambda: engine, wait=lambda: "quick")
    out: list = []
    worker = threading.Thread(target=lambda: out.append(client.run(StoppedStream(samples), patience_s=20.0)), daemon=True)
    worker.start()
    worker.join(timeout=8.0)
    assert not worker.is_alive(), "the listening loop is still waiting for audio the robot stopped sending"
    assert out[0].kind == "final" and out[0].text == "what is two plus two"
