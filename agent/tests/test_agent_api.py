"""The body agent API: source check, routes, name rules, size limit, wake ring, a real server on loopback."""
import json
import threading
import urllib.request

import agent_api


def make(allowed=("192.0.2.20",), look=True, clip=True):
    calls = []
    a = agent_api.Agent(lambda n: calls.append(("look", n)) or look, lambda n: calls.append(("clip", n)) or clip,
                        lambda: {"state": "awake"}, allowed)
    return a, calls


def test_foreign_source_gets_403_naming_the_setting():
    a, _ = make()
    s, body = a.handle("192.0.2.99", "GET", "/health")
    assert s == 403 and "MAIPAI_REACHY_HUB_ADDRESS" in body["error"]


def test_health_has_rss():
    a, _ = make()
    s, body = a.handle("192.0.2.20", "GET", "/health")
    assert s == 200 and body["state"] == "awake" and "rss_mb" in body


def test_look_and_clip_call_through():
    a, calls = make()
    assert a.handle("192.0.2.20", "POST", "/look", b'{"name":"happy"}')[0] == 200
    assert a.handle("192.0.2.20", "POST", "/clip", b'{"name":"brain.lost"}')[0] == 200
    assert calls == [("look", "happy"), ("clip", "brain.lost")]


def test_refused_look_is_409():
    a, _ = make(look=False)
    assert a.handle("192.0.2.20", "POST", "/look", b'{"name":"happy"}')[0] == 409


def test_bad_names_and_bodies():
    a, calls = make()
    for body in (b'{"name":"Has Caps"}', b'{"name":""}', b'{"name":5}', b"not json", b'{"name":"' + b"a" * 41 + b'"}'):
        assert a.handle("192.0.2.20", "POST", "/look", body)[0] == 400
    assert calls == []


def test_oversize_body_413():
    a, _ = make()
    assert a.handle("192.0.2.20", "POST", "/look", b"x" * 1025)[0] == 413


def test_unknown_route_404_and_handler_errors_are_500():
    a, _ = make()
    assert a.handle("192.0.2.20", "GET", "/nope")[0] == 404
    a.set_look = lambda n: 1 / 0
    assert a.handle("192.0.2.20", "POST", "/look", b'{"name":"x"}')[0] == 500


def test_wake_ring_wraps_and_since_works():
    a, _ = make()
    for _ in range(70):
        a.record_wake()
    s, body = a.handle("192.0.2.20", "GET", "/wake-events?since=0")
    assert len(body["events"]) == 64 and body["events"][0]["n"] == 7 and body["next"] == 70
    assert a.handle("192.0.2.20", "GET", "/wake-events?since=68")[1]["events"][0]["n"] == 69
    assert a.handle("192.0.2.20", "GET", "/wake-events?since=x")[0] == 400


def test_real_server_on_loopback():
    a, _ = make(allowed=("127.0.0.1",))
    srv = agent_api.make_server(a, "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{srv.server_address[1]}/health"
        with urllib.request.urlopen(url, timeout=3) as r:
            assert r.status == 200 and json.loads(r.read())["state"] == "awake"
    finally:
        srv.shutdown()
