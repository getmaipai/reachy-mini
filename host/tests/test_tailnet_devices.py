# ruff: noqa: E501
"""The host tailnet device list and name-to-address lookup, with a fake tailscale command.

Nothing runs the real command, reaches a network or reads a key. Placement: host tests."""

from __future__ import annotations

import json

import pytest
from maipai_bot_host import tailnet_devices

STATUS = json.dumps({
    "BackendState": "Running",
    "Self": {"DNSName": "Atlas-Hub.tail-example.ts.net.", "HostName": "atlas-hub", "TailscaleIPs": ["100.101.102.103", "fd7a:115c:a1e0::1"], "Online": True},
    "Peer": {
        "k1": {"DNSName": "zeta.tail-example.ts.net.", "HostName": "zeta", "TailscaleIPs": ["100.101.102.105"], "Online": False},
        "k2": {"DNSName": "alpha.tail-example.ts.net.", "HostName": "alpha", "TailscaleIPs": ["100.101.102.104"], "Online": True},
        "k3": {"DNSName": "", "HostName": "nameless", "TailscaleIPs": ["100.101.102.106"], "Online": True},
    },
})


def runner(table: dict[tuple[str, ...], str | None]):
    def run(argv: list[str], timeout: float) -> str | None:
        return table.get(tuple(argv))

    return run


def test_devices_this_computer_first_then_online_by_name_then_offline_and_the_dns_name_has_no_trailing_dot() -> None:
    out = tailnet_devices.devices(runner({("tailscale", "status", "--json"): STATUS}))
    assert out["ok"] is True
    assert [d["short"] for d in out["devices"]] == ["atlas-hub", "alpha", "zeta"]
    assert out["devices"][0] == {"name": "atlas-hub.tail-example.ts.net", "short": "atlas-hub", "ip": "100.101.102.103", "online": True, "self": True}
    assert out["devices"][2]["online"] is False


def test_the_macos_app_command_is_the_second_choice() -> None:
    app = "/Applications/Tailscale.app/Contents/MacOS/Tailscale"
    out = tailnet_devices.devices(runner({(app, "status", "--json"): STATUS}))
    assert out["ok"] and len(out["devices"]) == 3


def test_the_usual_install_folders_are_tried_because_the_lab_host_has_a_bare_path() -> None:
    out = tailnet_devices.devices(runner({("/usr/local/bin/tailscale", "status", "--json"): STATUS}))
    assert out["ok"] and out["devices"][0]["self"]


def test_not_installed_and_not_signed_in_each_say_one_plain_line() -> None:
    assert tailnet_devices.devices(runner({}))["reason"] == tailnet_devices.NOT_INSTALLED
    signed_out = json.dumps({"BackendState": "NeedsLogin"})
    out = tailnet_devices.devices(runner({("tailscale", "status", "--json"): signed_out}))
    assert out == {"ok": False, "devices": [], "reason": tailnet_devices.NOT_SIGNED_IN}
    assert tailnet_devices.devices(runner({("tailscale", "version"): "1.80"}))["reason"] == tailnet_devices.NOT_SIGNED_IN
    assert tailnet_devices.devices(runner({("tailscale", "status", "--json"): "not json"}))["ok"] is False


@pytest.mark.parametrize(
    ("given", "address"),
    [
        ("atlas-hub.tail-example.ts.net", "100.101.102.103"),
        ("Alpha.tail-example.ts.net.", "100.101.102.104"),
        ("alpha", "100.101.102.104"),
        ("100.64.0.7", "100.64.0.7"),
        ("192.168.1.5", ""),
        ("nobody.tail-example.ts.net", ""),
        ("", ""),
    ],
)
def test_resolve_turns_a_name_into_the_address_the_robot_record_holds(given: str, address: str) -> None:
    assert tailnet_devices.resolve(given, runner({("tailscale", "status", "--json"): STATUS})) == address


