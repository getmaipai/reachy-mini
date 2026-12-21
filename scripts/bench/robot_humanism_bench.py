#!/usr/bin/env python3
"""HUM-70: measure the humanism candidates on the Reachy Mini itself.

Run it on the robot with the MaiPai agent awake and a duplex conversation open (scripts/verify-robot-humanism-bench.sh
copies it there). It downloads nothing: stage the model files in MODELS first, from the hub's pinned asset route. A
missing model or package is SKIP, never PASS. The inputs are zeros of each model's shape, so this measures speed and
memory, not accuracy.

The wake word cannot be checked by a script: say the 10 test phrases during the combined run, then run again with
--wake ok (or --wake bad). Without it the combined run does not pass.
"""
import argparse
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

OUT = Path("data-scratch/robot-bench/RESULTS.md")
MODELS = Path("/home/pollen/scratch/maipai-weights/humanism")
SECONDS_EACH = 60
SECONDS_TOGETHER = 1200
# name: (p95 limit ms, runs a second in real use, model file, shape used where the model leaves a size open)
CANDIDATES = {
    "silero_vad": (8, 31.25, "silero_vad.onnx", {"input": [1, 576], "state": [2, 1, 128]}),
    "vocal_effort": (20, 0.5, "", {}),
    "smart_turn": (300, 1, "smart-turn-v3.2-int8.onnx", {"input_features": [1, 80, 800]}),
    "expression": (150, 2, "emotiefflib-b0.onnx", {"*": [1, 3, 224, 224]}),
    "sface": (150, 1, "sface.onnx", {"*": [1, 3, 112, 112]}),
    "head_direction": (150, 4, "yunet.onnx", {"*": [1, 3, 320, 320]}),
    "sound_tagger": (500, 1, "sound-tagger.onnx", {"*": [1, 32000]}),
    "yolox_nano": (1000 / 3, 3, "yolox_nano.onnx", {"*": [1, 3, 320, 320]}),
}
CPU_LIMIT = {"expression": 0.3, "head_direction": 0.25, "sound_tagger": 0.5}


def verdict(name, item):
    if item.get("status") == "skip":
        return "SKIP"
    ok = item.get("status") == "measured" and item.get("p95_ms", math.inf) <= CANDIDATES[name][0]
    ok = ok and item.get("cpu_cores", math.inf) <= CPU_LIMIT.get(name, math.inf)
    ok = ok and (name != "head_direction" or item.get("added_rss_mb", math.inf) <= 40)
    ok = ok and (name != "yolox_nano" or item.get("fps", 0) >= 3)
    return "PASS" if ok else "FAIL"


def problems(result):
    """Why this run does not pass. An empty list only for a complete run on the robot."""
    out = []
    if result.get("measured_on") != "reachy-mini":
        out.append("not measured on a Reachy Mini")
    for name in CANDIDATES:
        said = verdict(name, result.get("candidates", {}).get(name, {}))
        if said != "PASS":
            out.append(f"{name}: {said}")
    together = result.get("combined", {})

    def bad(key, fine):
        value = together.get(key)
        if value is None or not fine(value):
            out.append(f"together: {key} is {value}")

    bad("duration_s", lambda v: v >= SECONDS_TOGETHER)
    bad("added_rss_mb", lambda v: v <= 300)
    bad("free_mem_mb", lambda v: v >= 1536)
    bad("soc_temp_c", lambda v: len(v) >= 20 and max(v) <= 75)
    bad("dropped_mic_frames", lambda v: v == 0)
    bad("max_control_lateness_ms", lambda v: v <= 20)
    bad("wake_phrases_ok", lambda v: v is True)
    if not result.get("memtotal_mb") or not result.get("camera_formats"):
        out.append("memory size or camera formats not recorded")
    return out


def proc_stats():
    """(CPU seconds, resident MB) of this process."""
    fields = Path("/proc/self/stat").read_text().rsplit(")", 1)[1].split()
    rss = next(int(line.split()[1]) for line in Path("/proc/self/smaps_rollup").read_text().splitlines() if line.startswith("Rss:"))
    return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK"), rss / 1024


def one_run(name):
    """A function that runs the candidate once. FileNotFoundError or ImportError say what is missing."""
    import numpy as np
    _, _, model, open_shapes = CANDIDATES[name]
    if not model:                       # vocal effort: loudness, tilt and zero crossings of a 4 s utterance
        audio = np.zeros(64000, dtype=np.float32)

        def effort():
            np.sqrt(np.mean(audio * audio))
            np.abs(np.fft.rfft(audio.reshape(125, 512), axis=1)).mean(axis=0)
            np.mean(np.diff(np.signbit(audio).astype(np.int8)) != 0)
        return effort
    if not (MODELS / model).is_file():
        raise FileNotFoundError(str(MODELS / model))
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    session = ort.InferenceSession(str(MODELS / model), options, providers=["CPUExecutionProvider"])
    feed = {}
    for spec in session.get_inputs():
        if "int" in spec.type:
            feed[spec.name] = np.array(16000, dtype=np.int64)
            continue
        shape = spec.shape
        if not all(isinstance(d, int) for d in shape):
            shape = open_shapes.get(spec.name) or open_shapes.get("*") or [d if isinstance(d, int) else 1 for d in shape]
        feed[spec.name] = np.zeros(shape, dtype=np.float32)
    return lambda: session.run(None, feed)


