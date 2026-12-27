"""EXPR-05: a body-agnostic web dashboard.

The server is shared (``maipai_bot_host.dashboard``). This package tells it what is this robot's own: where the page files are, the settings
backend and how ``python -m maipai_body.reachy_dashboard`` builds the Reachy Mini body, through ``seams.set_dashboard_hooks``. Registering reads nothing
heavy; the body, its client and the settings backend are imported when the launcher or the server asks for them.
"""

from __future__ import annotations

import argparse
import os
import shlex
import socket
import subprocess
from pathlib import Path

from maipai_bot_host import seams as _seams
from maipai_bot_host.dashboard.hooks import DashboardBody, DashboardHooks
from maipai_body.reachy_dashboard.wiring import wire_settings_backend

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
LOCAL_ONLY = "Robot settings are local only; open the dashboard on the robot host."


def _ipv4_address(host: str, port: int) -> str:
    """The first IPv4 address of ``host``, or ``host`` itself: a ``.local`` name also resolves to an IPv6 link-local address that never answers, and the SDK gives up before it tries IPv4."""
    try:
        results = socket.getaddrinfo(host, port, family=socket.AF_INET, type=socket.SOCK_STREAM)
    except OSError:
        return host
    if not results:
        return host
    return str(results[0][4][0])


def _body_factory(args: argparse.Namespace) -> DashboardBody:
    """The Reachy Mini profile with the recorded replay (``--fake``) or the daemon client, and its settings backend."""
    from maipai_body.bodies.reachy_mini.profile import REACHY_MINI_PROFILE as profile

    # Dashboard requests are exposed on all interfaces by default; settings handlers
    # still authorize using the peer address in the shared server.
    args.host = "0.0.0.0"

    if args.fake:
        from maipai_body.bodies.reachy_mini.fake import FakeReachyMiniClient

        client = FakeReachyMiniClient(profile)
    else:
        from maipai_body.bodies.reachy_mini.client import ReachyMiniClient

        client = ReachyMiniClient(profile, host=_ipv4_address(args.daemon_host, args.daemon_port), port=args.daemon_port, connection_mode="network", media_backend="no_media")  # the dashboard needs no camera or microphone, and the robot's media port is not open to this computer

    from maipai_body.robot_config import load_config
    config = load_config()
    from maipai_body.reachy_dashboard import usage_settings

    if args.fake:
        from maipai_body.reachy_dashboard.robot_agent import FakeAgentRobot

        kit = FakeAgentRobot()
    else:
        from maipai_body.reachy_dashboard.robot_agent import AgentRobot

        kit = AgentRobot(args.daemon_host)
        from maipai_bot_host import seams

        seams.set_robot_health(kit.health)

    usage_settings.set_backend(
        usage_settings.FakeTelemetryBackend()
        if args.fake
        else usage_settings.TelemetryBackend(f"http://{args.daemon_host}:{args.daemon_port}")
    )
    return DashboardBody(
        client,
        profile,
        settings=_make_settings(args, config.home.language, client),
        extras={"robot_agent": kit, "brain_switch": _brain_switch(args, kit)},
    )


def _mind_source(server):
    from maipai_body.reachy_dashboard.mind_source import mind_source
    return mind_source(server)


def _front_starter():
    """The command that starts Local Mini's front (``MAIPAI_REACHY_FRONT_START``, set by scripts/dashboard-run.sh); None when it is not set."""
    command = os.environ.get("MAIPAI_REACHY_FRONT_START", "").strip()
    if not command:
        return None

    def start() -> bool:
        try:
            done = subprocess.run(shlex.split(command), timeout=150, capture_output=True, text=True, check=False)  # noqa: S603
        except (OSError, subprocess.SubprocessError) as error:
            print(f"brain page: could not start Local Mini ({error}). Check MAIPAI_REACHY_FRONT_START.", flush=True)
            return False
        if done.returncode != 0:
            print(f"brain page: starting Local Mini failed: {(done.stdout + done.stderr).strip()[-300:]}", flush=True)
        return done.returncode == 0

    return start


