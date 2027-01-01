"""Shadow mode for the soft word: the name head scores and logs, and never wakes the robot."""
import home_report


def test_mode_is_off_without_the_model_and_shadow_by_default_with_it(tmp_path):
    models = tmp_path / "models"
    models.mkdir()
    assert home_report.soft_word_mode("shadow", -1, str(models)) == "words"
    (models / "reachy_name.onnx").write_bytes(b"x")
    assert home_report.soft_word_mode("", -1, str(models)) == "shadow"            # a bare install watches first
    assert home_report.soft_word_mode("on", -1, str(models)) == "on"
    assert home_report.soft_word_mode("OFF", -1, str(models)) == "off"
    assert home_report.soft_word_mode("", 0, str(models)) == "off"                # the older setting still turns it off
    assert home_report.soft_word_mode("", 1, str(models)) == "on"
    assert home_report.soft_word_mode("typo", -1, str(models)) == "shadow"        # an unknown word never wakes anyone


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
    assert 'SOFT_WORD_RUNS = SOFT_WORD_MODE in ("shadow", "on")' in src and 'SOFT_WORD_ON = SOFT_WORD_MODE in ("on", "words")' in src
    assert '(["--name-head"] if SOFT_WORD_RUNS else [])' in src and "soft_word=SOFT_WORD_ON" in src
