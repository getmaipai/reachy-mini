"""HUM-72 smile gate, Reachy's body seam. The gate and the settings rule are commons (maipai_bot_host.presence.smile_reflex)."""

import os

from maipai_bot_host.presence.smile_reflex import KEYS as _KEYS  # noqa: F401  (the tests read the setting names here)
from maipai_bot_host.presence.smile_reflex import SmileReflex, SmileSettings

MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "expression.onnx")
_settings = SmileSettings()


def wanted(values):
    """Whether the reflex is wanted now, None when this change is about neither setting (the shared rule)."""
    return _settings.apply(values)


def load(cue, path=MODEL_PATH):
    """The reflex, or None while no expression model is on this robot (none is pinned yet)."""
    if not os.path.isfile(path):
        return None
    try:
        import expression_model
        return SmileReflex(expression_model.load(path), cue)
    except (ImportError, OSError, ValueError):
        return None
