"""Wake scan (found, not found, time-boxed), no spoken line by default, and lock-on switching to a clear active speaker."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import home_body  # noqa: E402
import home_client  # noqa: E402
import home_hold  # noqa: E402
import motion_gate  # noqa: E402


def stops_of(scan, now=0.0):
    out = []
    while (stop := scan.next_stop(now)) is not None:
        out.append(stop)
    return out


def test_the_wake_scan_covers_the_reachable_arc_once():
    scan = home_body.WakeScan(started=0.0)
    stops = stops_of(scan)
    assert max(abs(s) for s in stops) == home_body.SWEEP_WIDE_DEG
    assert all(abs(b - a) <= home_body.SWEEP_SEGMENT_DEG for a, b in zip([0.0] + stops, stops))
    assert home_body.sweep_seconds([(s, 0.0) for s in stops] + [(0.0, 0.0)], 0.0) > home_body.SWEEP_MAX_S      # slow, so the ten-second box is what ends it


def test_any_face_stops_the_wake_scan_and_the_robot_locks_on_it():
    scan = home_body.WakeScan(started=0.0)
    assert scan.next_stop(0.0) is not None
    scan.add([(0.002, 0.5, home_body.NOSE_Y)], 85.0, -10.0)         # a small, far face still counts
    assert scan.next_stop(1.0) is None
    yaw, pitch = scan.target()
    assert yaw == pytest.approx(85.0 - 0.5 * home_body.HALF_WIDTH_DEG)


def test_nobody_found_returns_to_the_front_and_level():
    scan = home_body.WakeScan(started=0.0)
    stops_of(scan)
    assert scan.target() == (0.0, home_body.HOME_PITCH_DEG)


def test_a_scan_ends_at_ten_seconds_whatever_is_left():
    scan = home_body.WakeScan(started=100.0)
    assert scan.next_stop(100.5) is not None
    assert scan.next_stop(110.1) is None
    assert scan.target() == (0.0, home_body.HOME_PITCH_DEG)


def test_the_voice_scan_is_time_boxed_returns_to_front_and_is_silent(monkeypatch):
    spoken = []
    monkeypatch.setattr(home_body, "say_line", lambda *a, **k: spoken.append(a))
    search = home_body.Search()
    search.begin(0.0, 100.0, None, "readings weak")
    now, done, executed = 100.0, 100.0, []
    while now < 125.0:
        if now >= done or search.expired(now):
            step = search.next(None, now)
            if step is not None:
                executed.append((now, step))
                at = executed[-2][1][0] if len(executed) > 1 else 0.0
                done = now + motion_gate.plan_duration(at, step[0], 0.4) + home_body.SWEEP_DWELL_S
            search.take_finished(now)
        now += 0.1
    assert executed[-1][1] == (0.0, home_body.HOME_PITCH_DEG)                              # the way back to the front, level
    assert executed[-1][0] - 100.0 <= home_body.SWEEP_MAX_S + 0.5      # it started home by the ten-second mark
    assert search.steps == []
    assert spoken == []                                                # no audio request
    assert search.begin(0.0, executed[-1][0] + 5.0, None, "x") is None       # no second scan for 60 s
    assert search.begin(0.0, executed[-1][0] + 60.5, None, "x") is not None


def test_the_cant_see_line_is_off_unless_the_setting_is_on(monkeypatch):
    monkeypatch.delenv("AGENT_SAY_CANT_SEE", raising=False)
    assert home_body.say_cant_see_enabled() is False
    monkeypatch.setenv("AGENT_SAY_CANT_SEE", "0")
    assert home_body.say_cant_see_enabled() is False
    monkeypatch.setenv("AGENT_SAY_CANT_SEE", "1")
    assert home_body.say_cant_see_enabled() is True


def test_a_held_face_yields_only_to_a_clear_other_speaker():
    hold = home_hold.FaceHold()
    hold.see((0.0, 0.0), 100.0)
    assert hold.refuses(60.0, 100.5) is True                          # a voice from elsewhere: stay
    assert hold.refuses(60.0, 100.5, clear=True) is False             # clear and far away: switch
    assert hold.refuses(10.0, 100.5, clear=True) is False


class Sink:
    def write(self, data):
        pass

    def flush(self):
        pass


class FakeProc:
    stdin = Sink()

    def poll(self):
        return None


def sent(body):
    out = []
    while not body.lines.empty():
        out.append(json.loads(body.lines.get_nowait()))
    return [line for line in out if line.get("command") == "turn_to"]


def test_the_turn_says_whether_the_speaker_is_clear():
    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    for i in range(3):
        body.note_direction(100.0 + i * 0.2, 80.0)
    body.turn_early(100.5)
    first = sent(body)
    assert first and not first[0].get("clear")                        # three readings: a turn, not a switch
    other = home_client.BodyFeatures(enabled=True)
    other.proc = FakeProc()
    for i in range(6):
        other.note_direction(100.0 + i * 0.15, 80.0)
    other.turn_early(100.95)
    second = sent(other)
    assert second and second[0].get("clear") is True                  # five or more agreeing: a clear speaker
