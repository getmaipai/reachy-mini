"""The robot plays the shared soft tones: one thinking tone after a person's wake, when Home starts thinking."""

import agent_service
from test_home_cue import companion, fresh_cue


class Eyes:
    def raw(self, line):
        pass


def robot(monkeypatch):
    sounds = []
    monkeypatch.setattr(agent_service, "play", lambda name: sounds.append(name))
    monkeypatch.setattr(agent_service, "play_async", lambda name: sounds.append(name))
    monkeypatch.setattr(agent_service, "SOFT_WAKE", 1)
    fresh_cue(monkeypatch)
    comp = companion(monkeypatch, [])
    comp.voice_state = None
    comp.activity = lambda *when: None
    comp._camera_back = lambda: None
    return comp, sounds


def states(comp, *values):
    for value in values:
        agent_service.home_state(comp, Eyes(), value, 100.0)


def test_plan_rv3_a_wake_word_rings_when_heard_then_sounds_the_thinking_tone_when_speech_ends(monkeypatch):
    comp, sounds = robot(monkeypatch)
    comp._wake_and_chat("wake word")
    assert sounds == []                                          # nothing before Home can hear
    comp.home_hearing()
    states(comp, "listening")
    assert sounds == ["ready.wav"]
    states(comp, "thinking", "speaking", "listening", "thinking")
    assert sounds == ["ready.wav", "thinking.wav"]


def test_plan_rv3_a_soft_wake_gets_only_the_thinking_tone_and_a_dropped_one_gets_nothing(monkeypatch):
    comp, sounds = robot(monkeypatch)
    comp._wake_and_chat("soft word")
    comp.home_hearing()
    states(comp, "listening")
    assert sounds == []                                          # overheard speech Home drops makes no sound
    states(comp, "thinking")
    assert sounds == ["thinking.wav"]


def test_plan_rv3_no_tone_for_a_session_the_robot_opened_itself_or_with_soft_sounds_off(monkeypatch):
    comp, sounds = robot(monkeypatch)
    comp._wake_and_chat("wake word")
    comp._wake_and_chat("announce")
    states(comp, "thinking")
    monkeypatch.setattr(agent_service, "SOFT_WAKE", 0)
    comp._wake_and_chat("wake word")
    states(comp, "listening", "thinking")
    assert sounds == []


def test_plan_rv3_the_thinking_tone_file_is_written_with_the_other_cue_sounds(monkeypatch, tmp_path):
    monkeypatch.setattr(agent_service, "SOUNDS", str(tmp_path))
    agent_service.make_sounds()
    assert (tmp_path / "thinking.wav").stat().st_size > 1000
