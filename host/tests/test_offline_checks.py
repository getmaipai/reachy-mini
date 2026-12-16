"""Slice 3: offline basics checks over fake event lists from a disconnected Home."""

from maipai_body.bodies.reachy_mini.offline_checks import (
    check_disconnection_shown_once,
    check_no_network_send_after_disconnect,
    check_offline_commands_work,
    check_reflexes_after_disconnect,
    check_stock_never_selected_by_body,
)


def _events(*rows):
    return sorted(rows, key=lambda e: e["t"])


def _offline_run(**kwargs):
    events = _events(
        {"t": 0.0, "type": "speech_onset"},
        {"t": 0.05, "type": "gain", "value": 0.25},
        {"t": 1.0, "type": "home_disconnect"},
        {"t": 1.02, "type": "notice", "kind": "disconnected", "quiet": False},
        {"t": 1.1, "type": "stop"},
        {"t": 1.2, "type": "motion", "active": False},
        {"t": 1.4, "type": "wake"},
        {"t": 1.5, "type": "motors_awake", "awake": True},
        {"t": 1.6, "type": "volume_set", "value": 40},
        {"t": 1.8, "type": "sleep"},
        {"t": 2.0, "type": "motors_asleep", "asleep": True},
        {"t": 2.2, "type": "speech_end"},
        {"t": 2.4, "type": "gain", "value": 1.0},
    )
    return check_reflexes_after_disconnect(events, **kwargs)


def test_reflexes_pass_after_disconnect():
    assert _offline_run(stop_limit=0.2, wake_limit=0.6) == "pass"


def test_stop_late_reports_reason():
    events = _events(
        {"t": 0.0, "type": "speech_onset"},
        {"t": 1.0, "type": "home_disconnect"},
        {"t": 1.1, "type": "stop"},
        {"t": 1.9, "type": "motion", "active": False},
    )
    reason = check_reflexes_after_disconnect(events, stop_limit=0.2, wake_limit=0.6)
    assert reason.startswith("stop took ") and "limit 0.2" in reason


def test_wake_late_reports_reason():
    events = _events(
        {"t": 0.0, "type": "speech_onset"},
        {"t": 1.0, "type": "home_disconnect"},
        {"t": 1.1, "type": "stop"},
        {"t": 1.2, "type": "motion", "active": False},
        {"t": 1.4, "type": "wake"},
        {"t": 3.0, "type": "motors_awake", "awake": True},
    )
    reason = check_reflexes_after_disconnect(events, stop_limit=0.2, wake_limit=0.6)
    assert reason.startswith("wake took ") and "limit 0.6" in reason


def test_missing_disconnect_reports_reason():
    events = [{"t": 0.0, "type": "stop"}, {"t": 0.1, "type": "motion", "active": False}]
    reason = check_reflexes_after_disconnect(events, stop_limit=0.2, wake_limit=0.6)
    assert "no home disconnect" in reason


def test_missing_stop_reports_reason():
    events = [
        {"t": 0.0, "type": "speech_onset"},
        {"t": 1.0, "type": "home_disconnect"},
        {"t": 1.4, "type": "wake"},
        {"t": 1.6, "type": "motors_awake", "awake": True},
    ]
    reason = check_reflexes_after_disconnect(events, stop_limit=0.2, wake_limit=0.6)
    assert "no stop command after disconnect" in reason


def test_volume_and_sleep_commands_still_work():
    events = _events(
        {"t": 1.0, "type": "home_disconnect"},
        {"t": 1.1, "type": "stop"},
        {"t": 1.2, "type": "motion", "active": False},
        {"t": 1.4, "type": "wake"},
        {"t": 1.6, "type": "volume_set", "value": 40},
        {"t": 1.7, "type": "volume_read", "value": 40},
        {"t": 1.8, "type": "sleep"},
        {"t": 2.0, "type": "motors_asleep", "asleep": True},
    )
    assert check_offline_commands_work(events) == "pass"


def test_volume_command_ignored_reports_reason():
    events = _events(
        {"t": 1.0, "type": "home_disconnect"},
        {"t": 1.6, "type": "volume_set", "value": 40},
        {"t": 1.7, "type": "volume_read", "value": 100},
        {"t": 1.8, "type": "sleep"},
        {"t": 2.0, "type": "motors_asleep", "asleep": True},
    )
    reason = check_offline_commands_work(events)
    assert reason.startswith("volume came back as ") and "expected 40" in reason


