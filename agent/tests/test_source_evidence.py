"""Home mode: what the robot tells Home it sees while someone speaks (talk timing, step 2).

Facts only: where the voice came from, where the head points, where the one face the daemon tracks is, and whether the
camera is pointed toward the voice. No picture, no name. Off unless Home asks or AGENT_HOME_EVIDENCE=1, and free when off.
"""
import asyncio
import json
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def doa(angle_deg, speech=True):
    return {"angle": math.radians(angle_deg), "speech_detected": speech}


def full(yaw_deg):
    return {"head_pose": {"yaw": math.radians(yaw_deg)}}


def face(x=0.0, detected=True):
    return {"detected": detected, "x": x, "y": 0.0}


def test_a_face_in_the_middle_of_the_picture_is_at_the_voice_the_head_faces():
    import home_client
    ev = home_client.SourceEvidence()
    # The array reads 90 degrees for straight ahead of the head; the head points 20 degrees left.
    sample = ev.sample(doa(90), full(20), face(0.0), now=10.0, settled=True, t_ns=5)
    assert sample == {"v": 1, "t_ns": 5, "speech": True, "voice_bearing_deg": 20.0, "align_ms": 0.0,
                      "faces": [{"bearing_deg": 20.0, "age_ms": 0.0}], "head_yaw_deg": 20.0, "looked": True}


def test_a_face_at_the_edge_of_the_picture_is_half_the_camera_width_off_the_head():
    import home_client
    ev = home_client.SourceEvidence()
    right = ev.sample(doa(90), full(0), face(1.0), now=1.0, settled=True, t_ns=1)
    assert right["faces"][0]["bearing_deg"] == pytest.approx(-37.5, abs=0.5)      # right of the picture is a negative bearing
    left = home_client.SourceEvidence().sample(doa(90), full(0), face(-0.5), now=1.0, settled=True, t_ns=1)
    assert left["faces"][0]["bearing_deg"] == pytest.approx(21.0, abs=0.5)


def test_no_speech_or_missing_state_gives_no_sample():
    import home_client
    ev = home_client.SourceEvidence()
    assert ev.sample(doa(90, speech=False), full(0), face(), now=1.0, settled=True) is None
    assert ev.sample({"speech_detected": True}, full(0), face(), now=1.0, settled=True) is None
    assert ev.sample(doa(90), {}, face(), now=1.0, settled=True) is None


def test_no_face_is_reported_as_looked_only_when_the_finder_is_known_to_work_and_the_camera_points_there():
    import home_client
    ev = home_client.SourceEvidence()
    # The finder has never seen a face this session: it may be off, so an empty picture proves nothing.
    assert ev.sample(doa(90), full(0), face(detected=False), now=1.0, settled=True)["looked"] is False
    assert ev.sample(doa(90), full(0), face(0.1), now=2.0, settled=True)["looked"] is True
    # Now it is known to work. The head faces the voice, the picture is empty and the old face has aged out.
    empty = ev.sample(doa(90), full(0), face(detected=False), now=10.0, settled=True)
    assert empty["looked"] is True and empty["faces"] == []
    # A voice far to the side of where the head points is outside the picture.
    aside = ev.sample(doa(20), full(0), face(detected=False), now=11.0, settled=True)
    assert aside["voice_bearing_deg"] == pytest.approx(70.0) and aside["looked"] is False
    # While the head is still moving the picture is not trusted.
    assert ev.sample(doa(90), full(0), face(detected=False), now=12.0, settled=False)["looked"] is False
    # The face endpoint did not answer: nothing is known, and the sample is marked as never aligned.
    lost = ev.sample(doa(90), full(0), None, now=13.0, settled=True)
    assert lost["looked"] is False and lost["align_ms"] == 60000.0


def test_a_face_seen_a_moment_ago_is_kept_with_its_age_and_then_dropped():
    import home_client
    ev = home_client.SourceEvidence()
    ev.sample(doa(90), full(10), face(0.0), now=1.0, settled=True)
    kept = ev.sample(doa(90), full(10), face(detected=False), now=2.0, settled=True)
    assert kept["faces"] == [{"bearing_deg": 10.0, "age_ms": 1000.0}]
    assert ev.sample(doa(90), full(10), face(detected=False), now=3.0, settled=True)["faces"] == []


class Socket:
    def __init__(self):
        self.sent = []

    async def send(self, message):
        self.sent.append(json.loads(message))


