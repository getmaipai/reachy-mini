from maipai_body.bodies.reachy_mini.duck_controller import DuckController


def test_onset_ducks_to_quarter_gain():
    controller = DuckController()
    action = controller.on_voice_onset(0.0)
    assert action.kind == "duck"
    assert action.gain == 0.25
    assert controller.gain_at(0.0) == 0.25


def test_confirmation_flushes_and_repeat_stop_works():
    controller = DuckController()
    controller.on_voice_onset(1.0)
    action = controller.on_confirm(1.4)
    assert (action.kind, action.gain, action.outcome) == ("flush", 0.0, "stopped")
    repeat = controller.on_confirm(1.5)
    assert (repeat.kind, repeat.outcome) == ("flush", "stopped")


def test_confirmation_at_deadline_flushes():
    controller = DuckController()
    controller.on_voice_onset(0.0)
    action = controller.on_confirm(0.6)
    assert (action.kind, action.outcome) == ("flush", "stopped")


def test_no_confirmation_resumes_at_deadline():
    controller = DuckController()
    controller.on_voice_onset(0.0)
    assert controller.tick(0.599).kind == "none"
    action = controller.tick(0.6)
    assert (action.kind, action.gain, action.outcome) == ("resume", 1.0, "resumed_noise")


def test_short_cough_resumes_as_noise():
    controller = DuckController()
    controller.on_voice_onset(0.0)
    action = controller.on_voice_end(0.1)
    assert (action.kind, action.outcome) == ("resume", "resumed_noise")


def test_reaction_and_echo_reasons_are_preserved():
    controller = DuckController()
    controller.on_voice_onset(0.0)
    assert controller.on_voice_end(0.2, reason="reaction").outcome == "resumed_reaction"
    controller.on_voice_onset(1.0)
    assert controller.on_voice_end(1.2, reason="echo").outcome == "resumed_echo"


def test_tv_confirmation_can_refuse_flush():
    controller = DuckController()
    controller.on_voice_onset(0.0)
    action = controller.on_confirm(0.2, allow_flush=False)
    assert (action.kind, action.outcome) == ("resume", "resumed_echo")


def test_two_unconfirmed_ducks_exhaust_budget_then_recovers():
    controller = DuckController()
    for onset in (0.0, 2.0):
        assert controller.on_voice_onset(onset).kind == "duck"
        controller.on_voice_end(onset + 0.7)
    assert controller.on_voice_onset(3.0).kind == "none"
    assert controller.on_confirm(3.1).kind == "flush"
    assert controller.on_voice_onset(33.0).kind == "duck"


def test_gain_restores_linearly_over_two_tenths_second():
    controller = DuckController()
    controller.on_voice_onset(0.0)
    controller.on_voice_end(0.6)
    assert controller.gain_at(0.6) == 0.25
    assert abs(controller.gain_at(0.7) - 0.625) < 1e-12
    assert controller.gain_at(0.8) == 1.0
