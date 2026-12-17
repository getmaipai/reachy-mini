---
title: "Troubleshooting"
type: how-to
audience: user
---
[//]: # (Generated; edit the source in commons bot-host/docs)
# Troubleshooting

Start with the host status page and the connection tests in the AI settings.

> **Not available yet.** This page is about MaiPai Mini AI and your own AI, which work without MaiPai Home. It is not ready and has not been tested on a robot. For local AI today, use MaiPai Home. What works today is [the MaiPai Agent](../agent/index.md).

| What you see | What to check |
|---|---|
| The host dashboard does not open | Check that the host is running and that you opened the address shown by your install guide. |
| A service test gets no answer | Check that the service is running and that its address and port are correct. |
| your robot cannot reach the host | Check that both are on a network where they can connect, and that a firewall allows the connection. See your robot repo's network guide. |
| MaiPai Mini AI download stops | Check the network connection and try the download again. Read [Install MaiPai Mini AI](local-stack.md). |
| An AI part will not update | Read the message in the **Updates** section, then follow [Update MaiPai Mini AI](mini-ai-updates.md). |
| A host part stops or restarts | Read the message on the status page, then check the host logs. See [See what is running](status-and-health.md). |

If you still need help, share the host version, the message you saw, and the step that failed. Do not include passwords, access tokens, or private conversation text.
## Still need help?

Follow the support link in your robot repo documentation.