def _stock() -> dict | None:
    """The identity's stock brain as the brain page shows it, or None when the body declares none (the option is then hidden)."""
    from maipai_bot_host import brain_kinds

    for kind in brain_kinds.kinds():
        if kind["id"] == "stock":
            return {"label": kind["label"], "description": kind["description"], "notice": kind["notice"]}
    return None


def _brain_switch(args: argparse.Namespace, kit):
    """The brain switch for this robot, moving the agent mode on the kit along with the app endpoint."""
    from maipai_body.reachy_dashboard.brain_switch import make_switch

    def mode_changed(mode: str) -> None:
        result = kit.set_mode(mode)
        if not result.get("ok"):
            raise RuntimeError(str(result.get("message") or "The robot reported no reason for the failed mode change."))

    return make_switch(
        args.daemon_host,
        fake=bool(args.fake),
        stock=_stock(),
        starter=_front_starter(),
        mode_changed=mode_changed,
    )


def _kit(handler):
    """The kit link for this robot, or a clear error when the body registered none."""
    kit = handler.server.extras.get("robot_agent")
    if kit is None:
        handler._error(500, "The robot kit link is not registered. Restart the dashboard, then reload the Robot page.")
        return None
    return kit


# The mode as the Home card names it; a mode this kit does not know is shown as it reports itself.
MODE_LABELS = {"stock": "Stock", "agent": "MaiPai Agent", "home": "MaiPai Home"}


# What each mode does with voice, listening, the wake word and the AI, in the words the Voice and AI pages show (one place, so the pages never describe the Local host).
MODE_CARDS = {
    "home": {
        "voice": "Voice and listening are set in MaiPai Home. The robot sends what it hears to your MaiPai Home and plays the answer in the voice you chose there.",
        "wake": 'The robot listens for "Hey Reachy" itself. Turn it on or off and set how sure it must be on the Robot page.',
        "ai": "MaiPai Home does the thinking. Pick the AI and its model in MaiPai Home.",
    },
    "agent": {
        "voice": "Pollen's chat app listens and speaks, started by the MaiPai Agent. Your voice goes to Pollen's cloud service. The volume is on the Robot page.",
        "wake": 'The MaiPai Agent listens for "Hey Reachy" on the robot. Turn it on or off and set how sure it must be on the Robot page.',
        "ai": "Pollen's cloud service does the thinking. To let MaiPai Home answer instead, choose Home on the Robot page.",
    },
    "stock": {
        "voice": "Pollen's own app listens and speaks. Your voice goes to Pollen's cloud service. The volume is on the Robot page.",
        "wake": 'The wake word is Pollen\'s: say "Hey Reachy". The MaiPai Agent adds nothing in Stock mode.',
        "ai": "Pollen's cloud service does the thinking. To use MaiPai Agent or MaiPai Home, choose it on the Robot page.",
    },
}


def _home_data(handler, kit) -> dict:
    """What the Home card shows for this robot: whether it answers, what the kit reports now, the shortcuts and the steps left to do."""
    if not handler._local_admin():
        # Another computer gets no ssh trip: only what the dashboard already knows about its own client.
        return {
            "name": "Reachy Mini",
            "online": bool(handler.server.client.connected),
            "status": [],
            "steps": [],
            "actions": [],
        }

    snapshot = kit.status()
    reachable = bool(snapshot.get("reachable"))
    running = bool(snapshot.get("running"))
    mode = str(snapshot.get("mode") or "")
    settings = snapshot.get("settings") or {}

    data: dict = {
        "name": "Reachy Mini",
        "online": reachable,
        "status": [],
        "steps": [
            # No links: the sidebar is the one way to another page, so each step names the page to open.
            {"label": "Connect your robot (Robot page)", "href": "", "done": reachable},
            {"label": "Start the MaiPai Agent (Robot page)", "href": "", "done": running},
            {"label": "Choose how it answers (Robot page)", "href": "", "done": mode in ("agent", "home")},
        ],
        "actions": [],
    }
    # The brain the robot really runs (the kit's mode), for the AI and Voice rows; never the Local host's own config.
    data["brain"] = {
        "mode": mode if reachable else "",
        "label": MODE_LABELS.get(mode, mode) if reachable else "Robot not reachable",
        "card": MODE_CARDS.get(mode) if reachable else None,
    }
    if reachable:
        lines = [f"Mode: {MODE_LABELS.get(mode, mode)}", "Kit running" if running else "Kit stopped"]
        if "AGENT_VOLUME" in settings:
            lines.append(f"Volume setting {int(settings['AGENT_VOLUME'])}%")
        data["status"] = lines
    else:
        data["help"] = snapshot.get("error") or ""
    return data


