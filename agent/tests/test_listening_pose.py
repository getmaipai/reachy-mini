"""While someone is speaking the robot visibly listens: antennas up and in, head lifted a little, still breathing.

Owner, 2026-12-20: with the stock freeze there was no way to know whether the robot was listening or had frozen.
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


def test_speech_lifts_the_antennas_in_and_keeps_breathing(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(home_body.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(home_body, "_heard_at", -1e9)
    idle = home_body.idle_at(Move, pose, 0.0, 0.0)()
    before = run(idle, 0.0, 6.0)
    home_body.note_hearing()
    during = []
    for i in range(100):                                  # 2 s of speech
        now[0] += 0.02
        home_body.note_hearing()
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
    now[0] += 3.0                                                 # they stopped talking
    after = run(idle, 8.0, 3.0)
    assert abs(after[-1][1][0] - right_q) < 0.15                  # and it relaxes again


def test_the_client_tells_the_body_while_it_hears_speech_and_not_for_its_own_voice():
    body = home_client.BodyFeatures()
    sent = []
    body._command = sent.append
    body.note_direction = lambda *a, **k: None
    body.turn_early = lambda *a: None
    doa = {"speech_detected": True, "angle": 1.5}
    full = {"head_pose": {"yaw": 0.0}}
    for i in range(20):                                    # 2 s of polls every 0.1 s
        body.on_poll(100.0 + i * 0.1, doa, full, False, False)
    assert 3 <= sent.count("hearing") <= 6                 # often enough to hold the pose, not every poll
    sent.clear()
    body.on_poll(200.0, doa, full, False, True)            # the robot itself is talking
    body.on_poll(300.0, {"speech_detected": False}, full, False, False)
    assert "hearing" not in sent


def test_one_noisy_poll_or_the_motors_are_not_someone_talking():
    body = home_client.BodyFeatures()
    sent = []
    body._command = sent.append
    body.note_direction = lambda *a, **k: None
    body.turn_early = lambda *a: None
    doa, quiet = {"speech_detected": True, "angle": 1.5}, {"speech_detected": False}
    full = {"head_pose": {"yaw": 0.0}}
    for i, d in enumerate((doa, quiet) * 5):                # a click now and then
        body.on_poll(100.0 + i * 0.1, d, full, False, False)
    body.turning_until = 500.0                              # the head is moving
    for i in range(10):
        body.on_poll(400.0 + i * 0.1, doa, full, False, False)
    assert "hearing" not in sent
