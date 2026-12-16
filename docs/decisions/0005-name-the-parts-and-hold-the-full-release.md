---
title: "Name the parts and hold the full release"
type: decision
audience: developer
status: accepted
date: 2026-12-09
---
This repo has two named parts: MaiPai Agent (works today) and MaiPai Local (not available yet). No release of MaiPai Local is published until the owner has seen it work and says it is ready. Spark's install instructions are published now.

## Context

The repo started as the full local AI for Reachy Mini. None of that is tested on a robot. The interim kit, built to make a stock robot useful, is what works: boot to chat, sleep, wake word, silent start, volume and the Reachy Eyes. Readers could not tell which part to trust.

## Decision

- **MaiPai Agent** is the interim kit (`spark/`). It is branded as its own thing, with its own user guide (`docs/user/spark/`) and developer notes (`docs/dev/spark/`). Its install instructions are public.
- **MaiPai Local** is the full local AI (`host/`, the local brain). Every page about it carries a "Not available yet" notice, and the README says so.
- **Name (2026-12-16).** The agent was first called MaiPai Spark. The `spark/` folder and the `spark` mode value still carry the old word.
- **Release rule.** A MaiPai Local release (a `vX.Y.Z` tag, a wheel, a wheelhouse, a GitHub release) is never published until the owner has seen it work and says it is ready. `scripts/publish-release.sh` refuses to run unless the file `release-approval.txt` at the repo root contains a line `<tag> Owner-approved: <date>`. Only the owner adds that line. Spark may be published without it.
- **Developer docs** have three sections: the stock robot, the agent, and MaiPai Local.

## Consequences

Nobody mistakes the plan for a product. When MaiPai Local works, the owner approves a release, the notices come off, and the agent is deleted.

## Where to read more

See the [decision index](index.md), [MaiPai Agent](../dev/spark/index.md) and [MaiPai Local](../dev/local-ai/index.md).
