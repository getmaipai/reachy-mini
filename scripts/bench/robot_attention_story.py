#!/usr/bin/env python3
"""PERCEPT-42: does the head go to what is interesting? Run ON the robot with a person doing each step; `--check FILE` judges a saved result.

Each step names what happens and on which side of the robot (its own left is a positive yaw). The head's yaw is read at the end of the step.
"""
import json
import math
import sys
import time
import urllib.request

STEPS = (("screen", "left", "Turn a television on to the robot's left."), ("movement", "right", "Wave on the robot's right."),
         ("pet", "left", "Bring a pet, or a pet video on a phone, to the robot's left."), ("voice", "right", "Speak to the robot from its right."))
MIN_YAW_DEG = 10.0


def problems(result):
    """Why this story does not pass; empty when it does."""
    if result.get("measured_on") != "reachy-mini":
        return ["not measured on the robot"]
    by_name = {step.get("name"): step for step in result.get("steps", [])}
    found = []
    for name, side, _ in STEPS:
        step = by_name.get(name)
        if step is None or "yaw" not in step:
            found.append(f"{name}: not measured")
        elif (step["yaw"] if side == "left" else -step["yaw"]) < MIN_YAW_DEG:
            found.append(f"{name}: the head did not turn {side} (yaw {step['yaw']:.0f})")
    return found


def head_yaw():
    with urllib.request.urlopen("http://127.0.0.1:8000/api/state/full", timeout=5) as response:
        return math.degrees(json.load(response)["head_pose"]["yaw"])


def main(argv):
    if argv[:1] == ["--check"]:
        try:
            with open(argv[1], encoding="utf-8") as handle:
                result = json.load(handle)
        except (OSError, ValueError):
            print(f"robot-attention-story: no measurement at {argv[1]}. With the robot awake: MAIPAI_ROBOT_STORY=1 bash scripts/verify.sh robot-attention-story")
            return 1
        found = problems(result)
        print("robot-attention-story: " + ("; ".join(found) if found else "pass"))
        return 1 if found else 0
    steps = []
    for name, side, say in STEPS:
        print(f"{say} Reading the head in 8 seconds.", file=sys.stderr, flush=True)
        time.sleep(8)
        steps.append({"name": name, "side": side, "yaw": round(head_yaw(), 1)})
    print(json.dumps({"measured_on": "reachy-mini", "steps": steps}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
