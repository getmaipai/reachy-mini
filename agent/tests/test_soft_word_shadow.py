"""Shadow mode for the soft word: the name head scores and logs, and never wakes the robot."""
import home_report
import wake_stats


def test_mode_is_off_without_the_model_and_shadow_by_default_with_it(tmp_path):
    models = tmp_path / "models"
    models.mkdir()
    assert home_report.soft_word_mode("shadow", -1, str(models)) == "off"        # no model: costs nothing, whatever is asked
    (models / "reachy_name.onnx").write_bytes(b"x")
    assert home_report.soft_word_mode("", -1, str(models)) == "shadow"            # a bare install watches first
    assert home_report.soft_word_mode("on", -1, str(models)) == "on"
    assert home_report.soft_word_mode("OFF", -1, str(models)) == "off"
    assert home_report.soft_word_mode("", 0, str(models)) == "off"                # the older setting still turns it off
    assert home_report.soft_word_mode("", 1, str(models)) == "on"
    assert home_report.soft_word_mode("typo", -1, str(models)) == "shadow"        # an unknown word never wakes anyone


def test_a_hit_is_written_once_after_its_window_with_whether_the_wake_word_followed():
    sh = wake_stats.Shadow(window_s=5.0)
    sh.hit(100.0, 0.83)
    sh.hit(200.0, 0.71)
    sh.real_wake(102.0)                        # the wake word followed the first one
    assert sh.due(103.0) == []                 # window still open
    first = sh.due(106.0)
    assert len(first) == 1 and "(0.83)" in first[0] and first[0].endswith("within 5 s: yes")
    assert sh.due(106.0) == []                 # reported once
    later = sh.due(210.0)
    assert len(later) == 1 and "(0.71)" in later[0] and later[0].endswith("within 5 s: no")


def test_a_wake_before_the_name_does_not_count_as_following(monkeypatch):
    sh = wake_stats.Shadow(window_s=5.0)
    sh.real_wake(90.0)
    sh.hit(100.0, 0.9)
    assert sh.due(106.0)[0].endswith("no")


def _comp(monkeypatch, mode):
    import agent_service
    logged, ran = [], []
    monkeypatch.setattr(agent_service, "log", logged.append)
    monkeypatch.setattr(agent_service, "SOFT_WORD_MODE", mode)
    comp = object.__new__(agent_service.Companion)
    comp.name_q = agent_service.queue.Queue()
    comp.cooldown, comp.app_running = 0.0, False
    monkeypatch.setattr(comp, "_run", lambda fn, *a: ran.append(a))
    return comp, logged, ran


def test_in_shadow_the_name_never_wakes_the_robot_and_one_line_is_logged(monkeypatch):
    import agent_service
    comp, logged, ran = _comp(monkeypatch, "shadow")
    comp.name_q.put("NAME 0.88")
    comp.take_names(100.0, waiting=True)
    assert ran == []                                           # nothing woke
    comp.shadow().pending = [(t - 10.0, s) for t, s in comp.shadow().pending]   # the window has closed
    comp.shadow_tick(agent_service.time.monotonic())
    lines = [m for m in logged if m.startswith("soft word shadow")]
    assert len(lines) == 1 and "(0.88)" in lines[0] and "would have woken" in lines[0]


def test_in_shadow_a_name_in_a_conversation_is_not_a_would_be_wake(monkeypatch):
    comp, logged, ran = _comp(monkeypatch, "shadow")
    comp.app_running = True
    comp.name_q.put("NAME 0.88")
    comp.take_names(100.0, waiting=True)
    assert comp.shadow().pending == [] and ran == []


def test_in_on_mode_the_name_wakes_as_before_and_nothing_is_shadowed(monkeypatch):
    comp, logged, ran = _comp(monkeypatch, "on")
    comp.name_q.put("NAME 0.90")
    comp.take_names(100.0, waiting=True)
    assert ran == [("NAME 0.90",)] and comp.shadow().pending == []


def test_the_service_runs_the_head_in_shadow_but_declares_the_capability_only_when_on():
    import pathlib
    src = (pathlib.Path(__file__).resolve().parents[1] / "agent_service.py").read_text()
    assert 'SOFT_WORD_RUNS = SOFT_WORD_MODE != "off"' in src and 'SOFT_WORD_ON = SOFT_WORD_MODE == "on"' in src
    assert '(["--name-head"] if SOFT_WORD_RUNS else [])' in src and "soft_word=SOFT_WORD_ON" in src
