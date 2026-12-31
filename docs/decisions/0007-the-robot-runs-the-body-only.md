---
title: "The robot runs the body only"
type: decision
audience: developer
status: accepted
date: 2026-12-10
---
The Reachy Mini's Compute Module 4 runs the body only: the daemon, motors, capture, eyes, cues, clips, wake word and watchdogs. The host and every model run on a nearby computer.

## Context

The CM4 has about 2.4 GB of memory and 2.5 cores free beside Pollen's software. The old plan installed the host and its models on the robot, pinned to daemon 1.11.0. The robot runs 1.16.0, so the installer refused it, and no model fits in the memory left.

## Decision

- The host (`host/`) runs on a computer on the same network and reaches the robot's daemon by name (`MAIPAI_REACHY_DAEMON_HOST`, default `reachy-mini.local`, port 8000). It uses the daemon's REST and websocket API only.
- The host pins `reachy-mini==1.16.0`. The recorded `openapi.json` and `daemon_status.json` fixtures come from the robot at that version.
- `bash scripts/host-deploy.sh host` installs a numbered release of the host on the computer and keeps the one before it; `--rollback` switches back.
- The robot-resident software has a budget of 128 MB (slice 9 measures it).
- The shared host code comes from commons `bot-host`, pinned by commit with its tag in a comment on the same line.

## Consequences

Every feature has a body half on the robot and a brain half on the computer. The robot works without the computer only for what the body does alone (wake word, clips, eyes, sleep).

## Where to read more

See the design log `docs/design/reachy-experience/daily-plan.md`, the [decision index](index.md) and [MaiPai Agent deploys](../dev/agent/setup.md).
