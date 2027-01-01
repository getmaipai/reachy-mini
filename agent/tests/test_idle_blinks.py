"""Blink timing tied to speech (AGENT_IDLE_TIMING)."""
from types import SimpleNamespace

import agent_service
import idle_rhythm


def test_plan_p22_no_blink_while_talking_then_one_as_it_stops():
    blinks = idle_rhythm.Blinks(0.0)
    assert not any(blinks.due(t / 10, True) for t in range(0, 400))
    assert blinks.due(40.0, False)


def test_plan_p22_the_end_of_speech_blink_is_not_doubled():
    sent = []
    eyes = SimpleNamespace(raw=sent.append)
    comp = SimpleNamespace(voice_state="speaking", tones=None, activity=lambda: None, blinks=idle_rhythm.Blinks(0.0))
    agent_service.home_state(comp, eyes, "listening", 1.0)
    assert sent == []
