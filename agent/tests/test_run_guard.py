import run_guard


def test_a_runaway_run_is_named_and_a_normal_one_is_not():
    assert run_guard.too_much(200, 700) is None
    assert "memory" in run_guard.too_much(run_guard.MAX_MB + 1, 1)
    assert "ran" in run_guard.too_much(10, run_guard.MAX_SECONDS + 1)
