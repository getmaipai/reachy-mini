"""The scoreboard counter and the robot probe's judge (slice 1)."""
import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "robot" / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def row(i, status="MATCH"):
    return "| U%02d | b | m | %s | %s | %s | %s | 1 | body |" % (i, status, status, status, status)


def test_counts_four_options():
    pc = load("parity_count")
    counts, total, errors = pc.count("\n".join([row(1), row(2, "MISSING")]))
    assert total == 2 and not errors
    assert counts["stock"]["MATCH"] == 1 and counts["home"]["MISSING"] == 1


def test_unknown_status_and_duplicate_fail():
    pc = load("parity_count")
    _, _, errors = pc.count("\n".join([row(1, "DONE"), row(1)]))
    assert any("unknown status" in e for e in errors)
    assert any("duplicate id" in e for e in errors)


def test_real_board_passes():
    pc = load("parity_count")
    assert pc.main(["x", "--check", str(ROOT / "docs/design/reachy-experience/parity-scoreboard.md")]) == 0


def test_probe_judge():
    probe = load("probe")
    good = {"daemon/status": '{"version":"1.16.0","backend_status":{"motor_control_mode":"disabled","control_loop_stats":{"mean_control_loop_frequency":49.5}}}',
            "state/full": '{"control_mode":"disabled"}', "volume/current": '{"volume":100}', "apps/current-app-status": "null"}
    assert probe.judge(good)[1] == []
    slow = dict(good, **{"daemon/status": good["daemon/status"].replace("49.5", "30")})
    assert probe.judge(slow)[1] == ["loop_hz=30.0"]
