# MaiPai for Reachy Mini

Host program (`host/`) for the MaiPai for Reachy Mini robot, package `maipai-reachy-mini`, command `reachy-mini`, repo `getmaipai/reachy-mini`.
Org standards (writing style, privacy, PII) apply; see `getmaipai/.github`. This file comes from the bot template (commons `bot-template/`): the rules above `## This robot` are synced, so change them in commons, not here.

## Hard rules
- The MaiPai software that runs on the robot so MaiPai can control it is the **MaiPai Agent**, on every bot. Use that name in every page, screen and message. It is not a brain and not a separate product.
- No dependency on any other MaiPai repo except the pinned `maipai-bot-host` package: no submodule, no runtime call, no import. Never import Home. `scripts/boundary-check.sh` enforces it.
- Shared host code (server page, brain setup, settings, pairing, updates) lives in commons `bot-host` and arrives only through the pin. Fix it there once; never copy it here.
- Vendored snapshots from commons `spec` are definitions and fixtures, never host code, and carry a drift check.
- Pin `maipai-bot-host` in `host/pyproject.toml` to the 40-character commit of a tag, and name the tag in a comment on the same line (a tag can move, a commit cannot): `"maipai-bot-host @ git+https://github.com/getmaipai/commons@<commit>#subdirectory=bot-host",  # pinned to the commit of tag bot-host-vX.Y.Z`. A bare tag URL fails `boundary-check.sh`.
- No em dashes, no filler vocabulary. American spelling. Every error message says what went wrong and what to do.
- Every feature has a body half (the robot and the host, always here) and a brain half (own model or a Home adapter). A missing brain half hides the feature.
- An optional feature that is off costs no memory and is not imported.
- Never commit keys, tokens, real names, real addresses or LAN IPs. Examples use 192.0.2.x and example.com.

## Commons first
Every MaiPai bot follows one design, one set of standards and one machinery; each bot has its own ingredients. The deciding question for any new code, page or doc: **is it bot-neutral and reusable by another bot?** If yes, it goes into commons `bot-host`, even when this bot's hardware is the only one that can run it today; each bot declares what it implements and a later bot switches it on. If it is specific to this robot (hardware, firmware, robot SDK, this bot's own wording), it stays here. This covers the dashboard, code, README and docs.
- Checklist before writing code here: (1) does the pinned `maipai_bot_host` already have it? (2) is it bot-neutral and reusable by another bot? If yes to 2: commons worktree, tests, `bot-host-vX.Y.Z` tag, bump the pin here. A body-specific part stays here as a seam the shared code calls.
- Declare capabilities in `BotIdentity(capabilities=frozenset({...}))`; shared code asks `capabilities.supports(name)`, and a shared page hides a feature with `capabilities.when_supported(name, html)`. The names are the registry `capabilities.KNOWN`: camera, canned_clips, child_gate, egress_guard, health_panel, motion, own_brain, persistent_journal, resource_guard, speaker_id, wake_word. A capability need not be built yet to be declared or opted out of; a new name goes into the registry in commons first.
- Docs: shared user and dev pages live in commons `bot-host/docs` with `@@bot@@` and `@@command@@` tokens; this repo keeps only pages true for this robot, under other names. The README keeps the shared skeleton (what it is, install, start, where things are).
- Packages follow the shared contract in `bot-host` (0.15.0 and later): describe each as a `maipai_bot_host.packages.PackageSpec`, and a test calls `packages_contract.assert_contract(specs, source_root)` (it runs `check_package` on each).
- `check.sh` also runs `python -m maipai_bot_host.drift_guard` (rule: commons `docs/dev/shared-dashboard-code.md`): a module with the path or the dashboard or settings role of a shared one fails unless `docs/design/shared-code-allow.txt` lists it with a reason. A robot block above the search field goes through `seams.set_left_top`, never a second left column. Both bots pin the same `bot-host` tag.
- `scripts/boundary-check.sh` fails only on a file whose path matches a shared module (`scripts/shared-modules.txt`) or page (`scripts/shared-docs.txt`). Old copies wait in `docs/design/boundary-debt.txt`; it only shrinks.
- `scripts/cloud-label-check.sh` fails when "Cloud" is a brain-option label here; only the `uses_cloud_service` flag and its notices may say it (leftovers: `docs/design/cloud-label-allow.txt`).

