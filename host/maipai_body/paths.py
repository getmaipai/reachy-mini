"""Where the host keeps its files: one data folder, found the same way by every part."""

from __future__ import annotations

import os
from pathlib import Path


def data_dir() -> Path:
    """The host's data folder: ``MAIPAI_BOT_DATA_DIR`` when it is set, else ``~/.local/share/maipai-bot``."""
    default = str(Path.home() / ".local/share/maipai-bot")
    return Path(os.environ.get("MAIPAI_BOT_DATA_DIR") or default)


def default_pairing_path() -> Path:
    """The saved pairing with Home."""
    return data_dir() / "hub-pairing.json"


def models_cache_dir() -> Path:
    """Where downloaded and synced model files are kept."""
    return data_dir() / "models"
