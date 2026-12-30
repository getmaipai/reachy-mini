"""An enabled coding companion has a listening endpoint in the running host."""

from __future__ import annotations

import json
import socket
import threading
import urllib.request

from maipai_body import app, robot_config
from maipai_packages.coding_companion.server import AgentAuth, default_token_path
from maipai_packages.coding_companion.state import shared_status


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def test_plan_hp2_enabled_package_starts_the_endpoint(tmp_path, monkeypatch):
    port = _free_port()
    config = robot_config.RobotConfig.model_validate(
        {"packages": {"coding_companion": {"enabled": True, "port": port}}}
    )
    monkeypatch.setattr(robot_config, "load_config", lambda *a, **k: config)
    monkeypatch.setattr(app, "_start_settings_page", lambda *a: None)
    monkeypatch.setattr(app, "_data_dir", lambda: tmp_path)
    monkeypatch.setattr("maipai_body.paths.data_dir", lambda: tmp_path)

    services = app._start_services(threading.Event(), robot=dict, connected=lambda: True, seen=lambda: None)
    try:
        token = AgentAuth(default_token_path(tmp_path)).token
        request = urllib.request.Request(
            f"http://127.0.0.1:{port}/status",
            data=json.dumps({"state": "waiting", "kind": "question"}).encode(),
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=5) as reply:
            assert reply.status == 200
        assert shared_status().current().state == "waiting"
    finally:
        services.stop()
    with socket.socket() as probe:
        assert probe.connect_ex(("127.0.0.1", port)) != 0, "the endpoint kept listening after stop"
