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

Start at [Robot software: developer notes](agent/index.md), and see [Run the Reachy dashboard](agent/dashboard.md). Code: [`agent/`](https://github.com/getmaipai/reachy-mini/tree/main/agent).

## 3. MaiPai Mini AI and your own AI (not available yet)

Running without MaiPai Home: the body app and host in `host/`. Design and early code. Not tested on a robot, not released.

Start at [Mini AI and your own AI: developer notes](local-ai/index.md).

## Everything else

- [Contributing](contributing.md)
- [Design decisions](../decisions/index.md)
- [Humanism bench](benches/humanism-bench.md) and the [shared look result](benches/shared-look-result.md)

## Source map

- `agent/`: the robot software.
- `host/maipai_body/bodies/reachy_mini/`: Reachy hardware adapter (not available yet).
- `host/maipai_body/`: host app, brain adapters, settings, and shared host integration (not available yet).
- `scripts/install-reachy.sh`: installs a `host/` release to the robot over SSH.
- `scripts/robot-conf/`: robot firewall configuration.
- `docs/design/`: repo design and decision records.

Shared host framework code comes from the pinned `maipai-bot-host` package in commons. This repo does not import MaiPai Home or another robot repository.
