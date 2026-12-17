"""The pages of this dashboard, each wrapped by the shared layout (``maipai_bot_host.dashboard_shell.apply``): the sidebar, the search field,
one content column and, on a phone, the bar at the foot. The files in ``static/`` hold only the content; the layout comes from commons."""

from __future__ import annotations

from pathlib import Path

from maipai_bot_host import dashboard_shell, home_page

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


def _wrapped(name: str, active: str) -> bytes:
    return dashboard_shell.apply((STATIC_DIR / name).read_text(encoding="utf-8"), active).encode("utf-8")


def body_page() -> bytes:
    """The robot card (address ``/``): this robot's picture over its data from ``/api/home``, lit as the Home item of the sidebar."""
    picture = (STATIC_DIR / "reachy.svg").read_text(encoding="utf-8")
    return dashboard_shell.apply(home_page.page(picture), "home").encode("utf-8")


def control_page() -> bytes:
    """The live view and the primitive buttons (address ``/control``), lit as the Control item of the sidebar."""
    return _wrapped("dashboard.html", "control")


def brain_page() -> bytes:
    """The Stock or Local Mini switch (address ``/brain``), lit as the AI item of the sidebar."""
    return _wrapped("brain.html", "brain")


def robot_page() -> bytes:
    """The MaiPai Agent settings and modes (address ``/robot``), lit as the Robot item of the sidebar."""
    return _wrapped("robot.html", "robot")
