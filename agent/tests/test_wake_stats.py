"""Honest hourly counters for the wake word: uptime, wakes, near misses, word to ready. No audio and no words are kept."""
import wake_stats


def test_an_hour_reports_uptime_wakes_near_misses_and_ready_times():
    st = wake_stats.WakeStats(now=0.0)
    for t in range(10, 3601, 10):
        st.tick(float(t), should_hear=True, listening=t > 360)   # the first 360 s the listener was not up
    st.wake()
    st.near(0.55)
    st.near(0.41)
    st.ready(409)
    line = st.report(3601.0)
    assert line is not None
    assert "up 90%" in line and "wakes 1" in line and "near misses 2 (best 0.55)" in line and "word to ready 409 ms" in line


def test_time_the_robot_is_in_a_conversation_does_not_count_against_uptime():
    st = wake_stats.WakeStats(now=0.0)
    for t in range(10, 3601, 10):
        st.tick(float(t), should_hear=t <= 1800, listening=t <= 1800)
    assert "up 100%" in st.report(3601.0)


def test_no_line_before_the_hour_is_over_and_the_next_hour_starts_clean():
    st = wake_stats.WakeStats(now=0.0)
    st.tick(10.0, True, True)
    assert st.report(100.0) is None
    st.wake()
    assert "wakes 1" in st.report(3600.0)
    st.tick(3610.0, True, True)
    assert "wakes 0" in st.report(7200.0)


def test_a_clock_jump_cannot_inflate_a_window():
    st = wake_stats.WakeStats(now=0.0)
    st.tick(5000.0, True, True)          # one tick that claims 5000 s passed: only a bounded slice counts
    assert st.waiting_s <= 60


def test_the_service_says_why_a_listener_died_and_comes_back_in_seconds(monkeypatch, tmp_path):
    import agent_service
    monkeypatch.setattr(agent_service, "KIT", str(tmp_path))
    (tmp_path / "wake.log").write_text("12:00:00 near miss 0.40\nImportError: cannot import name 'onnx_wake'\n")
    assert "onnx_wake" in agent_service.listener_death_reason()

    class Dead:
        def poll(self):
            return 1

    logged = []
    monkeypatch.setattr(agent_service, "log", logged.append)
    comp = object.__new__(agent_service.Companion)
    comp.listener, comp.listener_retry_at, comp.listener_began, comp.listener_fails = Dead(), 0.0, agent_service.time.monotonic(), 0
    comp.start_listener()
    assert "onnx_wake" in logged[-1] and "retrying in 3 s" in logged[-1]
    assert comp.listener_retry_at - agent_service.time.time() < 4
