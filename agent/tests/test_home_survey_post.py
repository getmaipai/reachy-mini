"""The look-around sends its pictures through the one shared call, to the leased vision address, signed in, with the standard library."""
import io
import json

import home_survey


class _Reply(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_the_posting_code_is_the_shared_one():
    from maipai_bot_host.presence import room_survey

    assert home_survey.survey_id is room_survey.survey_id
    source = open(home_survey.__file__).read()
    assert "urlopen(request, timeout=HTTP_TIMEOUT_S" not in source and "/survey/" not in source


def test_a_picture_goes_to_the_vision_address_with_the_cookie_the_origin_and_the_angles(monkeypatch):
    sent = []

    def opener(request, timeout):
        sent.append(request)
        return _Reply(json.dumps({"recognized": True} if request.full_url.endswith("pitch=-5.0") else {"verdict": "new"}).encode())

    class Ports:
        def __init__(self, base):
            pass

        def base_for(self, role):
            assert role == "vision"
            return "http://192.0.2.20:62901"

    monkeypatch.setattr(home_survey.home_ports, "HomePorts", Ports)
    monkeypatch.setattr(home_survey, "PlainSession", lambda context=None: __import__(
        "maipai_bot_host.link.plain_session", fromlist=["PlainSession"]).PlainSession(opener=opener))
    seen = {}
    assert home_survey.post_frame("http://192.0.2.20:8787", "sess=abc", "sid1", b"jpeg", 30.0, -5.0, seen) == 200
    frame = sent[0]
    assert frame.full_url == "http://192.0.2.20:62901/api/devices/me/survey/sid1/frame?yaw=30.0&pitch=-5.0"
    assert frame.data == b"jpeg" and frame.get_header("Cookie") == "sess=abc"
    assert frame.get_header("Origin") == "http://192.0.2.20:62901" and seen == {"recognized": True}
    assert home_survey.finish_survey("http://192.0.2.20:8787", "sess=abc", "sid1") == {"verdict": "new"}
    assert sent[1].full_url == "http://192.0.2.20:62901/api/devices/me/survey/sid1/finish" and sent[1].get_method() == "POST"


def test_home_down_is_status_zero_and_one_plain_line(monkeypatch, capsys):
    import urllib.error

    def down(request, timeout):
        raise urllib.error.URLError("down")

    monkeypatch.setattr(home_survey.home_ports, "HomePorts", lambda base: type("P", (), {"base_for": lambda self, role: base})())
    monkeypatch.setattr(home_survey, "PlainSession", lambda context=None: __import__(
        "maipai_bot_host.link.plain_session", fromlist=["PlainSession"]).PlainSession(opener=down))
    assert home_survey.post_frame("http://192.0.2.20:8787", "sess=abc", "s", b"j", 0.0, 0.0) == 0
    assert home_survey.finish_survey("http://192.0.2.20:8787", "sess=abc", "s") is None
    err = capsys.readouterr().err
    assert "check the address in AGENT_HOME_URL" in err and "the room stays unnamed until the next survey" in err
