"""Slice 2: stock parity checks over fake playback event lists."""

from maipai_body.bodies.reachy_mini.duck_controller import DuckController
from maipai_body.bodies.reachy_mini.parity_checks import (
    check_duck_timing,
    check_face_continuity,
    check_gesture_cancellation,
    check_settings_persistence,
)


def _duck_events(onsets, ends):
    events = []
    for onset in onsets:
        events.append({"t": onset, "type": "speech_onset"})
    for end in ends:
        events.append({"t": end, "type": "speech_end"})
    return sorted(events, key=lambda e: e["t"])


def test_duck_happens_within_limit_after_onset():
    controller = DuckController()
    events = [{"t": 0.0, "type": "speech_onset"}, {"t": 0.05, "type": "gain", "value": 0.25}]
    assert check_duck_timing(events, controller, duck_limit=0.2, restore_limit=0.4) == "pass"


def test_duck_late_reports_reason():
    controller = DuckController()
    events = [{"t": 0.0, "type": "speech_onset"}, {"t": 0.9, "type": "gain", "value": 0.25}]
    reason = check_duck_timing(events, controller, duck_limit=0.2, restore_limit=0.4)
    assert reason.startswith("duck took ") and "limit 0.2" in reason


def test_duck_missing_entirely_reports_reason():
    controller = DuckController()
    events = [
        {"t": 0.0, "type": "speech_onset"},
        {"t": 0.05, "type": "gain", "value": 0.25},
        {"t": 0.5, "type": "speech_end"},
        {"t": 0.7, "type": "gain", "value": 1.0},
        {"t": 3.0, "type": "speech_onset"},
        {"t": 3.4, "type": "speech_end"},
        {"t": 3.6, "type": "gain", "value": 1.0},
    ]
    reason = check_duck_timing(events, controller, duck_limit=0.2, restore_limit=0.4)
    assert "duck never reached gain" in reason


def test_restore_slow_reports_reason():
    controller = DuckController()
    events = [
        {"t": 0.0, "type": "speech_onset"},
        {"t": 0.05, "type": "gain", "value": 0.25},
        {"t": 0.5, "type": "speech_end"},
        {"t": 1.6, "type": "gain", "value": 1.0},
    ]
    reason = check_duck_timing(events, controller, duck_limit=0.2, restore_limit=0.4)
    assert reason.startswith("restore took ") and "after speech end" in reason


def test_restore_fast_passes():
    controller = DuckController()
    events = [
        {"t": 0.0, "type": "speech_onset"},
        {"t": 0.05, "type": "gain", "value": 0.25},
        {"t": 0.5, "type": "speech_end"},
        {"t": 0.7, "type": "gain", "value": 1.0},
    ]
    assert check_duck_timing(events, controller, duck_limit=0.2, restore_limit=0.4) == "pass"


def test_two_onsets_both_checked():
    controller = DuckController()
    events = [
        {"t": 0.0, "type": "speech_onset"},
        {"t": 0.05, "type": "gain", "value": 0.25},
        {"t": 0.5, "type": "speech_end"},
        {"t": 0.7, "type": "gain", "value": 1.0},
        {"t": 3.0, "type": "speech_onset"},
        {"t": 3.05, "type": "gain", "value": 0.25},
        {"t": 3.4, "type": "speech_end"},
        {"t": 3.6, "type": "gain", "value": 1.0},
    ]
    assert check_duck_timing(events, controller, duck_limit=0.2, restore_limit=0.4) == "pass"


def test_face_continuity_survives_short_dropout():
    samples = [
        {"t": 0.0, "track": "a", "gaze": True},
        {"t": 0.1, "track": "a", "gaze": True},
        {"t": 0.2, "track": None, "gaze": False},
        {"t": 0.3, "track": "a", "gaze": True},
        {"t": 0.4, "track": "a", "gaze": True},
    ]
    assert check_face_continuity(samples, max_dropout=0.5) == "pass"


def test_face_continuity_long_dropout_fails():
    samples = [
        {"t": 0.0, "track": "a", "gaze": True},
        {"t": 0.1, "track": "a", "gaze": True},
        {"t": 0.2, "track": None, "gaze": False},
        {"t": 1.4, "track": "a", "gaze": True},
    ]
    reason = check_face_continuity(samples, max_dropout=0.5)
    assert reason.startswith("dropout lasted ") and "over limit" in reason


def test_face_continuity_never_gazes_fails():
    samples = [{"t": 0.0, "track": None, "gaze": False}, {"t": 0.1, "track": None, "gaze": False}]
    reason = check_face_continuity(samples, max_dropout=0.5)
    assert "never held gaze" in reason


def test_face_continuity_empty_fails():
    assert check_face_continuity([], max_dropout=0.5).startswith("no face samples")


def test_gesture_stop_halts_within_limit():
    events = [
        {"t": 0.0, "type": "gesture_start", "name": "wave"},
        {"t": 0.02, "type": "motion", "active": True},
        {"t": 0.5, "type": "stop"},
        {"t": 0.6, "type": "motion", "active": False},
    ]
    assert check_gesture_cancellation(events, stop_limit=0.2) == "pass"


def test_gesture_stop_slow_reports_reason():
    events = [
        {"t": 0.0, "type": "gesture_start", "name": "wave"},
        {"t": 0.02, "type": "motion", "active": True},
        {"t": 0.5, "type": "stop"},
        {"t": 1.3, "type": "motion", "active": False},
    ]
    reason = check_gesture_cancellation(events, stop_limit=0.2)
    assert reason.startswith("stop took ") and "limit 0.2" in reason


def test_gesture_no_stop_event_fails():
    events = [
        {"t": 0.0, "type": "gesture_start", "name": "wave"},
        {"t": 0.02, "type": "motion", "active": True},
    ]
    reason = check_gesture_cancellation(events, stop_limit=0.2)
    assert "no stop command" in reason


def test_gesture_stop_without_motion_fails():
    events = [{"t": 0.0, "type": "gesture_start", "name": "wave"}, {"t": 0.5, "type": "stop"}]
    reason = check_gesture_cancellation(events, stop_limit=0.2)
    assert "never reported motion" in reason


def test_settings_saved_reads_back_after_restart():
    events = [
        {"t": 0.0, "type": "setting_set", "key": "volume", "value": 40},
        {"t": 0.1, "type": "restart"},
        {"t": 0.2, "type": "setting_read", "key": "volume", "value": 40},
    ]
    assert check_settings_persistence(events, "volume") == "pass"


def test_settings_lost_value_reports_reason():
    events = [
        {"t": 0.0, "type": "setting_set", "key": "volume", "value": 40},
        {"t": 0.1, "type": "restart"},
        {"t": 0.2, "type": "setting_read", "key": "volume", "value": 100},
    ]
    reason = check_settings_persistence(events, "volume")
    assert reason.startswith("volume came back as ") and "expected 40" in reason


def test_settings_missing_read_reports_reason():
    events = [
        {"t": 0.0, "type": "setting_set", "key": "volume", "value": 40},
        {"t": 0.1, "type": "restart"},
    ]
    reason = check_settings_persistence(events, "volume")
    assert "no read of volume after restart" in reason


def test_settings_never_saved_fails():
    events = [
        {"t": 0.1, "type": "restart"},
        {"t": 0.2, "type": "setting_read", "key": "volume", "value": 100},
    ]
    reason = check_settings_persistence(events, "volume")
    assert "volume was never saved" in reason
