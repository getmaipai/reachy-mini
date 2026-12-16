# ruff: noqa: E501
"""The core settings page: one small local page, no Home, no household data.

``SettingsBackend`` is the shared ``SettingsBackendBase`` (maipai-bot-host 0.23.0) filled with this robot's config reader, its assets folder and its one
robot fact. Every route lives in the shared base; this robot has no route of its own. Only the host computer, or a phone with the settings token, may call them.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from maipai_bot_host.settings_backend import BackendDeps, SettingsBackendBase


def _load_config() -> Any:
    from maipai_body.robot_config import load_config

    return load_config()


def _load_config_at(path: Path) -> Any:
    from maipai_body.robot_config import load_config

    return load_config(path)


class SettingsBackend(SettingsBackendBase):
    def __init__(
        self,
        *,
        robot: Callable[[], dict[str, Any]] | None = None,
        host_address: str = "",
        language: str = "en",
    ) -> None:
        """``robot()`` describes this host's one robot for the page: ``{"id", "name", "body", "connected"}``."""
        deps = BackendDeps(
            load_config=_load_config,
            load_config_at=_load_config_at,
            assets_dir=Path(__file__).parent / "assets",
            switch_prefix_refusal=True,  # an address under a package switch that no route names is refused 403 to a non-admin, as before
        )
        super().__init__(deps, host_address=host_address, language=language)
        self.robot = robot or (lambda: {"id": "", "name": "", "body": "", "connected": False})

    def state_extras(self) -> dict[str, Any]:
        return {"robot": self.robot()}
