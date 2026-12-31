"""How much of the body answers a sound, and the antennas holding still while someone speaks."""
import math

import home_body
import home_client


class Body(home_client.BodyFeatures):
    def __init__(self):
        super().__init__(enabled=True)
        self.sent = []

    def command(self, item):
        self.sent.append(item)
        return True


class Move:
    def __init__(self, **kwargs):
        pass


def pose(x, y, z, roll, pitch, yaw, degrees=True):
    return (yaw, pitch, z, roll)


def full():
    return {"head_pose": {"yaw": 0.0, "pitch": 0.0, "roll": 0.0}}


def idle_run(monkeypatch, seconds, at=None, start=6.0, dt=0.02):
    """Evaluate the real idle move frame by frame on a fake clock; at(i, now) may act on the body before a frame."""
    now = [100.0]
    monkeypatch.setattr(home_body.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(home_body, "_listening", False)
    idle = home_body.idle_at(Move, pose, 0.0, 0.0)()
    frames = [idle.evaluate(i * dt) for i in range(int(start / dt))]
    out = []
    for i in range(int(seconds / dt)):
        now[0] += dt
        if at:
            at(i, now[0])
        out.append(idle.evaluate(start + i * dt))
    return frames[-1], out


def test_plan_p9_a_clap_asks_for_the_antennas_only():
    body = Body()
    body.on_poll(10.0, {"angle": math.radians(20), "speech_detected": False}, full(), False, False, loud=True)
    body.on_poll(10.6, {"angle": math.radians(20), "speech_detected": False}, full(), False, False, impulse=True)
    assert body.sent == [{"command": "noise"}]


def test_plan_p9_the_noise_command_moves_the_antennas_and_nothing_else(monkeypatch):
    monkeypatch.setattr(home_body, "_noise_at", -math.inf, raising=False)
    plain = idle_run(monkeypatch, 1.0)[1]
    monkeypatch.undo()
    body = idle_run(monkeypatch, 1.0, at=lambda i, now: i == 0 and home_body.perk_antennas())[1]
    moved = max(abs(a[1][0] - b[1][0]) for a, b in zip(plain, body))
    assert moved > 0.15
    assert all(a[2] == b[2] for a, b in zip(plain, body))                          # the body does not turn
    assert all(abs(x - y) < 1e-3 for a, b in zip(plain, body) for x, y in zip(a[0], b[0]))     # nor the head
    steps = [abs(b[1][0] - a[1][0]) for a, b in zip(body, body[1:])]
    assert max(steps) / 0.02 < math.radians(60)                                    # inside the antenna speed limit
