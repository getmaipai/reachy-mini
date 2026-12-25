---
title: "Hotspot proof, 2026-12-25"
type: reference
audience: developer
---
# Hotspot proof, 2026-12-25

The robot joined a phone hotspot, kept its Tailscale link to the hub and left home Wi-Fi and came back cleanly. The Agent could not reach Home on the hotspot, because it is still configured with the home LAN address. Voice was not tested.

## Why the robot did not see the hotspot at first

- `nmcli device wifi list` showed only the home network on two scans, one with the phone open on the hotspot screen. The NetworkManager list is stale while the robot is linked.
- A direct scan (`wpa_cli -i wlan0 scan`, then `scan_results`) found the phone at -49 dBm on channel 6 (2437 MHz).
- The saved SSID matched the phone's name, curly apostrophe included. Nothing needed changing.
- Read the scan with `wpa_cli`, not `nmcli`, before judging that a hotspot is missing.

## Safe switch

1. Robot reachable over Tailscale first (SSH to the `100.x` address, no LAN needed).
2. Timed revert armed: a detached `sleep 600; sudo nmcli connection up home`.
3. `sudo nmcli connection down home`, then `sudo nmcli connection up phone-hotspot`. The SSH session dropped and was reopened over Tailscale.

## Results on the hotspot (times GMT)

| Check | Result |
|---|---|
| Network | `wlan0` on the phone's 172.20.10.x network, gateway answered |
| Tailscale to the hub | `tailscale ping`: direct path, 100 ms |
| SSH to the robot over Tailscale | works, 07:08 |
| Hub port 3000 over the tailnet | times out after 5 s (lockdown holds) |
| Hub ports 62900 to 62902 | TCP opens; plain HTTP and HTTPS get no reply |
| Home check-in | not arriving: the log says "cannot reach Home at https://192.0.2.10:3000 (timed out)" and the brain is "lost" |
| Voice command | not tested: the wake listener restarted every 30 s on an import error from a half-deployed Agent update |

## Back at home

At 07:09 the robot was on the home network again and the log showed "Home check-in: back". The revert timer was stopped. The Agent kept running.

## What blocks the full proof

1. `AGENT_HOME_URL` on the robot is the home LAN address. Away from home it must be the hub's tailnet address on a leased port (62900 to 62999), which `home_ports.py` already expects. The address walk or a settings change is not done.
2. The hub's leased ports accept TCP but did not answer a plain request. Check the hub side of the lease gateway.
3. `hub-endpoints.json` does not exist on the robot yet, so no lease was ever fetched.
4. Redo the voice test once the Agent update finishes.

## Where to read more

- [Tailnet design](reachy-tailnet-2026-12-21.md)
- [How the robot handles several Wi-Fi networks](../dev/agent/wifi.md)
