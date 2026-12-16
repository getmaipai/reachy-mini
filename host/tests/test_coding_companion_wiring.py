"""The coding companion takes its data folder and command constructor from the bot, not from the body package."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from maipai_packages.coding_companion import server


def test_token_path_follows_the_configured_data_folder(tmp_path):
    server.configure(data_dir=lambda: tmp_path)
    try:
        assert server.default_token_path() == tmp_path / "coding-companion-token"
        assert server.default_token_path(tmp_path / "other") == tmp_path / "other" / "coding-companion-token"
    finally:
        server.configure()


def test_token_path_falls_back_to_the_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("MAIPAI_BOT_DATA_DIR", str(tmp_path))
    assert server.default_token_path() == tmp_path / "coding-companion-token"


def test_presenter_sends_commands_built_by_the_bot():
    sent = []
    bus = SimpleNamespace(send=lambda device, command: sent.append((device, command)))
    present = server.make_presenter(bus, lambda: ["unit-1"], command=lambda name, params, source: (name, params, source))
    present(SimpleNamespace(state="waiting", kind="permission"))
    assert [c[1][0] for c in sent] == ["light.look", "sound.play"] and all(c[1][2] == "agent" for c in sent)
    present(SimpleNamespace(state="waiting", kind="permission"))
    assert [c[1][0] for c in sent].count("sound.play") == 1  # a repeat refreshes the light but never pings again


def test_presenter_without_a_command_constructor_says_what_to_do():
    with pytest.raises(ValueError, match="command="):
        server.make_presenter(object(), list)
