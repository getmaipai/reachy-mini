"""Canned clips for the moments the brain is down. The rules are shared by every bot: maipai_bot_host.speech.offline_rules.

This file keeps the names the agent and its tests read, and the clip pack that sits beside it (agent/clips).
"""
import os

from maipai_bot_host.speech import offline_rules as _rules
from maipai_bot_host.speech.offline_rules import (  # noqa: F401  (the agent and its tests read these here)
    BACK,
    LOOKS,
    LOST,
    NO_REPLY,
    RETRY,
    VARIANT,
    ClipRules,
    pick_line,
    variants,
)

HERE = os.path.dirname(os.path.abspath(__file__))


def load_pack(directory=None):
    """The clip ids in the manifest, mapped to their wav paths."""
    return _rules.load_pack(directory or os.path.join(HERE, "clips"))
