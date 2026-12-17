#!/usr/bin/env python3
"""PERCEPT-03: can the robot find people and pets while the chat app is awake? Run ON the robot; `--check FILE` judges a saved result anywhere.

It times YOLOX nano on noise frames pinned to one core, reads how many cores were idle, and counts new control loop errors from the daemon.
The released model takes 416 pixels, which is more work than the planned 320, so a pass here is a pass at 320.
"""
import json
import os
import sys
import time
import urllib.request

MIN_FPS = 3.0
SECONDS = 30.0
NEEDED = ("measured_on", "chat_app_awake", "frames", "fps", "cores_free", "input_size", "control_errors_added")


def problems(result):
    """Why this result does not pass; empty when it does."""
    missing = [key for key in NEEDED if key not in result]
    if missing:
        return [f"not measured: {', '.join(missing)}"]
    found = []
    if result["measured_on"] != "reachy-mini":
        found.append("not measured on the robot")
    if not result["chat_app_awake"]:
        found.append("the chat app was not awake; wake her and run again")
    if result["fps"] < MIN_FPS:
        found.append(f"{result['fps']:.1f} frames a second on one core, needs {MIN_FPS:.0f}")
    if result["control_errors_added"] > 0:
        found.append(f"{result['control_errors_added']} movement frames were dropped")
    return found


def daemon(path):
    with urllib.request.urlopen(f"http://127.0.0.1:8000{path}", timeout=5) as response:
        return json.load(response)


def control_errors():
    stats = (daemon("/api/daemon/status").get("backend_status") or {}).get("control_loop_stats") or {}
    return int(stats["nb_error"])


def idle_and_total():
    with open("/proc/stat", encoding="utf-8") as handle:
        values = [int(part) for part in handle.readline().split()[1:]]
    return values[3] + values[4], sum(values)


def measure(model):
    import numpy
    import onnxruntime

    before_idle, before_total = idle_and_total()
    time.sleep(5)
    after_idle, after_total = idle_and_total()
    cores_free = (after_idle - before_idle) / max(1, after_total - before_total) * os.cpu_count()
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    session = onnxruntime.InferenceSession(model, options, providers=["CPUExecutionProvider"])
    spec = session.get_inputs()[0]
    size = int(spec.shape[-1])
    frame = numpy.random.default_rng(1).uniform(0, 255, (1, 3, size, size)).astype(numpy.float32)
    awake = daemon("/api/state/full").get("control_mode") != "disabled"
    errors, frames, start = control_errors(), 0, time.monotonic()
    while time.monotonic() - start < SECONDS:
        session.run(None, {spec.name: frame})
        frames += 1
    return {"measured_on": "reachy-mini", "chat_app_awake": awake, "frames": frames, "fps": frames / (time.monotonic() - start),
            "cores_free": round(cores_free, 2), "input_size": size, "control_errors_added": control_errors() - errors}


def main(argv):
    if argv[:1] == ["--check"]:
        try:
            with open(argv[1], encoding="utf-8") as handle:
                result = json.load(handle)
        except (OSError, ValueError):
            print(f"robot-detect-bench: no measurement at {argv[1]}. With the robot awake: MAIPAI_ROBOT_BENCH=1 bash scripts/verify.sh robot-detect-bench")
            return 1
        found = problems(result)
        print("robot-detect-bench: " + ("; ".join(found) if found else f"pass, {result['fps']:.1f} frames a second"))
        return 1 if found else 0
    print(json.dumps(measure(argv[0]), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
