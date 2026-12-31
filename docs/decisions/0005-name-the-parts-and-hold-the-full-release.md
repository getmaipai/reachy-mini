---
title: "Name the parts and hold the full release"
type: decision
audience: developer
status: accepted
date: 2026-12-09
---
This repo has two named parts: MaiPai Agent (works today) and Mini AI and your own AI (not available yet). No release of Mini AI and your own AI is published until the owner has seen it work and says it is ready. MaiPai Agent's install instructions are published now.

## Context

The repo started as the full local AI for Reachy Mini. None of that is tested on a robot. The interim kit, built to make a stock robot useful, is what works: boot to chat, sleep, wake word, silent start, volume and the Reachy Eyes. Readers could not tell which part to trust.

## Decision

- **MaiPai Agent** is the interim kit (`agent/`). It is the software MaiPai uses to control the robot, with a user guide (`docs/user/agent/`) and developer notes (`docs/dev/agent/`). Its install instructions are public.
- **Mini AI and your own AI** is the unreleased AI options (`host/`). Every page about it carries a "Not available yet" notice, and the README says so.
- **Name (2026-12-16).** The robot software is the MaiPai Agent. The `spark` mode value remains for compatibility.
- **Release rule.** A Mini AI and your own AI release (a `vX.Y.Z` tag, a wheel, a wheelhouse, a GitHub release) is never published until the owner has seen it work and says it is ready. `scripts/publish-release.sh` refuses to run unless the file `release-approval.txt` at the repo root contains a line `<tag> Owner-approved: <date>`. Only the owner adds that line. MaiPai Agent may be published without it.
- **Developer docs** have three sections: the stock robot, the agent, and Mini AI and your own AI.

## Consequences

Nobody mistakes the plan for a product. When Mini AI and your own AI works, the owner approves a release, the notices come off, and the agent is deleted.

## Where to read more

See the [decision index](index.md), [MaiPai Agent](../dev/agent/index.md) and [Mini AI and your own AI](../dev/local-ai/index.md).
