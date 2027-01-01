"""The robot plays the shared thinking ping: after a person's wake, from when Home starts thinking until it stops."""

import agent_service
from test_home_cue import companion, fresh_cue


class Eyes:
    def raw(self, line):
        pass


def robot(monkeypatch):
    sounds = []

    class Ping:                       # the looping player, without its thread
        def start(self):
            if agent_service.SOFT_WAKE:
                sounds.append("ping on")
            return bool(agent_service.SOFT_WAKE)

        def end(self):
            sounds.append("ping off")

    monkeypatch.setattr(agent_service, "play", lambda name: sounds.append(name))
    monkeypatch.setattr(agent_service, "play_async", lambda name: sounds.append(name))
    monkeypatch.setattr(agent_service, "THINK_TONE", Ping())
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


def test_plan_rv3_a_wake_word_sounds_the_thinking_tone_when_speech_ends(monkeypatch):
    """Owner, 2026-12-31: no chime when Home hears. The listening sound comes with the pose (test_listening_signs.py)."""
    comp, sounds = robot(monkeypatch)
    comp._wake_and_chat("wake word")
    comp.home_hearing()
    states(comp, "listening")
    assert sounds == []
    states(comp, "thinking", "thinking")
    assert sounds == ["ping on"]                                 # it pings while Home works on the answer
    states(comp, "speaking", "listening", "thinking")
    assert sounds == ["ping on", "ping off"]                     # it stops when the answer starts; a later turn stays quiet


def test_plan_rv3_a_soft_wake_gets_only_the_thinking_tone_and_a_dropped_one_gets_nothing(monkeypatch):
    comp, sounds = robot(monkeypatch)
    comp._wake_and_chat("soft word")
    comp.home_hearing()
    states(comp, "listening")
    assert sounds == []                                          # overheard speech Home drops makes no sound
    states(comp, "thinking")
    assert sounds == ["ping on"]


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
    (tmp_path / "thinking.wav").write_bytes(b"the two-note tone of 2026-12-31")
    (tmp_path / "listening.wav").write_bytes(b"the listening beeps of 2026-12-31")
    agent_service.make_sounds()
    assert (tmp_path / agent_service.THINK_FILE).stat().st_size > 100000        # several loops of the ping
    assert not (tmp_path / "thinking.wav").exists() and not (tmp_path / "listening.wav").exists()
