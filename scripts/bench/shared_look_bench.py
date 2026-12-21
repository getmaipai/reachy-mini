#!/usr/bin/env python3
"""HUM-86 joint attention bench. Every measurement trial requires --yes."""
import argparse
import json
import math
import statistics
import sys
import time
import urllib.request
from pathlib import Path

OUT = Path("data-scratch/robot-bench/shared-look.md")
MAX_ERROR_DEG = 15.0


def problems(result):
    errors = []
    if result.get("measured_on") != "reachy-mini":
        errors.append("not measured on Reachy Mini")
    trials = result.get("trials")
    if not isinstance(trials, list) or not trials:
        return errors + ["no trials recorded"]
    for i, trial in enumerate(trials, 1):
        required = ("target_deg", "readings_deg", "decision_s", "final_yaw_deg")
        if not all(k in trial for k in required) or not trial["readings_deg"]:
            errors.append(f"trial {i}: incomplete measurement")
            continue
        if abs(trial["final_yaw_deg"] - trial["target_deg"]) > MAX_ERROR_DEG:
            errors.append(f"trial {i}: final yaw misses target by more than {MAX_ERROR_DEG:g} degrees")
        if trial["decision_s"] < 0 or any(not math.isfinite(float(v)) for v in trial["readings_deg"]):
            errors.append(f"trial {i}: invalid sensor or timing value")
    return errors


def get_state():
    with urllib.request.urlopen("http://127.0.0.1:8000/api/state/full", timeout=5) as response:
        return json.load(response)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--yes", action="store_true", help="confirm a person is present and the robot may move")
    parser.add_argument("--check", type=Path)
    args = parser.parse_args(argv)
    if args.check:
        result = json.loads(args.check.read_text())
        verdict = problems(result)
        print("Verdict: " + ("FAIL" if verdict else "PASS") + " joint_attention_accuracy")
        return int(bool(verdict))
    if not args.yes:
        print("Refusing to move: rerun with --yes after clearing the head area and confirming a person is present.", file=sys.stderr)
        return 2
    trials = []
    tables = (("H7 direction readings", "readings_deg"), ("H7 decision times", "decision_s"), ("H7 final yaw", "final_yaw_deg"), ("H7 angular error", "error_deg"))
    try:
        while True:
            input("Press Enter to start a trial (Ctrl-C to finish). ")
            target = float(input("True target angle in degrees (-60 to 60): "))
            if not -60 <= target <= 60:
                print("Target must be between -60 and 60 degrees.", file=sys.stderr)
                continue
            readings, start = [], time.monotonic()
            deadline = start + 12
            while time.monotonic() < deadline:
                state = get_state()
                pose = state.get("head_pose") or {}
                readings.append(round(math.degrees(float(pose.get("yaw", 0))), 1))
                if readings and abs(readings[-1] - target) <= MAX_ERROR_DEG:
                    break
                time.sleep(0.2)
            final = readings[-1] if readings else 0.0
            trials.append({"target_deg": target, "readings_deg": readings, "decision_s": round(time.monotonic() - start, 3), "final_yaw_deg": final})
    except (KeyboardInterrupt, EOFError):
        pass
    result = {"measured_on": "reachy-mini", "trials": trials}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Shared look bench", "", "Measurements are daemon head yaw readings sampled every 200 ms. Each trial records the typed target, samples, decision time, and final yaw.", ""]
    for title, key in tables:
        values = []
        for trial in trials:
            values.extend([abs(v-trial["target_deg"]) for v in trial["readings_deg"]] if key == "error_deg" else trial[key] if isinstance(trial[key], list) else [trial[key]])
        passed = bool(trials) and (max(values) <= MAX_ERROR_DEG if key in ("final_yaw_deg", "error_deg") else bool(values))
        lines.append(f"{title}: {values}; Verdict: {'PASS' if passed else 'FAIL'}")
    OUT.write_text("\n".join(lines) + "\n")
    result_path = OUT.with_suffix(".json")
    result_path.write_text(json.dumps(result, indent=2) + "\n")
    verdict = problems(result)
    print("Verdict: " + ("FAIL" if verdict else "PASS") + " joint_attention_accuracy")
    return int(bool(verdict))


if __name__ == "__main__":
    raise SystemExit(main())
