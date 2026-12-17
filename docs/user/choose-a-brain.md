---
title: "Choose an AI for Reachy Mini"
type: how-to
audience: user
---
# Choose an AI for Reachy Mini

Choose where Reachy Mini sends a request when you speak. You can run an AI on your computer, connect your own services, or use MaiPai Home.

> **Not available yet.** This page is about MaiPai Mini AI and your own AI, which work without MaiPai Home. It is not ready and has not been tested on a robot. For local AI today, use MaiPai Home. What works today is [the MaiPai Agent](agent/index.md).

| Choice | Where it runs | What it needs |
|---|---|---|
| MaiPai Mini AI | On the host computer | Disk space, memory, and internet access to download the model and speech tools |
| Your own model | On services you run | Model and speech service addresses |
| MaiPai Home AI | On your MaiPai Home hub | A reachable hub address |

Open **AI** in the host dashboard and select a choice. The dashboard shows the active choice.

## MaiPai Mini AI

The host downloads a model and speech tools, then runs them on your computer. The host shows download size, needed disk space, memory estimate, and download sites before a download starts. Pick a size your computer can run. See [Install MaiPai Mini AI](shared/local-stack.md).

## Your own model

Enter your model server address and model name, then add your speech-to-text and text-to-speech addresses. Test each service before you save. See [Use your own model and speech services](shared/use-your-own-stack.md).

## MaiPai Home

Enter the hub address, test the connection, and save it. Requests go to that hub. See [Use MaiPai Home as the AI](shared/with-maipai-home.md).

You can switch choices later. Each choice handles information differently. Read [What leaves Reachy Mini](reachy-mini-privacy.md) and [what stays private on the host](shared/privacy.md).

## Still need help?

Start with [Troubleshooting](troubleshooting.md).
