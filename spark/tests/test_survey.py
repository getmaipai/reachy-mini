"""The room survey: what a sweep sends, when it stops, and when one is due."""
import survey


class Head:
    def __init__(self, lift_after=None):
        self.moves, self.lift_after = [], lift_after

    def move(self, yaw, pitch):
        self.moves.append((yaw, pitch))
        return yaw, pitch

    def held(self):
        return self.lift_after is not None and len(self.moves) >= self.lift_after


def run(head=None, statuses=(200,), grab=lambda: b"\xff\xd8jpeg", finish=None, yaws=(-45.0, 0.0, 45.0)):
    head = head or Head()
    posted, finished = [], []
    codes = list(statuses)

    def post_frame(jpeg, yaw, pitch):
        posted.append((yaw, pitch))
        return codes.pop(0) if len(codes) > 1 else codes[0]

    def done():
        finished.append(True)
        return finish if finish is not None else {"verdict": "new", "place_name": "A new room"}

    result = survey.run_survey(head.move, grab, post_frame, done, head.held, list(yaws), sleep=lambda s: None)
    return result, head, posted, finished


def test_sweep_yaws_are_symmetric_and_stay_inside_the_limit():
    yaws = survey.sweep_yaws(150.0, 45.0)
    assert yaws == [-135.0, -90.0, -45.0, 0.0, 45.0, 90.0, 135.0]


def test_a_full_sweep_posts_every_angle_then_finishes():
    result, head, posted, finished = run()
    assert [yaw for yaw, _ in posted] == [-45.0, 0.0, 45.0]
    assert finished == [True]
    assert result == {"stopped": None, "sent": 3, "verdict": "new", "name": "A new room"}


def test_a_held_robot_never_moves_and_never_finishes():
    result, head, posted, finished = run(Head(lift_after=0))
    assert head.moves == [] and posted == [] and finished == []
    assert result["stopped"] == "lifted"


def test_a_lift_during_the_sweep_drops_that_picture_and_stops():
    result, head, posted, finished = run(Head(lift_after=2))
    assert len(head.moves) == 2 and len(posted) == 1 and finished == []
    assert result["stopped"] == "lifted"


def test_home_saying_vision_is_off_stops_at_once():
    result, head, posted, finished = run(statuses=(403,))
    assert len(posted) == 1 and finished == [] and result["stopped"] == "off"


def test_an_old_home_without_surveys_stops_at_once():
    result, _, posted, finished = run(statuses=(404,))
    assert len(posted) == 1 and finished == [] and result["stopped"] == "unsupported"


def test_three_failures_in_a_row_stop_the_sweep():
    result, _, posted, finished = run(statuses=(503,), yaws=(-90.0, -45.0, 0.0, 45.0, 90.0))
    assert len(posted) == 3 and finished == [] and result["stopped"] == "home"


def test_no_picture_from_the_camera_finishes_nothing():
    result, _, posted, finished = run(grab=lambda: None)
    assert posted == [] and finished == [] and result["stopped"] == "no_pictures"


def test_the_log_line_names_the_place():
    assert "Office" in survey.describe({"stopped": None, "sent": 7, "verdict": "known", "name": "Office"})
    assert "lifted" in survey.describe({"stopped": "lifted", "sent": 2})


def trigger():
    return survey.Trigger(settle_s=10.0, quiet_s=20.0, idle_every_s=100.0, retry_s=30.0)


def carried(t):
    t.note_held(0.0, True)
    t.note_held(5.0, False)


def test_due_only_after_a_carry_settled_and_quiet():
    t = trigger()
    assert t.due(50.0, quiet_for=60.0) is None            # never carried
    carried(t)
    assert t.due(9.0, quiet_for=60.0) is None             # not settled
    assert t.due(30.0, quiet_for=5.0) is None             # someone is talking
    assert t.due(30.0, quiet_for=25.0) == "set_down"
    t.note_held(31.0, True)
    assert t.due(60.0, quiet_for=60.0) is None            # in a hand again


