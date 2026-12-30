"""Plays a recorded move through the HAL seam.

Eases to the move's first sample with one ``goto`` (so a move never
begins with a jump), then streams ``set_target`` at the recording's own
timing. The whole move is checked against the profile's envelope before
anything moves, so an out-of-envelope recording never plays halfway.
Arbitration decides who may drive; a muted body plays nothing; ``stop``
ends playback with a ``hold``. Every tick re-checks mute and
arbitration, and clamps each streamed target so one tick never moves the
head further than the slew limit allows.
"""

from __future__ import annotations

import math
import threading
import time
from collections.abc import Callable

from maipai_bot_host.hal.seam import (
    BodyProfile,
    HeadActuator,
    AntennaPositions,
    HeadPose,
)
from maipai_bot_host.presence.arbitration import ArbitrationState, expression_may_drive

from maipai_body.bodies.reachy_mini.envelope import clamp_target

from .recorded_move import MoveFrame, RecordedMove


def _is_muted(muted: bool | Callable[[], bool]) -> bool:
    """Whether the body is muted right now: a flag, or whatever the caller's probe says."""
    return bool(muted() if callable(muted) else muted)


def _current_arbitration(
    arbitration: ArbitrationState | Callable[[], ArbitrationState],
) -> ArbitrationState:
    """The arbitration state right now: the one passed in, or whatever the caller's probe says."""
    return arbitration() if callable(arbitration) else arbitration


def _slew_limited(previous: MoveFrame, target: MoveFrame, max_step: float) -> MoveFrame:
    """Pull ``target`` back toward ``previous`` so no field moves more than ``max_step``."""
    if max_step <= 0.0:
        return previous

    def pull(current: float, wanted: float) -> float:
        delta = wanted - current
        if abs(delta) <= max_step:
            return wanted
        return current + math.copysign(max_step, delta)

    return MoveFrame(
        pose=HeadPose(
            **{
                field: pull(getattr(previous.pose, field), getattr(target.pose, field))
                for field in ("x", "y", "z", "roll", "pitch", "yaw")
            }
        ),
        antennas=AntennaPositions(
            left=pull(previous.antennas.left, target.antennas.left),
            right=pull(previous.antennas.right, target.antennas.right),
        ),
        body_yaw=pull(previous.body_yaw, target.body_yaw),
    )

LEAD_IN_S = 0.5
TICK_S = 0.02  # 50 Hz, the rate the vendor's own move player streams at
MAX_STEP_PER_TICK_S = 0.05  # radians (or meters) one tick may move any single field


class MoveRefused(RuntimeError):
    """Playback is not allowed right now (muted, or a higher priority owns the head)."""


class MovePlayer:
    def __init__(
        self,
        client: HeadActuator,
        profile: BodyProfile,
        *,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._client = client
        self._profile = profile
        self._sleep = sleep
        self._monotonic = monotonic
        self._stopped = threading.Event()

    def stop(self) -> None:
        self._stopped.set()

    def play(
        self,
        move: RecordedMove,
        arbitration: ArbitrationState | Callable[[], ArbitrationState],
        *,
        muted: bool | Callable[[], bool] = False,
    ) -> None:
        if _is_muted(muted):
            raise MoveRefused("the body is muted")
        if not expression_may_drive(_current_arbitration(arbitration)):
            raise MoveRefused("something with higher priority owns the head")
        for frame in move.frames:
            clamp_target(self._profile, frame.pose, frame.antennas, frame.body_yaw)

        self._stopped.clear()
        first = move.frames[0]
        self._client.goto(
            pose=first.pose, antennas=first.antennas, body_yaw=first.body_yaw, duration_s=LEAD_IN_S
        )
        start = self._monotonic()
        last_sent = first
        last_tick = start
        while True:
            if self._stopped.is_set():
                self._client.hold()
                return
            now = self._monotonic()
            # Mute and arbitration are re-checked every tick: the body can be
            # muted, or a higher priority can take the head, mid-move.
            if _is_muted(muted):
                self._client.hold()
                return
            if not expression_may_drive(_current_arbitration(arbitration)):
                self._client.hold()
                return
            elapsed = now - start
            frame = move.sample(elapsed)
            budget = max(now - last_tick, 0.0)
            limited = _slew_limited(last_sent, frame, budget * MAX_STEP_PER_TICK_S / TICK_S)
            self._client.set_target(
                pose=limited.pose, antennas=limited.antennas, body_yaw=limited.body_yaw
            )
            previous_sent = last_sent
            last_sent = limited
            last_tick = now
            if elapsed >= move.duration_s:
                # The recording's own timing may end before the slew limit lets the
                # head catch up; keep streaming until the last sample is reached.
                settled = all(
                    abs(getattr(previous_sent.pose, f) - getattr(limited.pose, f)) <= 1e-9
                    for f in ("x", "y", "z", "roll", "pitch", "yaw")
                ) and (
                    abs(previous_sent.antennas.left - limited.antennas.left) <= 1e-9
                    and abs(previous_sent.antennas.right - limited.antennas.right) <= 1e-9
                    and abs(previous_sent.body_yaw - limited.body_yaw) <= 1e-9
                )
                if settled:
                    return
            self._sleep(TICK_S)
