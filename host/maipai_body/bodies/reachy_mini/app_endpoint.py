# ruff: noqa: E501
"""Where Pollen's conversation app on the robot sends its audio: the hosted service or a local front on this computer.

The app speaks JSON-RPC 2.0 over a websocket at ``ws://<robot>:7860/rpc``. ``conversation.status`` reads what it is pointed
at, ``backend.config`` saves a new target. Nothing here switches by itself: only ``set_endpoint`` changes the app, and
``status`` only reports health of each end next to what the app says right now.
"""

from __future__ import annotations

import itertools
import json
import socket
import urllib.error
import urllib.request

from websockets.exceptions import WebSocketException
from websockets.sync.client import connect

FRONT_PORT = 8791  # 8765 is taken on the nearby computer by the host itself
APP_PORT = 7860
HOSTED_HEALTH_URL = "https://pollen-robotics-reachy-mini-realtime-url.hf.space/session"

_ids = itertools.count(1)


class AppEndpointError(RuntimeError):
    """The app did not answer, or the request was not shaped right; the message says what to do."""


def _call(robot_host: str, method: str, params: dict | None = None, *, port: int = APP_PORT, timeout: float = 5.0) -> dict:
    """One JSON-RPC call, waiting for the reply with our own id and ignoring notifications (frames without an id)."""
    url = f"ws://{robot_host}:{port}/rpc"
    request_id = next(_ids)
    try:
        with connect(url, open_timeout=timeout, close_timeout=timeout) as conn:
            conn.send(json.dumps({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params or {}}))
            while True:
                frame = json.loads(conn.recv(timeout=timeout))
                if frame.get("id") != request_id:
                    continue
                if frame.get("error"):
                    raise AppEndpointError(
                        f"The robot's app refused {method}: {frame['error']}. Fix the value it names, then run it again."
                    )
                return frame.get("result") or {}
    except (OSError, ValueError, WebSocketException) as exc:
        raise AppEndpointError(
            f"Pollen's app did not answer on {robot_host}:{port} ({type(exc).__name__}). Check the robot is awake, then run it again."
        ) from exc


def _shape(state: dict) -> dict:
    mode = str(state.get("hf_connection_mode") or "").strip().lower()
    if mode != "local":
        return {"endpoint": "hosted", "front_host": None, "front_port": None}
    host = state.get("hf_direct_host")
    port = state.get("hf_direct_port")
    return {
        "endpoint": "local",
        "front_host": str(host) if host else None,
        "front_port": int(port) if isinstance(port, int) else None,
    }


def get_endpoint(robot_host: str, *, port: int = APP_PORT, timeout: float = 5.0) -> dict:
    """What the app points at now: ``{"endpoint": "hosted"|"local", "front_host": str|None, "front_port": int|None}``."""
    return _shape(_call(robot_host, "conversation.status", {}, port=port, timeout=timeout))


def set_endpoint(
    robot_host: str,
    endpoint: str,
    *,
    front_host: str | None = None,
    front_port: int = FRONT_PORT,
    port: int = APP_PORT,
    timeout: float = 10.0,
) -> dict:
    """Point the app at the hosted service or at a local front, then read the change back from the app."""
    name = str(endpoint or "").strip().lower()
    if name == "local":
        host = (front_host or "").strip()
        if not host:
            raise AppEndpointError(
                "The local front needs an address. Pass --front-host <the address of the front on this computer>, then run it again."
            )
        params = {"hf_mode": "local", "hf_host": host, "hf_port": int(front_port)}
    elif name == "hosted":
        params = {"hf_mode": "deployed"}
    else:
        raise AppEndpointError(
            f"'{endpoint}' is not an endpoint. Use 'hosted' for the hosted service or 'local' for a front on this computer, then run it again."
        )
    _call(robot_host, "backend.config", params, port=port, timeout=timeout)
    return _shape(_call(robot_host, "conversation.status", {}, port=port, timeout=timeout))


def front_health(host: str, port: int = FRONT_PORT, *, timeout: float = 2.0) -> bool:
    """True when a TCP connection to the local front opens."""
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except OSError:
        return False


def hosted_health(url: str = HOSTED_HEALTH_URL, *, timeout: float = 3.0) -> bool:
    """True when the hosted service answers with a status below 500; any network error is False."""
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:   # noqa: S310 - the caller picks the address
            return response.status < 500
    except urllib.error.HTTPError as exc:
        return exc.code < 500
    except Exception:
        return False


def status(
    robot_host: str,
    *,
    front_host: str | None = None,
    port: int = APP_PORT,
    timeout: float = 5.0,
    health_timeout: float = 3.0,
) -> dict:
    """What the app points at plus health of both ends. The app keeps whatever it already had."""
    current = get_endpoint(robot_host, port=port, timeout=timeout)
    probed_host = (front_host or "").strip() or current["front_host"]
    return {
        "endpoint": current["endpoint"],
        # None means "not checked": an app pointed at a local front must not reach out to the hosted service.
        "hosted_ok": None if current["endpoint"] == "local" else hosted_health(timeout=health_timeout),
        "local_ok": front_health(probed_host, current["front_port"] or FRONT_PORT, timeout=health_timeout)
        if probed_host
        else False,
        "auto_switch": 0,
    }