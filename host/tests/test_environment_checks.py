"""Slice 6: environment checks over timed event lists."""

from maipai_body.bodies.reachy_mini.environment_checks import (
    check_habituation_recovers_after_quiet_minutes,
    check_object_detection_is_request_only,
    check_one_question_per_ten_minutes,
    check_quiet_hours_suppress_ambient_output,
    check_reflex_cooldown_of_thirty_seconds,
    check_source_gating_for_tv_and_self_playback,
)


def _events(*rows):
    return sorted(rows, key=lambda event: event["t"])


def _bark(t, *, direction="left", cls="dog_bark", **extra):
    return {"t": t, "type": "sound", "cls": cls, "direction": direction, **extra}


def test_reflex_cooldown_boundary_passes():
    events = _events(
        _bark(0), {"t": 0.1, "type": "reflex"},
        _bark(30), {"t": 30.1, "type": "reflex"},
    )
    assert check_reflex_cooldown_of_thirty_seconds(events) == "pass"


def test_reflex_before_cooldown_reports_reason():
    events = _events(
        _bark(0), {"t": 0.1, "type": "reflex"},
        _bark(29), {"t": 29.1, "type": "reflex"},
    )
    assert "cooldown" in check_reflex_cooldown_of_thirty_seconds(events)


def test_reflex_without_prior_sound_reports_reason():
    reason = check_reflex_cooldown_of_thirty_seconds([{"t": 1, "type": "reflex"}])
    assert "no sound evidence" in reason


def test_questions_at_ten_minute_boundary_pass():
    events = [{"t": 0, "type": "question"}, {"t": 600, "type": "question"}]
    assert check_one_question_per_ten_minutes(events) == "pass"


def test_question_inside_ten_minutes_reports_reason():
    events = [{"t": 0, "type": "question"}, {"t": 599, "type": "question"}]
    assert "one per 10 minutes" in check_one_question_per_ten_minutes(events)


def test_no_questions_passes():
    assert check_one_question_per_ten_minutes([]) == "pass"


def test_habituation_reduces_for_same_class_and_direction_then_recovers():
    events = _events(
        _bark(0), {"t": 0.1, "type": "reflex", "strength": 1.0},
        _bark(60), {"t": 60.1, "type": "reflex", "strength": 0.5},
        {"t": 100, "type": "quiet_period_start"},
        {"t": 700, "type": "quiet_period_end"},
        _bark(701), {"t": 701.1, "type": "reflex", "strength": 1.0},
    )
    assert check_habituation_recovers_after_quiet_minutes(events) == "pass"


def test_habituation_requires_matching_sound_key():
    events = _events(
        _bark(0), {"t": 0.1, "type": "reflex", "strength": 1.0},
        _bark(60, direction="right"),
        {"t": 60.1, "type": "reflex", "strength": 0.5},
    )
    assert "same class and direction" in check_habituation_recovers_after_quiet_minutes(events)


def test_habituation_requires_ten_quiet_minutes():
    events = _events(
        _bark(0), {"t": 0.1, "type": "reflex", "strength": 1.0},
        _bark(60), {"t": 60.1, "type": "reflex", "strength": 0.5},
        {"t": 100, "type": "quiet_period_start"},
        {"t": 699, "type": "quiet_period_end"},
        _bark(700), {"t": 700.1, "type": "reflex", "strength": 1.0},
    )
    assert "no quiet period of 10 minutes" in check_habituation_recovers_after_quiet_minutes(events)


def test_tv_and_self_playback_sources_are_suppressed():
    events = _events(
        {"t": 0, "type": "source_state", "source": "tv", "known": True},
        _bark(1, source="tv"), {"t": 1.1, "type": "reflex", "suppressed": True},
        {"t": 2, "type": "source_state", "source": "self_playback", "known": True},
        _bark(3, source="self_playback"),
        {"t": 3.1, "type": "reflex", "suppressed": True},
    )
    assert check_source_gating_for_tv_and_self_playback(events) == "pass"


def test_known_tv_unsuppressed_reflex_reports_reason():
    events = _events(
        {"t": 0, "type": "source_state", "source": "tv", "known": True},
        _bark(1, source="tv"), {"t": 1.1, "type": "reflex", "suppressed": False},
    )
    assert "known tv source" in check_source_gating_for_tv_and_self_playback(events)


def test_quiet_hours_allow_only_suppressed_ambient_actions():
    events = _events(
        {"t": 0, "type": "quiet_hours", "active": True},
        {"t": 1, "type": "turn", "suppressed": True},
        {"t": 2, "type": "startle", "suppressed": True},
        {"t": 3, "type": "question", "suppressed": True},
        {"t": 4, "type": "quiet_hours", "active": False},
        {"t": 5, "type": "turn"},
    )
    assert check_quiet_hours_suppress_ambient_output(events) == "pass"


def test_quiet_hours_unsuppressed_startle_reports_reason():
    events = _events(
        {"t": 0, "type": "quiet_hours", "active": True},
        {"t": 1, "type": "startle"},
    )
    assert "startle" in check_quiet_hours_suppress_ambient_output(events)


def test_object_detection_allows_request_and_narrow_detectors():
    events = _events(
        {"t": 0, "type": "detector_config", "name": "object", "mode": "request_only"},
        {"t": 1, "type": "detection_run", "name": "object", "requested": True},
        {"t": 2, "type": "detection_run", "name": "person"},
        {"t": 3, "type": "detection_run", "name": "raised_hand"},
        {"t": 4, "type": "detection_run", "name": "pet"},
    )
    assert check_object_detection_is_request_only(events) == "pass"


def test_object_detection_without_request_reports_reason():
    events = [
        {"t": 0, "type": "detector_config", "name": "object", "mode": "request_only"},
        {"t": 1, "type": "detection_run", "name": "object", "requested": False},
    ]
    assert "without a request" in check_object_detection_is_request_only(events)


def test_object_detection_requires_config():
    events = [{"t": 1, "type": "detection_run", "name": "object", "requested": True}]
    assert "no detector config" in check_object_detection_is_request_only(events)
