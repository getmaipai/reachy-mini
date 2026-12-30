# ruff: noqa: E501
"""Pointing Pollen's conversation app at the hosted service or a local front, and reading health of each end."""

from __future__ import annotations

import json
import socket
import sys
import threading

import pytest
from websockets.sync.server import serve

from maipai_body.bodies.reachy_mini import app_endpoint


class _FakeApp:
    """The robot's JSON-RPC 2.0 websocket app: `conversation.status` reads state, `backend.config` writes it."""

    def __init__(self) -> None:
        self.methods: list[str] = []
        self.state = {
            "hf_connection_mode": "deployed",
            "hf_direct_host": None,
            "hf_direct_port": None,
            "has_hf_connection": True,
        }

    def handle(self, conn) -> None:
        while True:
            try:
                raw = conn.recv()
            except Exception:
                return
            frame = json.loads(raw)
            method = frame.get("method")
            self.methods.append(method)
            if method == "conversation.status":
                conn.send(json.dumps({"jsonrpc": "2.0", "method": "app.tick"}))   # a notification with no id: the client must ignore it
                result = dict(self.state)
            elif method == "backend.config":
                params = frame.get("params") or {}
                if params.get("hf_mode") == "local":
                    self.state.update(
                        hf_connection_mode="local",
                        hf_direct_host=params.get("hf_host"),
                        hf_direct_port=int(params.get("hf_port") or app_endpoint.FRONT_PORT),
                        has_hf_connection=True,
                    )
                else:
                    self.state.update(hf_connection_mode="deployed", hf_direct_host=None, hf_direct_port=None, has_hf_connection=True)
                result = {"ok": True, "message": "saved", **self.state}
            else:
                result = {}
            conn.send(json.dumps({"jsonrpc": "2.0", "id": frame.get("id"), "result": result}))


@pytest.fixture
def fake_app():
    app = _FakeApp()
    server = serve(app.handle, "127.0.0.1", 0, compression=None)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield app, server.socket.getsockname()[1]
    server.shutdown()


def test_get_endpoint_reads_hosted(fake_app):
    app, port = fake_app
    assert app_endpoint.get_endpoint("127.0.0.1", port=port) == {
        "endpoint": "hosted",
        "front_host": None,
        "front_port": None,
    }


def test_set_local_then_read_back(fake_app):
    app, port = fake_app
    changed = app_endpoint.set_endpoint("127.0.0.1", "local", front_host="192.0.2.44", port=port)
    assert changed == {"endpoint": "local", "front_host": "192.0.2.44", "front_port": app_endpoint.FRONT_PORT}
    assert app_endpoint.get_endpoint("127.0.0.1", port=port) == changed


def test_set_hosted_clears_the_front(fake_app):
    app, port = fake_app
    app_endpoint.set_endpoint("127.0.0.1", "local", front_host="192.0.2.44", port=port)
    assert app_endpoint.set_endpoint("127.0.0.1", "hosted", port=port)["endpoint"] == "hosted"


def test_local_without_front_host_says_what_to_do(fake_app):
    _, port = fake_app
    with pytest.raises(app_endpoint.AppEndpointError) as err:
        app_endpoint.set_endpoint("127.0.0.1", "local", port=port)
    assert "--front-host" in str(err.value)


def test_bad_endpoint_raises(fake_app):
    _, port = fake_app
    with pytest.raises(app_endpoint.AppEndpointError):
        app_endpoint.set_endpoint("127.0.0.1", "somewhere", port=port)


def test_refused_connection_says_what_to_do():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        closed_port = probe.getsockname()[1]
    with pytest.raises(app_endpoint.AppEndpointError) as err:
        app_endpoint.get_endpoint("127.0.0.1", port=closed_port, timeout=1.0)
    message = str(err.value)
    assert f"127.0.0.1:{closed_port}" in message
    assert "Check the robot is awake" in message


def test_front_health_true_when_listening_and_false_when_closed():
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    open_port = listener.getsockname()[1]
    assert app_endpoint.front_health("127.0.0.1", open_port) is True
    listener.close()
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        closed_port = probe.getsockname()[1]
    assert app_endpoint.front_health("127.0.0.1", closed_port) is False


def test_hosted_health_is_false_on_an_unreachable_url():
    assert app_endpoint.hosted_health("http://127.0.0.1:1/", timeout=1.0) is False


def test_status_reports_both_ends_and_never_switches_by_itself(fake_app, monkeypatch):
    app, port = fake_app
    monkeypatch.setattr(app_endpoint, "hosted_health", lambda *a, **kw: True)
    monkeypatch.setattr(app_endpoint, "front_health", lambda host, p=app_endpoint.FRONT_PORT, **kw: host == "192.0.2.44")
    report = app_endpoint.status("127.0.0.1", port=port)
    assert report["auto_switch"] == 0
    assert report["endpoint"] == "hosted"
    assert report["hosted_ok"] is True
    assert report["local_ok"] is False
    assert set(app.methods) == {"conversation.status"}


def test_plan_hb10_hc11b_status_on_a_local_front_never_calls_the_hosted_service(fake_app, monkeypatch):
    _, port = fake_app
    calls = []
    monkeypatch.setattr(app_endpoint, "hosted_health", lambda *a, **k: calls.append(1) or True)
    app_endpoint.set_endpoint("127.0.0.1", "local", front_host="192.0.2.44", port=port)
    report = app_endpoint.status("127.0.0.1", port=port, health_timeout=0.1)
    assert report["endpoint"] == "local" and report["hosted_ok"] is None
    assert calls == []


def test_plan_hb10_hc11b_detector_reads_the_cache_only(monkeypatch):
    from huggingface_hub.errors import LocalEntryNotFoundError
    from reachy_mini.vision import face_detector

    from maipai_body.vision import detect

    asked = []

    def fetch(*args, **kwargs):
        asked.append(kwargs.get("local_files_only"))
        raise LocalEntryNotFoundError("not cached")

    monkeypatch.setattr(face_detector, "hf_hub_download", fetch)
    with pytest.raises(RuntimeError, match="offline cache"):
        detect.FiveLandmarkDetector()
    assert asked == [True]
    assert face_detector.hf_hub_download is fetch


def test_cli_status_prints_one_json_line(monkeypatch, capsys):
    from maipai_body import cli

    monkeypatch.setattr(
        app_endpoint,
        "status",
        lambda host, **kw: {"endpoint": "local", "hosted_ok": True, "local_ok": False, "auto_switch": 0},
    )
    monkeypatch.setattr(sys, "argv", ["reachy-mini", "app-endpoint", "status", "--robot-host", "192.0.2.10"])
    assert cli.main() == 0
    lines = [line for line in capsys.readouterr().out.splitlines() if line.strip()]
    assert len(lines) == 1
    assert json.loads(lines[0])["endpoint"] == "local"