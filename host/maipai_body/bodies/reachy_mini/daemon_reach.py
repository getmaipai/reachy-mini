"""Reach the robot's daemon by name from the computer that runs the host, with plain reads that take no lock.

The robot runs the body only (decision 0007); this host runs on a nearby computer. ``MAIPAI_REACHY_DAEMON_HOST`` names the
robot (default ``reachy-mini.local``) and ``MAIPAI_REACHY_DAEMON_PORT`` its daemon port (default 8000). Reads use the daemon's
REST API, never ``ReachyMini(...)``, so they do not take the SDK's connection or the robot lock.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass

import requests

DEFAULT_HOST = "reachy-mini.local"
DEFAULT_PORT = 8000


def daemon_host() -> str:
    return os.environ.get("MAIPAI_REACHY_DAEMON_HOST", "").strip() or DEFAULT_HOST


def daemon_port() -> int:
    raw = os.environ.get("MAIPAI_REACHY_DAEMON_PORT", "").strip()
    return int(raw) if raw.isdigit() else DEFAULT_PORT


@dataclass(frozen=True)
class DaemonReading:
    version: str
    state: str
    control_mode: str
    state_read_ms: float


class DaemonUnreachable(Exception):
    """The daemon did not answer; the message says what to check."""


def read_daemon(host: str | None = None, port: int | None = None, timeout: float = 5.0) -> DaemonReading:
    host = host or daemon_host()
    base = f"http://{host}:{port or daemon_port()}"
    try:
        status = requests.get(f"{base}/api/daemon/status", timeout=timeout).json()
        started = time.monotonic()
        full = requests.get(f"{base}/api/state/full", timeout=timeout).json()
        elapsed_ms = (time.monotonic() - started) * 1000.0
    except (requests.RequestException, ValueError) as exc:
        raise DaemonUnreachable(
            f"the robot's daemon at {host} did not answer ({type(exc).__name__}). Check that the robot is on and on this network, "
            "that this computer is in MAIPAI_REACHY_ADMIN_ADDRESSES on the robot, and set MAIPAI_REACHY_DAEMON_HOST if the robot has another name."
        ) from exc
    return DaemonReading(
        version=str(status.get("version", "unknown")),
        state=str(status.get("state", "unknown")),
        control_mode=str(full.get("control_mode", "unknown")),
        state_read_ms=elapsed_ms,
    )
