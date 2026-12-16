---
title: "Leave Wi-Fi roaming to the access points, not the robot"
type: decision
audience: developer
status: accepted
date: 2026-12-09
---
The robot does not run its own roaming script. A script that forced it onto a stronger access point was followed by the robot going unresponsive until a power cycle, and no evidence survived. Roaming is tuned on the access points instead.

## Context

Carried around the house, the robot stayed on a far access point. Its Wi-Fi chip does not scan while linked, so it never learned about closer ones. A script scanned at a weak signal and forced a roam. It worked twice, then the robot stopped answering during a walk. Logs are lost at reboot, so the cause is unproven.

## Decision

- No roaming script ships in the kit. `roam.sh` is removed from the robot and the repo.
- Saved networks use NetworkManager priority: home 100, phone hotspot 10.
- Sticky-client fixes are made on the access points (BSS Transition, Roaming Assistant, a conservative Minimum RSSI).

## Consequences

- The robot may still hold a far access point until the access points nudge it.
- A robot on the phone hotspot stays there until that link drops.
- A script can return only with a persistent journal and a link-state recorder, tested on a robot that can be power-cycled.

## Where to read more

- [How the robot handles several Wi-Fi networks and access points](../dev/spark/wifi.md)
