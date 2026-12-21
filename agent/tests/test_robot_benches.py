"""PERCEPT-03 and 42: the robot benches' verdicts, which pass only on complete measurements from a robot."""
import importlib.util
from pathlib import Path

BENCH = Path(__file__).resolve().parents[2] / "scripts" / "bench"


def load(name):
    spec = importlib.util.spec_from_file_location(name, BENCH / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


GOOD = {"measured_on": "reachy-mini", "chat_app_awake": True, "frames": 90, "fps": 3.4, "cores_free": 1.6,
        "input_size": 416, "control_errors_added": 0}


def test_headroom_passes_only_complete_and_fast_enough():
    judge = load("robot_detect_bench").problems
    assert judge(GOOD) == []
    assert judge({}) != []
    assert judge({**GOOD, "fps": 2.0}) != []
    assert judge({**GOOD, "control_errors_added": 3}) != []
    assert judge({**GOOD, "chat_app_awake": False}) != []
    assert judge({**GOOD, "measured_on": "laptop"}) != []


def test_attention_story_needs_every_step_toward_the_right_side():
    judge = load("robot_attention_story").problems
    steps = [{"name": name, "side": side, "yaw": 20.0 if side == "left" else -20.0}
             for name, side in (("screen", "left"), ("movement", "right"), ("pet", "left"), ("voice", "right"))]
    assert judge({"measured_on": "reachy-mini", "steps": steps}) == []
    assert judge({"measured_on": "reachy-mini", "steps": steps[:3]}) != []
    assert judge({"measured_on": "reachy-mini", "steps": [{**steps[0], "yaw": -20.0}, *steps[1:]]}) != []
    assert judge({}) != []


def test_shared_look_requires_complete_accurate_trials():
    judge = load("shared_look_bench").problems
    sample = {
        "measured_on": "reachy-mini",
        "trials": [{"target_deg": 30, "readings_deg": [29, 31, 30], "decision_s": 1.2, "final_yaw_deg": 28}],
    }
    assert judge(sample) == []
    assert judge({})
    assert judge({**sample, "trials": [{**sample["trials"][0], "final_yaw_deg": -15}]})


def test_humanism_verdicts_pass_only_complete_measurements():
    bench = load("robot_humanism_bench")
    each = {"status": "measured", "p95_ms": 5.0, "median_ms": 4.0, "cpu_cores": 0.1, "added_rss_mb": 20.0, "fps": 5.0}
    combined = {"duration_s": 1200, "added_rss_mb": 250, "free_mem_mb": 1700, "soc_temp_c": [60] * 20,
                "dropped_mic_frames": 0, "max_control_lateness_ms": 12, "wake_phrases_ok": True}
    good = {"measured_on": "reachy-mini", "memtotal_mb": 3900, "camera_formats": ["MJPG"],
            "candidates": {name: dict(each) for name in bench.CANDIDATES}, "combined": combined}
    assert bench.problems(good) == []
    assert bench.verdict("silero_vad", {**each, "p95_ms": 9}) == "FAIL"
    assert bench.verdict("sface", {"status": "skip", "needs": "sface.onnx"}) == "SKIP"
    assert bench.problems({**good, "candidates": {**good["candidates"], "sface": {"status": "skip", "needs": "x"}}})
    assert bench.problems({**good, "combined": {**combined, "dropped_mic_frames": None}})
    assert bench.problems({**good, "combined": {**combined, "wake_phrases_ok": None}})
    assert bench.problems({**good, "measured_on": "laptop"})
