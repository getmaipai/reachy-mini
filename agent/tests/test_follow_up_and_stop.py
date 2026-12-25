"""The robot's half of a follow-up and of a spoken stop, on the two-way wire.

Home hears the whole session, so Home decides what a follow-up is and which
words mean stop (its stop list cuts the reply with a `flush`). The robot's
half is small and is what these tests drive end to end: the mic keeps
streaming after a reply with no second wake word, and a `flush` cuts the
reply short and leaves the session listening.
"""
import json
import time

import numpy as np
from playback_fake import size_of, wait_until
from test_home_body_lane import HomeClient

RATE = 16000
REPLY = np.full(3200, 1000, dtype="<i2").tobytes()          # 0.2 s
PLAYED_REPLY = len(REPLY) * 2                               # the player writes two channels


def test_the_mic_stays_open_after_a_reply_so_a_follow_up_needs_no_wake_word(tmp_path):
    heard_after = []

    async def duplex(socket):
        replies = 0
        after = 0
        async for message in socket:
            if not isinstance(message, bytes):
                continue
            if replies == 0:
                replies = 1
                await socket.send(json.dumps({"type": "state", "value": "speaking"}))
                await socket.send(REPLY)
                await socket.send(json.dumps({"type": "state", "value": "listening"}))
            elif replies == 1:
                after += len(message)
                if after >= RATE * 2:                        # one more second of the room, no wake word in between
                    replies = 2
                    heard_after.append(after)
                    await socket.send(json.dumps({"type": "state", "value": "speaking"}))
                    await socket.send(REPLY)
                    await socket.send(json.dumps({"type": "state", "value": "listening"}))

    client = HomeClient(tmp_path, duplex, {})
    try:
        client.expect("UP")
        client.say("wake")                                   # the only wake of the session
        client.expect("HEARING")
        assert wait_until(lambda: size_of(client.played) >= PLAYED_REPLY * 2), "the follow-up was never answered"
        assert heard_after and heard_after[0] >= RATE * 2
    finally:
        client.close()


def test_homes_flush_for_a_spoken_stop_cuts_the_reply_and_keeps_listening(tmp_path):
    long_reply = np.full(RATE * 10, 1000, dtype="<i2").tobytes()         # ten seconds of talking

    async def duplex(socket):
        answered = False
        async for message in socket:
            if isinstance(message, bytes) and not answered:
                answered = True
                await socket.send(json.dumps({"type": "audio", "generation": 1}))
                await socket.send(json.dumps({"type": "state", "value": "speaking"}))
                await socket.send(long_reply)
                await socket.send(json.dumps({"type": "flush", "generation": 1, "fade_ms": 120}))   # somebody said stop
                await socket.send(json.dumps({"type": "state", "value": "listening"}))

    client = HomeClient(tmp_path, duplex, {})
    try:
        client.expect("UP")
        client.say("wake")
        client.expect("HEARING")
        client.expect("STATE listening")
        time.sleep(4.0)                                      # anything still queued would keep playing through this
        assert size_of(client.played) < len(long_reply) * 2 / 4, "the reply kept playing after the stop"
        assert client.proc.poll() is None                    # the session is still up for the next thing said
    finally:
        client.close()
