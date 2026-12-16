---
title: "MaiPai Local: developer notes"
type: reference
audience: developer
---
# MaiPai Local: developer notes

MaiPai Local is the full local AI for Reachy Mini: design notes and early code, none of it tested on a robot.

> **Not available yet.** There is no release. For what works today, read [MaiPai Spark](../spark/index.md).

MaiPai Local is the long-term goal: a robot that runs on local AI with the same services as the other MaiPai robots (speech, model, memory, MaiPai Home). It has two halves:

- **Body half:** the Reachy hardware adapter and the host program in [`host/`](https://github.com/getmaipai/reachy-mini/tree/main/host) (package `maipai-reachy-mini`, command `reachy-mini`).
- **Brain half:** a small local model, your own model and speech services, or a MaiPai Home adapter.

Everything here is design or untested code. Treat it as a plan until a page says it was run on a robot.

## Design and research notes

| Page | What it covers |
|---|---|
| [Design (2026-09-27)](https://github.com/getmaipai/reachy-mini/blob/main/docs/dev/local-ai/design-reachy-mini-2026-09-27.md) | The first design for the body and host |
| [Gap audit (2026-09-27)](https://github.com/getmaipai/reachy-mini/blob/main/docs/dev/local-ai/reachy-mini-gap-audit-2026-09-27.md) | What the stock robot has that MaiPai Local still lacks |
| [Media stack (2026-10-05)](https://github.com/getmaipai/reachy-mini/blob/main/docs/dev/local-ai/reachy-mini-media-stack-2026-10-05.md) | Audio and camera paths |
| [Research: MiniCPM 5 (2026-09-27)](https://github.com/getmaipai/reachy-mini/blob/main/docs/dev/local-ai/research-minicpm5-reachy-mini-2026-09-27.md) | A candidate local model |

What testing MaiPai Spark taught us (volume resets, clock jumps, wake timing, shared sound card) is in [Spark design lessons](../spark/design-lessons.md). The reference for what MaiPai Local has to match is [How the Reachy Mini Wireless works](../stock-robot/index.md), including the [rebuild guide](../stock-robot/rebuild-guide.md), which says where the local brain plugs in.

## Release rule

No release of MaiPai Local is published until the owner has seen it work and says it is ready. See [decision 0005](../../decisions/0005-name-the-parts-and-hold-the-full-release.md). `scripts/publish-release.sh` refuses to run without the owner's approval file.
