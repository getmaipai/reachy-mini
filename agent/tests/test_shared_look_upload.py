"""HUM-84: the picture of where the person looked goes to Home over the pinned Home certificate, not the system store."""
import threading

import home_body


def test_the_shared_look_picture_trusts_the_home_certificate(monkeypatch):
    seen = {}
    stopping = threading.Event()

    class Camera:
        def get_frame_jpeg(self):
            return b"\xff\xd8jpeg"

    def fake_urlopen(request, timeout=None, context=None):
        seen["context"] = context
        seen["origin"] = request.get_header("Origin")
        stopping.set()                          # ends the retries; this test is about the first send
        raise OSError("stop here")

    sentinel = object()
    monkeypatch.setattr(home_body.home_pair, "ssl_context", lambda: sentinel)
    monkeypatch.setattr(home_body.urllib.request, "urlopen", fake_urlopen)
    home_body.send_shared_look(Camera(), "https://192.0.2.5:3000", "c=1", stopping, -30.0, 0)
    assert seen["context"] is sentinel
    assert seen["origin"] == "https://192.0.2.5:3000"       # the scene upload sends it; without it Home answered HTTP errors (2026-12-22)
