# ruff: noqa: E501
"""The brain page logic and routes: one click points Pollen's conversation app on the robot at Stock or Local Mini.

Nothing switches by itself. A failed or unhealthy Local Mini leaves the app exactly where it was and says so, and there is no automatic
fallback to Stock, ever. ``status`` only reports what the app points at now plus health of each end; ``switch`` makes the change a person asked for.
"""

from __future__ import annotations

import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable

from maipai_body.bodies.reachy_mini.app_endpoint import (
    FRONT_PORT,
    AppEndpointError,
    _call,
    front_health,
    get_endpoint,
    hosted_health,
    set_endpoint,
)

STOCK_ID = "stock"
MINI_ID = "mini"
MINI_LABEL = "Local Mini"
MINI_DESCRIPTION = "A small model that runs on a computer in your home. Nothing leaves your home."
STOCK_HEALTHY_DETAIL = "The hosted service answers."
STOCK_UNHEALTHY_DETAIL = "The hosted service does not answer. Check your internet connection."
MINI_HEALTHY_DETAIL = "The speech front and the model server are running on this computer."
MINI_UNHEALTHY_DETAIL = "Local Mini is not running on this computer. Start it, then press Switch."
ROBOT_ERROR = "The robot did not answer. Check it is awake, then reload this page."


class AppBackend:
    """The real backend: the app on the robot, the local front and the model server on this computer."""

    def __init__(
        self,
        robot_host: str,
        *,
        front_host: str = "127.0.0.1",
        front_port: int = FRONT_PORT,
        model_url: str = "http://127.0.0.1:8092/v1",
        starter: Callable[[], bool] | None = None,
    ) -> None:
        self.robot_host = robot_host
        self.front_host = front_host
        self.front_port = int(front_port)
        self.model_url = model_url.rstrip("/")
        self.starter = starter

    def endpoint(self) -> str:
        """What the app points at now: ``"hosted"`` or ``"local"``."""
        return str(get_endpoint(self.robot_host).get("endpoint") or "")

    def set_endpoint(self, endpoint: str) -> None:
        """Point the app at the hosted service or at the front on this computer."""
        set_endpoint(self.robot_host, endpoint, front_host=self.front_host, front_port=self.front_port)

    def app_connected(self) -> bool:
        """True when the app says its backend is connected."""
        return bool(_call(self.robot_host, "conversation.status", {}).get("backend_connected"))

    def front_ok(self) -> bool:
        """True when the local speech front accepts a connection."""
        return front_health(self.front_host, self.front_port)

    def model_ok(self) -> bool:
        """True when the model server lists its models within two seconds; any error is False."""
        try:
            with urllib.request.urlopen(f"{self.model_url}/models", timeout=2.0) as response:   # noqa: S310 - the caller picks the address
                return response.status < 500
        except urllib.error.HTTPError as exc:
            return exc.code < 500
        except Exception:
            return False

    def hosted_ok(self) -> bool:
        """True when the hosted service answers with a status below 500."""
        return hosted_health()

    def start_front(self) -> bool:
        """Run the configured starter once, then report whether the front answers. False when no starter is set."""
        if self.starter is None:
            return False
        try:
            self.starter()
        except Exception:
            pass
        return self.front_ok()


class FakeAppBackend:
    """An in-memory backend for ``--fake``: starts on hosted with both ends healthy, and ``set_endpoint`` moves it."""

    def __init__(self, starter: Callable[[], bool] | None = None) -> None:
        self.endpoint_value = "hosted"
        self.connected = True
        self.front_up = True
        self.model_up = True
        self.hosted_up = True
        self.starter = starter

    def endpoint(self) -> str:
        return self.endpoint_value

    def set_endpoint(self, endpoint: str) -> None:
        self.endpoint_value = "local" if endpoint == "local" else "hosted"

    def app_connected(self) -> bool:
        return self.connected

    def front_ok(self) -> bool:
        return self.front_up

    def model_ok(self) -> bool:
        return self.model_up

    def hosted_ok(self) -> bool:
        return self.hosted_up

    def start_front(self) -> bool:
        if self.starter is None:
            return False
        try:
            self.starter()
        except Exception:
            pass
        return self.front_ok()


