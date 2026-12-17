---
title: "Get Reachy Mini talking"
type: tutorial
audience: user
---
# Get Reachy Mini talking

Install the host and robot software, then choose the AI that will answer you. The first setup takes about 30 minutes if the release files and network details are ready.

> **Not available yet.** This page is about MaiPai Mini AI and your own AI, which work without MaiPai Home. It is not ready and has not been tested on a robot. For local AI today, use MaiPai Home. What works today is [the MaiPai Agent](agent/index.md).

## What you need

- A Reachy Mini Wireless with its power supply.
- A computer that can run the MaiPai host.
- SSH access to the robot and a built release wheel, wheelhouse, and checksum files.
- A MaiPai Home hub, local model, or your own model and speech services.

Keep the robot on a stable surface while it moves. Do not force its head or antennas by hand.

1. Follow [Install the host and robot software](install-the-host.md). The install script restarts the Reachy daemon when it finishes.
2. Start the host with `reachy-mini run`.
3. Open the host dashboard and choose **AI**. Pick MaiPai Mini AI, MaiPai Home AI, or Your own model.
4. Follow [Choose an AI](choose-a-brain.md) to set and test the choice.
5. Speak to the robot through its microphone and listen for the reply. If it does not answer, use [Troubleshooting](troubleshooting.md).

You will know setup worked when the dashboard shows the selected AI as active and the robot answers a spoken request.

## Still need help?

Start with [Troubleshooting](troubleshooting.md) and note the host version and message you saw. Do not share passwords or access tokens.
