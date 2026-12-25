# Placement: host (Reachy's part of the shared Network page: this computer's own tailnet address)
"""What only this robot's host adds to the shared Network page (commons ``maipai_bot_host.network_page``).

The shared page draws the checks and the robot from the health document. This module adds the away card from this computer's own Tailscale
address (local state only, no network call, no key). The away connection is set up in Tailscale itself, so the card shows its state and offers no
switch and no setup (``can_toggle`` and ``can_setup`` are false): a robot with no tailnet says so in one plain sentence."""

from __future__ import annotations

from typing import Any

from maipai_bot_host import tailnet_address

ON = "This computer is on your Tailscale network, so the robot can be reached from away from home at the address below."
OFF = "This computer is not on a Tailscale network. To reach the robot away from home, install Tailscale on this computer and sign in."


def read() -> dict[str, Any]:
    """The away card for this computer: on with its tailnet address, or not set up with what to do."""
    address = tailnet_address.host_tailnet_address() or ""
    if address:
        away = {"phase": "on", "line": ON, "address": address, "can_toggle": False, "can_setup": False}
    else:
        away = {"phase": "not_set_up", "line": OFF, "address": "", "can_toggle": False, "can_setup": False}
    return {"away": away, "address": address}
