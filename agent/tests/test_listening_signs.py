"""Listening is shown two ways at once, and silently: the pose (antennas in, head tilted) and cyan eyes.

Owner, 2026-12-31: the signs ran on separate rules (the pose from the voice client, the eyes from Home's state, a chime only
after a wake word), so they never came together. Now the client's one `listen_pose` call starts and ends them.
Owner, 2027-01-01: no sound for listening or for thinking ("remove the tone playing, its distracting").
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


def test_pose_on_turns_the_eyes_cyan_without_a_sound_and_off_ends_it(monkeypatch):
    sounds = []
    monkeypatch.setattr(agent_service, "play", sounds.append)
    monkeypatch.setattr(agent_service, "play_async", sounds.append)
    monkeypatch.setattr(agent_service, "log", lambda message: None)
    up = agent_service.listening_sign(None, "on a held look", 100.0, None)
    assert up == 100.0 + agent_service.LISTEN_EYES_S
    assert agent_service.listening_sign(None, "off the body ended it", 108.0, up) is None
    assert agent_service.listening_sign(None, "off Home is thinking", 109.0, None) is None
    assert sounds == []


def test_homes_listening_state_alone_never_turns_the_eyes_cyan():
    comp = types.SimpleNamespace(voice_state=None, activity=lambda: None)
    eyes = types.SimpleNamespace(raw=lambda line: None)
    assert agent_service.home_state(comp, eyes, "listening", 100.0, None) is None
    agent_service.home_state(comp, eyes, "speaking", 101.0, None)
    assert agent_service.home_state(comp, eyes, "listening", 102.0, ("speak", 161.0)) == ("speak", 102.0 + agent_service.SPEAK_TAIL_S)


class Eyes:
    def raw(self, line):
        pass


def test_a_whole_turn_makes_no_sound_and_the_old_sound_files_are_removed(monkeypatch, tmp_path):
    from test_home_cue import companion, fresh_cue

    sounds = []
    monkeypatch.setattr(agent_service, "play", sounds.append)
    monkeypatch.setattr(agent_service, "play_async", sounds.append)
    monkeypatch.setattr(agent_service, "SOFT_WAKE", 1)
    fresh_cue(monkeypatch)
    comp = companion(monkeypatch, [])
    comp.voice_state = None
    comp.activity = lambda *when: None
    comp._camera_back = lambda: None
    comp._wake_and_chat("wake word")
    comp.home_hearing()
    agent_service.listening_sign(comp, "on woke by wake_word, Home hears the microphone", 100.0, None)
    convo = None
    for state in ("listening", "thinking", "speaking", "listening"):
        convo = agent_service.home_state(comp, Eyes(), state, 101.0, convo)
    assert sounds == []

    monkeypatch.setattr(agent_service, "SOUNDS", str(tmp_path))
    for name in ("thinking.wav", "listening.wav", "thinking-ping.wav"):
        (tmp_path / name).write_bytes(b"a sound of an earlier kit")
    agent_service.make_sounds()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["getting-ready.wav", "help.wav", "ready.wav"]


def test_the_signs_come_back_every_time_someone_starts_speaking_while_home_listens(monkeypatch):
    """Owner, 2027-01-01: in an open conversation the signs dropped after 8 quiet seconds and came back only once, so later
    words got no pose and no cyan although the robot was listening."""
    body, sent, said = live_body(monkeypatch)
    body.note_direction = lambda *a, **k: None
    body.turn_early = lambda *a: None
    pose = {"head_pose": {"yaw": 0.0}}
    read_fd, write_fd = os.pipe()
    body.stare_fd = read_fd
    body.state("listening", now=10.0)
    for round_ in range(3):
        said.clear()
        start = 20.0 + 30 * round_
        body.on_poll(start - 5, {"speech_detected": True}, pose, False, False)       # one blip (a click, a TV word)
        body.on_poll(start - 4.8, {"speech_detected": False}, pose, False, False)
        assert said == [], (round_, said)                                            # raises nothing: nothing would keep it up
        for i in range(5):                                                           # someone talks: raised once, not twice
            body.on_poll(start + 0.2 * i, {"speech_detected": True}, pose, False, False)
        assert said == ["POSE on Home is listening and the robot hears speech"], (round_, said)
        os.write(write_fd, b"pose_off\n")                                            # 8 quiet seconds: the body lets go
        assert body.take_stare() is False
        body.on_poll(start + 9, {"speech_detected": False}, pose, False, False)
    said.clear()
    for i in range(5):
        body.on_poll(200.0 + 0.2 * i, {"speech_detected": True}, pose, False, True)  # the robot's own voice raises nothing
    assert said == []
    os.close(read_fd)
    os.close(write_fd)


def test_a_wake_while_home_was_away_shows_the_signs_when_home_comes_back():
    """Robot, 2027-01-01 14:04: "Hey Reachy" while Home was away, Home back 7 s later with the microphone open, and no pose
    and no cyan eyes. The kit sends no wake reason for an offline wake, so the client never raised the signs."""
    assert home_client.wake_shows_listening(None, retry=True)
    assert home_client.wake_shows_listening("wake_word", retry=False)
    assert not home_client.wake_shows_listening("soft_word", retry=True)      # a quiet check stays quiet
    assert not home_client.wake_shows_listening(None, retry=False)            # Home's own start, a resume


def test_the_eyes_are_cyan_exactly_while_the_pose_is_up_whatever_else_happens():
    """Owner, 2027-01-01: "all the listening indicators are one and can never separate". The robot sat in the listening pose
    with white eyes, because Home's state, the talk look and the pose each had a say in the eye color. Now one flag, set
    only by the pose's own on and off, decides cyan, and nothing that Home says or the eyes show can change it."""
    comp = types.SimpleNamespace(voice_state="listening", blinks=None, activity=lambda: None)
    eyes = types.SimpleNamespace(raw=lambda *a: None)
    kind = agent_service.look_kind
    for state in ("listening", "thinking", "speaking"):                    # Home's state never makes or returns a listen look
        for convo in (None, ("speak", 161.0), ("think", 120.0)):
            got = agent_service.home_state(comp, eyes, state, 101.0, convo)
            assert got is None or got[0] != "listen", (state, convo, got)
    party = {"fam": "party", "look": "a party look", "until": 999.0}
    for overlay in (None, party):
        for connecting in (False, True):
            for convo in (None, ("speak", 161.0), ("think", 120.0)):
                assert kind(False, 0, 132.0, overlay, connecting, convo) == "listen"      # pose up: cyan over everything awake
                assert kind(False, 0, None, overlay, connecting, convo) != "listen"       # pose down: never cyan
    assert kind(True, 0, 132.0, None, False, None) == "asleep"                            # asleep shows no pose either
    assert kind(False, 30.0, 132.0, None, False, None) == "getting sleepy"


