"""Turn face boxes and the array's direction angle into the `source_evidence` Home's turn route reads (gate v0).

Facts only: where each live face is and where the voice came from, in one frame. No embedding, no name, no recognition.
Geometry follows design section 4: the array reads 0 at the left and pi at the right; head-relative bearing is
`pi/2 - reading`, left positive; the front hypothesis puts the voice at `head_yaw + bearing` in the base frame; a face at pixel
column x sits at `atan((width/2 - x) / f)` with `f = 518` at 1280 pixels wide. Home applies every threshold (lib/peopleGate.ts).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Sequence

FRAME_WIDTH_PX = 1280
FOCAL_PX = 518.0  # 640 / tan(51 degrees), design section 4; unverified for this lens until HP2


@dataclass(frozen=True)
class FaceBox:
    """One detected face box in a frame taken at `t_ms` on the robot clock; `x` is the left edge, `w` the width, in pixels."""

    t_ms: float
    x: float
    w: float


@dataclass(frozen=True)
class DirectionSample:
    """One 10 Hz state sample: the array reading in radians, the speech flag and the head yaw in degrees (left positive)."""

    t_ms: float
    angle_rad: float
    speech: bool
    head_yaw_deg: float = 0.0


def voice_bearing_deg(sample: DirectionSample) -> float:
    """Base-frame bearing of the voice, front hypothesis, left positive, wrapped to -180..180."""
    beta = 90.0 - math.degrees(sample.angle_rad)
    return _wrap(sample.head_yaw_deg + beta)


def face_bearing_deg(box: FaceBox, head_yaw_deg: float, frame_width_px: int = FRAME_WIDTH_PX) -> float:
    """Base-frame bearing of a face box; the center column maps through the pinhole model, left positive."""
    center = box.x + box.w / 2.0
    focal = FOCAL_PX * frame_width_px / FRAME_WIDTH_PX
    return _wrap(head_yaw_deg + math.degrees(math.atan((frame_width_px / 2.0 - center) / focal)))


def build_source_evidence(
    t_ms: float,
    samples: Sequence[DirectionSample],
    face_frames: Sequence[Sequence[FaceBox]],
    frame_times_ms: Sequence[float],
    frame_width_px: int = FRAME_WIDTH_PX,
) -> dict[str, Any]:
    """The evidence for a stretch of speech that ended at `t_ms`.

    `samples` are the direction samples in time order, `face_frames[i]` the boxes of the frame at `frame_times_ms[i]`. The latest direction
    sample at or before `t_ms` carries the voice; the latest frame at or before `t_ms` carries the faces. `align_ms` is the gap between
    those two, so a lagging camera shows up as a misaligned turn instead of a wrong match.
    """
    sample = _latest(samples, t_ms, lambda s: s.t_ms)
    frame_index = _latest_index(frame_times_ms, t_ms)
    speech = bool(sample and sample.speech)
    bearing = voice_bearing_deg(sample) if sample is not None else None
    faces: list[dict[str, Any]] = []
    align = 0.0
    if frame_index is not None and sample is not None:
        align = abs(frame_times_ms[frame_index] - sample.t_ms)
        for box in face_frames[frame_index]:
            faces.append({
                "bearing_deg": round(face_bearing_deg(box, sample.head_yaw_deg, frame_width_px), 2),
                "width_px": max(1, int(round(box.w))),
                "age_ms": max(0.0, round(t_ms - frame_times_ms[frame_index], 1)),
            })
    elif sample is not None:
        align = 60_000.0  # no frame at all: never aligned
    return {
        "v": 1,
        "t_ns": int(t_ms * 1_000_000),
        "speech": speech,
        "voice_bearing_deg": None if bearing is None else round(bearing, 2),
        "align_ms": round(align, 1),
        "faces": faces,
    }


def _wrap(deg: float) -> float:
    return (deg + 180.0) % 360.0 - 180.0


def _latest(items: Sequence[Any], t_ms: float, key: Any) -> Any:
    best = None
    for item in items:
        if key(item) <= t_ms:
            best = item
    return best


def _latest_index(times: Sequence[float], t_ms: float) -> int | None:
    best = None
    for i, t in enumerate(times):
        if t <= t_ms:
            best = i
    return best
