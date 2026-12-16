"""Attach the settings features that are available in both host and dashboard servers."""

from __future__ import annotations

import time
from typing import Any, Callable


def wire_settings_backend(
    backend: Any,
    *,
    robot: Callable[[], dict[str, Any]],
    connected: Callable[[], bool],
    seen: Callable[[], float | None],
    lan: bool,
    port: int,
    auth: Any = None,
    service: bool = True,
) -> Any:
    """Install the same health, phone and optional feature routes on either server."""
    from maipai_body import app

    app._wire_brain_page(backend)
    app._start_wake_word_maker(backend)
    app._start_interpreter(backend)
    app._start_language_coach(backend)

    from maipai_bot_host import service_handover
    from maipai_bot_host.health import build_health
    from maipai_bot_host.service_cmd import Service

    def service_state() -> dict[str, bool]:
        probe = Service(say=lambda _text: None)
        # the dashboard is started by scripts/dashboard-run.sh, not by the MaiPai Local host's service, so it offers no install
        return {"can_install": service and probe.system in ("mac", "linux") and not probe.file().exists()}

    backend.robot = robot  # the Home card of the settings page reads the robot from here
    backend.service_state = service_state
    backend.service_handover = service_handover.start_handover
    backend.phone_link = lambda: {
        "lan": lan,
        "base": f"http://{app._lan_address()}:{port}",
        "token": auth.token if auth else "",
    }
    supervisor = app._RUNTIME.get("supervisor")
    started = app._RUNTIME.get("started") or time.time()

    def health() -> dict[str, Any]:
        card = robot()
        stamp = seen()
        return build_health(
            supervisor,
            connected=[card["id"]] if connected() else [],
            paired={card["id"]: {"last_seen": stamp} if stamp else {}},
            started=started,
            names={card["id"]: card["name"]},
        )

    backend.health = health
    return backend
