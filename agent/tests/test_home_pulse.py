"""The pulse the robot sends Home: this robot's readings in the shared RobotPulse shapes, sent by the shared sender."""
import io
import json
import threading
import urllib.error

import pytest
from maipai_bot_host import pulse as shared

import home_pulse

WIRELESS = "Inter-| sta-|   Quality        |\n face | tus | link level noise |\n wlan0: 0000   %s.  %s.  -256        0\n"


def test_power_is_volts_in_tenths_with_the_robots_own_limits():
    assert home_pulse.power({"state": "battery", "volts": 6.42}) == {"source": "battery", "decivolts": 64, "flag": "ok"}
    assert home_pulse.power({"state": "low", "volts": 6.05})["flag"] == "low"
    assert home_pulse.power({"state": "low", "volts": 6.0})["flag"] == "critical"
    assert home_pulse.power({"state": "plugged", "volts": 5.9}) == {"source": "plugged", "decivolts": 59, "flag": "ok"}
    assert home_pulse.power(None) is None


def test_posture_from_the_handling_report():
    assert home_pulse.posture(None) is None
    assert home_pulse.posture(("still", "upright")) == "upright"
    assert home_pulse.posture(("still", "upright"), holding=True) == "held"
    assert home_pulse.posture(("still", "on_side"), holding=True) == "on_side"
    assert home_pulse.posture(("falling", "upright")) == "falling"
    assert home_pulse.posture(("still", "tilted")) == "tilted"


def test_signal_words_from_the_wireless_file_and_none_on_a_cable():
    assert home_pulse.link(WIRELESS % (60, -52)) == {"signal": "strong", "path": "home"}
    assert home_pulse.signal(WIRELESS % (40, -68)) == "medium"
    assert home_pulse.signal(WIRELESS % (20, -80)) == "weak"
    assert home_pulse.link("") is None


def test_health_names_the_checks_that_are_not_ok():
    record = {"state": "failed", "checks": [{"name": "motors", "state": "failed"}, {"name": "memory", "state": "ok"}]}
    assert home_pulse.health(record) == {"state": "fail", "failing": ["motors"]}
    assert home_pulse.health(None) is None


class Watch:
    _seen = ("still", "upright")
    _was_holding = False


def make(body):
    return home_pulse.seams(power_record=lambda: body["power"], health_record=lambda: {"state": "ok", "checks": []}, handling=lambda: body["watch"],
                            asleep=lambda: body["asleep"], talking=lambda: False, wireless=lambda: WIRELESS % (60, -52))


def test_the_shared_pulse_is_full_first_then_only_on_a_change_and_sends_no_place():
    body = {"power": {"state": "battery", "volts": 6.4}, "watch": Watch(), "asleep": False}
    pulse = shared.Pulse(make(body), version="0.61.3")
    first = pulse.next()
    assert first["power"] == {"source": "battery", "decivolts": 64, "flag": "ok"} and first["posture"] == "upright" and first["activity"] == "awake"
    assert first["version"] == "0.61.3" and "place" not in first and "conditions" not in first
    assert pulse.next() is None
    body["watch"] = None                    # the handling watch is off: the posture is left out, never guessed
    body["asleep"] = True
    changed = pulse.next()
    assert "posture" not in changed and changed["activity"] == "asleep"


def test_sender_puts_the_record_and_reads_homes_answers():
    sent = []
    session = type("Session", (), {"cookie": "c"})()
    sender = home_pulse.Sender(session, put=sent.append)
    assert sender({"seq": 0, "ts": "2026-12-23T12:00:00Z"}) is True
    assert json.loads(sent[0]) == {"seq": 0, "ts": "2026-12-23T12:00:00Z"}

    def refuse(code):
        def put(_body):
            raise urllib.error.HTTPError("http://192.0.2.1", code, "no", {}, io.BytesIO(b""))
        return put

    assert home_pulse.Sender(session, put=refuse(409))({"seq": 1, "ts": "x"}) is False
    assert home_pulse.Sender(session, put=refuse(401))({"seq": 1, "ts": "x"}) is False and session.cookie is None
    for code in (403, 404):              # a Home from before the pulse: asked again only every ten minutes
        session.cookie = "c"
        with pytest.raises(shared.NoPulseRoute):
            home_pulse.Sender(session, put=refuse(code))({"seq": 1, "ts": "x"})
    assert session.cookie == "c" or session.cookie is None


def test_start_runs_the_shared_sender_and_returns_it_for_a_last_gasp():
    started = []

    class Thread:
        def __init__(self, target, daemon, name):
            started.append(name)

        def start(self):
            pass

    body = {"power": None, "watch": None, "asleep": False}
    sender = home_pulse.start(type("Session", (), {"cookie": "c"})(), make(body), threading.Event(), version="1", thread=Thread)
    assert started == ["home-pulse"] and isinstance(sender, shared.PulseSender)


def test_a_home_that_is_restarting_is_one_plain_line_not_a_traceback():
    said = []

    def put(body):
        raise urllib.error.URLError("connection refused")

    sender = home_pulse.Sender(session=None, put=put, log=said.append)
    assert sender({"a": 1}) is False and sender({"a": 1}) is False
    assert len(said) == 1 and "Traceback" not in said[0] and "tried again" in said[0]
