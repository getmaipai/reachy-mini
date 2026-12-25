"""Overheard: while the robot waits for its wake word, the listener keeps the last seconds of sound in memory only.

When a held look wakes the robot, the service asks for a clip (SIGUSR1 after writing a request file). The listener picks the
latest speech that ended just before the look with the shared policy (maipai_bot_host.presence.overheard) and hands it over
through files in /dev/shm (memory, never disk). Nothing leaves the robot except through the Home voice connection.
"""
import json
import math
import os

import numpy as np

RATE = 16000
BLOCK = 1280                   # the listener's block: 80 ms
BLOCK_S = BLOCK / RATE
CAPACITY_S = 12.0
HANG_BLOCKS = 5                # speech stays "voiced" this long after the last loud block, so a pause is not a split
VOICED_MIN = 300.0             # RMS of 16 bit samples; below this is room sound
REQUEST = "/dev/shm/maipai-overheard-request.json"
CLIP = "/dev/shm/maipai-overheard.pcm"
META = "/dev/shm/maipai-overheard.json"


class Voiced:
    """Loud against the room's own sound, with a short hang so words of one sentence stay together."""

    def __init__(self):
        self.floor = 100.0
        self.hang = 0
        self.rms = 0.0              # the level of the block just judged (read by the listener's log-only rest sound line)

    def __call__(self, block):
        rms = float(math.sqrt(np.mean(np.square(block.astype(np.float32))))) if len(block) else 0.0
        self.rms = rms
        loud = rms > max(VOICED_MIN, 2.5 * self.floor)
        if not loud:
            self.floor = 0.98 * self.floor + 0.02 * rms
        self.hang = HANG_BLOCKS if loud else max(0, self.hang - 1)
        return loud or self.hang > 0


class Keeper:
    def __init__(self, request=REQUEST, clip=CLIP, meta=META):
        from maipai_bot_host.presence.overheard import OverheardRing

        self.ring = OverheardRing(capacity_s=CAPACITY_S)
        self.audio = {}
        self.voiced = Voiced()
        self.n = 0
        self.request, self.clip, self.meta = request, clip, meta

    def add(self, block, end_s):
        """One listener block that ended at end_s (monotonic seconds)."""
        cid = str(self.n)
        self.n += 1
        self.audio[cid] = block.tobytes()
        self.ring.push(cid, end_s - BLOCK_S, end_s, self.voiced(block), None, False)
        for gone in self.ring.dropped():
            self.audio.pop(gone, None)

    def serve(self):
        """Answer a request file, if there is one: write the clip, then the meta (the meta is what the service waits for)."""
        try:
            with open(self.request) as f:
                req = json.load(f)
            os.remove(self.request)
        except (OSError, ValueError):
            return False
        chosen = None
        try:
            chosen = self.ring.choose(float(req["look_started_s"]), None, window_s=float(req.get("window_s", 4.0)),
                                      quiet=bool(req.get("quiet")), speaker_matches_face=True)
        except (KeyError, TypeError, ValueError):
            pass
        meta = {"ok": False}
        if chosen is not None:
            data = b"".join(self.audio.get(c, b"") for c in chosen.chunk_ids)
            if data:
                tmp = self.clip + ".part"
                with open(tmp, "wb") as f:
                    f.write(data)
                os.replace(tmp, self.clip)
                meta = {"ok": True, "started_ms_ago": chosen.started_ms_ago, "ended_ms_ago": chosen.ended_ms_ago}
        tmp = self.meta + ".part"
        with open(tmp, "w") as f:
            json.dump(meta, f)
        os.replace(tmp, self.meta)
        return True
