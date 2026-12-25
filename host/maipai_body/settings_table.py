"""The settings page table of this robot: what it tells the shared settings engine (``maipai_bot_host.settings_ui``).

The four navigation items (Home, AI, Voice, System) come from ``BotIdentity.nav`` in ``maipai_body/__init__.py``; the brand and the API prefix come from the identity too. This table holds
the front pages (their rows are ``SET.push`` registry rows in the page modules), the server pages that keep their own address, the page modules and the adapters over the engine.
Registered once, in ``maipai_body/__init__.py``, with ``seams.set_settings_table``; built on first use so the page modules are imported late."""

from __future__ import annotations

from functools import lru_cache

from maipai_bot_host import settings_ui

# page id -> its front page. "rows" are SET ids in order, "controls" one short label per row, "groups" the titled (or untitled) groups the rows sit in.
FRONT = {
    "home": {
        "title": "Home",
        "help": "",
        "rows": [],  # no links to other pages: the sidebar is the one way between them
        "controls": [],
    },
    "ai": {
        "title": "AI",
        "help": "Where should your robot do its thinking?",
        "rows": [],  # the kit's mode card only: interpreter, language coach and web search need MaiPai Local, which is not available yet
        "controls": [],
    },
    "voice": {
        "title": "Voice",
        "help": "Voice and listening",
        "rows": ["listening", "speaking", "wakeword"],
        "controls": ["Listening engine", "Speaking engine", "Wake word"],
        "groups": [[None, ["listening", "speaking"]], [None, ["wakeword"]]],
    },
    "network": {
        "title": "Network",
        "help": "",
        "rows": ["netrobots", "netcheck", "netaway"],
        "controls": ["Robots", "Run a check", "Away from home"],
    },
    "system": {
        "title": "System",
        "help": "",
        "rows": ["phone"],
        "controls": ["Phone login"],
    },
}

# A server page that keeps its own address and lights a menu item.
WRAPPED = {"/brain": "ai"}

# Gray under a search result: the page a row lives on.
PATHS = {page: [str(spec["title"])] for page, spec in FRONT.items()}


@lru_cache(maxsize=1)
def build() -> settings_ui.SettingsTable:
    """The table. The modules are imported here, not at package import, so an optional page costs nothing until the settings page is drawn."""
    from maipai_body import settings_ui_adapters, settings_ui_p_ai, settings_ui_p_home, settings_ui_p_system, settings_ui_p_voice

    return settings_ui.SettingsTable(
        front=FRONT,
        routes={},
        wrapped=WRAPPED,
        page_modules=(
            *settings_ui.shared("qr", "system", "dashlang", "web_search", "interpreter", "language_coach", "brainwiz", "aipaths", "network"),
            settings_ui_p_home,
            settings_ui_p_voice,
            settings_ui_p_system,
            settings_ui_p_ai,
        ),
        extra_js=settings_ui_adapters.JS,
        paths=PATHS,
    )
