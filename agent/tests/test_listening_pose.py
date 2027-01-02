"""While the robot is listening to you it shows it: antennas up and in, head tilted a little, still breathing.

Owner, 2026-12-20: with the stock freeze there was no way to know whether the robot was listening or had frozen.
Owner, 2026-12-21: the pose means the robot is listening and nothing else: not speech heard, not a look.
"""
import home_body
import home_client


class Move:
    def __init__(self, **kwargs):
        pass


def pose(x, y, z, roll, pitch, yaw, degrees=True):
    return (yaw, pitch, z, roll)


def run(idle, start, seconds, dt=0.02):
    out = []
    for i in range(int(seconds / dt)):
        t = start + i * dt
        out.append(idle.evaluate(t))
    return out


def test_listening_lifts_the_antennas_in_and_keeps_breathing(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(home_body.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(home_body, "_listening", False)
    idle = home_body.idle_at(Move, pose, 0.0, 0.0)()
    before = run(idle, 0.0, 6.0)
    home_body.set_listening_pose(True)
    during = []
    for i in range(100):                                  # 2 s of listening, with nobody speaking
        now[0] += 0.02
        during.append(idle.evaluate(6.0 + i * 0.02))
    (_, pitch_quiet, _, roll_quiet), (right_q, left_q), _ = before[-1]
    (_, pitch_heard, _, roll_heard), (right, left), _ = during[-1]
    assert right > right_q + 0.25 and left < left_q - 0.25        # both antennas come in
    assert roll_heard > roll_quiet + 4.0                          # the head tilts to one side
    assert abs(pitch_heard - pitch_quiet) < 1.0                   # and does not tip back
    lifts = [p[2] for p, _, _ in during]
    assert max(lifts) - min(lifts) > 0.001                        # still breathing: not a freeze
    steps = [abs(b[1][0] - a[1][0]) for a, b in zip([before[-1]] + during, during)]
    assert max(steps) < 0.05                                      # no jump
    home_body.set_listening_pose(False)                           # the robot is thinking or speaking
    after = run(idle, 8.0, 3.0)
    assert abs(after[-1][1][0] - right_q) < 0.15                  # and it relaxes again


def test_the_pose_follows_what_home_says_and_nothing_else():
    body = home_client.BodyFeatures()
    body.proc = type("Alive", (), {"poll": lambda self: None})()
    sent = []
    body._enqueue = sent.append
    body.note_direction = lambda *a, **k: None
    body.turn_early = lambda *a: None
    doa = {"speech_detected": True, "angle": 1.5}
    for i in range(20):                                    # someone talks to a robot that is not listening yet
        body.on_poll(100.0 + i * 0.1, doa, {"head_pose": {"yaw": 0.0}}, False, False)
    assert not any("listen_" in line for line in sent)
    for state, word in (("thinking", "listen_off"), ("speaking", "listen_off"), ("listening", "listen_on")):
        sent.clear()
        body.state(state)
        assert any(word in line for line in sent), (state, sent)


def test_home_listening_and_doa_speech_raise_the_pose():
    body = home_client.BodyFeatures(enabled=True)
    body.proc = type("Alive", (), {"poll": lambda self: None})()
    sent = []
    body._enqueue = sent.append
    body.state("listening", now=10.0)
    for i in range(3):                                      # three speech polls in a row: someone is talking
        body.on_poll(10.1 + 0.2 * i, {"speech_detected": True, "angle": 1.5}, {"head_pose": {"yaw": 0.0}}, False, False)
    assert any('"command": "listen_on"' in line for line in sent), sent


def test_a_thought_with_no_answer_does_not_raise_the_pose_again():
    """A TV makes Home think and go back to listening all evening; that kept the pose up (owner, 2026-12-21)."""
    body = home_client.BodyFeatures()
    body.proc = type("Alive", (), {"poll": lambda self: None})()
    sent = []
    body._enqueue = sent.append
    for state in ("thinking", "listening", "listening", "thinking", "listening"):
        body.state(state)
    assert not any("listen_on" in line for line in sent), sent


def test_the_pose_ends_by_itself_when_nobody_speaks(monkeypatch, capsys):
    """No message from Home ends it (Home gone, a dropped socket, a wake with no speech): it still lets go."""
    now = [50.0]
    monkeypatch.setattr(home_body.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(home_body, "_listening", False)
    home_body.set_listening_pose(True, "woke by antenna")
    now[0] += home_body.LISTEN_QUIET_S - 0.1
    assert home_body.listening_pose()
    now[0] += 0.2
    assert not home_body.listening_pose()
    logged = capsys.readouterr().err
    assert "listening on (woke by antenna)" in logged and "listening off (nobody spoke)" in logged


def test_speech_keeps_the_pose_up_to_the_limit_and_never_starts_it(monkeypatch):
    now = [50.0]
    monkeypatch.setattr(home_body.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(home_body, "_listening", False)
    home_body.keep_listening_pose()
    assert not home_body.listening_pose()                         # speech alone is not listening
    home_body.set_listening_pose(True)
    for _ in range(int(home_body.LISTEN_MAX_S / 0.4) - 2):        # a person, or a TV, that never stops
        now[0] += 0.4
        home_body.keep_listening_pose()
        assert home_body.listening_pose()
    now[0] += 1.2
    home_body.keep_listening_pose()
    assert not home_body.listening_pose()


def test_flickering_room_noise_raises_the_pose_only_once_while_home_listens():
    """Owner, 2026-12-28: the head stayed cocked. A TV flickers the speech flag, and each flicker raised the pose again."""
    body = home_client.BodyFeatures(enabled=True)
    body.proc = type("Alive", (), {"poll": lambda self: None})()
    sent = []
    body._enqueue = sent.append
    body.note_direction = lambda *a, **k: None
    body.turn_early = lambda *a: None

    def flicker(start):
        for i in range(10):
            body.on_poll(start + i, {"speech_detected": i % 2 == 0, "angle": 1.5}, {"head_pose": {"yaw": 0.0}}, False, False)

    body.state("listening", now=10.0)
    sent.clear()
    flicker(11.0)
    assert sum("listen_on" in line for line in sent) == 0
    body.state("thinking", now=30.0)                      # nor in the next listening stretch
    body.state("listening", now=31.0)
    sent.clear()
    flicker(32.0)
    assert sum("listen_on" in line for line in sent) == 0


def eased_in(monkeypatch):
    """The pose is on and fully eased in on an idle motion; returns that idle's last frame."""
    monkeypatch.setattr(home_body.time, "monotonic", lambda: 100.0)
    monkeypatch.setattr(home_body, "_listening", False)
    monkeypatch.setattr(home_body, "_listen_level", 0.0)
    idle = home_body.idle_at(Move, pose, 0.0, 0.0)()
    home_body.set_listening_pose(True)
    return run(idle, 0.0, 2.0)[-1]


def test_a_head_move_does_not_drop_the_listening_pose(monkeypatch):
    """Owner, 2027-01-01: cyan eyes, but no tilt and no antennas. Each head move (a turn to the voice, a cue, a face lock)
    started a new idle motion whose pose began at zero, so with moves every few seconds the pose was never seen."""
    (_, _, _, roll_before), (right_before, left_before), _ = eased_in(monkeypatch)
    assert roll_before > 5.0 and right_before > 0.2
    after_move = home_body.idle_at(Move, pose, 30.0, 0.0)(start_antennas=[right_before, left_before])
    (_, _, _, roll), (right, left), _ = after_move.evaluate(0.0)
    assert roll > 5.0, "the idle motion after a move starts with the head already tilted"
    assert right > 0.2 and left < -0.2, "and with the antennas still in"


def test_the_head_stays_tilted_and_the_antennas_in_while_it_turns(monkeypatch):
    (_, _, _, _), (right_before, left_before), _ = eased_in(monkeypatch)
    turn = home_body.humane_move.Turn(0.0, 30.0, 0.0, 0.0, 0.0, 30.0, seconds=1.0, speed0=0.0)
    move = home_body.turning(Move, pose, turn, [-0.17, 0.17])()      # antennas read at rest: the turn itself must bring them in
    for i in range(1, 40):
        (_, _, _, roll), (right, left), _ = move.evaluate(i * 0.02)
        assert roll > 5.0, f"tilted {i * 0.02:.2f} s into the turn"
        assert right > 0.2 and left < -0.2, f"antennas in {i * 0.02:.2f} s into the turn"
