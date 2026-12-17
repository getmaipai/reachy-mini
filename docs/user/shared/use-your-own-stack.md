---
title: "Use your own stack"
type: how-to
audience: user
---
[//]: # (Generated; edit the source in commons bot-host/docs)
# Use your own stack

Connect the host to model and speech services that you run.

> **Not available yet.** This page is about MaiPai Mini AI and your own AI, which work without MaiPai Home. It is not ready and has not been tested on a robot. For local AI today, use MaiPai Home. What works today is [the MaiPai Agent](../agent/index.md).

Open **AI** in the host dashboard and select **Your own model**. Enter these details:

1. The address of your OpenAI-style model server, without a trailing `/v1`. Press **Test**.
2. The model name used by your server.
3. The speech-to-text and text-to-speech service addresses. Press **Test** for each.
4. If the model needs a key, the name of the environment variable that holds it. Do not enter the key itself.
5. Press **Save**.

If a test says nothing answered, check that the service is running and that its address and port are correct. The host and each service must be able to reach one another.

Compare this choice with [the other AI options](choose-a-brain.md).
## Still need help?

Start with [Troubleshooting](troubleshooting.md).