def measure(name, seconds=SECONDS_EACH):
    try:
        _, rss0 = proc_stats()
        run = one_run(name)
        run()
    except Exception as exc:
        return {"status": "skip", "needs": f"{type(exc).__name__}: {exc}"[:200]}
    times, (cpu0, _), start = [], proc_stats(), time.monotonic()
    while time.monotonic() - start < seconds:
        began = time.monotonic()
        run()
        times.append((time.monotonic() - began) * 1000)
    cpu1, rss1 = proc_stats()
    ordered = sorted(times)
    per_run_cpu = (cpu1 - cpu0) / len(times)
    return {"status": "measured", "median_ms": round(statistics.median(times), 2),
            "p95_ms": round(ordered[min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1)], 2),
            "cpu_cores": round(per_run_cpu * CANDIDATES[name][1], 3),      # at the rate it would really run
            "added_rss_mb": round(max(0.0, rss1 - rss0), 1), "fps": round(len(times) / seconds, 2)}


def daemon_counters():
    """(dropped mic frames, control loop lateness ms) as the daemon reports them, None where it does not."""
    try:
        with urllib.request.urlopen("http://127.0.0.1:8000/api/daemon/status", timeout=5) as response:
            state = json.load(response).get("backend_status") or {}
    except (OSError, ValueError):
        return None, None
    return state.get("microphone_dropped_frames"), state.get("max_control_lateness_ms")


def together(names, wake):
    """Keep the passing models loaded and running at their real rates for twenty minutes."""
    _, rss0 = proc_stats()
    runs = [(one_run(name), 1.0 / CANDIDATES[name][1]) for name in names]
    due = [0.0] * len(runs)
    mic0, _ = daemon_counters()
    temps, start, next_temp = [], time.monotonic(), 0.0
    while (elapsed := time.monotonic() - start) < SECONDS_TOGETHER:
        for i, (run, period) in enumerate(runs):
            if elapsed >= due[i]:
                run()
                due[i] = elapsed + period
        if elapsed >= next_temp:
            raw = float(Path("/sys/class/thermal/thermal_zone0/temp").read_text())
            temps.append(raw / 1000 if raw > 200 else raw)
            next_temp += 60
        time.sleep(0.01)
    mic1, late = daemon_counters()
    free = next(int(line.split()[1]) for line in Path("/proc/meminfo").read_text().splitlines() if line.startswith("MemAvailable:"))
    return {"duration_s": round(time.monotonic() - start), "models": names, "added_rss_mb": round(max(0.0, proc_stats()[1] - rss0), 1),
            "free_mem_mb": round(free / 1024), "soc_temp_c": temps,
            "dropped_mic_frames": None if mic0 is None or mic1 is None else mic1 - mic0,
            "max_control_lateness_ms": late, "wake_phrases_ok": wake}


def hardware_facts():
    total = next(int(line.split()[1]) for line in Path("/proc/meminfo").read_text().splitlines() if line.startswith("MemTotal:"))
    try:
        listed = subprocess.run(["v4l2-ctl", "--list-formats-ext"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        listed = ""
    return {"memtotal_mb": round(total / 1024), "camera_formats": [line.strip() for line in listed.splitlines() if "'" in line or "Size:" in line]}


def render(result):
    lines = ["# Reachy Mini humanism bench", "", f"Memory: {result['memtotal_mb']} MB. Camera: {'; '.join(result['camera_formats']) or 'not recorded'}.", "",
             "| Candidate | Median ms | P95 ms | CPU cores at real rate | Added MB | Verdict |", "|---|---:|---:|---:|---:|---|"]
    for name, item in result["candidates"].items():
        cells = [item.get(k, "n/a") for k in ("median_ms", "p95_ms", "cpu_cores", "added_rss_mb")]
        lines.append(f"| {name} | " + " | ".join(str(c) for c in cells) + f" | {verdict(name, item)} {item.get('needs', '')} |")
    lines += ["", "Together: " + json.dumps(result.get("combined", {}), sort_keys=True), ""]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--list-models", action="store_true")
    parser.add_argument("--wake", choices=("ok", "bad"), help="what the 10 wake phrases did during the combined run")
    args = parser.parse_args(argv)
    if args.list_models:
        for name, (_, _, model, _) in CANDIDATES.items():
            print(f"{name}: {MODELS / model if model else 'no model file (numpy only)'}")
        return 0
    if platform.machine() != "aarch64" or not Path("/venvs/apps_venv").is_dir():
        print("This bench must run on the Reachy Mini robot.", file=sys.stderr)
        return 2
    result = {"measured_on": "reachy-mini", "candidates": {name: measure(name) for name in CANDIDATES}, **hardware_facts()}
    passing = [name for name, item in result["candidates"].items() if verdict(name, item) == "PASS"]
    wake = None if args.wake is None else args.wake == "ok"
    result["combined"] = together(passing, wake) if passing else {}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(result))
    for name, item in result["candidates"].items():
        print(f"Verdict: {verdict(name, item)} {name}")
    for reason in problems(result):
        print(f"not passing: {reason}")
    return int(bool(problems(result)))


if __name__ == "__main__":
    raise SystemExit(main())
