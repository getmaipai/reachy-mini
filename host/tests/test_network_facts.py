"""Reachy's part of the shared Network page (network_facts.py): the away card comes from this computer's own tailnet address; nothing is switched or keyed here."""

from __future__ import annotations

from maipai_bot_host import capabilities, network_page, seams
from maipai_body import network_facts


def test_a_computer_on_a_tailnet_shows_its_address(monkeypatch) -> None:
    monkeypatch.setattr(network_facts.tailnet_address, "host_tailnet_address", lambda: "100.64.0.1")
    away = network_facts.read()["away"]
    assert (away["phase"], away["address"], away["can_toggle"], away["can_setup"]) == ("on", "100.64.0.1", False, False)


def test_a_computer_off_a_tailnet_says_what_to_do(monkeypatch) -> None:
    monkeypatch.setattr(network_facts.tailnet_address, "host_tailnet_address", lambda: None)
    away = network_facts.read()["away"]
    assert away["phase"] == "not_set_up" and away["address"] == "" and "install Tailscale" in away["line"]


def test_the_body_declares_the_page_and_the_shared_view_carries_the_card(monkeypatch) -> None:
    import maipai_body  # noqa: F401  (registers the identity and the seam)

    assert capabilities.supports(network_page.CAPABILITY)
    monkeypatch.setattr(network_facts.tailnet_address, "host_tailnet_address", lambda: "100.64.0.1")
    assert seams.network_facts is not None
    view = network_page.view({"checks": [], "units": [{"unit": "robot-1", "name": "Rover", "connected": True}], "summary": "Everything is running.", "advice": []})
    assert view["away"]["address"] == "100.64.0.1" and view["robots"] == [{"name": "Rover", "online": True}]
