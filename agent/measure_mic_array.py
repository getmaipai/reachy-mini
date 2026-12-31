#!/usr/bin/env python3
"""Print read-only microphone array telemetry for a short robot measurement."""
import argparse
import json
import subprocess
import sys
import time

import daemon_link
from mic_array import MicArray


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=20)
    args = parser.parse_args()
    if args.seconds < 1:
        parser.error("--seconds must be at least 1")
    busy = subprocess.run(["pgrep", "-af", "arecord.*reachymini_audio_src"], capture_output=True, text=True).stdout.strip()
    capture = None
    owned = False
    if busy:
        print("capture held by another process; reporting beam values alone", flush=True)
    else:
        try:
            capture = subprocess.Popen(["arecord", "-q", "-D", "reachymini_audio_src", "-f", "S16_LE", "-r", "16000", "-c", "6", "-t", "raw"], stdout=subprocess.PIPE)
            owned = True
        except OSError as exc:
            print(f"capture could not start: {exc}; check arecord and the audio device", file=sys.stderr)
    array = MicArray()
    doa_count = raw_count = beam_count = 0
    deadline = time.monotonic() + args.seconds
    next_line = time.monotonic()
    next_print = next_line
    last_angle = last_speech = beams = levels = None
    while time.monotonic() < deadline:
        try:
            doa = daemon_link.get_json(daemon_link.url() + "/api/state/doa", 0.3)
            last_angle = doa.get("angle") if isinstance(doa, dict) else None
            last_speech = doa.get("speech_detected") if isinstance(doa, dict) else None
            if last_angle is not None:
                doa_count += 1
            beams = array.beams()
        except Exception:
            beams = None
        if beams is not None and len(beams) == 4:
            beam_count += 1
        if owned and capture and capture.stdout:
            try:
                block = capture.stdout.read(16000 * 6 * 2 // 5)
                if len(block) == 16000 * 6 * 2 // 5:
                    array.feed(block)
                    levels = array.mic_levels_dbfs()
                    if levels is not None and len(levels) == 4:
                        raw_count += 1
            except OSError:
                levels = None
        now = time.monotonic()
        if now >= next_print:
            print(json.dumps({"daemon_angle": last_angle, "speech_detected": last_speech, "beams": beams, "raw_levels_dbfs": levels}, separators=(",", ":")), flush=True)
            next_print += 1.0
        next_line += 0.2
        time.sleep(max(0.0, next_line - time.monotonic()))
    if owned and capture:
        capture.terminate()
        capture.wait(timeout=2)
    ok = doa_count >= max(1, args.seconds * 5) and beam_count > 0 and owned and raw_count > 0
    if ok:
        print("near-far-telemetry: PASS doa_hz>=5 raw_channels=4 beam_values=4")
    else:
        reason = f"valid doa samples={doa_count}, beam samples={beam_count}, raw samples={raw_count}"
        action = "wait until the other capture process releases the device, then rerun" if busy else "check the daemon and six-channel capture device, then rerun"
        print(f"near-far-telemetry: FAIL {reason}; {action}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
