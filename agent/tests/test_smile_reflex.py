"""HUM-72: private, bounded smile detection and one brief return cue."""

from smile_reflex import SmileReflex


def test_two_smiling_results_trigger_once():
    cues = []
    now = [10.0]
    reflex = SmileReflex(lambda crop: True, lambda: cues.append("smile"), clock=lambda: now[0])
    assert not reflex.observe(object(), enabled=True)
    now[0] += 0.5
    assert reflex.observe(object(), enabled=True)
    assert cues == ["smile"]


def test_one_smiling_result_does_not_trigger():
    cues = []
    now = [10.0]
    seen = iter([True, False])
    reflex = SmileReflex(lambda crop: next(seen), lambda: cues.append("smile"), clock=lambda: now[0])
    assert not reflex.observe(object(), enabled=True)
    now[0] += 0.5
    assert not reflex.observe(object(), enabled=True)
    assert cues == []


def test_held_robot_gives_no_smile():
    cues = []
    reflex = SmileReflex(lambda crop: True, lambda: cues.append("smile"), clock=lambda: 10)
    reflex.observe(object(), enabled=True, held=True)
    reflex.observe(object(), enabled=True, held=True)
    assert cues == []


def test_second_smile_inside_cooldown_gives_none():
    cues = []
    now = [10.0]
    reflex = SmileReflex(lambda crop: True, lambda: cues.append("smile"), clock=lambda: now[0])
    for at in (10.0, 10.5, 20.0, 20.5):
        now[0] = at
        reflex.observe(object(), enabled=True)
    assert cues == ["smile"]


def test_one_setting_at_a_time_is_enough():
    import smile_reflex as module
    module._settings._known.clear()
    assert module.wanted({"robot.follow_gaze": True}) is None
    assert module.wanted({"robot.perception.attributes": True}) is True     # the camera setting defaults to continual
    assert module.wanted({"robot.vision": "continual"}) is True
    assert module.wanted({"robot.vision": "asked"}) is False
    module._settings._known.clear()


def test_no_model_file_loads_nothing(tmp_path):
    from smile_reflex import load
    assert load(lambda: None, path=str(tmp_path / "expression.onnx")) is None
