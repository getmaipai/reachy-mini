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
    for state, word in (("listening", "listen_on"), ("thinking", "listen_off"), ("speaking", "listen_off")):
        sent.clear()
        body.state(state)
        assert any(word in line for line in sent), (state, sent)
