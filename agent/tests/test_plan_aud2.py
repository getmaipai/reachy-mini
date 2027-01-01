"""Every picture goes to Home through one sender, home_body.send_picture."""
import pathlib

import home_body

SOURCE = (pathlib.Path(__file__).resolve().parents[1] / "home_body.py").read_text()


def test_plan_aud2_one_place_builds_the_picture_request():
    assert SOURCE.count("{PICTURE_ROUTE}") == 1
    assert SOURCE.count('"/api/devices/me/vision') == 1


def test_plan_aud2_the_sender_posts_a_jpeg_to_the_leased_vision_address(monkeypatch):
    sent = []

    class Ports:
        def __init__(self, base):
            pass

        def base_for(self, role):
            return f"https://{role}.example.com"

    monkeypatch.setattr(home_body.home_ports, "HomePorts", Ports)
    monkeypatch.setattr(home_body.home_pair, "ssl_context", lambda: None)
    monkeypatch.setattr(home_body.urllib.request, "urlopen", lambda request, timeout, context: sent.append((request, timeout)) or "answer")
    assert home_body.send_picture("https://home.example.com", "c=1", "purpose=scene", b"jpg", timeout=30.0) == "answer"
    request, timeout = sent[0]
    assert (request.full_url, request.get_method(), request.data, timeout) == (
        "https://vision.example.com/api/devices/me/vision?purpose=scene", "POST", b"jpg", 30.0)
    assert request.get_header("Origin") == "https://vision.example.com" and request.get_header("Cookie") == "c=1"