## Who does the work
Owner routing: edits go to API workers and Codex first, then the local coder, then a Claude subscription session. A Claude agent is never the first choice for edits, test fixing or builds. A decided change of at most three files with a test that can fail is edited by the session that holds the context.
Workers are one-shot: put the full scope, the files they own, the stop point, the tests and the done criteria in the launch brief. Workers commit by file name and never push. One worker per disjoint file set.

## Commands
- `bash scripts/install-hooks.sh` sets the repo-local hooks path (once per clone).
- `bash scripts/fresh-check.sh` says in one line whether this checkout is current; `check.sh` runs it first.
- `bash scripts/check.sh` is the full gate (hygiene, boundary, lint, secrets, docs grade, indexes). It runs no tests. Bot-only gates go in `scripts/check-extra.sh`.
- `bash scripts/verify.sh host|docs` proves a change: one result line, the exit code is the verdict, the log is `.runs/verify-<mode>.log`. Name the mode in the `Test:` line. A bot adds a mode with `scripts/verify-<mode>.sh`.
- `bash scripts/land.sh` lands your committed branch on `origin/main` (rebase, push, one line). `bash scripts/gitx.sh <args>` is git with the https env named by `MAIPAI_GIT_ENV` applied.
- `bash scripts/run-bg.sh NAME -- cmd...` runs a long command with output in `.runs/NAME.log`; `--wait NAME` blocks until it ends. Never poll with a sleep loop.
- `bash scripts/timeout.sh SECS cmd` stands in for a missing `timeout`.
- `bash scripts/repo-map.sh` and `python3 scripts/make-script-index.py` regenerate the repo and script indexes; the pre-commit hook does it too.
- `bash scripts/sync-bot.sh --check` (from commons `bot-template/`, pass this repo) shows drift from the template; `--apply` takes the fix.

## Working economically
- Read `docs/design/INDEX.md` and the one file for your slice; do not grep or read the whole tree.
- Do not paste build output, test logs or diffs into a message; give the path.
- Write results to `.runs/<slice>.result.md` (15 lines) and reply with one line.
- Stop after three failed attempts at the same step and report; do not widen scope.
- Use scripts for anything deterministic; use a model only for judgement.
- Never run two writers on the same files; own your directory.
- Keep this file under 100 lines; move detail to `docs/design/`.

## This robot
This repo contains the MaiPai body for Reachy Mini Wireless. The Python package is `maipai-reachy-mini`; its module is `host/maipai_body`, and the installed command is `reachy-mini`. The body adapter lives in `host/maipai_body/bodies/reachy_mini/`.

Reachy Mini Wireless has a Raspberry Pi Compute Module 4 and a battery. The optional Reachy Eyes LED board connects by USB. The host body half and robot integration live here. The brain half is a local model or a MaiPai Home adapter. See [design notes](docs/design/decisions.md) and [the user guide](docs/user/index.md).

Robot-specific commands:
- `reachy-mini run` starts the host.
- `scripts/install-reachy.sh <host> <wheel-path>` installs a built release over SSH. The release wheelhouse and SHA-256 files must sit beside the wheel. Set `MAIPAI_REACHY_HUB_ADDRESS`, `MAIPAI_REACHY_ROUTER_ADDRESS`, and `MAIPAI_REACHY_SUBNET` first.
- `scripts/install-reachy.sh --dry-run <host> <wheel-path>` prints the planned remote actions and checks those network settings.

Two parts (decision 0005): **MaiPai Agent** (`agent/`, works today, tested on a robot) and **Mini AI and your own AI** (`host/`, not available yet, untested; there is no product called "MaiPai Local"). Never describe them as available. Every such page keeps its "Not available yet" notice. Never publish a Local release (tag, wheel, GitHub release) until the owner has seen it work and added the tag to `release-approval.txt`; `scripts/publish-release.sh` enforces it. MaiPai Agent's install instructions are public. Developer docs have three sections: `docs/dev/stock-robot/`, `docs/dev/agent/`, `docs/dev/local-ai/`.

The agent on a robot: read `docs/dev/agent/design-lessons.md` before changing `agent/agent_service.py` (volume resets to 62, the clock can jump at boot, the sound card is shared, wake takes 10 to 17 s, knock-to-sleep failed). Known open problem: the eyes board freezes and needs a 2 minute power-off, reported as [reachy-eyes#3](https://github.com/brainwavecollective/reachy-eyes/issues/3). Deploy and test recipes: the `reachy-robot` skill (`.claude/skills/reachy-robot/`). Prove every MaiPai Agent change on a real robot before saying it works, and keep the robot and `agent/` identical: `bash scripts/robot-drift.sh` checks it.
