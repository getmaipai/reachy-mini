---
title: "Where the stock robot's code and data are published"
type: reference
audience: developer
---
# Where the stock robot's code and data are published

Almost everything on the stock Reachy Mini Wireless is public, so this guide links to the source instead of copying it. We copy a file only when you asked for it in full (the [default personality](default-personality.md)) or when it exists only on the robot (the [robot snapshot](robot-snapshot.md)).

Versions are the ones on the robot we read, on 2026-12-09.

| What | Version on the robot | Public source | License |
|---|---|---|---|
| Daemon, Python SDK, hardware config, kinematics, Bluetooth and shutdown services | `reachy_mini` 1.16.0 | [pollen-robotics/reachy_mini](https://github.com/pollen-robotics/reachy_mini/tree/v1.16.0) | Apache-2.0 |
| Conversation app (the chat) | `reachy_mini_conversation_app` 1.3.1 | [pollen-robotics/reachy_mini_conversation_app](https://github.com/pollen-robotics/reachy_mini_conversation_app/tree/v1.3.1) | Apache-2.0 |
| All 16 personalities (prompts, voices, tool lists) | with the app, as `reachy_talk_data` | [profiles/ in the app repo](https://github.com/pollen-robotics/reachy_mini_conversation_app/tree/v1.3.1/profiles) | Apache-2.0 |
| Dances | `reachy_mini_dances_library` 0.2.1 | [pollen-robotics/reachy_mini_dances_library](https://github.com/pollen-robotics/reachy_mini_dances_library/tree/v0.2.1) | Apache-2.0 |
| Recorded emotions | downloaded at run time | Hugging Face datasets [reachy-mini-emotions-library](https://huggingface.co/datasets/pollen-robotics/reachy-mini-emotions-library) and [Anne-Charlotte/new-emotions](https://huggingface.co/datasets/Anne-Charlotte/new-emotions) | Apache-2.0 |
| Operating system image (ReachyMiniOS 0.2.7, built 2026-06-17) | Debian 13 on a Pi CM4 | [pollen-robotics/reachy-mini-os](https://github.com/pollen-robotics/reachy-mini-os) (a Raspberry Pi `pi-gen` build) | BSD-3-Clause |
| Hardware description, assembly, troubleshooting, daemon API | | [Hugging Face Reachy Mini docs](https://huggingface.co/docs/reachy_mini) and [the docs folder in the SDK repo](https://github.com/pollen-robotics/reachy_mini/tree/v1.16.0/docs/source) | Apache-2.0 |
| Parts list and electronics summary | | [Seeed Reachy Mini hardware wiki](https://wiki.seeedstudio.com/reachymini_platforms_reachy_mini_hardware/) | |

The daemon's full HTTP API is not copied here either. The running daemon serves it at `/openapi.json` and `/docs` on the robot's port 8000, and the source is in the SDK repo.

## Where each fact in this guide comes from

- The pages on [conversation](conversation.md), [personality and tools](personality-and-tools.md), and [movement and vision](movement-and-vision.md) were read from the conversation app 1.3.1 and the SDK 1.16.0 code on the robot. Paths in those pages are relative to the package roots, so you can find the same file in the repos above.
- The [resources](resources.md) page and the [robot snapshot](robot-snapshot.md) are measurements and readings from one robot. They are not in any repo.
- [Hardware](hardware.md) combines the Seeed wiki, the Pollen docs and what the robot reports.

## What this guide leaves out on purpose

- **Anything private to one robot or person:** SSH keys, Wi-Fi settings, network addresses, serial numbers, the telemetry ID, saved memories, tokens and the robot's name.
- **Large public data we only link to:** the other fifteen personalities, the dance and emotion move files, the model and OS package lists, the URDF and meshes, the SDK API reference.
- **Binary assets:** the robot's sound files (wake-up, sleep, dance cues) and 3D models.
- **Pollen's tests, CI and build files.**

If a page here disagrees with the repos, the repos win. Tell us and we will fix the page.