def _get_route(handler, path: str) -> bool:
    """``/``, ``/control``, ``/brain`` and ``/robot`` are pages in the shared layout; ``/api/home``, ``/api/brain``, ``/api/robot`` are data."""
    from maipai_body.reachy_dashboard import brain_switch, pages, usage_settings

    if path == "/api/telemetry" and not handler._local_admin():
        handler._error(
            403, "telemetry settings are local only; open the dashboard on the robot host"
        )
        return True
    if usage_settings.get_route(handler, path):
        return True

    if path == "/":
        handler._send(200, pages.body_page(), "text/html; charset=utf-8")  # noqa: SLF001
        return True
    if path == "/control":
        handler._send(200, pages.control_page(), "text/html; charset=utf-8")  # noqa: SLF001
        return True
    if path == "/brain":
        # The Stock or Local Mini page needs MaiPai Local, which is not available yet; the mode is chosen on the Robot page.
        handler._send(200, pages.robot_page(), "text/html; charset=utf-8")  # noqa: SLF001
        return True
    if path == "/robot":
        handler._send(200, pages.robot_page(), "text/html; charset=utf-8")  # noqa: SLF001
        return True
    if path == "/api/home":
        kit = _kit(handler)
        if kit is None:
            return True
        handler._json(200, _home_data(handler, kit))
        return True
    if path.startswith("/api/robot"):
        if not handler._local_admin():
            handler._error(403, LOCAL_ONLY)
            return True
        kit = _kit(handler)
        if kit is None:
            return True
        handler._json(200, kit.status())
        return True
    return brain_switch.get_route(handler, path)


def _post_route(handler, path: str, body: dict) -> bool:
    from maipai_body.reachy_dashboard import brain_switch, usage_settings

    if path == "/api/telemetry" and not handler._local_admin():
        handler._error(
            403, "telemetry settings are local only; open the dashboard on the robot host"
        )
        return True
    if path.startswith("/api/robot"):
        if not handler._local_admin():
            handler._error(403, LOCAL_ONLY)
            return True
        kit = _kit(handler)
        if kit is None:
            return True
        if path == "/api/robot/mode":
            handler._json(200, kit.set_mode((body or {}).get("mode")))
        else:
            handler._json(200, kit.save_settings(body or {}))
        return True
    if path == "/api/brain/switch" and not handler._local_admin():
        handler._error(403, LOCAL_ONLY)
        return True
    if usage_settings.post_route(handler, path, body):
        return True

    return brain_switch.post_route(handler, path, body)


_dashboard_hook_values = dict(
    static_dir=STATIC_DIR,
    settings_prefixes=("/assets/brand/", "/api/reachy-mini/", "/health"),
    body_factory=_body_factory,
    get_route=_get_route,
    post_route=_post_route,
)
# The commons pin in this checkout predates the mind view. Keep imports and
# host tests usable until the coordinator advances the pin to bot-host 0.115.0.
import inspect as _inspect
if "mind_source" in _inspect.signature(DashboardHooks).parameters:
    _dashboard_hook_values["mind_source"] = _mind_source
_seams.set_dashboard_hooks(DashboardHooks(**_dashboard_hook_values))


def _make_settings(args: argparse.Namespace, language: str, client=None):
    """Build and wire the same settings backend used by the host settings server."""
    from maipai_body.settings_page import SettingsBackend
    backend = SettingsBackend(host_address=f"{args.host}:{args.port}", language=language)
    wire_settings_backend(
        backend,
        robot=lambda: {"id": "reachy-mini", "name": "Reachy Mini", "body": "reachy_mini", "connected": bool(getattr(client, "connected", True))},
        connected=lambda: bool(getattr(client, "connected", True)),
        seen=lambda: None,
        lan=args.host not in {"127.0.0.1", "::1", "localhost"},
        port=args.port,
        service=False,
    )
    return backend
