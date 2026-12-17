---
title: "Choose an AI for MaiPai for Reachy Mini"
type: how-to
audience: user
---
[//]: # (Generated; edit the source in commons bot-host/docs)
# Choose an AI for MaiPai for Reachy Mini

Pick where your robot gets its answers: on this computer, from MaiPai Home, or from services you run.

> **Not available yet.** This page is about MaiPai Mini AI and your own AI, which work without MaiPai Home. It is not ready and has not been tested on a robot. For local AI today, use MaiPai Home. What works today is [the MaiPai Agent](../agent/index.md).

Open **AI** in the host dashboard to compare the choices. Select one to see its settings. The choice marked **In use now** is active.

| Choice | What it does | What you need |
|---|---|---|
| MaiPai Mini AI | Downloads a language model and speech tools, then runs them on this computer. | Disk space, free memory, and a network connection for the download. |
| MaiPai Home AI | Sends requests to a MaiPai Home hub on your network. | The hub address. |
| Your own model | Connects to a model server and speech services that you run. | The model and speech service addresses. |

You can choose later if you are not ready to set up an AI yet.

## MaiPai Mini AI

Choose a bundle and press **Download**. The host shows the download size, the space it needs, the memory estimate, and the download sites before it starts. See [Install MaiPai Mini AI](local-stack.md) for the steps and [Update MaiPai Mini AI](mini-ai-updates.md) for updates.

## MaiPai Home AI

Enter the hub address, test the connection, and save it. See [Use MaiPai Home as the AI](with-maipai-home.md).

## Your own model

Enter the model server address and model name, then enter the speech-to-text and text-to-speech addresses. Test each address before saving. See [Use your own stack](use-your-own-stack.md).

If a service needs a key, enter the name of the environment variable that holds it. Do not paste the key itself.

## Choose again

You can return to this page and select another choice. The host manages its local MaiPai Mini AI files when you switch away. For how each choice handles data, read [What stays private](privacy.md).
## Still need help?

Start with [Troubleshooting](troubleshooting.md).
