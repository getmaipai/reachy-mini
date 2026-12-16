---
title: "How the robot handles several Wi-Fi networks and access points"
type: explanation
audience: developer
---
# How the robot handles several Wi-Fi networks and access points

The robot can save several Wi-Fi networks and prefers the one with the highest priority. It does not move between access points by itself while it is connected, and a script that forced that move once left the robot unresponsive. The fix belongs on the access points. Written 2026-12-09.

## What the robot runs

- Debian 13 (Raspberry Pi OS "trixie"), kernel 6.18, on a Raspberry Pi Compute Module 4.
- NetworkManager 1.52 with wpa_supplicant 2.10, and the Broadcom `brcmfmac` driver. The chip firmware is 7.45.265 (August 2023).
- The user `pollen` is in the `netdev` group, so it can run `wpa_cli` without root. Changing a saved network needs `sudo`, which is passwordless only after the owner allows it.

## What we measured

- **Saved networks.** Out of the box the robot had the home network and its own `Hotspot` profile, which does not connect on its own. A phone hotspot was added as a second saved network, priority 10 against 100 for home.
- **Fallback works.** Forced onto the phone hotspot, the robot joined, took 172.20.10.10, answered pings at about 110 ms and loaded a web page. On a timer it returned to home.
- **The scan list goes stale.** While linked, the chip does not scan. NetworkManager listed one access point (AP) for the home name. A forced scan listed about ten, several 20 to 40 dB stronger.
- **Priority is checked only when connecting.** A robot on the hotspot stays there until that link drops, even with home in range.
- **A phone hotspot name can hide a curly apostrophe.** The phone broadcast `Jesse’s iPhone` with U+2019. The profile saved with a straight apostrophe never matched, and NetworkManager said "The Wi-Fi network could not be found".

## What went wrong

A script (`roam.sh`, now removed) scanned below -65 dBm and ran `wpa_cli roam` to a stronger AP with the same name. It roamed twice: -69 to -31 dBm and -85 to -31 dBm. During a walk the robot answered briefly in another room, then stopped responding and needed a power cycle. The robot keeps no logs across a reboot, so the cause is unproven. The script is the only radio change made in that window, so it was backed out. See [the decision](../../decisions/0006-leave-roaming-to-the-access-points.md).

## What other sources say

Confirmed by official documentation or a maintainer:

- NetworkManager does not roam between APs that share a name, unless the profile is locked to one BSSID. wpa_supplicant and the driver decide.
- wpa_supplicant's `bgscan` setting is the built-in way to scan for roaming (for example `simple:30:-45:300`). We found no confirmed way to set it through NetworkManager.
- Among saved networks, the highest `autoconnect-priority` wins at connect time. Ties go to the one used last. Nothing detects a working but worse link and switches.

Forum and bug reports only, not confirmed:

- Raspberry Pi bug reports tie `brcmfmac` firmware to trouble with fast roaming (802.11r) and WPA3. The usual workaround is the driver option `roamoff=1`, which also turns off fast roaming. The home APs advertise a WPA2 and WPA3 mix.
- One blog says repeated background scans use up firmware memory. We could not verify it, and it fits what happened.

## What to do instead

Move the work to the access points. These are UniFi settings from vendor guides, not yet tried here:

1. Turn on BSS Transition and Roaming Assistant, a soft request that a weak client move.
2. Set a conservative Minimum RSSI per AP, a hard disconnect of a weak client so it picks a closer AP. The guides give no UniFi number; start low and test.
3. Leave Fast Roaming (802.11r) off for the home name. Some clients fail to join when it is on.

A script on the robot should come back only with a persistent journal and a link-state recorder, so a hang leaves evidence.

## Where to read more

- [Design lessons](design-lessons.md), item 10.
- [Add a phone hotspot as a second network](../../user/spark/wifi.md).
- [NetworkManager and Wi-Fi scans](https://blogs.gnome.org/dcbw/2016/05/16/networkmanager-and-wifi-scans/).
- [NetworkManager does not roam between same-name APs (maintainer comment)](https://bugzilla.gnome.org/show_bug.cgi?id=602215).
- [Pi 4 and 802.11r incompatibility](https://bugs.launchpad.net/raspbian/+bug/1929746).
- [UniFi Roaming Assistant](https://www.hostifi.com/support/unifi-what-is-roaming-assistant-within-unifi).
- [UniFi 802.11k and 802.11r guide](https://www.purple.ai/en-us/guides/unifi-802-11k-802-11r-fast-roaming).
