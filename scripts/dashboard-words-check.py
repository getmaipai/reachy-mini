#!/usr/bin/env python3
# Intent: hold the settings page to its word budget (front pages, detail pages, jargon); the logic is maipai_bot_host.settings_ui.budget.
import sys

import maipai_body  # noqa: F401  (registers this robot's identity and settings table)
from maipai_bot_host import i18n, settings_ui
from maipai_bot_host.settings_ui.budget import check_budget
from maipai_bot_host.settings_ui.table import current

# Two long notices stay as they are: the web search privacy notice is the shared text (commons), and the phone page warns that anyone with the address can change the settings.
KEPT = ("ai/web-search: help", "system/phone: help")
problems = [p for p in check_budget(current(), settings_ui.assemble(current(), "en")[1], i18n.CATALOG["en"]) if not p.startswith(KEPT)]
print("\n".join(problems) if problems else "dashboard-words: ok")
sys.exit(1 if problems else 0)
