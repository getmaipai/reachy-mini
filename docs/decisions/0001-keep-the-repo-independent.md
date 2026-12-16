---
title: "Keep this repo independent of every other robot repo and Home"
type: decision
audience: developer
status: accepted
date: 2026-12-08
---
This repo imports no other MaiPai repo except the pinned host package. No submodule, no runtime call, no import of Home. The boundary check enforces it.

## Context

The repo was cut with history from a sibling robot repo on 2026-12-08. Shared code between robots would couple their release cadence.

## Decision

Keep Reachy-specific work here. Share host code only through the pinned `maipai-bot-host` package.

## Consequences

Each robot ships on its own schedule. A change that two robots need goes into commons first. `scripts/boundary-check.sh` fails the gate on a stray import.

## Where to read more

See the [decision index](index.md) and [how it fits together](how-it-works.md).
