---
title: "Dashboard gap audit and build plan"
type: reference
audience: developer
---

The Reachy dashboard on port 8650 is the shared server plus two Reachy pages. Settings answers 403 because the server binds the LAN address and trusts only loopback. Voices, Status and the rest answer 404 because the server forwards only `/settings` to the shared backend. Most fixes are wiring.

> **Not available yet.** This page is about MaiPai Local. It is not ready and has not been tested on a robot. What works today is [MaiPai Agent](../../dev/agent/index.md).

## What the live dashboard does

Crawled with curl from the Mac Studio on 2026-12-11 against its LAN address (written `http://192.0.2.10:8650/`; deployed `deab7bf2-dirty`, bot-host 0.24.0).

| Path | Status | Note |
|---|---|---|
| `/`, `/brain` | 200 | Telemetry page and the Stock or Local Mini switch |
| `/static/dashboard.css`, `/static/dashboard.js`, `/assets/brand/maipai-brand-icon.png` | 200 | |
| `/api/state`, `/api/primitives`, `/events`, `/api/brain` | 200 | `/api/state` says `connected: false`, age 3.3 hours; `/api/brain` says "The robot did not answer. Check it is awake, then reload this page." |
| `/settings`, `/settings?q=`, `/api/reachy-mini/settings` | 403 | `{"error": "Open this page on the host computer to change settings."}` |
| `/voices`, `/home`, `/people`, `/health`, `/pairing`, `/logs`, `/updates`, `/gestures`, `/clips`, `/wifi`, `/journal`, `/languages`, `/quiet`, `/personalities`, `/apps` | 404 | `{"error": "not found"}` |
| `/api/reachy-mini/voices`, `.../health`, `.../brain`, `.../phone-link`, `.../wakeword`, `.../qr` | 404 | Same text |

Links on `/` and `/brain`: the logo, four sidebar items, four phone-bar items and the search form all point at `/settings` (403). Nothing links to `/brain`.

## Why it fails

- **DONE R1, Settings bind.** `host/maipai_body/reachy_dashboard/__init__.py` binds `0.0.0.0`; verify current loopback admin behavior after re-crawl.
- **DONE R2, routes forwarded.** The server forwards `/api/reachy-mini/` and `/health` through `settings_prefixes`. Re-crawl to establish current page status.
- **DONE R3, backend wiring.** The dashboard uses the body settings hooks and `/health` route. Re-crawl to confirm current page status.
- **R4, voice list.** The shared picker lists downloadable local voices. Stock has nine fixed voices that belong to a personality; Mini has its own list. Neither has an adapter.
- **R5, no capabilities.** `BotIdentity.capabilities` is empty, so every `when_supported` feature hides.
- **R6, the robot.** It was not answering (`dashboard.log`: lost `ws://reachy-mini.local:8000/ws/sdk`, timeout on port 7860). This is separate from the page defects.

## What exists and what StackChan has

**Shared package (pinned 0.24.0).** Routes under `/api/reachy-mini/`: qr, wakeword (word, clip, train, install, clear), interpreter, web-search, voices (download, stop), voice/test, smarter-understanding, recent-chats, chat-memory, language-coach, health, brain (wizard, mini-ai, install, apply, test, update), phone-link, service/keep-running. Also the `/health` page, the brain wizard page and `host_update`. We load all eight shared settings modules. Capabilities `KNOWN`: eleven, we declare none. The shared package has no module for people, quiet mode, journal, gestures, Wi-Fi or language Understand and Speak.

**StackChan: not read.** Its column is removed until the repository is inspected.

## Gap table

