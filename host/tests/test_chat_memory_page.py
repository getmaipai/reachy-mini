"""The Remember things switch, the privacy note and the Forget everything button on the AI page (docs/design/mini-personality.md)."""

from __future__ import annotations

# ---- the dashboard switch and the Forget everything button ---------------------------------------------------

def test_the_page_script_has_the_switch_the_privacy_note_and_the_button():
    CHAT_MEMORY = "/api/reachy-mini/chat-memory"
    from maipai_bot_host import i18n
    from tests.settings_page_js import shared_js

    js = shared_js("aipaths")
    for words in ("Remember things I say", "Stays on this computer.", "Forget everything", CHAT_MEMORY + "/set", CHAT_MEMORY + "/forget"):
        assert words in js
    for words in ("Remember things I say", "Stays on this computer.", "Forget everything"):
        assert all(i18n.CATALOG[code].get(words) for code in ("en", "es", "fr", "de", "pt", "it")), words