def test_sleep_without_motor_ack_reports_reason():
    events = _events(
        {"t": 1.0, "type": "home_disconnect"},
        {"t": 1.6, "type": "volume_set", "value": 40},
        {"t": 1.7, "type": "volume_read", "value": 40},
        {"t": 1.8, "type": "sleep"},
    )
    reason = check_offline_commands_work(events)
    assert "sleep never reached the motors" in reason


def test_empty_events_report_reason_for_commands():
    assert check_offline_commands_work([]).startswith("no home disconnect")


def test_no_network_send_after_disconnect_passes():
    events = _events(
        {"t": 0.5, "type": "net_send", "target": "stack.example.com"},
        {"t": 1.0, "type": "home_disconnect"},
        {"t": 1.2, "type": "local_playback", "clip": "wave"},
    )
    assert check_no_network_send_after_disconnect(events) == "pass"


def test_network_send_after_disconnect_reports_reason():
    events = _events(
        {"t": 1.0, "type": "home_disconnect"},
        {"t": 1.3, "type": "net_send", "target": "stack.example.com"},
    )
    reason = check_no_network_send_after_disconnect(events)
    assert reason.startswith("network send at ") and "after disconnect at " in reason


def test_deferred_upload_queue_reports_reason():
    events = _events(
        {"t": 1.0, "type": "home_disconnect"},
        {"t": 1.1, "type": "queue_flush", "items": 3},
    )
    reason = check_no_network_send_after_disconnect(events)
    assert reason.startswith("deferred upload of 3 items") and "after disconnect at 1" in reason


def test_network_send_before_disconnect_is_fine():
    events = _events({"t": 0.2, "type": "net_send", "target": "stack.example.com"})
    reason = check_no_network_send_after_disconnect(events)
    assert "no home disconnect" in reason


def test_disconnection_notice_shown_once():
    events = _events(
        {"t": 1.0, "type": "home_disconnect"},
        {"t": 1.02, "type": "notice", "kind": "disconnected", "quiet": False},
        {"t": 5.0, "type": "home_reconnect"},
    )
    assert check_disconnection_shown_once(events) == "pass"


def test_disconnection_notice_missing_reports_reason():
    events = [{"t": 1.0, "type": "home_disconnect"}]
    reason = check_disconnection_shown_once(events)
    assert "never shown" in reason


def test_disconnection_notice_twice_reports_reason():
    events = _events(
        {"t": 1.0, "type": "home_disconnect"},
        {"t": 1.02, "type": "notice", "kind": "disconnected", "quiet": False},
        {"t": 2.0, "type": "notice", "kind": "disconnected", "quiet": False},
    )
    reason = check_disconnection_shown_once(events)
    assert reason.startswith("shown 2 times") and "expected once" in reason


def test_notice_during_quiet_hours_reports_reason():
    events = _events(
        {"t": 1.0, "type": "home_disconnect"},
        {"t": 1.02, "type": "notice", "kind": "disconnected", "quiet": True},
    )
    reason = check_disconnection_shown_once(events)
    assert "quiet hours" in reason


def test_quiet_state_unknown_keeps_the_notice_held():
    events = _events(
        {"t": 1.0, "type": "home_disconnect"},
        {"t": 1.02, "type": "notice", "kind": "disconnected", "quiet": None},
    )
    reason = check_disconnection_shown_once(events)
    assert "quiet state unknown" in reason


def test_body_never_switches_to_stock():
    events = _events(
        {"t": 1.0, "type": "home_disconnect"},
        {"t": 1.1, "type": "profile_active", "profile": "reachy_mini"},
    )
    assert check_stock_never_selected_by_body(events) == "pass"


def test_body_switches_to_stock_reports_reason():
    events = _events(
        {"t": 1.0, "type": "home_disconnect"},
        {"t": 1.1, "type": "profile_active", "profile": "stock"},
    )
    reason = check_stock_never_selected_by_body(events)
    assert reason.startswith("body selected stock at ") and "no user action" in reason


def test_user_switch_to_stock_is_allowed():
    events = _events(
        {"t": 1.0, "type": "home_disconnect"},
        {"t": 1.1, "type": "user_action", "action": "select_stock"},
        {"t": 1.2, "type": "profile_active", "profile": "stock"},
    )
    assert check_stock_never_selected_by_body(events) == "pass"


def test_stock_check_without_profile_events_fails():
    assert check_stock_never_selected_by_body([{"t": 1.0, "type": "home_disconnect"}]).startswith(
        "no profile activation"
    )