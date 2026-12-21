#!/usr/bin/env python3
"""Read-only: how fast the daemon's face readings arrive. Run on the robot while a person moves in front of it.

    python3 face-latency-probe.py [seconds]

It only reads the daemon's face endpoint and /proc; it moves nothing and changes nothing."""
import json
import statistics
import subprocess
import sys
import time
import urllib.request

URL = "http://127.0.0.1:8000/api/media/tracking/face"
ASK_EVERY_S = 0.01


def read():
    with urllib.request.urlopen(URL, timeout=1.0) as response:
        return json.loads(response.read())["face_target"]


def middle(values, share):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))] if ordered else None


def probe(seconds, read=read, clock=time.monotonic, sleep=time.sleep):
    """Ask as fast as ASK_EVERY_S. A reading that differs from the last one is a new detection."""
    took, gaps, keys = [], [], set()
    asked = seen = new = 0
    last, changed_at = None, None
    start = clock()
    while clock() - start < seconds:
        before = clock()
        face = read()
        after = clock()
        asked += 1
        took.append((after - before) * 1000)
        keys.update(face)
        if face.get("detected") is True:
            seen += 1
            if face != last:
                new += 1
                if changed_at is not None:
                    gaps.append((after - changed_at) * 1000)
                changed_at, last = after, face
        else:
            changed_at, last = None, None
        sleep(ASK_EVERY_S)
    return {"asked": asked, "detected_share": round(seen / asked, 2) if asked else 0.0, "new_readings": new,
            "new_gap_ms_p50": round(statistics.median(gaps)) if gaps else None,
            "new_gap_ms_p95": round(middle(gaps, 0.95)) if gaps else None,
            "http_ms_p50": round(statistics.median(took), 1) if took else None,
            "http_ms_p95": round(middle(took, 0.95), 1) if took else None,
            "fields": sorted(keys)}


if __name__ == "__main__":
    print(json.dumps(probe(float(sys.argv[1]) if len(sys.argv) > 1 else 30.0)))
    print(subprocess.run("uptime; ps -eo pcpu,args --sort=-pcpu | head -8", shell=True, capture_output=True, text=True).stdout)