def test_a_finished_survey_is_not_repeated_and_a_lifted_one_is():
    t = trigger()
    carried(t)
    t.done(20.0, {"stopped": "lifted"})
    assert t.due(40.0, quiet_for=60.0) == "set_down"
    t.done(41.0, {"stopped": None})
    assert t.due(80.0, quiet_for=60.0) is None


def test_home_trouble_is_retried_twice_then_dropped():
    t = trigger()
    carried(t)
    t.done(20.0, {"stopped": "home"})
    assert t.due(30.0, quiet_for=60.0) is None
    assert t.due(55.0, quiet_for=60.0) == "set_down"
    t.done(56.0, {"stopped": "home"})
    t.done(100.0, {"stopped": "home"})
    assert t.due(200.0, quiet_for=60.0) is None


def test_an_old_home_is_not_asked_again():
    t = trigger()
    carried(t)
    t.done(20.0, {"stopped": "unsupported"})
    carried(t)
    assert t.due(100.0, quiet_for=60.0) is None
    assert t.idle_due(100.0) is False


def test_idle_survey_is_due_only_after_the_gap():
    t = trigger()
    assert t.idle_due(0.0) is True
    t.done(0.0, {"stopped": None})
    assert t.idle_due(99.0) is False
    assert t.idle_due(100.0) is True


def test_ticking_while_at_rest_does_not_restart_the_settle_timer():
    t = trigger()
    carried(t)
    for now in range(6, 40):
        t.note_held(float(now), False)
    assert t.due(40.0, quiet_for=60.0) == "set_down"


def test_a_robot_never_carried_is_not_due():
    t = trigger()
    t.note_held(0.0, False)
    assert t.due(500.0, quiet_for=600.0) is None


def test_off_is_not_asked_again_until_the_next_carry():
    t = trigger()
    carried(t)
    t.done(20.0, {"stopped": "off"})
    assert t.due(500.0, quiet_for=600.0) is None
    t.note_held(501.0, True)
    t.note_held(502.0, False)
    assert t.due(600.0, quiet_for=600.0) == "set_down"


def test_no_pictures_is_retried_and_then_dropped():
    t = trigger()
    carried(t)
    for now in (20.0, 60.0, 100.0):
        t.done(now, {"stopped": "no_pictures"})
    assert t.due(500.0, quiet_for=600.0) is None


def test_the_idle_gap_is_hours():
    t = survey.Trigger()
    t.done(0.0, {"stopped": None})
    assert t.idle_due(3600.0) is False


def test_one_failed_move_is_tried_again_and_the_sweep_goes_on():
    """Seen on the robot: the daemon failed a goto with "time value is out of range [0,1]" and the whole look-around died."""
    calls = []

    def move(yaw, pitch):
        calls.append(yaw)
        if len(calls) == 1:
            raise ValueError("time value is out of range [0,1]")

    result = survey.run_survey(move, lambda: b"jpeg", lambda j, y, p: 200, lambda: {"verdict": "new"}, lambda: False,
                               [-45.0, 0.0], sleep=lambda s: None)
    assert result["sent"] == 2 and calls == [-45.0, -45.0, 0.0]


def test_moves_that_keep_failing_stop_the_sweep_and_keep_the_count():
    def move(yaw, pitch):
        if yaw > 0:
            raise ValueError("a move is already running")

    result = survey.run_survey(move, lambda: b"jpeg", lambda j, y, p: 200, lambda: {}, lambda: False,
                               [0.0, 45.0, 90.0, 135.0], sleep=lambda s: None)
    assert result == {"stopped": "move", "sent": 1}


def test_a_sweep_stopped_by_moves_is_tried_again():
    trigger = survey.Trigger(settle_s=0.0, quiet_s=0.0, retry_s=30.0)
    trigger.note_held(0.0, True)
    trigger.note_held(1.0, False)
    trigger.done(2.0, {"stopped": "move", "sent": 0})
    assert trigger.due(40.0, 60.0) == "set_down"
