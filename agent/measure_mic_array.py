#!/usr/bin/env python3
"""Print read-only microphone array readings from the robot's daemon for a short measurement.

It only asks the daemon for values. It never opens the capture device: a second listener on the shared sound card
restarted the agent once (2026-12-31), so raw microphone levels are measured inside the agent's own capture, not here.
"""
import argparse
import json
import time

import daemon_link
from mic_array import MicArray

DOA_HZ = 5          # how often the daemon direction is read
MIN_DOA_HZ = 3      # the slowest read rate that still counts as a usable direction feed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=20)
    args = parser.parse_args()
    if args.seconds < 1:
        parser.error("--seconds must be at least 1")
    array = MicArray()
    doa_count = beam_reads = beam_values = speech_reads = energy_reads = 0
    start = time.monotonic()
    deadline = start + args.seconds
    next_read = next_print = start
    angle = speech = beams = None
    while time.monotonic() < deadline:
        try:
            doa = daemon_link.get_json(daemon_link.url() + "/api/state/doa", 0.3)
            angle = doa.get("angle") if isinstance(doa, dict) else None
            speech = doa.get("speech_detected") if isinstance(doa, dict) else None
            if angle is not None:
                doa_count += 1
                speech_reads += 1 if speech else 0
        except Exception:
            angle = speech = None
        now = time.monotonic()
        if now >= next_print:
            beams = array.beams()
            if beams:
                beam_reads += 1
                beam_values = max(beam_values, len(beams))
                energy_reads += 1 if any(b["speech_energy"] > 0 for b in beams) else 0
            print(json.dumps({"daemon_angle": angle, "speech_detected": speech, "beams": beams}, separators=(",", ":")), flush=True)
            next_print += 1.0
        next_read += 1.0 / DOA_HZ
        time.sleep(max(0.0, next_read - time.monotonic()))
    hz = doa_count / max(0.001, time.monotonic() - start)
    facts = f"doa_hz={hz:.1f} beam_reads={beam_reads} beam_values={beam_values} speech_reads={speech_reads} energy_reads={energy_reads} raw_channels=not_measured"
    if hz >= MIN_DOA_HZ and beam_reads >= max(1, args.seconds // 2) and beam_values >= 1:
        print(f"near-far-telemetry: PASS {facts}")
        return 0
    print(f"near-far-telemetry: FAIL {facts}; check that the robot's daemon answers on its local port and the microphone board is connected, then run this again")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
