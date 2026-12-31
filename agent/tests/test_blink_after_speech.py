"""The eyes blink once when the robot finishes talking."""
import types

import agent_service


class Eyes:
    def __init__(self):
        self.sent = []

    def raw(self, line):
        self.sent.append(line)


def test_one_blink_when_speech_ends():
    comp = types.SimpleNamespace(voice_state=None, activity=lambda now: None)
    eyes = Eyes()
    for state in ("listening", "thinking", "speaking"):
        agent_service.home_state(comp, eyes, state, 100.0)
    assert eyes.sent == []
    assert agent_service.home_state(comp, eyes, "listening", 101.0) == ("listen", 101.0 + agent_service.LISTEN_EYES_S)
    assert eyes.sent == ["BLINK"]
    agent_service.home_state(comp, eyes, "thinking", 102.0)
    assert eyes.sent == ["BLINK"]
