"""Wake debounces use elapsed time, not the robot's adjustable wall clock."""


def test_backward_wall_clock_step_does_not_block_the_next_wake(monkeypatch):
    import wake_listener

    wall = [10_000.0]
    monotonic = [20.0]
    monkeypatch.setattr(wake_listener.time, "time", lambda: wall[0])
    monkeypatch.setattr(wake_listener.time, "monotonic", lambda: monotonic[0])
    last = wake_listener.wake_due(monotonic[0], 0.0)
    wall[0] -= 3600
    monotonic[0] += 4
    assert wake_listener.wake_due(monotonic[0], last)
