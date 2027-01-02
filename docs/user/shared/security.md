---
title: "Keep the host secure"
type: explanation
audience: user
---
[//]: # (Generated; edit the source in commons bot-host/docs)
# Keep the host secure

Use a trusted network and keep dashboard access tokens private.

> **Not available yet.** This page is about MaiPai Mini AI and your own AI, which work without MaiPai Home. It is not ready and has not been tested on a robot. For local AI today, use MaiPai Home. What works today is [the MaiPai Agent](../agent/index.md).

The host dashboard is intended for use on the host computer. If your host release lets you open it to your local network, follow its setup steps and use the required access token. From another device, open the dashboard once with `?token=` and that token at the end of its address. Without it the page shows the robot's state, but muting and movement are refused. Anyone with that token can change settings and move the robot, so do not share it.

Pairing and device access rules depend on the robot software connected to the host. See your robot repo's security page for those details.

Host and MaiPai Mini AI updates have separate steps. Follow the update instructions for the host release you use, and read [Update MaiPai Mini AI](mini-ai-updates.md) before changing its installed files.

For data handling, see [What stays private](privacy.md). For help with a host connection, see [Troubleshooting](troubleshooting.md).
## Still need help?

Start with [Troubleshooting](troubleshooting.md).
