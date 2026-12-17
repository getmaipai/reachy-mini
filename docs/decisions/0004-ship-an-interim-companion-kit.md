---
title: "Ship an interim companion kit outside the host"
type: decision
audience: developer
status: accepted
date: 2026-12-09
---
`agent/` runs Pollen's chat app, sleep and wake, the Reachy Eyes board and the speaker volume until the MaiPai brain runs on the robot. Delete it then.

## Context

The goal is a robot that runs on 100% local AI. The local brain is not ready, and the kit's chat is cloud-based.

## Decision

Keep the kit outside `host/`. It is not clean-room: it imports the eyes creator's library. The wake word model is non-commercial (CC BY-NC-SA 4.0) and is downloaded at install, never committed.

## Consequences

The kit changes none of Pollen's software. The host's eyes client should match the [eye behavior map](../dev/agent/eyes-behavior-map.md).

## Where to read more

See the [decision index](index.md) and [how it fits together](how-it-works.md).
