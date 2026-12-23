"""Item 8: the robot's own voice, and a replay of it, never reach Home as a person asking."""
import asyncio
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import home_client  # noqa: E402
import self_voice  # noqa: E402

FRAME = self_voice.FRAME
BANDS = (200, 450, 800, 1400, 2500, 5000)


def speech(seed, seconds=3.0):
    """Synthetic speech-like sound: each 20 ms frame has its own random mix of six bands."""
    rng = np.random.default_rng(seed)
    t = np.arange(FRAME) / 16000
    out = []
    for _ in range(int(seconds * 50)):
        gains = rng.uniform(0, 1, 6) ** 2 * 3000
        out.append(sum(g * np.sin(2 * math.pi * f * t + rng.uniform(0, 6)) for g, f in zip(gains, BANDS)))
    return np.array(out).astype("<i2")


def run(played, heard, delay=6, voice=None):
    """Play `played`, hear `heard` after a delay (in frames); return the guard and the blocks Home would receive."""
    voice = voice or home_client.HomeVoice()
    voice.body.voice_guard = self_voice.SelfVoiceGuard()
    for i, frame in enumerate(played):
        voice.body.voice_guard.played(frame, i * 0.02)
    sent = []
    for i, frame in enumerate(heard):
        sent.append(voice.guard_block(frame.tobytes(), (i + delay) * 0.02))
    return voice, sent


def loud(sent):
    return sum(any(block) for block in sent)


def test_the_robots_last_reply_at_the_microphone_is_silenced():
    reply = speech(1)
    room = (reply * 0.5).astype("<i2")             # quieter and a little late: the room and the sound card
    voice, sent = run(reply, room)
    assert loud(sent) <= 14                         # only the first quarter second, before the match is certain
    assert loud(sent[40:]) == 0


def test_a_recorded_owner_clip_is_not_the_robots_voice():
    voice, sent = run(speech(1), speech(2))
    assert loud(sent) == len(sent)                  # a different voice passes untouched (the loudspeaker clue below handles replays)


def test_ordinary_live_speech_with_nothing_played_is_unaffected():
    voice, sent = run([], speech(3))
    assert loud(sent) == len(sent)


def test_a_reply_that_is_not_playing_anymore_does_not_silence_later_speech():
    reply = speech(1, 2.0)
    voice, _ = run(reply, (reply * 0.5).astype("<i2"))
    later = speech(4, 1.0)
    out = [voice.guard_block(frame.tobytes(), 30.0 + i * 0.02) for i, frame in enumerate(later)]
    assert loud(out) == len(out)


def poll_evidence(voice, own=False, loudspeaker=False, face=True):
    state = {home_client.DOA_URL: {"angle": math.radians(90), "speech_detected": True},
             home_client.FULL_STATE_URL: {"head_pose": {"yaw": 0.0}},
             home_client.FACE_URL: {"face_target": {"detected": face, "x": 0.0, "y": 0.0}}}
    voice.evidence_on = True
    voice.body.loudspeaker = loudspeaker
    if own:
        voice.body.voice_guard.until = 1e12
    sent = []

    class Socket:
        async def send(self, message):
            sent.append(json.loads(message))

    async def go():
        task = asyncio.create_task(voice._direction(Socket(), home_client.Player()))
        for _ in range(500):
            await asyncio.sleep(0.002)
            if len(sent) >= 3:
                break
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    import unittest.mock as mock
    with mock.patch.object(home_client, "_get_json", lambda url, timeout=0.6: state[url]), \
            mock.patch.object(home_client, "DOA_POLL_S", 0.001):
        asyncio.run(go())
    return sent


def test_own_voice_is_reported_to_home_as_not_confirmed_and_sends_no_direction():
    sent = poll_evidence(home_client.HomeVoice(), own=True)
    evidence = [m["source"] for m in sent if m["type"] == "evidence"]
    assert evidence and all(e["self_voice"] and e["looked"] is False and e["faces"] == [] for e in evidence)
    assert not any(m["type"] == "direction" for m in sent)


def test_live_speech_with_a_face_is_confirmable_as_before():
    sent = poll_evidence(home_client.HomeVoice())
    source = [m["source"] for m in sent if m["type"] == "evidence"][0]
    assert source["looked"] is True and "self_voice" not in source and "replay_suspect" not in source


def test_speech_with_no_face_while_a_loudspeaker_is_flagged_is_a_suspected_replay():
    sent = poll_evidence(home_client.HomeVoice(), loudspeaker=True, face=False)
    source = [m["source"] for m in sent if m["type"] == "evidence"][0]
    assert source["replay_suspect"] is True and source["looked"] is False


def test_speech_with_a_face_is_not_a_replay_even_when_a_loudspeaker_is_flagged():
    sent = poll_evidence(home_client.HomeVoice(), loudspeaker=True)
    source = [m["source"] for m in sent if m["type"] == "evidence"][0]
    assert "replay_suspect" not in source


def test_the_player_loop_feeds_the_guard():
    import threading
    import time

    class Out:
        def write(self, b): pass
        def flush(self): pass

    class Proc:
        stdin = Out()

    class Body:
        voice_guard = self_voice.SelfVoiceGuard()
        def audio(self, chunk, at): pass

    player, stop = home_client.Player(), threading.Event()
    player.push(speech(1, 0.1).tobytes())
    t = threading.Thread(target=home_client.HomeVoice._play, args=(player, Proc(), stop, Body()), daemon=True)
    t.start()
    time.sleep(0.6)
    stop.set()
    t.join(2)
    assert len(Body.voice_guard.out) == 5