async def polled(socket, evidence):
    """Wait for three sent directions, and for an evidence message when one is expected, however slow the computer is."""
    deadline = asyncio.get_running_loop().time() + 30
    while asyncio.get_running_loop().time() < deadline:
        kinds = [item["type"] for item in socket.sent]
        if kinds.count("direction") >= 3 and (not evidence or "evidence" in kinds):
            return
        await asyncio.sleep(0.001)


def poll(monkeypatch, env, ask=False):
    """Run the direction poller briefly; return what it sent and which daemon addresses it read."""
    import home_client
    state = {home_client.DOA_URL: doa(90), home_client.FULL_STATE_URL: full(0),
             home_client.FACE_URL: {"face_target": face(0.0)}}
    read = []

    def get(url):
        read.append(url)
        return state[url]

    monkeypatch.setattr(home_client, "_get_json", get)
    monkeypatch.setattr(home_client, "DOA_POLL_S", 0.001)
    monkeypatch.delenv("AGENT_TURN_TRACE", raising=False)
    if env is None:
        monkeypatch.delenv("AGENT_HOME_EVIDENCE", raising=False)
    else:
        monkeypatch.setenv("AGENT_HOME_EVIDENCE", env)

    async def run():
        socket = Socket()
        voice = home_client.HomeVoice()
        if ask:
            voice.evidence_on = True          # what the listener does when Home sends the send_evidence command
        task = asyncio.create_task(voice._direction(socket, home_client.Player()))
        await polled(socket, evidence=ask or env == "1")
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        return socket.sent

    return asyncio.run(run()), read


def test_off_by_default_nothing_is_sent_and_the_face_finder_is_never_read(monkeypatch):
    import home_client
    sent, read = poll(monkeypatch, None)
    assert sent and all(item["type"] == "direction" for item in sent)
    assert home_client.FACE_URL not in read


def test_the_kit_env_switch_sends_evidence_beside_each_direction(monkeypatch):
    import home_client
    sent, read = poll(monkeypatch, "1")
    evidence = [item for item in sent if item["type"] == "evidence"]
    assert evidence and home_client.FACE_URL in read
    assert sum(item["type"] == "direction" for item in sent) >= len(evidence)
    source = evidence[0]["source"]
    assert source["v"] == 1 and source["speech"] is True and source["looked"] is True
    assert source["faces"][0]["bearing_deg"] == pytest.approx(0.0)
    assert set(source) == {"v", "t_ns", "speech", "voice_bearing_deg", "align_ms", "faces", "head_yaw_deg", "looked"}


def test_home_can_ask_for_evidence_with_one_command(monkeypatch):
    sent, _ = poll(monkeypatch, None, ask=True)
    assert any(item["type"] == "evidence" for item in sent)


def test_the_listener_turns_evidence_on_when_home_asks():
    import home_client

    class Messages:
        def __aiter__(self):
            return self

        def __init__(self):
            self.items = [json.dumps({"type": "command", "name": "send_evidence"})]

        async def __anext__(self):
            if not self.items:
                raise StopAsyncIteration
            return self.items.pop(0)

    voice = home_client.HomeVoice()
    assert voice.evidence_on is False
    asyncio.run(voice._listen(Messages(), home_client.Player(), home_client.IdleClock(0)))
    assert voice.evidence_on is True


def test_a_face_read_that_fails_never_stops_the_direction(monkeypatch):
    import home_client
    state = {home_client.DOA_URL: doa(90), home_client.FULL_STATE_URL: full(0)}

    def get(url):
        if url == home_client.FACE_URL:
            raise OSError("camera closed")
        return state[url]

    monkeypatch.setattr(home_client, "_get_json", get)
    monkeypatch.setattr(home_client, "DOA_POLL_S", 0.001)
    monkeypatch.setenv("AGENT_HOME_EVIDENCE", "1")
    monkeypatch.delenv("AGENT_TURN_TRACE", raising=False)

    async def run():
        socket = Socket()
        task = asyncio.create_task(home_client.HomeVoice()._direction(socket, home_client.Player()))
        await polled(socket, evidence=True)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        return socket.sent

    sent = asyncio.run(run())
    assert any(item["type"] == "direction" for item in sent)
    lost = [item["source"] for item in sent if item["type"] == "evidence"]
    assert lost and all(source["looked"] is False and source["faces"] == [] for source in lost)


def test_the_example_settings_file_documents_the_switch():
    text = (Path(__file__).resolve().parents[1] / "agent.env.example").read_text()
    assert "AGENT_HOME_EVIDENCE=" in text