class BrainSwitch:
    """One lock, so two clicks at once run one after the other, and the rules for pointing the app at an end."""

    def __init__(
        self,
        backend,
        *,
        stock: dict | None,
        tier: str = "small",
        connect_timeout_s: float = 60.0,
        poll_s: float = 1.0,
        wait=None,
        clock=None,
        mode_changed: Callable[[str], None] | None = None,
    ) -> None:
        self.backend = backend
        self.stock = stock
        self.tier = tier
        self.connect_timeout_s = float(connect_timeout_s)
        self.poll_s = max(0.0, float(poll_s))
        self.wait = wait if wait is not None else time.sleep
        self.clock = clock if clock is not None else time.monotonic
        self.mode_changed = mode_changed
        self._lock = threading.Lock()

    def _labels(self) -> dict[str, str]:
        labels = {MINI_ID: MINI_LABEL}
        if self.stock:
            labels[STOCK_ID] = str(self.stock.get("label") or STOCK_ID)
        return labels

    def _current(self) -> tuple[str | None, str]:
        """What the app points at now, mapped to a brain id, plus an error text that stays empty when the robot answered."""
        try:
            endpoint = self.backend.endpoint()
        except AppEndpointError:
            return None, ROBOT_ERROR
        return (STOCK_ID if endpoint == "hosted" else MINI_ID), ""  # the app says "hosted" or "local"; the page says stock or mini

    def status(self) -> dict:
        current, error = self._current()
        options: list[dict] = []
        if self.stock:
            healthy = self.backend.hosted_ok()
            options.append(
                {
                    "id": STOCK_ID,
                    "label": self.stock["label"],
                    "description": self.stock["description"],
                    "notice": self.stock["notice"],
                    "healthy": healthy,
                    "detail": STOCK_HEALTHY_DETAIL if healthy else STOCK_UNHEALTHY_DETAIL,
                    "selected": current == STOCK_ID,
                }
            )
        mini_healthy = self.backend.front_ok() and self.backend.model_ok()
        options.append(
            {
                "id": MINI_ID,
                "label": MINI_LABEL,
                "description": MINI_DESCRIPTION,
                "notice": "",
                "healthy": mini_healthy,
                "detail": MINI_HEALTHY_DETAIL if mini_healthy else MINI_UNHEALTHY_DETAIL,
                "selected": current == MINI_ID,
            }
        )
        return {"current": current, "app_connected": self._connected(), "error": error, "options": options}

    def _connected(self) -> bool:
        try:
            return bool(self.backend.app_connected())
        except AppEndpointError:
            return False

    def switch(self, brain: str) -> dict:
        name = str(brain or "").strip().lower()
        with self._lock:
            labels = self._labels()
            known = list(labels)
            if name not in known:
                return {
                    "ok": False,
                    "current": self._current()[0],
                    "seconds": 0.0,
                    "message": f"'{name}' is not a brain here. This robot offers {' and '.join(repr(key) for key in known)}. Press Switch on one of them.",
                    "auto_switch": 0,
                }
            if name == MINI_ID and not (self.backend.front_ok() and self.backend.model_ok()):
                self.backend.start_front()
                if not (self.backend.front_ok() and self.backend.model_ok()):
                    current = self._current()[0]
                    return {
                        "ok": False,
                        "current": current,
                        "seconds": 0.0,
                        "message": (
                            f"Local Mini is not running on this computer, so the robot stays on {labels[current]}."
                            " Start it, then press Switch again."
                            if current in labels
                            else "Local Mini is not running on this computer, so nothing changed. Start it, then press Switch again."
                        ),
                        "auto_switch": 0,
                    }
            target = MINI_ID if name == MINI_ID else STOCK_ID
            already_current = self._current()[0] == target
            if not already_current:
                self.backend.set_endpoint("local" if target == MINI_ID else "hosted")
            if self.mode_changed is not None:
                try:
                    self.mode_changed("agent" if target == MINI_ID else "stock")
                except Exception as exc:
                    return {"ok": False, "current": target, "seconds": 0.0,
                            "message": f"The brain changed, but the robot could not change agent mode ({type(exc).__name__}). Run ~/maipai-agent/brain-mode.sh {'agent' if target == MINI_ID else 'stock'} on the robot, then reload this page.",
                            "auto_switch": 0}
            started = self.clock()
            connected = self._connected()
            deadline = started + self.connect_timeout_s
            while not connected and self.clock() < deadline:
                self.wait(self.poll_s)
                connected = self._connected()
            elapsed = 0.0 if already_current and connected else round(self.clock() - started, 3)
            other = [key for key in known if key != target]
            if connected:
                message = f"The robot now uses {labels[target]}."
            elif already_current:
                message = f"The app is still not connected to {labels[target]}. Wait for it, or press Switch on another brain."
            else:
                message = (
                    f"The app did not connect to {labels[target]} within {int(self.connect_timeout_s)} seconds."
                    f" The robot stays on {labels[target]};"
                    f" press Switch to {labels[other[0]]} to go back yourself."
                    if other
                    else f"The app did not connect to Local Mini within {int(self.connect_timeout_s)} seconds. Press Switch again."
                )
            return {"ok": bool(connected), "current": target if connected else self._current()[0], "seconds": elapsed, "message": message, "auto_switch": 0}


def make_switch(robot_host: str, *, fake: bool, stock: dict | None, starter=None, mode_changed=None) -> BrainSwitch:
    """A switch for this robot: the in-memory backend under ``--fake``, the real one otherwise."""
    backend = FakeAppBackend(starter) if fake else AppBackend(robot_host, starter=starter)
    return BrainSwitch(backend, stock=stock, mode_changed=mode_changed)


def get_route(handler, path: str) -> bool:
    """``/api/brain`` answers with the status JSON; any other path goes on to the shared server."""
    if path != "/api/brain":
        return False
    switch = handler.server.extras.get("brain_switch")
    if switch is None:
        handler._error(500, "The brain switch is not registered. Restart the dashboard, then reload this page.")
        return True
    handler._json(200, switch.status())
    return True


def post_route(handler, path: str, body: dict) -> bool:
    """``/api/brain/switch`` applies the click; any other path goes on to the shared server."""
    if path != "/api/brain/switch":
        return False
    switch = handler.server.extras.get("brain_switch")
    if switch is None:
        handler._error(500, "The brain switch is not registered. Restart the dashboard, then reload this page.")
        return True
    brain = str((body or {}).get("brain") or "").strip().lower()
    if brain not in (STOCK_ID, MINI_ID):
        handler._error(400, f"'{brain}' is not a brain here. Send 'stock' or 'mini' in the brain field, then press Switch again.")
        return True
    handler._json(200, switch.switch(brain))
    return True


__all__ = ["AppBackend", "BrainSwitch", "FakeAppBackend", "AppEndpointError", "make_switch", "get_route", "post_route"]
