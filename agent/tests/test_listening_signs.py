"""Listening is shown three ways at once: the pose (antennas in, head tilted), cyan eyes and the listening tone.

Owner, 2026-12-31: the three ran on three separate rules (the pose from the voice client, the eyes from Home's state, a chime
only after a wake word), so they never came together. Now the client's one `listen_pose` call starts and ends all three.
"""
import os
import types

import agent_service
import home_body
import home_client


def live_body(monkeypatch):
    body = home_client.BodyFeatures()
    body.proc = type("Alive", (), {"poll": lambda self: None})()
    sent, said = [], []
    body._enqueue = sent.append
    monkeypatch.setattr(home_client, "emit", said.append)
    return body, sent, said


def test_every_pose_the_body_gets_is_told_to_the_kit(monkeypatch):
    body, sent, said = live_body(monkeypatch)
    body.listen_pose(True, "woke by wake_word, Home hears the microphone")
    body.listen_pose(False, "Home is thinking")
    assert ["listen_on" in sent[0], "listen_off" in sent[1]] == [True, True]
    assert said == ["POSE on woke by wake_word, Home hears the microphone", "POSE off Home is thinking"]


def test_no_body_means_no_sign_at_all(monkeypatch):
    body, sent, said = live_body(monkeypatch)
    body.proc = None
    body.listen_pose(True, "a held look")
    assert sent == [] and said == []          # never cyan eyes and a tone with no pose


def test_the_signs_wait_until_the_robot_has_finished_its_answer(monkeypatch):
    """Home says `listening` when the reply is sent, which can be seconds before it has been said."""
    body, sent, said = live_body(monkeypatch)
    body.note_direction = lambda *a, **k: None
    body.turn_early = lambda *a: None
    playing = [True]
    body.played = lambda: not playing[0]
    body.state("speaking")
    said.clear()
    body.state("listening")
    body.on_poll(10.0, {"speech_detected": True}, {"head_pose": {"yaw": 0.0}}, False, True)    # its own voice is not a person
    assert not any(line.startswith("POSE on") for line in said)
    playing[0] = False
    body.on_poll(10.1, {}, {"head_pose": {"yaw": 0.0}}, False, False)
    assert said == ["POSE on Home answered and listens again"]


def test_the_body_tells_the_client_when_the_pose_ends_by_itself(monkeypatch):
    read_fd, write_fd = os.pipe()
    monkeypatch.setenv("AGENT_STARE_FD", str(write_fd))
    now = [50.0]
    monkeypatch.setattr(home_body.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(home_body, "_listening", False)
    home_body.set_listening_pose(True, "woke by antenna")
    now[0] += home_body.LISTEN_QUIET_S + 0.1
    assert not home_body.listening_pose()
    body, _, said = live_body(monkeypatch)
    body.stare_fd = read_fd
    assert body.take_stare() is False         # a pose ending is not a held look
    assert said == ["POSE off the body ended it"]
    home_body.tell_client("stare")
    assert body.take_stare() is True
    os.close(read_fd)
    os.close(write_fd)


class Tone:
    def __init__(self):
        self.calls = []

    def start(self):
        self.calls.append("start")
        return True

    def end(self):
        self.calls.append("end")


def test_pose_on_turns_the_eyes_cyan_and_starts_the_tone_and_off_ends_them(monkeypatch):
    tone = Tone()
    monkeypatch.setattr(agent_service, "LISTEN_TONE", tone)
    monkeypatch.setattr(agent_service, "log", lambda message: None)
    convo = agent_service.listening_sign(None, "on a held look", 100.0, ("speak", 130.0))
    assert convo == ("listen", 100.0 + agent_service.LISTEN_EYES_S) and tone.calls == ["start"]
    assert agent_service.listening_sign(None, "off the body ended it", 108.0, convo) is None
    assert agent_service.listening_sign(None, "off Home is thinking", 109.0, ("think", 120.0)) == ("think", 120.0)


def test_homes_listening_state_alone_never_turns_the_eyes_cyan():
    comp = types.SimpleNamespace(voice_state=None, activity=lambda: None)
    eyes = types.SimpleNamespace(raw=lambda line: None)
    assert agent_service.home_state(comp, eyes, "listening", 100.0, None) is None
    agent_service.home_state(comp, eyes, "speaking", 101.0, None)
    assert agent_service.home_state(comp, eyes, "listening", 102.0, ("speak", 161.0)) == ("speak", 102.0 + agent_service.SPEAK_TAIL_S)


def test_the_tone_repeats_until_it_is_ended(monkeypatch):
    played = []
    tone = agent_service.ListenTone()

    def play(name):
        played.append(name)
        if len(played) == 3:
            tone.end()

    monkeypatch.setattr(agent_service, "play", play)
    monkeypatch.setattr(agent_service, "SOFT_WAKE", 1)
    assert tone.start() is True
    tone.thread.join(3)
    assert played == ["listening.wav"] * 3 and not tone.thread.is_alive()


def test_soft_wake_off_keeps_the_tone_silent(monkeypatch):
    monkeypatch.setattr(agent_service, "SOFT_WAKE", 0)
    tone = agent_service.ListenTone()
    assert tone.start() is False and tone.thread is None


def test_the_listening_sound_is_the_quiet_one_the_owner_chose():
    samples = agent_service.listening_sound(rate=8000)
    assert len(samples) == 12 * 8000
    assert abs(max(abs(x) for x in samples) - agent_service.LISTEN_LEVEL) < 1e-6      # half the old chime's level
    assert all(x == 0.0 for x in samples[:int(0.29 * 8000)])                          # it starts with a breath of quiet
