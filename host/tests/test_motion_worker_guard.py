"""Slice 16 part A: a guarded tick loop, refused non-finite targets, and one resume path."""

from __future__ import annotations

import logging
import time

from maipai_bot_host.hal.seam import AntennaPositions, HeadPose

from maipai_body.bodies.reachy_mini.fake import FakeReachyMiniClient
from maipai_body.bodies.reachy_mini.profile import REACHY_MINI_PROFILE
from maipai_body.expression.motion_worker import (
    MotionLayer,
    MotionTarget,
    MotionWorker,
)


def _worker(clock=None):
    client = FakeReachyMiniClient()
    return MotionWorker(client, REACHY_MINI_PROFILE, clock=clock or time.monotonic), client


def test_the_thread_loop_survives_a_failing_mix_and_keeps_ticking(caplog):
    worker, client = _worker()
    calls = {"count": 0}
    original_mix = worker._mix

    def flaky_mix(now: float) -> dict[str, float]:
        calls["count"] += 1
        if calls["count"] == 1:
            raise RuntimeError("sink dropped the frame")
        return original_mix(now)

    worker._mix = flaky_mix
    worker.start()
    try:
        deadline = time.monotonic() + 2.0
        while worker.tick_errors < 1 and time.monotonic() < deadline:
            time.sleep(0.01)
        assert worker.tick_errors >= 1
        warned = [r for r in caplog.get_records("call") if r.levelno == logging.WARNING]
        assert any("sink dropped the frame" in r.getMessage() for r in warned)
        assert sum("sink dropped the frame" in r.getMessage() for r in warned) == 1
        # The loop keeps ticking after the failure, so the layer still lands.
        worker.set_layer(MotionLayer.GAZE, pose=HeadPose(yaw=0.5))
        settled = time.monotonic() + 2.0
        while time.monotonic() < settled:
            if abs(worker.last_target.pose.yaw - 0.5) < 0.01:
                break
            time.sleep(0.01)
        assert worker.last_target.pose.yaw > 0.4
        assert any(c.kind == "set_target" for c in client.sent_commands)
    finally:
        worker.close(timeout=2.0)


def test_one_warning_per_distinct_message_across_many_failures(caplog):
    worker, _client = _worker()
    attempts = {"count": 0}

    def always_fails(now: float) -> dict[str, float]:
        attempts["count"] += 1
        raise RuntimeError("sink dropped the frame")

    worker._mix = always_fails
    worker.start()
    try:
        deadline = time.monotonic() + 2.0
        while worker.tick_errors < 5 and time.monotonic() < deadline:
            time.sleep(0.01)
        assert worker.tick_errors >= 5
        warned = [
            r for r in caplog.get_records("call") if "sink dropped the frame" in r.getMessage()
        ]
        assert len(warned) == 1
    finally:
        worker.close(timeout=2.0)


def test_set_layer_refuses_non_finite_values_and_counts_them():
    worker, client = _worker()
    worker.set_layer(MotionLayer.GAZE, pose=HeadPose(yaw=0.4))
    before = worker.last_target.axes()

    worker.set_layer(MotionLayer.GAZE, pose=HeadPose(yaw=float("nan")))
    worker.set_layer(MotionLayer.GAZE, pose=HeadPose(pitch=float("inf")))
    worker.set_layer(
        MotionLayer.EXPRESSION, antennas=AntennaPositions(left=-float("inf"), right=0.2)
    )
    worker.set_layer(MotionLayer.IDLE, body_yaw=float("nan"))

    assert worker.refused_targets == 4
    assert worker.last_target.axes() == before
    assert not any(c.kind == "set_target" for c in client.sent_commands)


def test_set_layer_with_finite_values_behaves_as_before(caplog):
    worker, client = _worker()

    worker.set_layer(MotionLayer.GAZE, pose=HeadPose(yaw=0.4), duration_s=0.0)
    worker.tick(0.0)

    assert worker.refused_targets == 0
    assert worker.last_target.pose.yaw > 0.0
    assert any(c.kind == "set_target" for c in client.sent_commands)


def test_submit_sequence_refuses_steps_with_non_finite_values(caplog):
    worker, _client = _worker()
    good = MotionTarget(pose=HeadPose(yaw=0.3))
    bad = MotionTarget(pose=HeadPose(yaw=float("nan")))
    steps = [(good, 0.1), (bad, 0.1), (MotionTarget(body_yaw=float("inf")), 0.1)]

    worker.submit_sequence(MotionLayer.EXPRESSION, steps)

    assert worker.refused_targets == 2
    request = worker._requests[MotionLayer.EXPRESSION]
    assert request.target.axes()["head_yaw"] == good.pose.yaw
    assert request.duration == 0.1


def test_a_cleared_safety_stop_is_resumed_only_by_set_layer():
    worker, client = _worker()
    worker.set_layer(MotionLayer.EXPRESSION, pose=HeadPose(pitch=0.3), duration_s=0.0)
    held = worker.tick(0.0)

    worker.stop()

    assert client.sent_commands[-1].kind == "hold"
    # Nothing but set_layer resumes the mixer, and tick keeps returning the held output.
    assert worker.tick(0.02).axes() == held.axes()
    assert worker.tick(0.04).axes() == held.axes()

    worker.set_layer(MotionLayer.EXPRESSION, pose=HeadPose(pitch=0.3, roll=0.2), duration_s=0.0)

    resumed = worker.tick(0.06)
    assert (
        resumed.axes()["head_roll"] != held.axes()["head_roll"]
        or resumed.axes()["head_pitch"] != held.axes()["head_pitch"]
    )
    assert client.sent_commands[-1].kind == "set_target"


def test_a_cleared_safety_stop_stays_held_until_set_layer_arrives():
    worker, client = _worker()
    worker.set_layer(MotionLayer.EXPRESSION, pose=HeadPose(pitch=0.3), duration_s=0.0)
    worker.tick(0.0)
    worker.stop()
    holds_before = sum(1 for c in client.sent_commands if c.kind == "hold")

    worker.clear_layer(MotionLayer.EXPRESSION)
    worker.tick(0.02)

    assert sum(1 for c in client.sent_commands if c.kind == "hold") == holds_before
    assert worker.tick(0.04).pose.pitch == worker.last_target.pose.pitch
