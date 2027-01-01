"""Replay a recorded scene into the host's turn path against a Home dev hub (HP1, proof line `people-gate-v0`).

A fixture is one JSON file: direction samples (10 Hz state log), face frames (boxes per frame) and the turns heard, all on one clock.
For each turn the host builds `source_evidence` from the samples and boxes, and the real `TurnClient` posts it to the hub. A reply is a
turn the hub answered with `done` and text; a drop is the hub's cancel. Nothing here touches a robot, audio or the live hub.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from maipai_bot_host.speech.turn_client import TurnClient
from maipai_bot_host.cue import Phase

from maipai_bot_host.presence.evidence_session import EvidenceSession
from maipai_bot_host.presence.source_evidence import DirectionSample, FaceBox, build_source_evidence

LIVE_HUB_PORT = 8787
FOCAL_PX = 518.0  # 640 / tan(51 degrees) at 1280 pixels wide; unverified for this lens


@dataclass
class ReplayResult:
    name: str
    turns: int
    replies: int
    max_align_ms: float


def load_fixture(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def evidence_for_turn(fixture: dict[str, Any], t_ms: float) -> dict[str, Any]:
    samples = [DirectionSample(s["t_ms"], s["angle_rad"], bool(s["speech"]), float(s.get("head_yaw_deg", 0.0))) for s in fixture["samples"]]
    frames = fixture["frames"]
    boxes = [[FaceBox(f["t_ms"], b["x"], b["w"]) for b in f["boxes"]] for f in frames]
    return build_source_evidence(t_ms, samples, boxes, [f["t_ms"] for f in frames], FOCAL_PX, int(fixture.get("frame_w", 1280)))


def replay(fixture: dict[str, Any], hub_url: str, cookie: str, pace_s: float = 0.6) -> ReplayResult:
    """`pace_s` spaces real calls so the hub's per-person turn budget (5 turns, 0.5 a second back) is never the thing under test."""
    if f":{LIVE_HUB_PORT}" in hub_url:
        raise ValueError("That is the live hub's port. Start a Home dev hub (bun run dev) and pass its address.")
    current: dict[str, Any] = {}
    client = TurnClient(hub_url, cookie, session=EvidenceSession(lambda: current.get("evidence")))  # type: ignore[arg-type]
    replies = 0
    max_align = 0.0
    for turn in fixture["turns"]:
        time.sleep(pace_s)
        current["evidence"] = evidence_for_turn(fixture, float(turn["t_ms"]))
        max_align = max(max_align, float(current["evidence"]["align_ms"]))
        answered = False
        for event in client.stream(turn["text"], conversation_id=None):
            if event.cue is not None and event.cue.phase == Phase.DONE and event.reply_text:
                answered = True
        replies += 1 if answered else 0
    return ReplayResult(fixture["name"], len(fixture["turns"]), replies, max_align)


def proof_line(results: dict[str, ReplayResult]) -> tuple[bool, str]:
    """`people-gate-v0: PASS tv_only_replies=0 one_person_replies>=5 align_ms<=100`, with the measured numbers."""
    tv = results["tv_only"].replies
    one = results["one_person"].replies
    align = max(r.max_align_ms for r in results.values() if r.name == "one_person")
    silent = results["face_silent_tv"].replies + results["face_silent_quiet"].replies
    ok = tv == 0 and one >= 5 and align <= 100 and silent == 0
    return ok, f"people-gate-v0: {'PASS' if ok else 'FAIL'} tv_only_replies={tv} one_person_replies={one} face_silent_replies={silent} align_ms={align:g}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", type=Path, required=True, help="folder with tv_only.json, one_person.json, face_silent_tv.json, face_silent_quiet.json")
    parser.add_argument("--hub", required=True, help="a Home dev hub address, never the live hub")
    parser.add_argument("--cookie", required=True, help="the robot's session cookie on that dev hub")
    args = parser.parse_args(argv)
    results = {}
    for name in ("tv_only", "one_person", "face_silent_tv", "face_silent_quiet"):
        results[name] = replay(load_fixture(args.fixtures / f"{name}.json"), args.hub, args.cookie)
    ok, line = proof_line(results)
    print(line)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
