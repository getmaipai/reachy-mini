---
title: "Set up Reachy Mini with MaiPai"
type: how-to
audience: user
---
# Set up Reachy Mini with MaiPai

The host runs on your computer and talks to the MaiPai body app on Reachy Mini Wireless. Install the host and robot software, then choose an AI in the host dashboard.

> **Not available yet.** This page is about MaiPai Mini AI and your own AI, which work without MaiPai Home. It is not ready and has not been tested on a robot. For local AI today, use MaiPai Home. What works today is [the MaiPai Agent](agent/index.md).

You need the robot and power supply, a computer for the host, SSH access to the robot, and the complete release wheel files. The MaiPai installer requires the router, hub, and robot subnet values to set its firewall.

1. Follow [Install the host and robot software](install-the-host.md). It installs the app over SSH and restarts the Reachy daemon.
2. Start the host with `reachy-mini run`.
3. Open **AI** in the dashboard, select an AI, and test its services.
4. Speak to Reachy Mini. It uses the selected AI to answer.

The robot has no screen. Its head, antennas, and optional Reachy Eyes board provide physical feedback. Exact meanings depend on the installed body software and are not listed here until verified against the current interface.

## Time, timers and volume without MaiPai Home

Set `MAIPAI_REACHY_LOCAL_COMMANDS=1` for the body app to answer "what time is it", "timer" (five minutes), "louder", "quieter" and "stop" while MaiPai Home is away. It is off by default. The host needs its `kws` extra, and Reachy must reach MaiPai Home once to fetch the keyword model. The cost of the keyword spotter on the robot has not been measured.

## Hardware limits

Reachy Mini Wireless has a Raspberry Pi Compute Module 4 and a battery. The optional Reachy Eyes LED board connects over USB. The installer sets up USB access for that board. A Lite model is not covered by this install guide.

## Still need help?

See [Troubleshooting](troubleshooting.md) and [What leaves Reachy Mini](reachy-mini-privacy.md).
