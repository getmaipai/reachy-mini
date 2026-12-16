---
title: "How MaiPai for Reachy Mini fits together"
type: explanation
audience: developer
---

MaiPai for Reachy Mini has two halves. The body half runs on the robot and on your computer, always from this repo. The brain half is a model you choose, or MaiPai Home. A feature without a brain half stays hidden.

## The body half

The body app talks to Reachy Mini Wireless: its Raspberry Pi Compute Module 4, its battery and the optional Reachy Eyes board on USB. The adapter lives in `host/maipai_body/bodies/reachy_mini/`. The host runs on your computer and reaches the robot over SSH.

## The brain half

The brain is your own model and speech services, MaiPai Mini AI on your computer, or MaiPai Home. Requests go only to the services you set up. The [user guide](../user/choose-a-brain.md) shows how to choose.

## The shared host

The server page, settings, pairing and updates come from the pinned `maipai-bot-host` package. This repo never copies that code. See [decision 0002](0002-use-the-shared-host-package.md).

## The interim kit

Until the local brain runs on the robot, `spark/` starts Pollen's chat app and drives the eyes. See [decision 0004](0004-ship-an-interim-companion-kit.md).
