---
title: "Contribute to MaiPai for Reachy Mini"
type: how-to
audience: developer
---
# Contribute to MaiPai for Reachy Mini

Changes to the body, host integration, or docs belong in this repository. Shared host framework changes belong in commons `bot-host` and arrive through the pinned package.

## Set up a checkout

1. Read [the repo instructions](https://github.com/getmaipai/reachy-mini/blob/main/AGENTS.md) and [design decisions](../decisions/index.md).
2. Install the repo hooks with `bash scripts/install-hooks.sh` once per checkout.
3. Check whether this worktree is current with `bash scripts/fresh-check.sh`.
4. For a docs change, run `bash scripts/hygiene-check.sh README.md AGENTS.md docs/user/*.md docs/user/shared/*.md docs/dev/index.md docs/dev/contributing.md docs/design/decisions.md`.

The full gate is `bash scripts/check.sh`. Host verification is `bash scripts/verify.sh host`; it writes `.runs/verify-host.log`.

## Change boundaries

Keep robot-specific code and docs here. Do not add imports, runtime calls, submodules, or dependencies on other MaiPai repositories. The allowed shared framework dependency is the pinned `maipai-bot-host` package. Make framework fixes in commons `bot-host`.

Keep the Reachy body optional when a feature is off. Do not import or load optional model and robot pieces until a user enables them. Never commit keys, tokens, private names, addresses, or real LAN IPs.

## Still need help?

Read the [developer guide](index.md) and [design decisions](../decisions/index.md).