def test_a_body_helper_that_dies_with_the_pose_up_takes_the_cyan_down(monkeypatch):
    """The pose lives in the body helper. If the helper ends with the pose up, the kit is told at once, so the eyes never
    stay cyan over a head that is no longer posed."""
    body, sent, said = live_body(monkeypatch)
    body.listen_pose(True, "a held look")
    said.clear()
    body.proc = None                                  # the helper is gone
    body.pose_lost("the body helper stopped")
    assert said == ["POSE off the body helper stopped"] and body.pose_up is False
    body.pose_lost("the body helper stopped")         # told once
    assert said == ["POSE off the body helper stopped"]


def test_speech_raises_the_signs_from_the_moment_a_session_opens(monkeypatch):
    """Robot, 2027-01-01 15:56 to 16:04: a conversation resumed after a restart showed no listening signs for 8 minutes of
    talk. Home starts a session in "listening" and only reports a state when it changes, so the client, which waited to be
    told, never knew Home was listening until the first answered line."""
    body, sent, said = live_body(monkeypatch)
    body.note_direction = lambda *a, **k: None
    body.turn_early = lambda *a: None
    pose = {"head_pose": {"yaw": 0.0}}
    body.session_opened("wake_word")
    for i in range(3):
        body.on_poll(20.0 + 0.2 * i, {"speech_detected": True}, pose, False, False)
    assert said == ["POSE on Home is listening and the robot hears speech"]

    quiet, _, said_quiet = live_body(monkeypatch)
    quiet.note_direction = lambda *a, **k: None
    quiet.turn_early = lambda *a: None
    quiet.session_opened("soft_word")                 # a quiet check shows nothing until Home takes the words up
    for i in range(3):
        quiet.on_poll(20.0 + 0.2 * i, {"speech_detected": True}, pose, False, False)
    assert said_quiet == []
