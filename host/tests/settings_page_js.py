"""The settings page script as a test reads it: the shared page modules live in maipai_bot_host.settings_ui, so a test asks for their text here, with the tokens (the API prefix) filled in.

``page_js()`` is the whole assembled script of this robot's page; ``shared_js(name)`` is one shared module (``"aipaths"``, ``"brainwiz"``, ``"language_coach"``); ``page_css()`` is the style."""

from __future__ import annotations

from typing import Any

import maipai_body  # noqa: F401  (registers this robot's identity and settings table)
from maipai_bot_host import settings_ui
from maipai_bot_host.settings_ui import shell
from maipai_bot_host.settings_ui.table import current


def page_js(lang: str = "en") -> str:
    return settings_ui.assemble(current(), lang)[1]


def page_css(lang: str = "en") -> str:
    return settings_ui.assemble(current(), lang)[0]


def shared_module(name: str) -> Any:
    return settings_ui.shared(name)[0]


def shared_js(name: str, lang: str = "en") -> str:
    module = shared_module(name)
    text = module.js() if callable(getattr(module, "js", None)) else str(module.JS)
    return shell.fill(text, shell.tokens(current(), lang))
