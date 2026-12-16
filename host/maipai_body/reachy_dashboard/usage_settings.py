"""Dashboard controls for Reachy daemon usage telemetry."""
from __future__ import annotations

import requests


class TelemetryBackend:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def status(self) -> dict:
        response = requests.get(f"{self.base_url}/api/telemetry", timeout=5)
        response.raise_for_status()
        value = response.json()
        return {
            "enabled": bool(value["enabled"]),
            "disabled_by_env": bool(value["disabled_by_env"]),
        }

    def set_enabled(self, enabled: bool) -> dict:
        response = requests.put(
            f"{self.base_url}/api/telemetry", json={"enabled": enabled}, timeout=5
        )
        response.raise_for_status()
        value = response.json()
        return {
            "enabled": bool(value["enabled"]),
            "disabled_by_env": bool(value["disabled_by_env"]),
        }


class FakeTelemetryBackend:
    def __init__(self, enabled: bool = False) -> None:
        self.enabled = enabled

    def status(self) -> dict:
        return {"enabled": self.enabled, "disabled_by_env": False}

    def set_enabled(self, enabled: bool) -> dict:
        self.enabled = enabled
        return self.status()


_BACKEND = None


def set_backend(backend) -> None:
    global _BACKEND
    _BACKEND = backend


def get_route(handler, path: str) -> bool:
    if path != "/api/telemetry":
        return False
    try:
        handler._json(200, _BACKEND.status())
    except Exception as error:
        handler._json(
            503,
            {
                "error": f"Could not read telemetry status: {error}. "
                "Check the Reachy daemon, then reload."
            },
        )
    return True


def post_route(handler, path: str, body: dict) -> bool:
    if path != "/api/telemetry":
        return False
    enabled = body.get("enabled")
    if not isinstance(enabled, bool):
        handler._json(
            400,
            {
                "error": "Telemetry choice must be true or false. "
                "Choose a switch position and try again."
            },
        )
        return True
    try:
        handler._json(200, _BACKEND.set_enabled(enabled))
    except Exception as error:
        handler._json(
            503,
            {
                "error": f"Could not change telemetry: {error}. "
                "Check the Reachy daemon and try again."
            },
        )
    return True
