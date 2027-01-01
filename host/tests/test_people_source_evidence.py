"""HP1: source_evidence from face boxes and direction (no embeddings, no names)."""
from __future__ import annotations

import json
from pathlib import Path

from maipai_body.people import people_memory_provided
from maipai_body.people.replay import FOCAL_PX, evidence_for_turn, load_fixture
from maipai_bot_host.presence.evidence_session import EvidenceSession
from maipai_bot_host.presence.source_evidence import DirectionSample, FaceBox, face_bearing_deg, voice_bearing_deg

FIX = Path(__file__).parent / "fixtures" / "people"


def test_front_voice_and_centered_face_have_equal_bearings() -> None:
    assert abs(voice_bearing_deg(DirectionSample(0, 1.5708, True))) < 0.1
    assert abs(face_bearing_deg(FaceBox(0, 580, 120), 0.0, FOCAL_PX)) < 0.1


def test_left_is_positive_for_voice_and_face() -> None:
    assert voice_bearing_deg(DirectionSample(0, 0.7854, True)) > 44
    assert face_bearing_deg(FaceBox(0, 100, 120), 0.0, FOCAL_PX) > 30


def test_head_yaw_moves_both_into_the_base_frame() -> None:
    assert abs(voice_bearing_deg(DirectionSample(0, 1.5708, True, head_yaw_deg=30)) - 30) < 0.1


def test_plan_td10_one_person_fixture_matches_and_is_aligned() -> None:
    fx = load_fixture(FIX / "one_person.json")
    ev = evidence_for_turn(fx, fx["turns"][0]["t_ms"])
    assert ev["speech"] is True and ev["align_ms"] <= 100
    assert len(ev["faces"]) == 1 and abs(ev["faces"][0]["bearing_deg"] - ev["voice_bearing_deg"]) < 20


def test_tv_only_fixture_has_no_face_and_face_silent_tv_has_a_far_face() -> None:
    tv = evidence_for_turn(load_fixture(FIX / "tv_only.json"), 3000)
    assert tv["faces"] == [] and tv["voice_bearing_deg"] > 40
    far = evidence_for_turn(load_fixture(FIX / "face_silent_tv.json"), 3000)
    assert abs(far["faces"][0]["bearing_deg"] - far["voice_bearing_deg"]) > 20


def test_quiet_fixture_is_not_speech() -> None:
    assert evidence_for_turn(load_fixture(FIX / "face_silent_quiet.json"), 3000)["speech"] is False


def test_evidence_carries_no_identity_fields() -> None:
    ev = evidence_for_turn(load_fixture(FIX / "one_person.json"), 3000)
    assert set(ev) == {"v", "t_ns", "speech", "voice_bearing_deg", "align_ms", "faces"}
    assert set(ev["faces"][0]) == {"bearing_deg", "width_px", "age_ms"}
    json.dumps(ev)


def test_capability_is_provided_only_by_the_home_brain() -> None:
    assert people_memory_provided("home") is True
    for kind in ("mini", "own", "stock", None):
        assert people_memory_provided(kind) is False


def test_session_adds_evidence_only_to_the_turn_stream() -> None:
    class Inner:
        def __init__(self) -> None:
            self.calls: list[tuple[str, dict]] = []

        def post(self, url: str, **kw):  # noqa: ANN001
            self.calls.append((url, kw))
            return "ok"

    inner = Inner()
    session = EvidenceSession(lambda: {"v": 1}, inner)  # type: ignore[arg-type]
    session.post("http://hub.example.com/api/turn/stream", json={"text": "hi"})
    session.post("http://hub.example.com/api/turn/abc/cancel", timeout=10)
    assert inner.calls[0][1]["json"] == {"text": "hi", "source_evidence": {"v": 1}}
    assert "json" not in inner.calls[1][1]
