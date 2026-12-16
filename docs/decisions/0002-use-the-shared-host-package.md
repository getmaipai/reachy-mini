---
title: "Take shared host code from the pinned maipai-bot-host package"
type: decision
audience: developer
status: accepted
date: 2026-12-08
---
The server page, brain setup, settings, pairing and updates come from commons `bot-host`, pinned to a tag in `host/pyproject.toml`. Nothing in that area is copied here.

## Context

Every robot needs the same host behavior. A copy in each repo would drift.

## Decision

Pin `maipai-bot-host` to a tag. Fix shared behavior once in commons and bump the pin.

## Consequences

Shared user pages are rendered into `docs/user/shared/` by `scripts/render-shared-docs.py`. A fix to a shared page is made in commons, not here.

## Where to read more

See the [decision index](index.md) and [how it fits together](how-it-works.md).
