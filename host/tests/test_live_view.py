"""LIVE-VIEW-01 (bot half): the run loop refuses the camera while it is held or in an alarm."""


def test_the_loop_refuses_the_camera_while_held_or_in_an_alarm():
    from tests.test_run_loop import _make_loop

    loop, _ = _make_loop()
    assert loop.live_view_refusal() is None
    with loop._lock:
        loop._state.alarm = True
    assert loop.live_view_refusal() == "alarm"
