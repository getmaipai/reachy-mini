# Design decisions

This page records repo-level choices for MaiPai for Reachy Mini.

## 2026-12-08: Keep the repo independent

This repository was cut from a sibling robot repository with history on 2026-12-08. Keep Reachy-specific work in this repo. Do not import another robot repo or MaiPai Home, and do not add runtime calls or submodules to them. The boundary check enforces this rule.

## 2026-12-08: Use the shared host package

Shared host framework code comes from `maipai-bot-host`, pinned in `host/pyproject.toml` to a commons bot-host version. Changes to shared pages, pairing, settings, and host behavior belong in commons `bot-host`; do not copy that code into this repo.

## 2026-12-08: Keep Python

The Reachy body app and host use Python. Keep the robot adapter behind the body's existing interface so optional hardware and AI features can remain unloaded when they are off.

## 2026-12-09: Ship an interim companion kit outside the host

Our goal is a robot that runs on 100% local AI. Until the MaiPai brain runs on the robot, `spark/` is the script we use. It starts Pollen's chat app at boot. It puts the robot to sleep after 10 quiet minutes and wakes it on "Hey Reachy". It also drives the Reachy Eyes board and sets the speaker volume at boot and after each wake. It lives outside `host/` because it is not clean-room (it imports the eyes creator's library) and its chat is cloud-based. It changes none of Pollen's software. The wake word model is non-commercial (CC BY-NC-SA 4.0) and is downloaded at install, never committed. The eye behavior it uses is recorded in [the eye behavior map](../dev/agent/eyes-behavior-map.md), which the host's own eyes client should match. Delete the kit when the local brain replaces it.

## Body and brain scope

The body half includes Reachy hardware access and the host-to-robot path. The brain half is a local model or the MaiPai Home adapter. Reachy Mini Wireless uses a Raspberry Pi Compute Module 4 and battery. The optional Reachy Eyes LED board connects over USB.

## 2026-12-09: name the parts and hold the full release

The repo has two named parts: MaiPai Spark (`spark/`, the interim kit, works today) and Mini AI and your own AI (`host/`, the full local AI, not available yet). Every page about these options carries a "Not available yet" notice. No host release is published until the owner has seen it work and added the tag to `release-approval.txt`; `scripts/publish-release.sh` enforces it. Developer docs are split into the stock robot, the MaiPai Agent and local AI. See [decision 0005](../decisions/0005-name-the-parts-and-hold-the-full-release.md).

## 2026-12-10: Commons first

Owner rule: every bot follows one design, one set of standards and one machinery; each has its own ingredients. A capability built here that another bot's hardware cannot run yet still goes into commons `bot-host`; this bot declares what it implements in `BotIdentity.capabilities`. Only body-specific code (Reachy hardware, the robot SDK, this bot's own wording) stays here. The rule is the "Commons first" section of `AGENTS.md`, and `scripts/boundary-check.sh` fails on a file that copies a shared module or docs page. Found on first run: six modules (the settings server, keys, local guard, QR page, seams, tier 1 words) that commons `bot-host` 0.11.0 now owns, and three docs pages that are copies of shared pages. They are on `docs/design/boundary-debt.txt` and leave when this repo's pin moves to 0.11.0 or later. Open: `.gitleaks.toml`, `CLAUDE.md` and `scripts/check.sh` here are newer than the template and sit in `.bot-template-ignore` until they are backported to commons `bot-template`.

## 2026-12-10: Pin by commit, no "Cloud" label

The template now pins `maipai-bot-host` to the 40-character commit of a tag with the tag named in a comment on the same line (this repo already did), and `boundary-check.sh` refuses a bare tag URL. New `scripts/cloud-label-check.sh` (called from `scripts/check.sh`) fails when "Cloud" is a brain-option label; it passes here. The 0.17.0 modules that duplicate commons are on `docs/design/boundary-debt.txt` until the pin moves.

## 2026-12-15: Mini AI and your own AI reads the shared handling report (bot-host 0.27.0)

Fall, posture and fast-movement handling is one definition in commons (`maipai_bot_host.presence.handling`), and the shared run loop now reads it in place of the bare motion state machine, so `host/` carries no copy and no local threshold. A fallen body stops tracking, goes limp (`HeadActuator.disable()`), comes back on `enable()` when upright, and says one help line per fall. A carried body keeps the existing lift hold. No head angles are passed: whether the Reachy IMU sits in the body or the head is not confirmed on a unit, and that check is open. A robot with the sensor in a moving head gives `head_rpy` to the loop. The help clip `line.help` is not in the offline bundle yet, so the line goes through the hub voice and is silent when the hub is out of reach. Thresholds are unmeasured defaults. Mini AI and your own AI is still not available; nothing here was run on a robot.