| Page | Shared | Reachy now | Cause | Owner | Fix |
|---|---|---|---|---|---|---|
| Home card | yes (inferred) | state only | broken (403) | R1 | here | Slice 1 |
| Settings shell | yes | yes | broken | R1 | commons + here | C1, slice 1 |
| AI and brain | yes | yes | `/brain` works, orphaned | R1, R3 | here | Slices 1, 2 |
| Voices | yes | local only | broken (404) | R2, R4 | here | Slices 2, 4 |
| Status and health | yes | yes | missing | R2, R3, R5 | here | Slices 2, 3 |
| System, phone link | yes | yes | broken | R1, R3 | here | Slice 2 |
| Wake word | yes | yes | locked | R3 | here | Slice 2 |
| Interpreter, coach, web search | yes | yes | broken | R2, R3 | here | Slice 2 |
| Updates | yes | `host_update` | missing | no route | here | Slice 6 |
| Pollen app: personalities, gestures, clips | no | no | missing | none | here | Slice 5 |
| Wi-Fi, journal | partly | no | missing | none | here, C5 | Slice 6 |
| Language Understand, Speak | no | no | missing | design only | C4, here | Slice 7 |
| Quiet card, commands, People | no | no | missing | design only | C4, here | Slice 8 |

## Build plan

The repository currently has no `dashboard-crawl` verify mode. Re-crawl with the existing dashboard manually and add a supported verify mode only in a code change. **Contract:** JSON tests on the fake dashboard. **Look:** the coordinator takes screenshots at 1280 and 390 pixels wide in the built-in browser and saves them in `.runs/`.

**Here**

1. Bind `0.0.0.0` so loopback gets admin; add a Brain link on the AI page. Proof: `/settings` 200 on `127.0.0.1`, 403 JSON from the LAN address.
2. Set `settings_prefixes=("/api/reachy-mini/", "/health")`; move the `app.py` wiring (health, phone link, wake word, interpreter, coach, service state) into one function both servers call. Contract: every `/api/reachy-mini/...` string in the rendered settings page is non-404.
3. Declare `motion`, `camera`, `health_panel`; `/health` renders. Contract: `capabilities.supports` for each.
4. Voices: a `voice_picker_factory` with Stock (nine voices, read-only, no downloads) and Mini (the front's list). Contract: `view()` for stock, mini and none.
5. Pollen panel over `app_endpoint._call` (port 7860): personalities, gestures, clips, language, read first. Contract: fake RPC plus the offline message.
6. Wi-Fi, journal and updates panels.
7. Language Understand and Speak fields (`language-switching-design.md` section 10), after C4 lands the spec fields. Until then a read-only status line.
8. Quiet card, spoken commands, People: each stays hidden until its body half exists and a capability is declared.

**Ask commons (proposals only)**

- **C1.** Token login in `DashboardServer`, as `SettingsServer` has, so a phone can open Settings. Fold in BH-F4 to BH-F6 from `bot-host-findings.md`.
- **C2.** Route every `<api_prefix>/*` path and `/health` to the settings backend by default, with a test that fails when a shared page calls a path that 404s.
- **C3.** A voice-picker seam for fixed, per-personality voice lists; the BH-F7 options seam for `/brain`.
- **C4.** New `KNOWN` names (`quiet_mode`, `people_memory`, `spoken_commands`, `language_policy`) with shared pages behind `when_supported`; spec fields `understand_mode`, `understand_langs`, `speak_mode`, `speak_langs`.
- **C5.** Shared journal and logs pages driven by `persistent_journal`.

## Scope decision (2026-12-14)

The dashboard covers what is built, not every feature another bot has. Added: `/robot` (MaiPai Agent status, mode and six kit settings) and the brain page now changes MaiPai Agent's mode with it. Slices 4 to 8 wait until their features exist. How to run it: [Run the Reachy dashboard](../../dev/agent/dashboard.md).

## Current gaps added after review

| Area | Current state | Next proof |
|---|---|---|
| Dashboard routes and bind | Slices 1 to 3 are implemented: bind `0.0.0.0`, forward `/api/reachy-mini/` and `/health`. | Re-crawl after any route change. |
| Apps | `/apps` remains unimplemented. | Install, launch, stop and return flow. |
| Resources | No disk usage or per-app cost view. | Show measured before/after disk and launch memory floor. |
| Analytics | Dashboard switch exists and is off by default. Mode-switch hook may reset it. | Preserve the setting across mode changes. |
| Hearing controls | No local hearing/microphone controls are indexed here. | Show permission, microphone off and camera off states. |
