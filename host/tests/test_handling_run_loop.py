"""MOVE-HANDLE-01 in the shared run loop: a body that fell goes limp and calls for help once.

Driven by scripted IMU readings through the real presence tick, like test_motion_state_hold.
"""

from __future__ import annotations

from maipai_body.bodies.reachy_mini.fake import rest_reading, tipped_reading
from tests.test_motion_state_hold import Bench, face


class FallBench(Bench):
    def __init__(self) -> None:
        super().__init__()
        self.help_lines: list[str] = []
        self.loop._speak_offer_line = self.help_lines.append

    def lie(self, seconds: float) -> None:
        self.tick(seconds, tipped_reading(1.2))

    def stand(self, seconds: float) -> None:
        self.tick(seconds, rest_reading())


def test_a_body_that_stays_down_goes_limp_and_asks_for_help_once():
    bench = FallBench()
    bench.stand(0.5)
    assert bench.client.motors_enabled
    bench.lie(5.0)
    assert not bench.client.motors_enabled
    assert len(bench.help_lines) == 1
    assert "cannot get up" in bench.help_lines[0]
    bench.lie(70.0)  # still down a minute later: the monitor repeats its ask, the loop speaks one line per fall
    assert len(bench.help_lines) == 1


def test_nothing_is_tracked_while_down_and_the_motors_return_when_upright():
    bench = FallBench()
    bench.client.face_target = face()
    bench.stand(0.5)
    assert bench.loop.state.tracking
    bench.lie(5.0)
    assert not bench.loop.state.tracking
    bench.stand(2.0)
    assert bench.client.motors_enabled


def test_a_brief_tilt_is_not_a_fall():
    bench = FallBench()
    bench.stand(0.5)
    bench.lie(1.0)
    bench.stand(2.0)
    assert bench.client.motors_enabled
    assert bench.help_lines == []
