---
title: "MaiPai for Reachy Mini: developer guide"
type: reference
audience: developer
---
# MaiPai for Reachy Mini: developer guide

The guide has three sections. Each stands alone.

## 1. The stock robot

How the Reachy Mini Wireless works as Pollen ships it: hardware, software, conversation, the default personality in full, movement, resources, and a rebuild guide. Measured on a real robot.

Start at [How the Reachy Mini Wireless works](stock-robot/index.md). Read [the default personality, in full](stock-robot/default-personality.md).

## 2. Robot software (works today)

The interim kit that makes a stock robot a companion: boot to chat, sleep, wake word, silent start, volume, and the Reachy Eyes. The only part of this repo tested on a real robot.

Start at [Robot software: developer notes](spark/index.md), and see [Run the Reachy dashboard](spark/dashboard.md). Code: [`spark/`](https://github.com/getmaipai/reachy-mini/tree/main/spark).

## 3. MaiPai Local (not available yet)

The full local AI: the body app and host in `host/`, and the local brain. Design and early code. Not tested on a robot, not released.

Start at [MaiPai Local: developer notes](local-ai/index.md).

## Everything else

- [Contributing](contributing.md)
- [Design decisions](../decisions/index.md)

## Source map

- `spark/`: the robot software.
- `host/maipai_body/bodies/reachy_mini/`: Reachy hardware adapter (MaiPai Local).
- `host/maipai_body/`: host app, brain adapters, settings, and shared host integration (MaiPai Local).
- `scripts/install-reachy.sh`: installs a MaiPai Local release to the robot over SSH.
- `scripts/robot-conf/`: robot firewall configuration.
- `docs/design/`: repo design and decision records.

Shared host framework code comes from the pinned `maipai-bot-host` package in commons. This repo does not import MaiPai Home or another robot repository.
