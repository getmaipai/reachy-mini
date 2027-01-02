"""The four room numbers leave the robot only for a hub that asked for them, and live in memory only."""
import asyncio
import json
import logging
import math


import home_client
from maipai_bot_host import identity

DOA = {"angle": math.pi / 2, "speech_detected": True}
FULL = {"head_pose": {"yaw": 0.0}}
BLOCK = {"talk_share": 0.4, "talk_through_wake": 1, "directions_deg": None, "background_dbfs": -52.5}
ASKS = {"accepts": ["source_evidence_v2", "source_evidence_room"]}


def declare(monkeypatch, *names):
    monkeypatch.setattr(identity, "declared_capabilities", lambda: frozenset(names))


def sample(evidence, room=BLOCK):
    return evidence.sample(DOA, FULL, None, 10.0, True, t_ns=1, room=room)


def test_with_the_token_the_sample_carries_the_room_and_is_version_2(monkeypatch):
    declare(monkeypatch, "room_talk")
    evidence = home_client.SourceEvidence()
    evidence.hub_says("session_start", ASKS)
    got = sample(evidence)
    assert evidence.hub_room and got["v"] == 2 and got["room"] == BLOCK


def test_without_the_token_there_is_no_room(monkeypatch):
    declare(monkeypatch, "room_talk")
    evidence = home_client.SourceEvidence()
    evidence.hub_says("session_start", {"accepts": ["source_evidence_v2"]})
    got = sample(evidence)
    assert not evidence.hub_room and got["v"] == 1 and "room" not in got


def test_without_the_capability_there_is_no_room(monkeypatch):
    declare(monkeypatch, "mic_array")
    evidence = home_client.SourceEvidence()
    evidence.hub_says("session_start", ASKS)
    assert not evidence.hub_room and "room" not in sample(evidence)


def test_the_robot_declares_the_capability():
    import home_report
    assert "room_talk" in home_report.declared_capabilities(False)


def test_the_service_is_told_when_the_hub_asks_or_stops_asking(monkeypatch, capsys):
    declare(monkeypatch, "room_talk")
    voice = home_client.HomeVoice.__new__(home_client.HomeVoice)
    voice.evidence = home_client.SourceEvidence()
    for payload in (ASKS, ASKS, {"accepts": []}):
        voice.hub_says("session_start", payload)
    assert capsys.readouterr().out.splitlines() == ["ROOMTALK on", "ROOMTALK off"]


def test_the_block_is_read_from_the_wake_and_never_logged(monkeypatch, capsys, caplog):
    declare(monkeypatch, "room_talk")
    caplog.set_level(logging.DEBUG)
    assert home_client.wake_room("room=" + json.dumps(BLOCK, separators=(",", ":"))) == BLOCK
    assert home_client.wake_room("room=nonsense") is None
    assert home_client.wake_room('room=["a"]') is None
    printed = capsys.readouterr()
    assert "talk_share" not in printed.out + printed.err + caplog.text


def test_the_block_is_dropped_when_the_conversation_ends(monkeypatch, capsys, caplog):
    voice = home_client.HomeVoice.__new__(home_client.HomeVoice)
    voice.room = dict(BLOCK)
    voice.sleep_requested = asyncio.Event()

    async def session(woke_at):
        assert voice.room == BLOCK
        raise home_client.Fault("the microphone stopped")

    voice.session = session
    asyncio.run(voice.run_session(0.0))
    assert voice.room is None
    assert "talk_share" not in capsys.readouterr().out + caplog.text
