---
title: "Troubleshooting"
type: how-to
audience: user
---
# Troubleshooting

Check the host dashboard first. It shows whether the host and its managed parts are running.

> **Not available yet.** This page is about MaiPai Mini AI and your own AI, which work without MaiPai Home. It is not ready and has not been tested on a robot. For local AI today, use MaiPai Home. What works today is [the MaiPai Agent](agent/index.md).

## If Reachy Mini does not answer

Check that the robot and host can reach one another on the network. In the dashboard, open **AI** and test the active model and speech services. Restart the host with `reachy-mini run` if it is stopped.

## If the robot cannot reach the host

Check that both are on the network allowed by the install firewall. Confirm the hub address and robot subnet used during install. If you use a tailnet, make sure the install used `MAIPAI_TAILNET_ENABLED=1` and that the tailnet is set up.

## If the installer stops

- If a wheel or checksum is missing, put the wheel, wheelhouse archive, and both `.sha256` files in one folder.
- If the daemon version is wrong, use a release made for Reachy Mini daemon 1.11.0.
- If SSH fails, check the robot host name and your SSH access, then run the command again.
- If a network setting is missing, set the hub address, router address, and robot subnet before running the script.

Share the host version, the exact message, and the step that failed if you ask for help. Leave out passwords, keys, and private conversation text.

## Still need help?

Read the [Reachy privacy notes](reachy-mini-privacy.md) or the [shared host troubleshooting guide](shared/troubleshooting.md).
