"""Bot-host's Own brain talks to a fake owner stack on this computer: typed turn, speech in, speech out, no outside address."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest
from maipai_bot_host import services
from maipai_bot_host.brain.interface import TurnRequest
from maipai_bot_host.brain.own_llm import OwnLLMBrain
from maipai_bot_host.config import LlmConfig
from own_stack_fake import REPLY, TRANSCRIPT, OwnStack


@pytest.fixture(autouse=True)
def restore_host_services():
    configured = services._services.copy()
    yield
    services.configure(configured)


class Playback:
    def __init__(self):
        self.pushed = 0

    def output_samplerate(self):
        return 16000

    def push(self, audio):
        self.pushed += len(audio)
        return True


def resample(audio, src, dst):
    if src == dst:
        return audio
    idx = np.linspace(0, len(audio) - 1, int(len(audio) * dst / src)).astype(int)
    return audio[idx]


def brain(stack):
    cfg = LlmConfig(url=stack.url, model="test", stt_url=stack.url, tts_url=stack.url, keep_warm_seconds=0)
    full = SimpleNamespace(brain="llm", brain_route="custom", local_stack=SimpleNamespace(enabled=False), llm=cfg)
    services.configure({"resample_audio": resample, "load_config": lambda: full})
    return OwnLLMBrain(cfg, load_config=lambda: full)


def test_typed_turn_returns_the_reply():
    with OwnStack() as s:
        events = list(brain(s).stream_turn(TurnRequest(text="hello")))
    text = "".join((e.delta_text or "") for e in events) + "".join((e.reply_text or "") for e in events)
    assert REPLY.split()[0] in text


def test_speech_in_and_out_use_only_the_fake_stack():
    with OwnStack() as s:
        b = brain(s)
        assert b.transcribe_stream(np.zeros(16000, dtype=np.float32), 16000) == TRANSCRIPT
        pb = Playback()
        assert b.speak("hello there", playback=pb) is True
        assert pb.pushed > 0
        assert all(r.startswith(("POST", "GET")) for r in s.requests)
