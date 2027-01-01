"""Version 2 source evidence leaves the robot only for a hub that said it accepts it."""
import math

import home_client
from maipai_bot_host import identity

DOA = {"angle": math.pi / 2, "speech_detected": True}
FULL = {"head_pose": {"yaw": 0.0}}
BEAMS = [{"bearing_deg": 12.5, "speech_energy": 40000.0, "kind": "focused"}]


class Array:
    def __init__(self, beams=BEAMS, levels=None):
        self._beams, self._levels = beams, levels

    def beams(self):
        return self._beams

    def mic_levels_dbfs(self):
        return self._levels


def declare(monkeypatch, *names):
    monkeypatch.setattr(identity, "declared_capabilities", lambda: frozenset(names))


def sample(evidence):
    return evidence.sample(DOA, FULL, None, 10.0, True, t_ns=1)


def test_a_hub_that_never_says_it_accepts_version_2_gets_version_1(monkeypatch):
    declare(monkeypatch, "mic_array")
    evidence = home_client.SourceEvidence(Array())
    got = sample(evidence)
    assert got["v"] == 1 and "beams" not in got


def test_after_the_hub_accepts_the_next_sample_is_version_2_with_beams(monkeypatch):
    declare(monkeypatch, "mic_array")
    evidence = home_client.SourceEvidence(Array())
    evidence.hub_says("session_start", {"accepts": ["source_evidence_v2"]})
    got = sample(evidence)
    assert got["v"] == 2 and got["beams"] == BEAMS and "mic_levels_dbfs" not in got


def test_an_unknown_message_or_an_accept_list_without_it_changes_nothing(monkeypatch):
    declare(monkeypatch, "mic_array")
    evidence = home_client.SourceEvidence(Array())
    evidence.hub_says("something_new", {"accepts": ["source_evidence_v2"]})
    evidence.hub_says("session_start", {"accepts": ["other"]})
    evidence.hub_says("session_start", {})
    evidence.hub_says("session_start", {"accepts": "source_evidence_v2"})
    assert sample(evidence)["v"] == 1


def test_no_readings_or_no_capability_stays_version_1(monkeypatch):
    declare(monkeypatch, "mic_array")
    quiet = home_client.SourceEvidence(Array(beams=None, levels=None))
    quiet.hub_says("session_start", {"accepts": ["source_evidence_v2"]})
    assert sample(quiet)["v"] == 1
    declare(monkeypatch)
    undeclared = home_client.SourceEvidence(Array())
    undeclared.hub_says("session_start", {"accepts": ["source_evidence_v2"]})
    assert sample(undeclared)["v"] == 1
    assert home_client.mic_array_seam() is None


def test_the_seam_is_built_only_when_the_capability_is_declared(monkeypatch):
    declare(monkeypatch, "mic_array")
    assert home_client.mic_array_seam() is not None
