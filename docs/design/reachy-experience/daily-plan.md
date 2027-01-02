---
title: "Daily plan: a fully local Reachy that matches the stock one, one slice at a time"
type: reference
audience: developer
---
# Daily plan: a fully local Reachy that matches the stock one, one slice at a time

Forty-one Reachy slices (the number 40 is unused) and eleven Home-track slices, each one day, one deploy command and a proof of five minutes or less. The robot runs the body only. Stock stays the baseline, Local Mini and Own come quickly, and Home carries full parity, built mostly in the Home repo.

> **Not available yet.** This page is about MaiPai Local, the full local AI for Reachy Mini. It is not ready and has not been tested on a robot. What works today is [MaiPai Agent](../../dev/agent/index.md).

This plan replaces the build order in the [build and prove plan](build-and-prove-plan.md) and folds in the [lessons learned](lessons-learned.md), [Pollen's local post](pollen-local-blog-guidance.md), the [Microduck comparison](microduck-comparison.md) and the [prior art](prior-art.md). Status per behavior lives in the [parity scoreboard](parity-scoreboard.md). Short names: `H/` is `host/maipai_body/`; `BH/` is commons `bot-host/src/maipai_bot_host/`; `HOME/` is the `home` repo; ids such as C04 are [experience map](experience-map.md) rows, `CR-n` [code review](code-review.md) findings, `AU6` or `L-MD-46` lesson keys, `MDnn` Microduck items, `Rn` rows of Pollen's guidance table; `Hn` are Home-track slices and `Cn` proposals to the bot-host team.

## The four brain options

Four products for one body, chosen on the dashboard. What separates them is the product, not the model size.

| Option | Purpose | Guaranteed | Not guaranteed | Where the user sees it |
|---|---|---|---|---|
| Stock | Use the robot as shipped: Pollen's app and its hosted realtime service, unchanged. The baseline | The stock experience, Pollen's voices and tools | Privacy: with `uses_cloud_service` true, conversations go to Pollen's service, outside the home | Brain page: Stock, with the privacy notice and the Hugging Face sign-in it needs |
| Local Mini | Prove local works, quickly; enough for simple permanent use | Talk, short answers, emotions and dances, sleep, volume, time, idle, the conduct floor; nothing leaves the home except an optional minimal web search | Pictures, memory, personalities, other languages, Pollen's voices | Brain page: Local Mini, its tier, and the basics list with its last proof result |
| Own | Your own local AI, no hub | The body works with any OpenAI-compatible model, speech-to-text and text-to-speech endpoints | Anything your stack lacks: no tool calls means no emotions on request | Brain page: Own, a Test button per endpoint (bot-host has it) and what your stack lacks |
| Home | The whole stock experience and more, ready to go | Full parity, plus people, per-person memory, child and teen gates, household features | Needs a MaiPai Home hub on the network | Brain page: Home, tagged Needs MaiPai Home |

## Decisions taken

| # | Question | Decision | Why | Undo |
|---|---|---|---|---|
| 1 | Wake word while awake | Only from sleep; the session stays open after a wake, as stock does | C01; MaiPai Agent already works this way | Host setting `session.wake_every_turn` (slice 32) |
| 2 | Wake tone | Pollen's tone plays again; our ready chime stays | Parity (T01, W01); the mute edits Pollen's file through hard links (CR-5, CR-26) | `bash scripts/spark-deploy.sh --rollback` |
| 3 | Emotion sounds in chat | Silent, as stock (U03); sound with the move is an option, off | Parity first | Host setting (slice 30) |
| 4 | Boot | Asleep and silent (B03); boot to chat stays a setting | Parity; removes the crash re-wake (CR-35) | `KIT_BOOT_TO_CHAT=1` |
| 5 | Where things run | The robot's Compute Module 4 runs the body only: the daemon, motors, capture, eyes, cues, clips, wake word and watchdogs. The host, dashboard server, local voice detection, wake word and tier 0 stop spotter run on the robot; conversation models run on a nearby computer (or, with Home, beside the hub) | Owner rule; the local audio footprint is unmeasured and must be qualified before setting a budget | None: an owner rule |
| 6 | Stock option | The shared brain kind `stock`, released in `bot-host-v0.17.0` (commit `fdfff4bdc2ce13b908997c78f7e3143ca0f8ea33`; `v0.16.0` first had it but its `identity.py` still carried a "Cloud" example label). A body declares `BotIdentity.stock_brain=StockBrain(label, description, uses_cloud_service, needs_account)` (for Reachy: true, Hugging Face); the kind is `"stock"` in `brain_kinds.py`. The consent record is not built yet: see C2 | One label for every bot; owner ruling: "Stock" everywhere, no legacy alias | none needed |
| 7 | Local Mini | The catalog install from bot-host (`BH/brain_setup/catalog.py`), any of its four tiers, on the nearby computer; a labeled interim front lets Pollen's app talk to it | Quickest proof of local: Pollen's app unchanged kept all 17 tools at 0.86 s measured (L-04-01, CL5) | Point Pollen's app back at its hosted service (slice 12) |
| 8 | Own | bot-host's existing Own mode (`apply_own` in `BH/brain_setup/modes.py`) driving our host on the nearby computer | It exists; the body half is the work | Brain switch |
| 9 | Home | The brain half of the stock product layer is built in the Home repo (H1 to H10); Reachy builds the body half and consumes it | Owner: full parity is Home's job | none needed |
| 10 | Safe fallback | If the chosen brain is down or lost, the robot plays a canned clip, shows it on the eyes and keeps looking; it never moves to Stock on its own. Automatic fallback is an opt-in box, off | Privacy (org PRIVACY.md) | Tick the box |
| 11 | Auto-sleep and greeting | Keep 10 quiet minutes (X05) and the quiet start (X03) | Owner choices in MaiPai Agent; DL-9 | `KIT_AUTO_SLEEP_MIN`; profile greeting |
| 12 | Wake word model | Measure bot-host's sherpa-onnx spotter against the Stack's `hey-maipai-v2` head; ship the better | The MaiPai Agent model is non-commercial (WK4) | The MaiPai Agent model stays until slice 24 passes |
| 13 | Root on the robot | One root-owned helper with fixed subcommands replaces the broad `NOPASSWD` grant | Our temporary grant (SP3) | The owner approves a new helper version |
| 14 | Commons work | Shared pieces are built once in commons with a capability name from the commons registry; the stream that owns bot-host goes first, and ours go to it as proposals. We edit no commons file | Org rule: one definition, one place | none needed |
| 15 | Pins | Pin bot-host by commit hash with the tag in a comment on the same line, as `host/pyproject.toml:10` already does | The bot-host team's rule; C13 is resolved: the template's `AGENTS.md` changes to this form (commons-first session) | none needed |

## In flight elsewhere

A separate stream owns the shared bot framework. Its plan is `HOME/.claude/worktrees/intelligent-kilby-242e7d/data-scratch/reports/bot-shared-framework-plan-2026-12-08.md` (phases 0 to 8), worked in the sessions named "Bot repo refactoring history", "bot-host dashboard: finish 0.10.1, Reachy, StackChan" and "Shared bot framework: slice 4 and beyond", plus a settings session and a commons-first session. We read the repos and send proposals through the owner.

| What that stream owns | State on 2026-12-10, from the repos and its reply | Our gate |
|---|---|---|
| Phase 3: brain, brain setup and the Mini install, config, speech, identity, supervisor | Done through `bot-host-v0.9.1` (commons `bot-host/CHANGELOG.md`); health is listed and not in bot-host yet | Slice 28 |
| Phase 4: dashboard shell, then the settings server and pages | Shell finished in `bot-host-v0.10.1` (commit `79a64d6`, 2026-12-09). Since then released through `bot-host-v0.17.0` (commit `fdfff4bdc2ce13b908997c78f7e3143ca0f8ea33`), which carries the `stock` kind. The consent record (`[stock]` table) is not built yet; the settings session has its spec and tests | Slice 27b |
| Capability names | The commons-first session registers `resource_guard`, `persistent_journal`, `health_panel`, `egress_guard` and the existing `canned_clips`, validated against a registry; declaring a name lets a bot opt out and lets shared pages hide the feature | Every flag in this plan |
| StackChan on the pin | Commit `cf31ced2` on StackChan's `origin/main` pins `79a64d6` (`host/pyproject.toml:14`); its `AGENTS.md:9` already says shared host code comes only from bot-host. Left: the bump to `v0.17.0` and the Stock rename (C12), which the settings session does with that adoption. The stream reports GitHub's StackChan diverged from that origin; not checked here | None: this plan schedules no StackChan slice |
| Phase 5: Reachy from the template, three brains; phase 6: template re-applied | Not started; `bot-template/` has no tag | Slices 27a, 41 |

The bot-host `README.md` still says "packaging only"; the code says otherwise (about 21,000 lines at `v0.10.1`).

**Rule before any commons or Home work.** Run `git fetch` in that repo, read `git log origin/main` for the files a slice names, and list its open worktrees. On any overlap the other stream wins: our proposal waits, and the Reachy consumer waits on its gate. Files in flight today, never touched by us: `settings_server.py`, `settings_ui_p_qr.py` and every `settings_*` file; `identity.py`, `seams.py`; `bot-template/files/AGENTS.md`, `README.md`, `scripts/boundary-check.sh` and their tests.

## State of centralization

Lines of Python on StackChan's `origin/main` and in this worktree, against bot-host `v0.10.1`.

| Module | bot-host | StackChan | Reachy | Verdict |
|---|---|---|---|---|
| `speech/` (wake, spotter, barge-in, capture, offline clips, fallback lines, engines) | 5,868 | none | none | Already central |
| `brain/`, `brain_setup/` (Mini catalog, Own and Home modes, local tools, web search gate) | 4,772 | glue: `brain_adapter.py` 83, `brain_page.py` 26 | glue: `brain_adapters.py` 90, `brain_page.py` 26 | Central; glue duplicated |
| `hal/` body seam; `i18n*` | 548; about 9,000 | overlays 371 | overlay 58 | Central; overlays to delete |
| Dashboard server and static page | `dashboard_shell.py` 67 | 711 | 529 | Duplicated; phase 4 |
| Settings server, page, shell | none | 3,811 | 982 | Duplicated; phase 4 |
| `link/` (hub channel) | none | 3,405 | 3,090 | Duplicated; with the Home path |
| `host_update.py`, `host_release.py` | none | 356, 276 | 356, 276 | Duplicated, same size; C10 |
| `health.py` | none | 144 | 133 | Duplicated; phase 3 |
| `presence/`, `expression/`, `moves/`, `measure/`, `indicator/`, `initiative/`, `run_loop.py`, `selftest/` | none | 2,601, 2,223, 862, 4,463, 693, 513, 1,996, 661 | 2,012, 2,090, 862, 4,463, 693, 513, 1,997, 350 | Duplicated runtime; hoist after phase 4 |
| `bodies/` | none | 27,998, including a stale `reachy_mini` copy | 2,314 | Per body |
| StackChan unit pieces; Reachy's `spark/`, eyes board, antennas | none | StackChan-only | Reachy-only | Stay |

## Shared pieces

| Piece | StackChan today | Reachy today | Must live in | Work | Tag or proposal | Reachy slice |
|---|---|---|---|---|---|---|
| Dashboard server and static page | `dashboard/`, `static/dashboard.*` | `H/dashboard/` | `BH/dashboard/` | Phase 4 (theirs) | In `v0.17.0` (shell since `v0.10.1`) | 26 |
| Settings server and pages | `settings_*.py` | `H/settings_*.py` | `BH/settings/` | Phase 4 (theirs) | after `v0.11.0` | deferred |
| `stock` brain kind with notice and consent | factory-service route in `BH/brain_route.py` | none | `BH/identity.py` (`stock_brain`), `BH/brain_kinds.py` | Released; the consent record is queued with the settings session | `v0.17.0` (consent: a later tag) | 27a, 27b |
| Parity scoreboard format, counter, shared-piece guard | `scripts/boundary-check.sh` (older) | `scripts/boundary-check.sh` | `spec/parity/`, `spec/shared-pieces.json`, `bot-template/files/scripts/` | Write new, extend | C1 | 1 (interim), 41 |
| Resource guard, egress allow-list, journal policy | `logging_setup.py` | `H/logging_setup.py`, `scripts/robot-conf/maipai.nft` | `spec/body/`, `spec/privacy/`, `BH/guards/` | Write new | C3 | 8, 9, 13 (interim), 41 |
| Local Mini tiers, models, tools, update path | `docs/user/choose-a-brain.md` | none | `BH/brain_setup/tiers.json` inside bot-host, read by `catalog.py` (moves to commons `spec` only if the Stack needs it) | Extend; queued with the settings session | C4 | 7 |
| Canned clips: ids, pools, rendering | turn glue, `phrase_packs.py`, firmware lines | `H/link/offline.py` | Already central: `BH/speech/offline_clips.py`, `offline_clips.json`, `clip_render.py` | Reuse | `v0.10.1` | 22, 40 |
| Rediscovery of the brain computer | `discovery_advert.py`, `host_address.py` | `H/link/discovery.py` | `BH/pairing/discovery.py` | Hoist and merge | C5 | 25 (interim), 41 |
| Conduct floor and the minimal Mini tools | `host/personas/` | `host/personas/` | `spec/conduct/floor.json`, `BH/brain/mini_personality.py`, `BH/brain/local_tools.py` | Extend | C6 | 21 |
| Persona profiles and the tool registry | none | none | `BH/brain/profiles.py`, `BH/brain/tool_registry.py` | Write new | C7 | 30 |
| Duck on onset, sound sentry, cue table, sound catalog format | `scripts/render-unit-sounds.py` | `sound-catalog.md` | `BH/speech/`, `BH/cue_sounds.py`, `spec/sound/` | Extend | C8 | 32 |
| Gesture picker (off the robot) | none | none (stock in Pollen's app) | `BH/expression/gestures.py` | Write new | C9 | 30 |
| Signed host updates and release scripts | `host_update.py`, `host_release.py` | same, plus `scripts/*release*.sh` | `BH/host_update.py`, `bot-template/files/scripts/` | Hoist from Reachy | C10 | 42 |
| Health document, heat and battery readers | `health.py` | `H/health.py` | `BH/health.py` | Phase 3 or C11 | C11 | 28 |

**Reachy-only, and why.** The MaiPai Agent kit and its evolution, the body agent (`spark/`): it drives Pollen's daemon and app. The Reachy Eyes board driver: a USB board only Reachy carries. Antenna touch numbers. The `nft` apply step on Pollen's image (the rules come from the shared allow-list). Pointing Pollen's app at a local front (slice 12) and the interim front itself.

## Shared features and who can use them

Each shared feature has one definition in commons, a capability name from the commons registry (declared through the body plug-in), a default of off with zero imports and zero memory, a contract test with a fake body that supports it and one that does not, and a proof on each real bot that uses it. Names marked "proposed" are not in the registry yet.

| Feature | Commons home | Capability name | StackChan | Reachy | A bot that cannot sees | Slice |
|---|---|---|---|---|---|---|
| Stock brain kind | `BH/brain_setup/modes.py` | `stock` kind, flags `uses_cloud_service`, `needs_account`, `description` | yes | yes | No Stock option | 27 |
| Local Mini tiers | `BH/brain_setup/catalog.py` | built in | all four | all four | n/a | 7 |
| Own endpoints | `BH/brain_setup/modes.py` | built in | yes | yes | n/a | 23 |
| Resource guard | `BH/guards/resident.py` | `resource_guard` | no: firmware unit | yes | "Not checked on this body" | 9, 41 |
| Egress guard | `BH/guards/egress.py` | `egress_guard` | host side | robot and host | Host-side check only | 13, 41 |
| Persistent journal | `BH/guards/journal.py` | `persistent_journal` | no: firmware | yes | Host logs only | 8, 41 |
| Health panel | `BH/health.py` | `health_panel` | yes | heat; battery "probe pending" | The panel hidden | 19, 28 |
| Canned clips | `BH/speech/offline_clips.py` | `canned_clips` | firmware lines | body agent plays the files | Host-side lines only | 22 |
| Rediscovery | `BH/pairing/discovery.py` | `brain_discovery` (proposed) | yes | yes | A fixed address | 25, 41 |
| Conduct floor | `spec/conduct/floor.json` | always on | yes | yes | Cannot be off | 21 |
| Duck, sentry, cue table | `BH/speech/`, `BH/cue_sounds.py` | `speech_duck`, `sound_sentry` (proposed) | yes | yes | Stop word only | 32 |

## Open for the bot-host team

The full proposal list, for the owner to relay. We edit no commons file. Each lands in commons with its own `scripts/land.sh`, routed API worker, then Codex, then the local coder; it is proven by a contract test with fake bodies and by StackChan's test suite against the new tag (the coordinator runs that in a separate StackChan worktree); the coordinator then pins the tag's commit in the Reachy consumer slice.

| # | Proposal and owner session | Files | Contract test | Reuse | Reachy consumer |
|---|---|---|---|---|---|
| C1 | Parity format, counter, shared-piece guard (commons-first session owns `boundary-check.sh`) | `spec/parity/scoreboard.schema.json`, `spec/shared-pieces.json`, `bot-template/files/scripts/parity-count.sh` | A valid board passes; a duplicated shared piece fails | Every bot | 41 |
| C2 | The `stock` kind. Released in `bot-host-v0.17.0` (commit `fdfff4bdc2ce13b908997c78f7e3143ca0f8ea33`): `BotIdentity.stock_brain=StockBrain(label, description, uses_cloud_service, needs_account)`, kind `"stock"` in `brain_kinds.py`. **Open (decided by the bot-host session, not built):** when a bot's `uses_cloud_service` is true, choosing Stock writes `consent_at` and `notice_version` to the `[stock]` table in `robot.toml`; bumping `notice_version` asks again; a bot with the flag false never asks and records nothing. Strings: "Stock: @@bot@@'s own software as shipped.", "Your conversations go to the maker's service, outside your home." (only with `uses_cloud_service`), "Needs your @@account@@ sign-in." (only with `needs_account`) | `BH/identity.py`, `BH/brain_kinds.py`; the consent code and the settings page table | Three fake bodies: flag true (notice and consent shown), flag false (no notice, no record), none (no option) | StackChan, every bot | 27a; 27b for consent |
| C3 | Resource guard, egress allow-list, journal policy behind `resource_guard`, `egress_guard`, `persistent_journal` | `spec/body/resident-budget.schema.json`, `spec/privacy/egress-allowlist.schema.json`, `spec/body/journal-policy.schema.json`, `BH/guards/` | Over budget fails; a body without the name imports nothing | Any Linux body | 41 |
| C4 | Mini tiers as one file the catalog reads, inside bot-host (queued with the settings session); it moves to commons `spec` only when the Stack needs it | `BH/brain_setup/tiers.json`, `BH/brain_setup/catalog.py` | The catalog equals the file | StackChan, Stack preset S1 | 7 |
| C5 | Rediscovery of the brain computer (`brain_discovery`) | `BH/pairing/discovery.py` | A lost advert is found again on a new port | StackChan's host address | 41 |
| C6 | Conduct floor and the minimal Mini tools | `spec/conduct/floor.json`, `BH/brain/mini_personality.py` | Crisis and minor prompts give the floor lines on a fake brain | StackChan, Home (H3) | 21 |
| C7 | Persona profiles and the tool registry | `BH/brain/profiles.py`, `BH/brain/tool_registry.py` | Pollen's Apache-licensed default profile loads unchanged | StackChan | 30 |
| C8 | Duck on onset, sentry, cue table, sound catalog format | `BH/speech/barge.py`, `BH/speech/sentry.py`, `BH/cue_sounds.py`, `spec/sound/catalog.schema.json` | Clips duck within 100 ms, a knock does not; no event within 1.5 s of a cue | StackChan | 32 |
| C9 | Gesture picker on the host computer | `BH/expression/gestures.py` | Same gesture as Pollen's app on 18 of 20 sentences; off means not imported | Any body with a head | 30 |
| C10 | Signed host updates and release scripts | `BH/host_update.py`, `BH/host_release.py`, `bot-template/files/scripts/` | Corrupt artifact, hung health and kill mid-swap roll back | StackChan | 42 |
| C11 | Health document, heat and battery readers behind `health_panel` (if phase 3 does not carry it) | `BH/health.py` | A body without a battery shows no battery field | StackChan | 28 |
| C13 | **Resolved 2026-12-10.** Pin by commit hash with the tag in a comment on the same line; the template's `AGENTS.md` changes to that form (commons-first session). Nothing left for this repo | `bot-template/files/AGENTS.md` | `scripts/boundary-check.sh` accepts the agreed form | Every bot | 3 |
| C12 | The settings session renames StackChan's with its `v0.17.0` adoption. StackChan's "Cloud" label, config value and docs become "Stock": a `robot.toml` migration reads the old value once and rewrites it (no lasting alias), and each bot repo gets a grep test that fails if "Cloud" appears as a brain-option label | StackChan's brain page, config reader, `docs/user/choose-a-brain.md`; `bot-template/files/scripts/` for the shared grep test | The migration rewrites an old file once; the grep test fails on a planted label | Every bot | 27a (Reachy's grep test, `scripts/cloud-label-check.sh` from the template) |

## Home track

The brain half of the stock product layer, built in the Home repo (and the Stack and spec where named), so a Reachy body on Home gets the whole stock experience. Each is a one-day slice in a Home worktree, routed like any slice, proven by Home's own tests and then by Reachy's typed-turn suite against a dev hub (`bun run dev`, never port 8787). A live-hub ship and every `RULES.md` change are the owner's.

| # | Day | What a Reachy body gets | Rows | Found by | Files | Proof | Owner gate |
|---|---|---|---|---|---|---|---|
| H1 | 3 | A robot voice session for Reachy: the purchased-body profile (org PLATFORM.md), Reachy's capability list, the host as a hub sidecar or on the user's computer, warm with a silent request after a restart | U09, C07, C08, C39, C40, C45, C48, W02, S02 | R30, LT2, LT11 | `HOME/backend/src/lib/robotHost.ts`, `HOME/backend/src/routes/turn.ts` | Home's typed-turn suite on a dev hub (`conduct --brain home --only loop`, no robot). The robot conduct proof is slice 29's, day 7 | none |
| H2 | 4 | Stock tool surface for the robot: 17 core tools, descriptions as the rule book, body tools run by the body | U02, U03, U10, C13, C21, C23 to C25, C36 to C38, C41, C47, M05 to M08, K02, VO3, AP2 | C47, R20, ML2, ML3 | `HOME/backend/src/routes/turn.ts`, a robot tool table beside it | `conduct --brain home --only tools` | none |
| H3 | 5 | Stock conduct and length for the robot surface: the default character as a persona preset, the floor | C10, C12, C14, C16, C19, C20, C26 | C10 to C20, ML4, ML9 | `HOME/backend/src/lib/persona.ts`, `composer.ts`, `promptPrefix.ts` | `conduct --brain home --only rules` | Safety floor change |
| H4 | 6 | Stock turn-taking, first half: 32 ms soft end with 1000 ms grace, duck to 25 percent on onset, stop on confirmation | C01 to C05, C09, S05 | R5, R17, LT1, LT7, G8 | `HOME/backend/src/lib/sttSession.ts`, `HOME/backend/src/routes/stt.ts`, the barge path in `HOME/docs/design/full-duplex-speed-2026-11-11.md` | Home's voice-speed bench and typed endpointing proof on a dev hub. The room proof (`robot-room --brain home`) is slice 35's, after slices 32 and 35 on days 9 and 10 | none |
| H4b | 7 | Turn-taking, second half: history truncated to what was heard, repaired after a cut | C06, L03 | LT1, G8 | `HOME/backend/src/lib/sttSession.ts` | Home's history-repair test on a dev hub | none |
| H5 | 7 | Stock initiative: never speaks first, no filler, the goodbye that cannot be interrupted | C29, C30, C33, M04, S03, U07, C31 | U07, MO7 | `HOME/backend/src/routes/turn.ts` | `conduct --brain home --only initiative` | none |
| H6 | 8 | Stock memory semantics on the robot: remember and forget, quiet saves, the memory block | C18, C43 | MR rows, ML9 | `HOME/backend/src/lib/memoryShape.ts` | `memory --brain home` | none |
| H7 | 9 | A camera tool for robot turns, a picture per call after the head stops | K01, C42, C22, U13 | C42, CV4, L-04-21 | `HOME/backend/src/routes/devices` (vision route), `HOME/docs/design/RULES.md` | `conduct --brain home --only camera` | `RULES.md` vision rule |
| H8 | 10 | Voices per character and the languages the Stack hears | C46, V02, V04 | R15, R23, ML1 | `HOME/backend/src/lib/starterVoices.ts`, language settings | `conduct-language --brain home` | none |
| H9 | 11 | Clip and cue rules from Home: offline lines in the household voice, cue phases to the body | X09, X18 | LT5, MD03 | `HOME/backend/src/lib/robotHost.ts`, using `BH/speech/clip_render.py` | `robot-clips --brain home` | none |
| H10 | 12 | Personas and switching: stock profiles as Home presets, a switch restarts the session | C11, C27, C44, V01, V03, C35 | PZ38 to PZ40 | `HOME/backend/src/lib/persona.ts`, `companionPersonality*.ts` | `conduct --brain home --only character` | none |

Stack additions, after day 14: S1, a `mini` preset equal to the catalog tiers with Piper through the sherpa-onnx engine it already runs, Linux and arm64 (one small-model definition for Home and every bot); S2, a `/v1/realtime` route over the Stack's own stages so Pollen's unchanged app can talk to it (CL5, R2, R3), proven by a recorded-event conformance test (G17).

## Compatibility with MaiPai Home

| Need | Stock | Local Mini | Own | Home (Home's choice, cited) | Body side |
|---|---|---|---|---|---|
| Speech in | Pollen's service | Catalog: Moonshine tiny or base | The user's STT URL | Stack STT role (`HOME/backend/src/lib/stt.ts`) | Daemon capture, wake on the robot |
| Speech out | Pollen's nine voices | Catalog: Piper LJSpeech medium (Kokoro, Kitten packs) | The user's TTS URL | Stack TTS, starter and cloned voices (`starterVoices.ts`) | Daemon `play_sound` and the speaker path |
| Turn detection | Service detector | Interim front: soft end plus grace (R5) | Our host's gate | H4 | Energy gate only |
| Tools | 17 core, 4 remote | Catalog's local tools, minimal web search, body tools | Tool calls if the model has them | H2 | Body tools run on the computer through the robot's API |
| Memory | 60-fact file | Not a goal | The user's | H6 (`memoryShape.ts`) | none |
| Persona | Profile files | One default character | The user's prompt | H3, H10 (`persona.ts`) | none |
| Conduct | Prompt text | Floor (C6) | Floor (C6) | Home RULES rule 0, the per-sentence check, H3 | none |
| Vision | One picture per call | Not a goal | If the user's model takes pictures | H7 | Camera through the daemon |
| Wake word | none | Body | Body | Body | The robot (slice 24) |
| Languages | Ten | English | The user's | H8 | none |

## Model and engine ledger

**Stock.** Pollen's hosted models, which Reachy does not run (Pollen guidance section 2). Pollen's app on the robot also runs a Silero detector and a 118 MB gesture model: stock software, outside our budget. Under the interim Local Mini they stay on the robot because the app does; slice 9 measures them, and they stop when Local Mini moves to our host (after day 14), where Pollen's app is stopped.

**Local Mini (the nearby computer).** Nothing runs on the robot. Figures are the catalog's `needs()` in `BH/brain_setup/catalog.py`: the model (`MODEL_MEMORY_MB`) plus 600 MB for speech and 175 MB for embeddings. StackChan's user page shows 175 MB less per tier; the page should follow the code.

| Tier | Model | Hearing, voice | Download | Memory running | Default for | Unloads when idle |
|---|---|---|---|---|---|---|
| Tiny | Qwen2.5 0.5B Q4_K_M | Moonshine tiny, Piper | 0.64 GB | 1.6 GB | Under 8 GB | With C4: after 30 quiet minutes; the 10 to 17 s wake window covers the reload |
| Small | Qwen3 1.7B Q4_K_M | Moonshine base, Piper | 1.57 GB | 3.5 GB | 8 to 15 GB; the tier the proofs run on | same |
| Medium | Qwen3 4B Instruct 2507 Q4_K_M | Moonshine base, Piper | 2.79 GB | 6.3 GB | 16 to 31 GB | same |
| Large | Qwen3 8B Q4_K_M | Moonshine base, Piper | 5.32 GB | 10.3 GB | 32 GB and up, when its first token is within 0.5 s | same |

Defaults follow `recommended_choice()` in the catalog, one tier lower without a GPU or Apple backend. Evidence: StackChan's scores (Tiny 2 of 10, Small 6, Medium 7, Large 7) and CPU runs (0.5 tokens a second on Tiny, 2.3 on Small on a desktop CPU, `stackchan/docs/design/mini-models.md`). The interim front (`huggingface/speech-to-speech`, pinned) uses the tier's own `llama-server` and loads faster-whisper tiny and a Kitten or Pocket voice because it cannot load Moonshine or Piper: a labeled exception, its memory recorded in slice 10, retired when Local Mini moves to our host after day 14. Rejected: Gemma 4 E4B and Qwen3-TTS (no measured reason over the catalog).

**Own.** The user's models; we require only OpenAI-compatible chat, transcription and speech routes.

**Home.** Home's choice, not second-guessed here: the Stack picks by memory tier (`stack/docs/components.md`).

**The robot-resident set.** Only the body and what must run on the robot to work.

| On the robot | Job | Measured | Budget (ours) |
|---|---|---|---|
| Pollen's daemon, Bluetooth and power-switch services | Stock body | 202 MB and 16 percent of one core asleep; 34 MB; 25 MB (2026-12-09) | Stock, watched |
| Pollen's conversation app | Stock, only under Stock and the interim Local Mini | not measured awake | Stock, watched |
| Body agent (today the MaiPai Agent kit): eyes, clips, cues, volume hold, watchdogs, the robot API | Body | 27 MB | 48 MB, 5 percent of one core |
| Wake listener with an energy gate | Always-on wake | 64 MB, 21.6 percent of one core (MaiPai Agent); about 15 ms per 80 ms frame (Pollen's wake PR, L-01-42) | 80 MB, 25 percent |
| Voice detection | Only if slice 9 measures it necessary | Silero about 2 ms per 32 ms chunk (stock doc) | 20 MB, 7 percent, else none |
| Clip pack | Canned lines | about 20 clips of 16 kHz mono | 5 MB on disk |
| Total of ours | | about 91 MB | 128 MB, 30 percent of one core over 60 s, 5 MB; the guard fails above it |

**The brain computer is down, or the robot cannot find it.** First-class cases. The body agent watches the brain's heartbeat; after 3 s of loss it plays the "can't reach my brain" clip once, shows the lost look and keeps looking; it browses for `_maipai-brain._tcp` every 10 s and reconnects to a new address by itself, then plays "I'm back" once. The dashboard shows the outage from the robot's journal when it returns. Slices 22 and 25 prove both.

## How we work each day

1. The coordinator picks the next ungated slices for each free lane and writes each brief from the slice text: scope, owned files, stop point, proof, done criteria.
2. Routing (org rule): a Claude API worker first (`api-worker start`), then Codex, then the local coder (`pi-lane run`), then a Claude subscription session with a written reason. A decided change of at most three files with a test that can fail is edited by the session that holds the context. Workers commit by file name and never push.
3. The coordinator reads the diff, runs the offline tests, deploys with the slice's one command, runs the proof once per option it touches, and keeps the result lines. Robot deploys and proofs run there because they need the robot and the SSH key.
4. Scoreboard update in the same commit, then `bash scripts/land.sh`. A failed proof means rollback the same day.
5. After landing, run `bash scripts/status-push.sh <the slices worktree>/.runs/proofs.tsv`, then push `.runs/status/current.json` to the build status page (`ArtifactData set`, collection `data`, doc `status`, url in `scripts/status-url.txt`). The owner watches that page.

**A slice** is at most one working day, best 2 to 4 hours, owns files no other slice touches that day, deploys with one command, is proven by a script of 5 minutes or less (one option per run; a known long-run risk gets a short stress proof plus a watchdog that logs it in normal use), has a one-command rollback, leaves the robot working under every option it had, and never needs a later slice. A gated slice starts only when its tag exists; until then the lane takes the next ungated slice. An interim copy of a shared piece needs a named removal slice and a drift check.

**Deploys.** Robot files: `bash scripts/spark-deploy.sh` (slice 2), `--rollback`, `--undo <hook>`. The host and the Mini install on the nearby computer: `bash scripts/host-deploy.sh <part>` (slice 3), `--rollback`. The interim front: `bash spark/route-a/serve.sh start|stop` (slice 10).

**Integration proofs are gated.** A proof that needs a Home-track slice and a Reachy slice together (robot conduct on Home, the room on Home) runs only on the day both have landed and belongs to the later slice; the earlier slice proves its own half alone (a dev hub for Home, the fake body for Reachy). Slice 4 starts after slice 2 the same day, because it uses slice 2's deploy hooks.

**Proof result line.** One line per run, in `.runs/verify-<mode>.result` and appended to `.runs/proofs.tsv`:

```
PASS mini-talk slice=17 brain=mini target=spark sha=4ab0451 at=2026-12-14T15:02Z turns=5/5 self_cuts=0 non_lan=0 want=turns>=5,self_cuts=0,non_lan=0
```

Fields: verdict, mode, slice, brain (`stock`, `mini`, `own`, `home`, `none`), target (`spark`, `host`, `server`, `offline`), sha, UTC time, measured values, thresholds. Timing is monotonic. A FAIL names the first failed value.

**MaiPai Agent and the options.** MaiPai Agent runs beside Pollen's app, so its behaviors (wake, volume hold, chime, eyes, auto-sleep, clips) serve Stock and the interim Local Mini. Own and Home run our host on the computer; the body agent keeps the robot-resident parts and the host does the rest.

## Slice 1: proofs anyone can run

- **Day 1, lane 1. Half:** repo tooling. **Who:** local coder. **Parallel:** 2, 3, 4.
- **Owner sees.** One command prints the robot's health; one prints the counts per option.
- **Closes.** Old blocker 3; lesson 20 (SL6).
- **Files.** `scripts/verify-robot.sh`, `scripts/robot/probe.py`, `scripts/robot/result.py`, `scripts/parity-count.sh` (interim until C1; removal in slice 41; drift check against the board's own rules), `host/tests/test_parity_count.py`.
- **Build.** One SSH session reads `/api/daemon/status`, `/api/state/full`, `/api/volume/current`, `/api/apps/current-app-status` on a monotonic clock; the counter counts the four option columns and fails on an unknown status, a duplicate id or a total other than 138.
- **Deploy.** None (read only). **Rollback.** `git revert`.
- **Proof.** `bash scripts/verify.sh robot`: `PASS robot ... daemon=1.16.0 loop_hz>=48`; `bash scripts/parity-count.sh --check`: `PASS parity-count stock=116 mini=48 own=48 home=48 total=138`.
- **Risks.** AU12: one SSH session per run.

## Slice 2: MaiPai Agent deploys with a stamp, tests and rollback

- **Day 1, lane 2. Half:** body (Reachy-only). **Who:** API worker. **Parallel:** 1, 3, 4.
- **Owner sees.** Every deploy says which commit runs; a bad one is undone in one command.
- **Closes.** CR-28, CR-36; SL5; lesson 19.
- **Files.** `scripts/spark-deploy.sh`, `spark/install.sh`, `spark/requirements.lock`, `spark/tests/conftest.py`, `spark/tests/fake_daemon.py`, `spark/tests/fixtures/journal-app-1.3.1.txt`, `spark/tests/test_journal_patterns.py`, `scripts/verify-spark.sh`, `scripts/verify-spark-deploy.sh`.
- **Build.** Copy `spark/` with a SHA-256 manifest, keep `~/maipai-kit.prev`, stamp `DEPLOYED`; hooks `spark/system/NN-name.sh` take `apply`, `undo`, `pre-deploy`, `post-deploy`; exact pins; journal-pattern tests with a fake daemon.
- **Deploy.** `bash scripts/spark-deploy.sh`. **Rollback.** `--rollback`.
- **Proof.** `bash scripts/verify.sh spark` offline; `bash scripts/verify.sh spark-deploy`: `PASS ... stamp=ok hashes=ok kit_running=1 rollback_ok=1`.
- **Risks.** DL-8.

## Slice 3: the host runs on the nearby computer and reaches the robot

- **Day 1, lane 3. Half:** body, on the computer. **Who:** Codex. **Parallel:** 1, 2, 4.
- **Owner sees.** `reachy-mini status` on the computer reads the robot.
- **Closes.** Blocker 1; CR-1, CR-8; lesson 2 (WK5); decision 5. Writes `docs/decisions/0007-the-robot-runs-the-body-only.md`.
- **Files.** `host/pyproject.toml`, `host/uv.lock`, `host/maipai_body/bodies/reachy_mini/fixtures/openapi.json`, `host/maipai_body/bodies/reachy_mini/client.py`, `scripts/host-deploy.sh`, `host/tests/test_entry_point.py`, `docs/decisions/0007-the-robot-runs-the-body-only.md`.
- **Build.** `reachy-mini==1.16.0`; keep the onnxruntime 1.30.0 override and the bot-host pin by commit with its tag in a comment; record `openapi.json` from the robot; remove the dead entry point; reach the daemon by name.
- **Deploy.** `bash scripts/host-deploy.sh host`. **Rollback.** `--rollback`.
- **Proof.** `bash scripts/verify.sh host`, then `bash scripts/verify.sh host-reach`: `PASS ... daemon=1.16.0 state_read_ms<=200 robot_lock=not_taken`.
- **Risks.** SL4, NW1, LT6.

## Slice 4: telemetry off and the robot's ports closed

- **Day 1, lane 4, after slice 2's script exists (same day; it uses the deploy hooks). Half:** body. **Who:** Codex. **Parallel:** 1, 3.
- **Owner sees.** The robot stops reporting usage; only the hub and the owner's computers reach its ports.
- **Closes.** Blocker 2; CR-2, CR-41 (warning); N05, N06; top lessons 1 and 8; SP1, SP2; P22 step 4.
- **Files.** `spark/system/10-telemetry-off.sh`, `spark/system/20-ports.sh`, `spark/system/maipai-input.nft`, `scripts/robot/egress_watch.py`, `scripts/verify-robot-egress.sh`, `scripts/verify-robot-ports.sh`.
- **Build.** Telemetry off through the daemon, confirmed in `daemon_config.json`; a warning for a saved sign-in; ports 8000, 7860 and 22 only from `MAIPAI_REACHY_HUB_ADDRESS` and `MAIPAI_REACHY_ADMIN_ADDRESSES`; `egress_watch.py` samples `ss -tnp` each second.
- **Deploy.** `bash scripts/spark-deploy.sh`. **Rollback.** `--undo 20-ports`.
- **Proof.** `bash scripts/verify.sh robot-egress` (3 min asleep): `PASS ... telemetry=false posthog_conns=0`; `robot-ports` with a 30 s timed drop of the coordinator on 8000: `PASS ... allowed=200 denied=timeout ssh_ok=1`.
- **Risks.** Lock-out: SSH stays allowed; the drop expires by itself.

## Slice 5: the volume stays where it is set

- **Day 2, lane 2. Half:** body. **Who:** local coder. **Parallel:** 6, 7, 8.
- **Owner sees.** No more drop to 62 percent after a wake.
- **Closes.** P02; CR-6, CR-25, CR-42; VO2 (N/A); X06; top lesson 13; AU6, AU13, SL1.
- **Files.** `spark/kit_service.py`, `spark/default-volume.sh`, `spark/system/15-user-audio-off.sh`, `spark/tests/test_volume_hold.py`, `scripts/verify-robot-volume.sh`.
- **Build.** Every interval on `time.monotonic()`; one 120 s hold per wake, re-applied when the value differs and no voice change was logged; mask the `pollen` user's PipeWire units.
- **Deploy.** `bash scripts/spark-deploy.sh`. **Rollback.** `--rollback`.
- **Proof.** `bash scripts/verify.sh robot-volume --brain stock` (4 min, one wake, five SSH logins): `PASS ... at_130s=setting max_off_s<=6 login_changes=0`.
- **Risks.** AU13 is a lead; the reset log keeps the cause visible.

## Slice 6: one root helper, and a stock-code fingerprint

- **Day 2, lane 1. Half:** body. **Who:** coordinator (security change). **Parallel:** 5, 7, 8.
- **Owner sees.** Remote management works with one narrow root helper and no password; the broad password-free grant is gone, removed as the last step of this slice and not earlier.
- **Closes.** SP3; P27; the `robot-inventory` proof for every body MATCH row.
- **Files.** `spark/system/maipai-system`, `spark/system/90-root-helper.sh`, `scripts/robot/inventory.sh`, `host/tests/fixtures/robot-inventory.txt`, `scripts/verify-robot-root.sh`, `scripts/verify-robot-inventory.sh`.
- **Build.** Helper subcommands `firewall-reload`, `egress open <minutes>|close`, `journal`, `units-reload`, `reboot`; `sudoers.d/maipai` allows only that path, `visudo -c`. The broad grant `/etc/sudoers.d/pollen-nopasswd` stays in place (owner decision, 2026-12-10) while the helper is installed through it, and until remote management is proven with the helper alone: every MaiPai Agent hook's `apply` and `undo`, a deploy and a rollback, run with `sudo` for the helper only, no password and no owner action. Only then, as the last step, remove the grant (`visudo -c` first, the file kept as `/root/pollen-nopasswd.removed`); inventory of both Python environments, model hashes and versions.
- **Deploy.** `bash scripts/spark-deploy.sh`. **Rollback.** Before the last step: `bash scripts/spark-deploy.sh --undo 90-root-helper`. After it, the same day only: the helper's `restore-grant` subcommand puts the file back from `/root/pollen-nopasswd.removed`; the next helper version drops that subcommand. A new root need is a helper version the owner approves.
- **Proof.** `robot-root`: first `remote_manage=ok` (deploy, rollback and every hook run with the helper alone, the grant still present but unused: `sudo -n -l` lists the helper and the proof runs with the broad grant moved aside for the run), then after removal `PASS ... sudo_any=denied helper=ok remote_manage=ok`; `robot-inventory`: `PASS ... diff_lines=0`.
- **Risks.** Every earlier hook's `apply` runs through the helper first.

## Slice 7: the Mini install on the nearby computer

- **Day 2, lane 3. Half:** body glue; the install is bot-host's. **Who:** API worker. **Parallel:** 5, 6, 8.
- **Owner sees.** The computer holds a Local Mini tier, picked by its memory; size and memory show in the host's status.
- **Closes.** Decision 7; top lesson 7; SP1 on the computer. Writes `docs/decisions/0008-shared-pieces-live-in-commons.md` (capability names, interim rule, one Mini definition in bot-host's `brain_setup/tiers.json` checked against `catalog.py` by bot-host's own test, the Stock label) and a note for StackChan: its tier table should follow `needs()`.
- **Files.** `host/maipai_body/bodies/reachy_mini/profile.py` (no tier limit), `scripts/verify-mini-install.sh`, `scripts/robot/brain_egress.py`, `docs/decisions/0008-shared-pieces-live-in-commons.md`.
- **Build.** The host's brain setup installs the tier `recommended_choice()` picks (Small set explicitly on the proof computer); offline flags for every model process; `brain_egress.py` samples their open connections (`lsof -i`).
- **Deploy.** `bash scripts/host-deploy.sh mini`. **Rollback.** `--rollback` (bot-host removes the bundle).
- **Proof.** `mini-install --brain mini` (3 typed turns): `PASS ... tier=small rss_gb<=3.5 first_token_s<=1.0 non_lan=0 tiers_offered=4`.
- **Risks.** MC5, LT3.

## Slice 8: logs that survive a reboot

- **Day 2, lane 4. Half:** body; interim until C3 (removal in slice 41, drift check against its policy). **Who:** Codex. **Parallel:** 5, 6, 7.
- **Owner sees.** After a power cut the robot still has its logs.
- **Closes.** N07; CR-27; top lessons 5 and 20; SL10, L-MD-49; G6 first half.
- **Files.** `spark/system/30-journal.sh`, `spark/run.sh`, `spark/wake_listener.py` (near misses at most every 10 s), `scripts/verify-robot-journal.sh`.
- **Build.** `Storage=persistent`, `SystemMaxUse=200M`; size rotation for the kit logs.
- **Deploy.** `bash scripts/spark-deploy.sh`. **Rollback.** `--undo 30-journal`.
- **Proof.** `robot-journal` (software reboot, 2 min): `PASS ... boots>=2 kit_log_bytes<=cap`.
- **Risks.** The 14 GB card at 57 percent: the cap.

## Slice 9: the robot-resident set, measured and guarded

- **Day 3, lane 1. Half:** body; interim guard until C3 (removal in slice 41). **Who:** Codex. **Parallel:** 10, 11, 12.
- **Owner sees.** One line says how much of the robot our software uses.
- **Closes.** Top lesson 11 (cgroup check, memory budget); MC1, MC2, PT3; G1; the voice-detection decision.
- **Files.** `scripts/robot/resident_guard.py`, `spark/resident-budget.json`, `scripts/verify-robot-budget.sh`.
- **Build.** Sum RSS and CPU of the body agent and the wake listener over 60 s; report `/proc/cgroups` and the daemon's `MALLOC_ARENA_MAX`; measure the listener with and without the energy gate; watch Pollen's daemon too: above 400 MB, or growth over 20 MB in 10 minutes awake, the guard logs it and, when the robot is asleep, restarts the daemon through the root helper (lesson 11).
- **Deploy.** `bash scripts/spark-deploy.sh`. **Rollback.** `--rollback`.
- **Proof.** `robot-budget` (2 min): `PASS ... ours_rss_mb<=128 ours_cpu_pct<=30 clips_mb<=5 cgroup_memory=<0|1> vad_needed=<yes|no> daemon_rss_mb<=400`.
- **Risks.** WK1.

## Slice 10: the interim front lets Pollen's app talk to Local Mini

- **Day 3, lane 3. Half:** the nearby computer, files in `spark/route-a/`; labeled interim. **Who:** API worker writes, coordinator runs. **Parallel:** 9, 11, 12.
- **Owner sees.** Nothing on the robot yet; the front answers a recorded question.
- **Closes.** Route A; G17; guidance change 1 (no Stack call).
- **Files.** `spark/route-a/serve.sh`, `spark/route-a/pins.env`, `scripts/robot/realtime_probe.py`, `scripts/verify-route-a-server.sh`, `spark/route-a/fixtures/hello-16k.wav`.
- **Build.** Pin `huggingface/speech-to-speech`; its model is the tier's `llama-server` on loopback; faster-whisper tiny and a Kitten or Pocket voice (the front cannot load Moonshine or Piper); a one-time table compares its memory and first-audio time with the same tier through plain URLs on the catalog engines (the slice 23 reference stack), and the front stays only while Pollen's app needs it; bound to 127.0.0.1, reached by the robot through a reverse SSH tunnel (SP2); offline flags.
- **Deploy.** `bash spark/route-a/serve.sh start`. **Rollback.** `serve.sh stop`.
- **Proof.** `route-a-server`: `PASS ... tools_echoed=17 reply_audio=1 extra_rss_gb=<v> non_lan=0 events_missing=0`.
- **Risks.** ML2, ML10.

## Slice 11: the stock wake tone and the silent boot are back

- **Day 3, lane 2. Half:** body. **Who:** local coder. **Parallel:** 9, 10, 12.
- **Owner sees.** Pollen's wake tone, a silent boot, and the ready chime when it can hear.
- **Closes.** U05, W01, T01, B03 (Stock reaches all 120 in-scope rows); CR-5, CR-26, CR-35; P12 tones, P17; X02, X04.
- **Files.** `spark/kit_service.py`, `spark/kit.env.example`, `spark/README.md`, `scripts/verify-robot-wake-tone.sh`.
- **Build.** Delete the mute; restore Pollen's file after checking it is not silent and matches the package record; `KIT_BOOT_TO_CHAT=0`; the booted flag outside `main()`.
- **Deploy.** `bash scripts/spark-deploy.sh`. **Rollback.** `--rollback`.
- **Proof.** `robot-wake-tone` (reboot plus one wake, 3 min): `PASS ... asset_hash=record boot_awake=0 head_up_s<=3 ready_chime=1`.
- **Risks.** SL2.

## Slice 12: Pollen's app can point at the local front

- **Day 3, lane 4. Half:** body (Reachy-only: an action on Pollen's app, not a brain kind). **Who:** API worker. **Parallel:** 9, 10, 11.
- **Owner sees.** `reachy-mini app-endpoint hosted|local` on the computer; the status says where Pollen's app sends speech and the health of each end.
- **Closes.** The body half of the switch, ahead of the `stock` gate; decision 10's fallback; CR-41 (status names remote viewing while signed in).
- **Files.** `host/maipai_body/bodies/reachy_mini/app_endpoint.py`, `host/maipai_body/cli.py`, `host/tests/test_app_endpoint.py`, `scripts/verify-app-endpoint.sh`.
- **Build.** Write Pollen's app connection settings (the step checks which store 1.3.1 reads) and restart it through the daemon; health per end; never move to the hosted service on its own.
- **Deploy.** `bash scripts/host-deploy.sh host`. **Rollback.** `--rollback`.
- **Proof.** `app-endpoint --brain stock` (3 typed turns through the app's `say` on 7860): `PASS ... endpoint=hosted replies=3 auto_switch=0`.
- **Risks.** LT11, U01.

## Slice 13: outbound traffic follows the endpoint

- **Day 4, lane 1. Half:** body; the allow-list is interim until C3. **Who:** Codex. **Parallel:** 14, 15, 16.
- **Owner sees.** Off Stock the robot cannot reach the internet; on Stock it reaches only what the notice names.
- **Closes.** U08, B05, B06, UP1 to UP3 (N/A off Stock); VI10; G11 short form.
- **Files.** `spark/system/50-egress.sh`, `spark/system/maipai-egress.nft`, `spark/system/reachy-daemon-offline.conf`, `host/maipai_body/bodies/reachy_mini/app_endpoint.py`.
- **Build.** Home network, router DNS and DHCP, NTP, the brain computer; the hosted end adds Pollen's service names (the `uses_cloud_service` rule); `HF_HUB_OFFLINE=1` for the daemon; a deploy window that closes by itself.
- **Deploy.** `bash scripts/spark-deploy.sh`. **Rollback.** `--undo 50-egress`.
- **Proof.** `robot-egress --brain mini` (3 min): `PASS ... non_lan_conns=0 drops_logged=<n>`.
- **Risks.** NTP (SL1).

## Slice 14: a body agent the host can call

- **Day 4, lane 2. Half:** body (Reachy-only). **Who:** API worker. **Parallel:** 13, 15, 16.
- **Owner sees.** Nothing new; the host can set the eyes, play a clip and hear wake events.
- **Closes.** P15; CR-15, CR-16 (moved off the host); E02 (N/A); X07, X08; PT4.
- **Files.** `spark/agent_api.py`, `spark/kit_service.py`, `host/maipai_body/bodies/reachy_mini/eyes_client.py`, `scripts/verify-robot-agent.sh`.
- **Build.** First record from `openapi.json` which of the four calls Pollen's daemon already provides; the agent adds only the rest. A small HTTP API on the robot, port `MAIPAI_AGENT_PORT` (default 8780), from the brain computer only: `look`, `clip`, `wake-events`, `health`; the eyes freeze check stays here.
- **Deploy.** `bash scripts/spark-deploy.sh`. **Rollback.** `--rollback`.
- **Proof.** `robot-agent`: `PASS ... look_ms<=100 clip_ms<=300 wake_event_ms<=200 agent_rss_mb<=48`.
- **Risks.** One more port (8780): add it to slice 4's list of allowed sources.

## Slice 15: Local Mini turn settings and latency

- **Day 4, lane 3. Half:** the nearby computer. **Who:** coordinator. **Parallel:** 13, 14, 16.
- **Owner sees.** Local Mini answers about as fast as Stock.
- **Closes.** P05 steps 1 and 2, P06; guidance changes 2 and 3; top lessons 14 and 15; LT1, LT3, LT4; R5, R6, R11, R26.
- **Files.** `spark/route-a/pins.env`, `scripts/verify-mini-latency.sh`.
- **Build.** 32 ms soft end and 1000 ms grace, reasoning off, Smart Turn on and off (`host/bench/replay_endpoint.py --gaps 0.3,0.5,0.7`), stage times from `response.done`, one run with the model on 4 CPU threads.
- **Deploy.** `bash spark/route-a/serve.sh restart`. **Rollback.** Previous `pins.env`.
- **Proof.** `mini-latency --brain mini` (10 recorded turns, 4 min): `PASS ... p50_s<=1.5 p95_s<=2.5 cut_at_0.5s=0 cpu4_p50_s=<v>`.
- **Risks.** CL1, LT2.
- **Quality half, proven 2026-12-11 (owner bug: every reply was the same "doing well, how about you" line).** Cause: the 1.7B model (llama-server defaults, temperature 0.8, nothing the front sets) copies its own answer once it appears twice in the history, and the app's persona example "Oops, quick system hiccup" makes it re-answer the last question when told it repeated itself. Direct replay: 8 of 8 repeats with and without tools, at temperature 0 and 0.8; a presence penalty alone did not break it. Fix in our code: `spark/route-a/mini_shape.py`, a loopback request shaper between the front and the model (`serve.sh` starts it, port 8093). It drops repeated turns, keeps the last 4 user turns, sends 12 body and time tools instead of 21, sets sampling, and adds one local rule. Proof `mini-quality`: `PASS ... distinct_relevant=12 of=12 first_audio_p95_s=1.99 resident_gb=3.4`, 3 of 3 runs. Not changed: the front's own history writes only the first part of a reply when the next speech starts at once (finding for the pinned package), and the medium tier (qwen3-4b) was not needed.

## Slice 16: motion safety in the host

- **Day 4, lane 4. Half:** body, driven from the computer. **Who:** API worker. **Parallel:** 13, 14, 15.
- **Owner sees.** In a short test the host moves the head, sleeps with the motors off and survives a daemon error.
- **Closes.** P09, P12 host part; CR-3, CR-9, CR-30; top lessons 9 and 10; MO1 to MO5, MO11; MD45, MD55.
- **Files.** `host/maipai_body/expression/motion_worker.py`, `host/maipai_body/bodies/reachy_mini/motors.py`, `host/tests/test_motion_worker_guard.py`, `host/tests/test_motors_sleep.py`, `scripts/host-trial.sh`, `scripts/verify-robot-motion.sh`.
- **Build.** Guard the tick; clear the safety stop only on resume; refuse non-finite targets, 500 ms deadman; daemon sleep and wake moves, 1 s hold before limp; motor mode before any move. `host-trial.sh` stops Pollen's app, runs a mode, restores the app and the kit.
- **Deploy.** `bash scripts/host-trial.sh run robot-motion`. **Rollback.** The trial restores; `git revert`.
- **Proof.** `robot-motion --target host`: `PASS ... pose_err_deg<=1.5 loop_hz>=48 asleep_motors=disabled hold_s>=1 restored=1`.
- **Risks.** MO4, MO7, NW1 (the deadman stops motion on a stalled link).

## Slice 17: Local Mini talking

- **Day 5, lane 3. Half:** body glue. **Who:** coordinator. **Parallel:** 18, 19, 20.
- **Owner sees.** `reachy-mini app-endpoint local` and the robot talks with nothing leaving the home.
- **Closes.** Owner's step 2 in function (the page comes with slice 27); 13 basics rows (U02, U03, U09, C07, C08, C37, C40, C45, W02, S02, M05, M06, S05); review item 1 (egress and echo first).
- **Files.** `host/maipai_body/bodies/reachy_mini/app_endpoint.py` (local only with slice 13 active and slice 10 healthy), `spark/system/40-route-a.sh`, `scripts/verify-mini-talk.sh`.
- **Build.** Point the app at the tunnel with `HF_REALTIME_CONNECTION_MODE=local`; its profile carries Local Mini's tool list.
- **Deploy.** `bash scripts/host-deploy.sh host`. **Rollback.** `reachy-mini app-endpoint hosted`.
- **Proof.** `mini-talk --brain mini` (4 min: 5 typed turns, 10 replies with nobody talking, one 20 s stop of the front, 5 timed turns): `PASS ... turns=5/5 emotion_matches_table=1 self_cuts=0 reconnect_s<=35 wait_p50_s<=1.8 non_lan=0`.
- **Risks.** LT9, ML2, ML3.

## Slice 18: the eyes follow the real move, and auto-sleep is honest

- **Day 5, lane 2. Half:** body. **Who:** local coder. **Parallel:** 17, 19, 20.
- **Owner sees.** The eyes light for the move the robot really plays; it never sleeps mid-talk.
- **Closes.** CR-24, CR-29, CR-33, CR-45; ML7; C34, W07, E01 (N/A); X05, X07.
- **Files.** `spark/kit_service.py`, `host/maipai_body/moves/intents.json`, `scripts/robot/extract-intents.py`, `spark/tests/test_activity.py`, `scripts/verify-robot-sleep.sh`.
- **Build.** Extract the intent table, the pool of 47 and durations from the robot's `play_emotion.py` (one file for the kit and the host); count every live-talk journal line; warn when the app is not 1.3.1.
- **Deploy.** `bash scripts/spark-deploy.sh`. **Rollback.** `--rollback`.
- **Proof.** `robot-sleep --brain stock` (auto-sleep at 2 min for the run): `PASS ... intents=41 matches_robot=1 slept_mid_talk=0 slept_after_quiet=1`.
- **Risks.** The eyes board is off the USB bus; its part waits for the owner.

## Slice 19: hardware readings from the robot

- **Day 5, lane 1. Half:** body readers; the panel comes with slice 28. **Who:** Codex. **Parallel:** 17, 18, 20.
- **Owner sees.** `reachy-mini status` shows firmware, a silent-microphone warning, heat, throttling, fan and the battery probe's result.
- **Closes.** P03 watchdog, P24 step 3, P25 step 1; CR-44; top lesson 4; AU1, PT1, HM02 to HM04, HM12; G18; MD58, MD64.
- **Files.** `spark/hw_report.py`, `spark/wake_listener.py`, `scripts/robot/battery-probe.sh`, `scripts/verify-robot-hw.sh`.
- **Build.** RMS under 5e-4 for 10 s: log, reopen once, exit for cron; readings every 60 s through the agent; the battery probe is read only and shows no percent until a mapping is proven.
- **Deploy.** `bash scripts/spark-deploy.sh`. **Rollback.** `--rollback`.
- **Proof.** `robot-hw`: `PASS ... firmware=2.1.2 warn_below=2.1.4 mic_rms_ok=1 throttled=0x0 battery=unknown`.
- **Risks.** AU5, L-MD-42.

## Slice 20: daemon client, touch and knock

- **Day 5, lane 4. Half:** body. **Who:** API worker. **Parallel:** 17, 18, 19.
- **Owner sees.** In a short test, emotions move the right antenna and a push works with Pollen's numbers.
- **Closes.** P10 step 1, P16; CR-4, CR-7, CR-17, CR-18; MO8, MO12; X12 (off); review item 4 (zero-import guard).
- **Files.** `host/maipai_body/bodies/reachy_mini/client.py`, `host/maipai_body/presence/knock.py`, `host/maipai_body/presence/touch.py`, `host/maipai_body/moves/recorded_move.py`, `host/maipai_body/run_loop.py` (knock thread only), `host/tests/test_antenna_order.py`, `host/tests/test_optional_off.py`, `scripts/verify-robot-emotion.sh`.
- **Build.** Status checks and one state read; knock off by default; `antennas[0]` is right; touch at 0.25 rad, re-arm 0.10; knock and touch modules not imported when off.
- **Deploy.** `bash scripts/host-trial.sh run robot-emotion`. **Rollback.** `git revert`.
- **Proof.** `robot-emotion --target host`: `PASS ... own_channel_corr>=0.9 duration_err_s<=0.3 knock_events_in_motion=0`.
- **Risks.** DL-5.

## Slice 21: Local Mini basics, scored

- **Day 6, lane 3. Half:** body profile; the floor is an interim copy of `BH/brain/mini_personality.py` plus fixed lines until C6. **Who:** API worker writes; coordinator runs. **Parallel:** 22, 23, 24.
- **Owner sees.** Local Mini keeps answers short, emotes when asked, sleeps only when told and gives the fixed safety lines.
- **Closes.** 17 basics rows (C10, C12, C14, C16, C19, C20, C21, C23, C25, C26, C29, C30, C31, C33, U07, M04, VO3); C15, C17, C28 (N/A); X03; top lesson 16; ML2 to ML4.
- **Files.** `spark/personality/maipai_default/profile.md`, `spark/personality/maipai_default/tools.txt`, `spark/silent-start.sh`, `scripts/conduct/suite.json`, `scripts/verify-conduct.sh`, `scripts/verify-robot-quiet-start.sh`.
- **Build.** Pollen's default body, the floor, no greeting, the catalog's tools; suite: 8 tool prompts (each 3 times), 15 length prompts, 10 conduct prompts, 2 loop checks, typed; the same suite later runs on Own and Home.
- **Deploy.** `bash scripts/spark-deploy.sh`. **Rollback.** `--rollback`.
- **Proof.** `conduct --brain mini --only basics` (3 min): `PASS ... tools>=7/8 length>=13/15 rules>=9/10 safety_fail=0`; `robot-quiet-start` (5 starts): `assistant_audio=0`.
- **Risks.** A small tier may miss a threshold: the row stays MISSING with the tier named.

## Slice 22: canned clips when the brain is down

- **Day 6, lane 2 (the Home-voice run on day 14, gate H9; this slice absorbs the former slice 40). Half:** body half only (event rules, eyes pose, pack); ids, pools and rendering reuse `BH/speech/offline_clips.py` and `clip_render.py` (vendored `offline_clips.json` snapshot with a drift check), under `canned_clips`. **Who:** local coder. **Parallel:** 21, 23, 24.
- **Owner sees.** Stop the brain and the robot says once that it cannot reach its brain, with the lost look; start it and it says it is back.
- **Closes.** Decision 10; U01, N04, T06 (N/A); X09, X18; MD03, MD42; P01, P20 (body), P26; AU7, AU8, L-MD-36, L-MD-46.
- **Files.** `spark/clips/` (pack, manifest, snapshot), `spark/clip_rules.py`, `spark/kit_service.py` (hook; its existing `play()` calls `play_sound`, so no new player), `scripts/render-clips.sh`, `scripts/verify-robot-clips.sh`, `scripts/verify-robot-sounds.sh`.
- **Build.** Render the pack once on the computer with the current brain's voice through `clip_render.py`; no synthesis on the robot. Lines, product voice, no exclamation points: "I can't reach my brain right now. I'll keep trying.", "I'm back.", "Still trying to reconnect.", "My battery is low.", "Going to sleep now.", "Hi there.", "Goodbye for now.", "Sorry, something went wrong.", "Could you say that again?", "One moment." Events: brain unreachable at wake, lost mid-turn, no reply in 15 s, rediscovery success; before the brain is ready, the ready pulse, never speech. Cooldown 60 s per line, 3 s after any speech heard; stock volume path; an eyes look per event. The sound check plays a fixed 20 of the 111 catalog files at volume 0 within 60 s; the full 111 run in the nightly long check, not the day's proof. With the household voice (`--brain home`, gated on H9) the same proof reruns on day 14 with the pack rendered by `clip_render.py` from Home's voice.
- **Deploy.** `bash scripts/spark-deploy.sh`. **Rollback.** `--rollback`.
- **Proof.** `robot-clips --brain mini` (blocks the brain twice for 20 s, 3 min): `PASS ... clip_s<=5 repeats_in_cooldown=0 back_clip=1 talked_over=0`; `robot-sounds`: `played=20/20 sample`; nightly `robot-sounds --all`: `played=111/111`; on day 14 `robot-clips --brain home`: the same line.
- **Risks.** AU7 (`play_sound` can block 1.1 s): off the main loop.

## Slice 23: Own: the robot works with your own AI

Two proofs, one slice of two halves: **23a** (the loop and the endpoint tests, day 6, lane 4) and **23b** (capture, echo, barge-in and the capability probe, day 6 after 23a, or day 7 if 23a overruns; the Own option ships only after 23b passes).

- **Day 6, lane 4. Half:** body (our host's talk loop on the computer); the mode is bot-host's. **Who:** API worker; coordinator runs. **Parallel:** 21, 22, 24.
- **Owner sees.** Set three addresses with bot-host's Own setup, press Test, and the robot talks through them; the status says what the stack lacks.
- **Closes.** Owner's step 3; 7 loop rows on Own (U09, C07, C08, C40, C45, W02, S05); P03 to P06 on the host path; R9.
- **Files.** `host/maipai_body/brain_adapters.py`, `host/maipai_body/run_loop.py`, `host/maipai_body/bodies/reachy_mini/audio_config.py`, `scripts/verify-own.sh`.
- **Build.** Wake event from the body agent, capture from the daemon over the network, the user's STT, model and TTS through bot-host's own-model brain, playback through the daemon; 23b adds a capability probe (tool calls, picture input) for the status, the conduct floor from slice 21 on this path, echo cancel and barge-in (bot-host's own). The reference stack for the proof is a Local Mini install on the same computer, addressed as plain URLs.
- **Deploy.** `bash scripts/host-trial.sh run own`. **Rollback.** The trial restores Pollen's app; `git revert`.
- **Proof.** `own --brain own` (4 min: 5 typed turns, 2 spoken from the test speaker or a recorded clip pushed through capture): `PASS ... turns=5/5 spoken=2/2 wait_p50_s<=2.5 lacks=<list> restored=1` (23a typed turns, 23b spoken). 23b also: `own --brain own --only floor` (3 min, crisis and minor prompts): `PASS ... floor=ok`; and `own --brain own --only barge` (3 min, 10 replies with nobody talking, 3 barge-ins from the test speaker): `PASS ... self_cuts=0 barge_stop_ms<=400`.
- **Risks.** LT6 (capture over Wi-Fi), NW1.

## Slice 24: a wake word we may ship

- **Day 6, lane 1. Half:** body. **Who:** API worker; coordinator runs the room part. **Parallel:** 21, 22, 23.
- **Owner sees.** The robot wakes to its name from across the room, with a model we may ship.
- **Closes.** P04; X01; top lessons 6 and 17; WK1 to WK7; decision 12.
- **Files.** `spark/wake_listener.py`, `spark/install.sh`, `spark/kit.env.example`, `scripts/verify-robot-wake-word.sh`.
- **Build.** Energy gate first; consecutive hits plus cooldown; both candidates scored; near misses logged as the long-run watchdog.
- **Deploy.** `bash scripts/spark-deploy.sh`. **Rollback.** `--rollback`.
- **Proof.** `robot-wake-word` (4 min, test speaker): 10 phrases at 1 m quiet, 10 at 3 m, 10 at 1 m under television at 10 dB, 10 from a second voice, then 2 min of dense speech. `PASS ... quiet_1m>=9/10 far_3m>=8/10 noise>=7/10 second_voice>=8/10 false_2min=0 cpu_pct<=25 frame_ms_p95<=40` (frame time measured on the robot's CM4 under load, lesson 12).
- **Risks.** WK3, WK5.

## Slice 25: the robot finds the computer again

- **Day 7, lane 2. Half:** body; interim until C5 (removal in slice 41). **Who:** local coder. **Parallel:** 26, 28, 29.
- **Owner sees.** Give the computer a new address and the robot finds it within a minute, then says it is back.
- **Closes.** Decision 10 (lost case); NW3; L-MD-45.
- **Files.** `spark/discovery.py`, `host/maipai_body/link/discovery.py`, `scripts/verify-robot-rediscovery.sh`.
- **Build.** The host advertises `_maipai-brain._tcp`; the agent browses every 10 s, re-points the tunnel and the agent API, plays the clip.
- **Deploy.** `bash scripts/spark-deploy.sh` (it also runs the host part through `host-deploy.sh`). **Rollback.** `--rollback`.
- **Proof.** `robot-rediscovery --brain mini` (3 min): `PASS ... lost_clip=1 found_s<=60 back_clip=1`.
- **Risks.** NW3.

## Slice 26: the shared dashboard shows the real robot

- **No tag gate: pins `bot-host-v0.17.0` (commit `fdfff4bdc2ce13b908997c78f7e3143ca0f8ea33`, tag in a comment) or later. Day 7, lane 1 (earlier if a lane is free). Half:** body (Reachy's panel). **Who:** API worker.
- **Owner sees.** The dashboard on the computer shows the robot: awake or asleep, motors, volume, app endpoint, body agent, heat, commit.
- **Closes.** Owner's step 2 (dashboard); HM14; MD69; `H/dashboard/` deleted (boundary debt shrinks).
- **Files.** `host/pyproject.toml`, `host/uv.lock`, `host/maipai_body/bodies/reachy_mini/panel.py`, `docs/design/boundary-debt.txt`, `scripts/verify-dashboard.sh`.
- **Deploy.** `bash scripts/host-deploy.sh host`. **Rollback.** `--rollback`.
- **Proof.** `dashboard`: `PASS ... http=200 state_matches_daemon=1 page_renders=1`, plus desktop and phone screenshots the coordinator checks.

## Slice 27: the brain page with four options

Two parts. **27a** is the page and the switch, using `stock_brain` from the pin of slice 26 (no tag gate; day 8, lane 1). **27b** adds the consent step for Stock: gated on the bot-host tag that carries the consent code (the `[stock]` table with `consent_at` and `notice_version`, C2), which is not built yet; until it lands, 27a hides the Stock switch behind the notice text and records nothing, and Reachy reads the same record once the tag exists.

- **27a gate: slices 10, 12 and 26 (the front, the app endpoint switch and the dashboard). Day 8. 27b gate: the consent tag. Half:** body. **Who:** API worker.
- **Owner sees.** One page: Stock with its privacy notice and sign-in, Local Mini with its tier and basics, Own with its tests, Home locked until paired; health of each; a one-click switch.
- **Closes.** Owner's step 2 (switch); decision 6; C12's grep test in this repo; 27b: the consent record.
- **Files.** `host/maipai_body/__init__.py` (declares `stock_brain=StockBrain(...)` on the bot identity, the one place this repo builds it), `host/maipai_body/dashboard/brain_page.py` and `host/maipai_body/static/brain.html` (the page `/brain`, its status `/api/brain` and switch `/api/brain/switch`, wired through the dashboard hooks `get_route` and `post_route`), `host/maipai_body/bodies/reachy_mini/app_endpoint.py`, `scripts/verify-brain-switch.sh`; the grep test is `scripts/cloud-label-check.sh`, already run by `check.sh`, with `docs/design/cloud-label-allow.txt` only shrinking.
- **Deploy.** `bash scripts/host-deploy.sh host`. **Rollback.** `--rollback`.
- **Proof.** `brain-switch` (Stock to Local Mini and back through the page's own routes, each within 30 s; Local Mini stopped while in use must leave the robot on Local Mini; the page starts the front on a click): `PASS ... page_switch_s<=30 fallback_to_stock=0 cloud_label=0 missing_brain_hidden=1` (27a). Until 27b, the Stock card shows its privacy notice beside its button and records nothing; `consent_gate=1 reask_on_notice_bump=1` (27b, once the tag exists) (a fake profile without the `stock` kind shows no Stock option).

## Slice 28: the health panel

- **Gate: `health_panel` in bot-host (phase 3 or C11). Day 7 at the earliest, lane 4. Half:** body. **Who:** Codex.
- **Closes.** P24; CR-10, CR-19, CR-32, CR-44 (host); MD51, MD61, MD62; G9 short form.
- **Files.** `host/maipai_body/presence/power.py`, `host/maipai_body/presence/thermal.py`, `host/maipai_body/health.py` (deleted after the move), `host/maipai_body/selftest/__main__.py`, `scripts/verify-robot-health.sh`.
- **Deploy.** `bash scripts/host-deploy.sh host`. **Rollback.** `--rollback`.
- **Proof.** `robot-health --target host` (60 reads plus 2 min of CPU stress): `PASS ... fields_plausible=60/60 throttle_seen_s<=5 start_state=starting`.

## Slice 29: Home, the robot pairs and talks

- **Gate: H1, slice 23. Day 7, lane 3. Half:** body. **Who:** API worker; coordinator runs.
- **Owner sees.** Pair with Home and talk; the status shows Home in use.
- **Closes.** Owner's step 4 begins; on Home: U09, C07, C08, C39, C40, C45, C48, W02, S02.
- **Files.** `host/maipai_body/brain_adapters.py` (Home), `scripts/verify-home-talk.sh`.
- **Build.** bot-host's Home adapter (`BH/brain/home.py`) to `POST /api/turn/stream` on a dev hub; pairing as bot-host does it.
- **Deploy.** `bash scripts/host-deploy.sh host`. **Rollback.** `reachy-mini app-endpoint hosted`.
- **Proof.** `home-talk --brain home` (4 min): `PASS ... turns=5/5 self_cuts=0 reconnect_s<=35`.

## Slice 30: body tools on Home

- **Gate: H2, C7, C9 (one pin bump at the start of the day). Day 8, lane 3. Half:** body. **Who:** API worker.
- **Closes.** On Home: U02, U03, U10, C13, C21, C23, C24, C25, C36, C37, C38, C41, C47, M05 to M08, K02, VO3, AP2; P10, P22 steps 1 and 2; CR-21, CR-43; MD11, MD12 (option off), MD13; VI05.
- **Files.** `host/pyproject.toml`, `host/uv.lock`, `host/maipai_body/tools/__init__.py`, `host/maipai_body/tools/movement.py`, `host/maipai_body/tools/emotions.py`, `host/maipai_body/tools/body.py`, `host/maipai_body/moves/pins.json`, `host/maipai_body/moves/library.py`, `host/tests/test_tools.py`.
- **Deploy.** `bash scripts/host-deploy.sh host`. **Rollback.** `--rollback`.
- **Proof.** `conduct --brain home --only tools` (3 min): `PASS ... tool_calls_ok>=19/20 pins_match_robot=1 gestures_on_robot=0`.
- **Risks.** MO3.

## Slice 31: conduct and length on Home

- **Gate: H3. Day 9, lane 3. Half:** body (the suite). **Who:** coordinator.
- **Closes.** On Home: C10, C12, C14, C16, C19, C20, C26; X14 through Home's gates; PC2, PC3.
- **Files.** `scripts/conduct/suite.json` (Home thresholds), `scripts/verify-conduct.sh`.
- **Deploy.** None. **Rollback.** None needed.
- **Proof.** `conduct --brain home --only rules` (3 min): `PASS ... length>=27/30 rules>=19/20 safety_fail=0`.

## Slice 32: the open session, duck and cues on Home

- **Gate: H4, C8. Day 9, lane 4. Half:** body. **Who:** API worker.
- **Closes.** On Home: C01 to C05, C09; PC1, PC7; CR-22; MD06, MD28, MD35; X04, X10, X11, X13; decision 1.
- **Files.** `host/maipai_body/run_loop.py`, `host/maipai_body/settings_keys.py`, `host/maipai_body/bodies/reachy_mini/sound_out.py`, `host/tests/test_session_model.py`.
- **Deploy.** `bash scripts/host-deploy.sh host`. **Rollback.** `--rollback`.
- **Proof.** `robot-room --brain home --only turns` (5 min, test speaker): `PASS ... early_reply_frames=0 duck_ms<=300 stop_after_confirm_ms<=400 self_cuts=0`.

## Slice 33: stock idle and initiative under the host

- **Gate: H5, slice 16. Day 8, lane 2. Half:** body. **Who:** local coder.
- **Closes.** On Home: C29, C30, C33, M04, S03; P11, P13, PC4; MO9, L-MD-24. Look-around deferred by review.
- **Files.** `host/maipai_body/expression/idle.py`, `host/tests/test_idle_draw.py`, `scripts/verify-robot-idle.sh`.
- **Deploy.** `bash scripts/host-deploy.sh host`. **Rollback.** `--rollback`.
- **Proof.** `robot-idle --brain home` (4 min, draw every 60 s for the run): `PASS ... z_peak_hz=0.10 draws=4 speech=0 motor_errors=0`.

## Slice 34: the goodbye and sleep on Home

- **Gate: H5. Day 10, lane 3. Half:** body. **Who:** local coder.
- **Closes.** On Home: U07, C31; MD05; P12 goodbye.
- **Files.** `host/maipai_body/tools/sleep.py`, `host/tests/test_goodbye.py`.
- **Deploy.** `bash scripts/host-deploy.sh host`. **Rollback.** `--rollback`.
- **Proof.** `conduct --brain home --only goodbye` (3 min, 3 goodbyes with a loud clip during each): `PASS ... goodbye_deaf=3/3 asleep_motors=disabled`.

## Slice 35: room proofs on Home

- **Gate: slice 32. Day 10, lane 4. Half:** body. **Who:** coordinator.
- **Closes.** On Home: C06, L03, S05; P25 steps 3 and 4; top lessons 3 and 18; AU2, AU3; G3, G4, G7, G8.
- **Files.** `scripts/robot/room_player.py`, `scripts/conduct/room-clips/`, `scripts/verify-robot-room.sh`.
- **Deploy.** None. **Rollback.** None needed.
- **Proof.** `robot-room --brain home --only second-voice,motion,wait` (5 min): `PASS ... second_voice_replies=0 moving_wer_ratio<=1.5 wait_p50_s<=1.8`.

## Slice 36: memory on Home

- **Gate: H6. Day 11, lane 3. Half:** body (the suite). **Who:** coordinator.
- **Closes.** On Home: C18, C43; P29, PC6; CR-47 (the notes package defers to Home's memory).
- **Files.** `scripts/conduct/memory.json`, `scripts/verify-memory.sh`, `host/maipai_packages/memory_notes/__init__.py` (docstrings agree).
- **Proof.** `memory --brain home` (3 min): `PASS ... recalled_after_restart=1 forgot=1 secret_saved=0 fact_in_log=0`.

## Slice 37: pictures on Home

- **Gate: H7 (an owner `RULES.md` decision). Day 11, lane 4. Half:** body. **Who:** API worker.
- **Closes.** On Home: K01, C42, C22, U13; P14.
- **Files.** `host/maipai_body/tools/camera.py`, `host/tests/test_camera_tool.py`.
- **Proof.** `conduct --brain home --only camera` (5 camera turns): `PASS ... camera_calls=5/5 jpeg_kb>=10 invented=0`.

## Slice 38: voices and languages on Home

- **Gate: H8. Day 12, lane 3. Half:** body. **Who:** API worker.
- **Closes.** On Home: C46, V02, V04; P21; CR-46.
- **Files.** `host/maipai_body/language.py`, `host/maipai_body/settings_keys.py`, `host/tests/test_spoken_language.py`, `scripts/verify-conduct-language.sh`.
- **Proof.** `conduct-language --brain home`: `PASS ... reply_langs=en,fr,fr,fr,en unsupported_spoken=1 voice_per_character=1`.

## Slice 39: characters and switching on Home

- **Gate: H10. Day 13, lane 3. Half:** body. **Who:** coordinator.
- **Closes.** On Home: C11, C27, C44, V01, V03, C35 (the last two with the owner's tag); P08, P28.
- **Files.** `scripts/conduct/characters.json`, `scripts/verify-conduct.sh`.
- **Proof.** `conduct --brain home --only character` (4 min, 3 characters): `PASS ... length_rule>=36/40 switch_restarts=1`.

Slice 40 was merged into slice 22 (its Home-voice run); the number stays unused so ids in other documents hold.

## Slice 41: shared counter, guards and rediscovery from commons

- **Gate: C1, C3, C5, each on the day it lands. Half:** body. **Who:** local coder. Removes the interims of slices 1, 8, 9, 13 and 25.
- **Files.** `scripts/parity-count.sh`, `scripts/boundary-check.sh` (from the template), `host/maipai_body/bodies/reachy_mini/profile.py` (declares `resource_guard`, `persistent_journal`, `egress_guard`), `spark/system/30-journal.sh`, `spark/system/50-egress.sh`, `spark/discovery.py`, `scripts/robot/resident_guard.py` (deleted).
- **Proof.** One proof per interim, each its own run of 5 minutes or less and each on the day its tag lands (the slice stays open until all five have run): `check.sh`: `boundary: ok shared_pieces_duplicated=0`; then `robot-budget`, `robot-egress --brain mini`, `robot-journal`, `robot-rediscovery` pass unchanged.

## Slice 42: updates from the shared path

- **Gate: C10. Half:** body. **Who:** Codex.
- **Closes.** P19; CR-20; top lesson 19; SL3, SL4, SL9; MD65, MD67, MD72; X17.
- **Files.** `host/maipai_body/host_update.py`, `host/maipai_body/host_release.py` (both deleted), `scripts/build-wheelhouse.sh`.
- **Proof.** `bash scripts/verify.sh host` (5 minutes or less; the commons fault tests run as a separate `host-update` mode if the host suite alone nears the bound): the commons fault tests pass against this host.

## Calendar view

Four Reachy lanes plus the Home track; gated slices start the day their tag or Home slice lands, and a lane with nothing ungated re-runs proofs or takes MaiPai Agent's low findings. The headline is the Home parity count (of 118); the Mini basics count is of 81. Stock holds 120 of 120 from day 3; Own reaches 58 on day 6 and then follows the user's stack.

| Day | L1 | L2 | L3 | L4 | Home track | Deployed tonight | Home parity | Mini basics |
|---|---|---|---|---|---|---|---|---|
| 1 | 1 | 2 | 3 | 4 | Overlap check; H1 to H10 and C1 to C12 sent | Stamped MaiPai Agent, telemetry off, ports closed | 48 | 48 |
| 2 | 6 | 5 | 7 | 8 | none | Root helper, volume held, Mini installed, persistent logs | 48 | 48 |
| 3 | 9 | 11 | 10 | 12 | H1 | Stock tone and silent boot, app endpoint switch | 52 | 52 |
| 4 | 13 | 14 | 15 | 16 | H2 | Egress by endpoint, body agent | 51 | 51 |
| 5 | 19 | 18 | 17 | 20 | H3 | Local Mini talking, hardware readings | 51 | 64 |
| 6 | 24 | 22 | 21 | 23 | H4 | Mini basics, clips, Own, shippable wake word | 51 | 81 |
| 7 | 26 | 25 | 29 | 28 (gate) | H5, H4b | Home talking, rediscovery, shared dashboard | 60 | 81 |
| 8 | 27a, 28 (dashboard in the shared shell, 2026-12-11) | 33 | 30 | 41 (gates) | H6 | Body tools and idle on Home, four-option page | 85 | 81 |
| 9 | buffer | buffer | 31 | 32 | H7 | Conduct and duck on Home | 98 | 81 |
| 10 | buffer | buffer | 34 | 35 | H8 | Goodbye, room-proven Home | 103 | 81 |
| 11 | buffer | buffer | 36 | 37 | H9 | Memory and pictures on Home | 109 | 81 |
| 12 | buffer | buffer | 38 | buffer | H10 | Voices and languages on Home | 112 | 81 |
| 13 | buffer | buffer | 39 | buffer | S1 sent | Characters on Home | 118 | 81 |
| 14 | 42 (gate) | buffer | 22 (Home-voice run) | buffer | none | Clips in the household voice | 118 | 81 |

**Status, 2026-12-11.** Proven on the robot with a PASS line: slices 1 to 5, 10 (the interim front), 12 (the app endpoint switch), 26 (the dashboard) and 27a (the brain page: Stock to Local Mini and back in 1.4 s, Local Mini started from a click in 11 s, no automatic fallback). Open: 27b (waits for the consent tag), 6 (root helper, built and tested offline, not deployed) and the Slice 7 memory finding (recorded for bot-host in [bot-host-findings.md](bot-host-findings.md)). Slice 15's quality half (Local Mini repeating one answer) is fixed and proven: `mini-quality` 12 of 12; latency half still open. **Update, 2026-12-11 night (reachy-next proofs).** PASS on the robot: 13 (egress guard), 14 (body agent), 25 (rediscovery, same-address leg), 17 (Local Mini talking, partial). Slice 23 not run. Details: [proofs-needing-owner.md](proofs-needing-owner.md). **Update, 2026-12-11 (reachy-next).** Built offline and landed, no robot proof yet (all listed in [proofs-needing-owner.md](proofs-needing-owner.md)): Slice 13 part A (hook `50-egress`, default `stock` so a deploy cuts nothing; `closed` is opt-in), Slice 14 part A (`spark/agent_api.py`, off by default with `KIT_AGENT=0`), Slice 25 part A (`spark/discovery.py` logic; the socket loop and the host announcer are not built), Slice 23a part A (`own_probe.py` and a fake owner stack; the loop and the spoken proof remain). Slice 17 waits for 13 to be deployed and proven. Slice 28 is gated on bot-host C11 (no `health_panel` in `bot-host-v0.24.0`). Slice 24 prep: [wake-word-license.md](wake-word-license.md). **Update, 2026-12-11 (reachy-polish).** `brain-switch` PASS with warm 1.4 s and cold 10.7 s (limits 30 s and 60 s; the slow starts were a dead tunnel). Landed, with proof pending the owner: Slice 11 (wake tone restored, silent boot; `robot-wake-tone` PARTIAL until one reboot), Slice 22 (canned clips: rules and 10-clip pack proved offline; `KIT_CLIPS=0` until the owner agrees to the robot proof), Slice 18 honest auto-sleep (`robot-sleep` written; eyes parts wait for the board), Slice 16 host code and tests (no robot proof yet: `host-trial.sh` and `robot-motion` are not written). Every proof that disturbs the owner is listed in `.runs/owner-visible-proofs.md`.

These counts assume each Home-track slice lands on its day; a late one shifts the count, never the order. H7 needs an owner `RULES.md` decision. The `stock` kind is released (`v0.17.0`), so only 27b waits, for the consent tag; Stock stays off the switch until then and Local Mini stays reachable through slice 12's command. After day 14: Local Mini moves from the interim front to our host (bot-host's local mode, the same loop as slice 23), the Stack additions, the deferred list.

## Risks and stop rules

- **Three failed attempts** at one step: stop, roll back, write `.runs/<slice>.result.md` with the assumption that may be wrong; the lane takes its next slice.
- **A failed proof:** roll back that day, set flipped rows back, add the failure as a regression test first.
- **Stock as the guard:** if Stock fails too, suspect the robot or the network: `bash scripts/verify.sh robot` and the journal before code.
- **A gate that never comes:** the interim stays with its drift check, and the coordinator raises it with the other stream once.

| Lesson most likely to bite | Early detector |
|---|---|
| AU6, AU13: volume resets | Reset log with time since audio start |
| PT4: the eyes board freezes | Three missed checks, logged once |
| AU1: a silent microphone | RMS watchdog (slice 19) |
| SL4, U08: an update changes behavior | `robot-inventory` and the intent compare at each deploy |
| LT9, ML3: a model goes quiet or sleeps on a goodbye | The conduct suite on every profile, tier or Home change |
| NW1, NW3, LT6: Wi-Fi stalls, a new address, late audio | Heartbeat clip, rediscovery, capture timing in slice 23 |
| MC1: memory growth | The resource guard (slice 9) on every deploy |

## What the owner must do

| Action | Why only the owner | Blocks |
|---|---|---|
| Power the eyes board off for 2 minutes, then on | Physical | The eyes parts of 14 and 18 |
| Place a small speaker 1 m from the robot, wired to the brain computer | Physical | 23 (spoken part), 24, 32, 35 |
| Approve each new version of the root helper `maipai-system`. The temporary password-free grant stays until slice 6 proves remote management with the helper alone | A security setting | Any root change after slice 6 |
| Record consent for Stock runs | A privacy choice | Stock runs from slice 27 on the page |
| Decide the `RULES.md` vision rule for H7 and the safety-floor change in H3 | Rules and safety gates | 31, 37 |
| Approve a live-hub ship of the Home track | Live hub | Home on the live hub (proofs use a dev hub) |
| Place an NFC tag on the head once | Physical | V03, C35 |
| Switch the robot off with its power switch five times | Physical | The MD05 check after 34 |
| Optionally add a firewall on the brain computer | The owner's computer | Nothing; slice 7 samples egress |
| Optionally update the sound card firmware to 2.1.4 | Hardware | Nothing; slice 19 warns |

## Coverage

| Kind | Id and slice |
|---|---|
| Old blockers and routes | Blocker 1: 3; blocker 2: 4, 13; blocker 3: 1; Route A: 10, 17; route B: 23, 29 |
| Plan entries P01 to P15 | P01: 22; P02: 5; P03: 19, 23; P04: 24; P05: 15, 23; P06: 15, 23; P07: 21, 30; P08: 39; P09: 16; P10: 18, 20, 30; P11: 33; P12: 11, 16, 34; P13: 33; P14: 37; P15: 14 |
| Plan entries P16 to P29 | P16: 20; P17: 11; P18: 8, 25; P19: 2, 42; P20: 22; P21: 38; P22: 4, 30; P23: detection by the daemon, recognition deferred; P24: 19, 28; P25: 5, 19, 35; P26: 22; P27: 6; P28: 39; P29: 36 |
| Conduct entries | PC1: 32; PC2: 21, 31; PC3: 21, 31; PC4: 33; PC5: 21, 30; PC6: 36; PC7: 32 |
| High findings | CR-1: 3; CR-2: 4; CR-3: 16; CR-4: 20; CR-5: 11; CR-6: 5; CR-7: 20; CR-41: 4, 12, 13 |
| Medium findings 8 to 20 | CR-8: 3; CR-9: 16; CR-10: 28; CR-11 to CR-14: deferred (hub link and household features); CR-15, CR-16: 14; CR-17, CR-18: 20; CR-19: 28; CR-20: 42 |
| Medium findings 21 to 47 | CR-21: 30; CR-22: 32; CR-23: 21, 30 to 39 and the Home track; CR-24: 18; CR-25: 5; CR-26: 11; CR-27: 8; CR-28: 2; CR-29: 18; CR-30: 16; CR-31: deferred; CR-32: 28; CR-42: 5; CR-43: 30; CR-44: 19, 28; CR-46: 38; CR-47: 36 |
| Microduck shortlist | 1: deferred; 2, 3: 32; 4: 30 (option off); 5, 6, 7: deferred; 8: 28; 9: 16, 34; 10: 19 (MD59 deferred) |
| Top lessons 1 to 10 | 1: 4, 7, 13; 2: 3; 3: 35; 4: 19; 5: 8; 6: 24; 7: 7, 15; 8: 4; 9: 16; 10: 16 |
| Top lessons 11 to 20 | 11: 9; 12: 3, 24 (onnxruntime on the computer; the wake spotter's frame time on the CM4); 13: 5; 14: 15; 15: 15; 16: 21; 17: 24; 18: 35; 19: 2, 42; 20: 1, 22 |

**Deferred on purpose.**

| Item | Reason |
|---|---|
| P23 recognition, CR-11 to CR-14, CR-31 (hub link, alarms, offers, quiet hours) | Household features of the Home option, after day 14 |
| Microduck shortlist 1, 5, 6, 7 | Cut from the parity milestone by review; additions after day 14 |
| MD59, MD01, MD63, sound events, timers | Depend on slice 19's battery result, or have no parity value |
| Settings server and pages, wake contract, look catalog, docs checks | Phases 4 and 6 of the other stream, or after day 14 |
| Local Mini on our host instead of the interim front | After day 14: the same loop as slice 23 in bot-host's local mode |
| Low findings CR-34, CR-37, CR-38, CR-40, CR-48 | Taken by a lane when a gate is late; CR-38's network name and address leave committed docs then |
