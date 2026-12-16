"""What this robot hands the shared speech package (maipai-bot-host 0.11.0): six seams, filled once from ``maipai_body/__init__.py``.

Also the pin of the shared commons spec this checkout reads (``SPEC_VERSION``) and where that spec directory is found.
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path
from types import ModuleType

from maipai_bot_host import seams

SPEC_VERSION = "v0.1.208"
SPEC_TAG = f"spec-{SPEC_VERSION}"
SPEC_CHECKOUT = f"commons-tags/spec-{SPEC_TAG}/spec"

_HERE = Path(__file__).resolve().parent


def find_spec_root() -> Path:
    """The shared spec directory: the copy shipped inside the installed package, then the vendored snapshot in a checkout,
    then the pinned commons checkout beside the repository. ``MAIPAI_SPEC_DIR`` is read first by ``spec_pin.spec_root``."""
    configured = os.environ.get("MAIPAI_SPEC_DIR")
    if configured:
        return Path(configured)
    for candidate in (_HERE / "_spec", _HERE.parent / "spec-vendor" / "spec"):
        if (candidate / "vocab").is_dir():
            return candidate
    return _HERE.parents[2] / SPEC_CHECKOUT


def _pin_source(asset_id: str, unavailable_hint: str):
    from maipai_bot_host.link.assets import pinned_asset

    return pinned_asset(asset_id, unavailable_hint=unavailable_hint)


def _command_phrases() -> Iterable[str]:
    from maipai_bot_host.link.commands import COMMAND_PHRASES

    return (phrases[0] for phrases in COMMAND_PHRASES.values())


def _setting_keys() -> ModuleType:
    from maipai_bot_host import settings_keys

    return settings_keys


def _settings_backend():
    from maipai_body.settings_page import SettingsBackend

    return SettingsBackend()


def configure() -> None:
    """Fill the six seams in the light registry. Nothing heavy is imported here; the shared code reads each answer on first use."""
    seams.set_pin_source(_pin_source)
    seams.set_spec_resolver(find_spec_root)
    seams.set_command_phrases(_command_phrases)
    seams.set_setting_keys(_setting_keys)
    seams.set_settings_backend_factory(_settings_backend)  # Reachy needs neither the body-limit nor the prepare-body hook
    # Audio captures hold a person's voice and are refused inside this repository (the folder above host/).
    seams.set_repo_root(_HERE.parents[1])
    seams.set_data_dir(_data_dir)  # the data folder of the service, update and handover files and the service log


def _data_dir() -> Path:
    from maipai_body.paths import data_dir

    return data_dir()
