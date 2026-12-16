---
title: Prior art, Pollen apps, wake word and sessions
type: reference
audience: developer
---

Pollen is moving the wake word into the daemon. Draft PR 1626 runs it on a Compute Module 4 at 15 ms per frame behind a sound-card gate. The EVA issues are plan only, with no code. The app store and phone setup need a Hugging Face account, so a local product must replace that step.

## Projects reviewed

| Project | Link | Verdict | One line |
|---|---|---|---|
| Reachy EVA issues 1384 to 1390 | [issue 1384](https://github.com/pollen-robotics/reachy_mini/issues/1384) | ADAPT | Plan-only spec for wake-gated 30 s sessions; good acceptance list, no code |
| Daemon wake word, PR 1626 and conversation app issues 514, 617 | [PR 1626](https://github.com/pollen-robotics/reachy_mini/pull/1626) | ADOPT (design), ADAPT (model) | Wake word in the daemon, CM4 numbers, shared by every app |
| reachy_mini_conversation_app | [conversation app repo](https://github.com/pollen-robotics/reachy_mini_conversation_app) | ADAPT | v1.3.1: gesture classifier, local VAD, finish-then-sleep, phase events |
| reachy_mini_homeassistant | [Home Assistant repo](https://github.com/pollen-robotics/reachy_mini_homeassistant) | ADAPT | Polled REST entities; useful list of state and controls |
| reachy_mini_mobile_app | [mobile app repo](https://github.com/pollen-robotics/reachy_mini_mobile_app) | ADAPT (BLE setup), REJECT (HF gate) | BLE Wi-Fi setup with PIN and sealed password; success needs HF |
| reachy_mini_api and app store | [store API repo](https://github.com/pollen-robotics/reachy_mini_api) | WATCH | HF Space tags, fail-closed moderation; cloud only |
| Blog: Adding MCP Tools | [MCP tools post](https://pollen-robotics.com/reachy-mini/blog/adding-mcp-tools/) | ADAPT | `tools.txt` as the gate; out of date since PR 622 |
| Blog: NVIDIA and DGX Spark | [NVIDIA post](https://huggingface.co/blog/nvidia-reachy-mini) | WATCH | Router plus agent pattern; no latency, ElevenLabs TTS |

Evidence labels: read-in-code, read-in-docs, claimed (author's own number), measured (author ran it and says how), unknown. Stock rows are cited by experience-map id (W, L, AP, UP); plan entries by build-and-prove-plan id (P, PC).

## Reachy EVA issues 1384 to 1390

**What it is.** Seven issues opened 2026-08-30 by one contributor (SamuelZeng) and closed 2026-09-08 by a Pollen maintainer (FabienDanieau) with no linked pull request, no commits and no discussion beyond one comment (read-in-docs: [1384](https://github.com/pollen-robotics/reachy_mini/issues/1384), timeline events). The text is a product requirements document for a wake-gated Chinese-language controller around a third-party voice agent ("EVA"). It is a plan, not code. The only maintainer reply points at [issue 1253](https://github.com/pollen-robotics/reachy_mini/issues/1253), the daemon-side wake word request.

**Design it describes (read-in-docs, 1384 "Implementation Decisions").**

- One `ConversationController` owns idle, active, sleeping, stopping and error states. It takes audio frames, wake hits, agent events and gesture intents.
- The microphone opens once. A bounded fan-out queue feeds the wake detector and the agent. Before wake the agent receives no audio. Overflow is observable.
- openWakeWord with a custom phrase, trained on 30 to 50 positive recordings across distance, angle, volume and rate, plus negatives.
- A 30 s rolling window. Each valid user turn resets it. A local "sleep" phrase exits at once, offline. A "goodbye" phrase exits after the farewell. 30 s of silence returns to idle.
- Wake confirmation is a local sound plus an antenna gesture, never cloud speech (1384 "Implementation Decisions").
- Motion is one cancellable task, canceled on new speech, barge-in, timeout, sleep, stop or error. Lifecycle motions (listen, think, speak, interrupted) outrank semantic gestures.
- The model can request one gesture per turn, from an enum only, with a cooldown. It never sends joint values or durations (1388).
- Big moves ("dance") need an explicit user request and a spoken confirmation, an allowlist, and fail closed if the asset is missing (1389).
- Acceptance includes a hardware checklist: device opens once, camera still works after wake, echo cancellation avoids self-trigger during the prompt, barge-in cancels motion and playback, Enter and Ctrl+C release devices (1390).

**Findings.**

- The wake-gated session shape is the same one our plan P04 recommends (wake from sleep, session stays open, quiet timer closes). The 30 s window is shorter than stock's inactivity sleep and is a claimed target, not a measured one.
- Its one warning that matters: "Thresholds that work in a quiet recording may cause false triggers under TTS playback" (1384, Further Notes). No numbers are given. Our own 450 ms capture drain after playback (P04 hardware risks) addresses it.
- The restricted `perform_gesture` enum is a sound safety idea for a tool-calling model and matches the stock `play_emotion` allowlist. It also appears in a different form in the shipped classifier (see conversation app section).

**Problems.** No code, no license issue (Apache-2.0 repo, but nothing to copy). The wake phrase is Chinese; the training recipe is generic. Closed as not planned in effect; do not cite it as a Pollen commitment.

**Take.** The test list (fake PCM, fake detector, fake agent events, fake motion executor, all at one controller seam) as our T2 test shape. The "agent receives no audio before wake" invariant as a testable assertion. **Avoid.** Treating it as evidence the feature works.

## Daemon wake word: PR 1626 and conversation app issues 514, 617

**What it is.** Three linked threads show where Pollen is taking wake words:

- [Conversation app PR/issue 514](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/514) (2026-08-02, contributor saintpete): "go to sleep" arms a local openWakeWord detector instead of exiting. Maintainer reply 2026-08-05: the wake word belongs in the daemon so any startup app can be launched, and it should use one inference engine shared with head tracking.
- [Conversation app issue 617](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/617) (2026-11-23, YannisTevissen): opt-in "Hey Reachy" before audio goes to the backend; 200 KB model, claimed 11 ms per 80 ms frame on a Raspberry Pi 5 (not a CM4), CC BY-NC-SA.
- [Daemon PR 1626](https://github.com/pollen-robotics/reachy_mini/pull/1626) (draft, 2026-12-07, +794 -73, 5 files): the daemon's `--wake-word` flag. It does what an antenna touch does: wake and start the startup app.

**How PR 1626 works (read-in-code, `src/reachy_mini/media/wake_word.py` at head 448546b).**

- Capture: a GStreamer pipeline from the shared ALSA dsnoop source, 16 kHz mono int16, 80 ms frames (1280 samples). It is the same card path apps use, so no second open of the device (`wake_word.py:215-250`).
- Models: three ONNX files on onnxruntime, one thread each. The shared mel and embedding models are openWakeWord v0.5.1 files pinned by SHA-256 (`wake_word.py:51-56`), downloaded once and refused on a hash mismatch. The per-phrase head is a small file from a Hub repo. Default head: `pollen-robotics/nanowakeword-wake-up:wake_up_v1.onnx`, threshold 0.85 (`wake_word.py:36-37`).
- Gate: the embedding is "about 90 percent of the cost, about 15 ms per 80 ms frame on a CM4" (module docstring; the PR text repeats it). So the sound card's speech flag decides when to run it, with an energy detector as fallback. Modes: `card`, `energy`, `off` (`wake_word.py:48`).
- Pre-roll: 24 frames (1.92 s) are kept and replayed when the gate opens, so the phrase start is not lost. The code comment says the replay takes about 450 ms on a CM4 and the appsink buffer (100 buffers, about 1.6 s) holds the audio that arrives meanwhile (`wake_word.py:220-226`).
- Hold: scoring continues 2 s after the last speech signal (`GATE_HOLD_S`). Cooldown between hits: 2 s. Near misses (score of 0.3 or more) are logged when a burst ends, and a hit logs the last five frame scores so a real phrase ramp can be told from a single spike (`wake_word.py:320-395`).
- Listening is conditional: only while a startup app is configured and no app runs, so an app that sleeps and exits re-arms it (`should_listen`, PR text). Retries model download if it fails at boot (`startup_app.py:473-482`).

**Numbers.** From the PR text (claimed by the author, tested on a Wireless, one speaker): about 93 percent of "wake up" phrases caught; wake plus app start in about 3 s; "rare false wakes on short clicks (2 in about 25 min)". The code comment that "full" beat "lite" because "lite fired on keyboard typing at 0.91" is a measured tuning note (`wake_word.py:34-36`). Compare saintpete's claim in issue 514: 0.00 false accepts per hour over 75 minutes of living-room audio at 91 percent recall (claimed, one device, custom three-phrase model).

**Problems and fixes.**

- onnxruntime 1.27.0 exactly makes openWakeWord score near zero ([SDK issue 1493](https://github.com/pollen-robotics/reachy_mini/issues/1493), reported in conversation app 617 by the maintainer). The same exact pin broke installing Pipecat apps; [PR 1498](https://github.com/pollen-robotics/reachy_mini/pull/1498) widened it to `>=1.27,<2`. Wake word code needs `onnxruntime>=1.28`.
- On Python 3.12, openWakeWord's tflite dependency has no wheels; saintpete installs the extra with `--no-deps` plus onnxruntime and uses only the ONNX path (issue 514).
- The licenses are unsettled: openWakeWord models are CC BY-NC-SA 4.0; Google's original speech embedding is Apache-2.0 but the converted file's license is unclear ([openWakeWord issue 348](https://github.com/dscripka/openWakeWord/issues/348), cited in PR 1626). Pollen has not chosen the final phrase.
- Open question in the PR: wake word as a service for apps in standby (conversation app discussion 627; the discussion text could not be fetched, so unknown).

**What it does differently from stock (W01, W02, L04).** Stock has no wake word and no "heard you" cue (L04); wake is an antenna touch only. A voice wake that also launches the startup app is new. The daemon version means a sleeping robot has the same entry point whatever app is installed.

**Take for MaiPai.** ADOPT the architecture for plan P04: score on the daemon's shared stream, card speech flag as gate, pre-roll replay, near-miss logging, 2 s hold, hash-pinned feature models. ADAPT the model: train our own phrase with a license we may ship, and do not ship the CC BY-NC-SA heads. Their number to check on our body is "15 ms per frame at 80 ms frames", which is about 19 percent of one core before the gate; the P04 pass line of 25 percent of one core is consistent. **Avoid** the hard onnxruntime pin and the single-speaker 93 percent as proof; our 20-phrase test at 1 m and 3 m is stricter.

## reachy_mini_conversation_app (v1.3.1, 2026-12-08)

**What it is.** Pollen's Apache-2.0 stock app (375 stars, 47 open issues). Stock behavior is already mapped in experience-map.md; this section covers the last four months (v1.1.0 on 2026-10-15 through v1.3.1) and open issues. Release cadence: 12 releases since 2026-05; v1.2.0 2026-11-04, v1.3.0 2026-12-02, v1.3.1 2026-12-08 ([releases](https://github.com/pollen-robotics/reachy_mini_conversation_app/releases)).

**Recent changes worth reading.**

- Speech-driven gestures, on by default ([PR 614](https://github.com/pollen-robotics/reachy_mini_conversation_app/pull/614), 2026-11-26). Every robot sentence and every user turn goes through a MiniLM-L12 classifier (118 MB int8 ONNX, repo `HuggingFaceM4/reachy-gestures`) that picks one of 22 recorded emotions for what the robot says, 15 for what it hears, or none. The move plays cut to at most 3 s, easing to a stop over 0.5 s, timed to the sentence's audio. No tool call and no extra model round trip. Code: `src/reachy_mini_conversation_app/gestures.py:36-60` (levels, calm moves), `:259-300` (match).
  - Measured by the author on a CM4 in a live session: match 62 ms median for user turns, 97 ms for robot sentences (about 18 ms plus 3.6 ms per token, one thread); load 3.8 s; first-audio latency unchanged at a 141 ms median over 87 turns (PR 614 text).
  - Accuracy on held-out text: 83.5 percent on 462 model-written sentences, 94.9 percent on 411 real conversation sentences; the earlier phrase lookup scored 41.3 and 82.5 (author's tests, claimed).
  - Four levels: p of 0.8, 0.4 (default), 0.05, and "every sentence" with calm nods filling the gaps. Below p of 0.05 the pick is close to random: forced onto neutral sentences it picks fear about 30 percent of the time (`gestures.py:36-43`).
  - Fix 1: [PR 630](https://github.com/pollen-robotics/reachy_mini_conversation_app/pull/630) (2026-12-07). Creating the ONNX session held the Python lock for about 1.5 s, so microphone audio fell 1.55 s behind for about 3.4 s after the greeting. The session now loads at startup from files on disk, from an ahead-of-time optimized model with memory-mapped weights: 0.4 s instead of 1.3 s (measured on the robot, author).
- Local Silero VAD ([PR 569](https://github.com/pollen-robotics/reachy_mini_conversation_app/pull/569), 2026-10-15): freezes antennas and idle motion as soon as local or server VAD hears speech; server VAD still owns turns. Model pinned by revision and SHA-256 (`audio/local_vad.py:14-24`), minimum speech 160 ms to ignore knocks, silence 400 ms, barge-in silence 64 ms (`local_vad.py:30-34`). Falls back to server VAD if the model fails.
- Finish speaking before sleep ([PR 621](https://github.com/pollen-robotics/reachy_mini_conversation_app/pull/621), 2026-12-01). Before, `go_to_sleep` ran at the tool call, usually with the goodbye, so the stream closed mid-sentence. Now the sleep waits for the response to finish and its audio to play out (30 s cap), drops microphone audio and ignores barge-in from then on. Tried on a Wireless: the tool call came 2 s into a 15 s goodbye; sleep began 11.5 s after `response.done` (checked from logs, not by ear). A person talking over the goodbye was not tried. Cost: the robot is deaf from the request until stop.
- Phase events for clients ([PR 587](https://github.com/pollen-robotics/reachy_mini_conversation_app/pull/587)): `go_to_sleep` first pushes `conversation.phase {phase: "ended", reason: "sleep"}` so a phone does not keep a live conversation. Open mobile issue 116 shows it is still reported.
- Time is told on the robot instead of by a remote Space (PR 581); tool Spaces can be a plain MCP URL with a token read from an environment variable and never stored (PR 622, `tool-spaces add <url> [--alias] [--token-env] [--allow-insecure-http]`); plain HTTP is allowed only for loopback, private, link-local and `.local` hosts.
- Settings moved to JSON-RPC and a user config directory instead of `.env` (PR 552); settings page, status and say/interrupt are the same RPC the phone uses. Methods seen in code: `conversation.status|say|interrupt|history|mic`, `gestures.set_enabled|set_level`, `memory.list|forget|clear|set_enabled`, notifications `conversation.transcript|latency|level|activity|turn|phase|vad|personality` (`console.py:218-298`, `:706-819`; `memory_routes.py:95-98`).
- Idle behavior is a weighted random tool call: do nothing 60 percent, dance 16, emotion 16, move head 8 (`idle_policy.py:1-12, 55-60`). This answers part of experience-map Initiative rows and our P13.
- Local mode exists as `HF_REALTIME_CONNECTION_MODE=local` with `HF_REALTIME_WS_URL` (default example `ws://127.0.0.1:8765/v1/realtime`; `.env.example:25-30`, `config.py:91-92`). The server is the separate speech-to-speech repo, reviewed elsewhere.
- Inactivity sleep is a polling thread over `timeout_minutes` that calls the same go-to-sleep path (`main.py:63-93, 347-349`).

**Open issues and pull requests that matter (read, with dates).**

| Issue | Date | What | Why it matters to us |
|---|---|---|---|
| [574](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/574) | 2026-10-11 | Session goes deaf for 35 to 105 s every 1 to 3 minutes while mic level arrives; only a new session fixes it; onset right after an assistant turn | Same class as our stuck-listening faults (P20). Power save off did not fix it |
| [560](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/560) | 2026-10-11 | A reply that is only a no-response tool call (play_emotion) ends silently; measured 2 of 5 turns in one session | Rule for PC1 and PC7: an empty reply must trigger one follow-up |
| [559](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/559) | 2026-09-23 | Greeting plays while muted and repeats after unmute | Mute state must gate the greeting |
| [608](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/608) | 2026-11-12 | Proposal: pluggable turn gate so side talk gets no reply and a cough does not interrupt | Our PC1 turn-taking; unmerged |
| [629](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/629) | 2026-12-04 | Head tracking overrides head moves (sweep_look, move_head, dance) when not speaking | Layer priority bug in motion (P09, P10) |
| [526](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/526) | 2026-08-10 | Keep head tracking paused until assistant audio ends | Motion with speech (PC7) |
| [224](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/224) | 2026-02-28 | Breathing at 100 Hz `set_target` causes micro head vibrations | P13 idle; keep our rate lower than 100 Hz |
| [541](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/541) | 2026-08-21 | App crashes after reboot (`ModuleNotFoundError: reachy_mini.io.jsonrpc`) on daemon 1.9.0 | Version skew between daemon and app (P19) |
| [597](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/597) | 2026-10-27 | Upgrade to v1.1 dropped installed tool Spaces (manifest migration) | P19 update must migrate user data |
| [456](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/456) | 2026-07-14 | App store tab unusable in China: hardcodes huggingface.co | Cloud dependency of the store |
| [590](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/590) | 2026-10-22 | Session proxy returns `token_not_provided` with a valid HF token | Hosted default needs a token; local mode avoids it |
| [628](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/628) | 2026-12-04 | Reduce avoidable waits in conversation and action execution (no body yet) | Watch |
| [626](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/626) | 2026-12-02 | Which model IDs does the hosted backend use? Unanswered | Stock brain is opaque; hosted path is not our reference |

**Code quality.** 608 tests passing on macOS per PR 621; tests exist for lifecycle, moves, gestures, VAD, MCP client, memory. Lint, mypy, uv lock check and pytest run in CI. Heavy use of agent-written PRs; the pull request template asks for an AI-assistance note.

**Take.** ADAPT the gesture classifier idea for P10 and PC7 (see changes), the finish-then-sleep sequence for P12, the pinned-hash model download for P27, the phase-event channel for the phone surface. REJECT the hosted backend and the HF token path. WATCH issues 574 and 608.

## reachy_mini_homeassistant (v0.2.0, last push 2026-10-29)

**What it is.** A HACS custom integration, 20 stars. `custom_components/reachy_mini/manifest.json` declares `iot_class: local_polling`, device type, a zeroconf match on `_reachy-mini._tcp.local.` with manufacturer `pollen robotics`, and one requirement: an `aiortc` wheel stored in this repo, pinned by SHA-256 (`manifest.json`). GitHub reports the license as NOASSERTION, but `LICENSE` is the Apache-2.0 text with a 2026 Pollen header (read-in-code).

**State it exposes (read-in-docs, README "What you get").**

- Sensors: active app, app transport (local or webrtc), voice direction in radians (0 left, pi/2 front, pi right).
- Binary sensors: awake (motors enabled or gravity compensation, derived in `coordinator.py:63`), remote session held, speech detected (sound card voice detection).
- Camera: MJPEG about 10 fps and stills from the robot's WebRTC producer on `ws://<robot>:8443` through one shared session, only while awake.
- Select: motor mode, emotion (81 moves), dance (34 moves), installed app. Selecting stores a name; it does not play.
- Numbers: speaker and microphone volume, 0 to 100.
- Buttons: wake up, go to sleep, stop app, restart app, test sound, restart daemon, play emotion, play dance, start app.
- Service `reachy_mini.play_recorded_move(dataset, move)`; 13 blueprints (dim lights on speech, wake on presence, night volume, snapshot on speech, greet on arrival and others).
- Polling is every 30 s (`const.py:62`) over five daemon REST routes. No broker, no auth (README).

**Problems.**

- Compatibility churn: Home Assistant 2026.10 shipped `av` 19 and the pinned wheel asked for `av<19`; the integration failed to load ([issue 7](https://github.com/pollen-robotics/reachy_mini_homeassistant/issues/7)). A user forked and fixed it; [PR 8](https://github.com/pollen-robotics/reachy_mini_homeassistant/pull/8) added an av19 wheel. [Issue 12](https://github.com/pollen-robotics/reachy_mini_homeassistant/issues/12) asks to use aiortc from PyPI.
- Discovery needs a daemon mDNS record with `manufacturer=Pollen Robotics`, from a feature branch or newer release (README "Use"; [issue 1](https://github.com/pollen-robotics/reachy_mini_homeassistant/issues/1) is a user whose device was not found).
- "Go to sleep" and the daemon's standby differ. [PR 14](https://github.com/pollen-robotics/reachy_mini_homeassistant/pull/14) (open) adds Standby (`goto_sleep` move, motors off, daemon and antenna wake watcher keep running, daemon 1.9 and later) and renames the old button Deep sleep (`/api/daemon/stop?goto_sleep=true`). Pressing either when the backend is stopped raises "already asleep". The same split matters to our P12.
- Open request: start a conversation from Home Assistant with personality and greeting fields ([issue 11](https://github.com/pollen-robotics/reachy_mini_homeassistant/issues/11)).
- Test coverage is five test files for camera, stream, app slot, start app and wake/sleep.

**What to take.** The entity list is a ready checklist for our status page and for any Home surface: awake, speech detected, direction, active app, volume, motor mode, wake, sleep, play move. ADAPT: our Home Assistant surface should be pushed events, not 30 s polling, and must expose conversation state (listening, thinking, speaking, ended with reason), which this integration lacks. REJECT the camera design that needs a second WebRTC consumer on the robot, and the repo-hosted wheel. Our Home hub already talks to the body, so a Home Assistant integration belongs on the hub side, not the body (one definition per thing).

## reachy_mini_mobile_app (v0.9.x, last push 2026-12-09)

**What it is.** Apache-2.0 Tauri 2 app with React 19 and MUI 9 for iOS, Android and desktop (9 stars, 12 open issues). Sign in with Hugging Face, pick a robot from the central list, talk, run apps, drive the head, set volume. It also embeds BLE Wi-Fi setup. The robot is reached through a Hugging Face central signalling Space (`pollen-robotics-reachy-mini-central.hf.space`) and WebRTC, so it works from outside the home (README "Stack"). That is a cloud dependency by design.

**First-time setup flow, which is the part we need (read-in-docs, `docs/BLE_SETUP_FLOW.md`; read-in-code, `src/features/ble-provisioning/protocol.ts:1-60`).**

1. Continuous BLE scan; robots advertise "ReachyMini". Read hardware id from a GATT characteristic.
2. PIN: the serial suffix, 300 s session. A wrong PIN returns "ERROR: Incorrect PIN".
3. Key exchange: x25519; the Wi-Fi password is sealed and sent over BLE.
4. `WIFI_STATUS` returns mode `hotspot`, `wlan`, `disconnected` or `busy`. A hotspot is the robot's own access point and does not count as online.
5. `WIFI_SCAN` (retried 3 times for cache lag), `WIFI_CONNECT_ENC`, poll 45 s; a wrong password goes back to the pick step. `WIFI_FORGET` exists.
6. IP is read over BLE (`NETWORK_STATUS`, refreshes on a 10 s tick), then confirmed by an HTTP probe `GET :8000/api/daemon/status`, 5 s timeout. There is no mDNS fallback because `reachy-mini.local` is flaky on phone networks.
7. Link Hugging Face by device code; success is only "a robot with the matching hardware id appears on the HF central listing". Then a goto-sleep cue over BLE, then a first wake-up wizard.

Commands the daemon does not know are echoed back (`ECHO: <cmd>`), which is how an old robot is detected; the floor is daemon 1.8.2 (`protocol.ts:44-60`).

**First wake-up wizard** ([plan](https://github.com/pollen-robotics/reachy_mini_mobile_app/blob/main/docs/FIRST_WAKE_UP_WIZARD_PLAN.md)): welcome, microphone, motors, speaker, camera, success; the "completed" flag lives on the robot, not the phone.

**What stays local and what does not.** BLE provisioning and the LAN probe need no account. The HF link, central listing, realtime backend token and app catalog do. The `reachy_mini_api` store also mints short-lived OpenAI Realtime keys from a master key (`POST /api/openai/ephemeral`), so some paths reach OpenAI by design.

**Problems found in issues and docs.**

- iOS BLE setup failed with "connection dropped" on every connect for one version ([106](https://github.com/pollen-robotics/reachy_mini_mobile_app/issues/106)); setup screen froze while scanning (102); white screen when Bluetooth permission appears (100); hangs at "Almost there" if the daemon is stopped (92); no clear onboarding path for first-time Wireless setup (110). All closed.
- Android 17: direct local Wi-Fi connections time out ([169](https://github.com/pollen-robotics/reachy_mini_mobile_app/issues/169), [PR 170](https://github.com/pollen-robotics/reachy_mini_mobile_app/pull/170)).
- iOS: "Hugging Face sign-in expired" right after sign-in ([111](https://github.com/pollen-robotics/reachy_mini_mobile_app/issues/111), open).
- Phone keeps a live conversation after Reachy sleeps ([116](https://github.com/pollen-robotics/reachy_mini_mobile_app/issues/116), open); the robot side added the phase event.
- Robot's periodic Wi-Fi stalls, gateway losses, stale central peers and a "libnice abort" are listed as still open (`docs/ROBOT_APPS.md`, "Gaps").
- iOS blocks a plain-HTTP app page as mixed content, Android refuses cleartext, so app web interfaces open in the system browser on the LAN only (`ROBOT_APPS.md`, gap 3). A local web UI on our robot needs the same plan.

**Take.** ADAPT the BLE setup as a design for a fully local first boot: PIN from the serial, sealed Wi-Fi password, hotspot-is-not-online rule, IP probe as the real test, per-error recovery step, completed flag stored on the robot. REJECT the HF sign-in as the success signal; the robot itself should report "joined Wi-Fi and reachable". Unknown: whether a BLE service ships on our CM4 image (`bluetooth_service.py` is in the daemon; we have not checked our image).

## App store mechanism: reachy_mini_api and the daemon app sources

**What it is.** A Node service on a Hugging Face Space (`pollen-robotics/reachy-mini-api`, 1,534 lines in `server/index.js`, license unknown). It fetches all Spaces tagged `reachy_mini` (`index.js:~495`), marks Python apps by the tag `reachy_mini_python_app`, and serves `GET /api/js-apps`, `/api/apps`, `/api/mcp-tools`, `/api/moves`, with a block list and an official list kept in the dataset `pollen-robotics/reachy-mini-official-app-store`. Search is a multilingual embedding (`intfloat/multilingual-e5-small`).

**How apps install and run (read-in-code).**

- The daemon lists apps from the same dataset's `app-list.json` plus Spaces filtered by `reachy_mini_python_app` (`src/reachy_mini/apps/sources/hf_space.py:17-20`), with the stored HF token for private Spaces (`:244-256`).
- Install is a `uv pip install` of the Space into one shared apps virtual environment (`local_common_venv.py:453-480, 629-670`; pip is the fallback). Concurrent installs can corrupt that environment, so the phone verbs refuse with `busy` during any job (`ROBOT_APPS.md`, gap 4).
- Python apps run as daemon-managed processes with full robot access; there is no sandbox for them. JS apps run in a WebView iframe on the phone, which is the only sandboxed kind. One app at a time, enforced by a robot lock (AP1).
- Moderation covers JS apps and MCP tool Spaces only: a regex prescreen, then an 8B classifier returning allow, block or review against a closed taxonomy, fail-closed; a manual block list is a global kill switch (`server/moderate.js:1-50`, README "Catalog moderation"). Python apps and community moves get no review. The stated reason is App Store guideline 1.2.
- The README says there is "no LLM moderation pass" for moves because trajectory data has a smaller blast radius.

**The Space named Reachy_Mini_Apps.** The brief names it, but the fetch returned 401 and the Pollen Space list shows no Space of that name (searched by author). It may be renamed or private. Status: unknown. The store backend above is what the clients actually call.

**Take.** WATCH. For our rule "nothing leaves the home" the catalog cannot be a Hub fetch. ADAPT: a local app list on the hub, signed, with a block list we control; keep the tag idea (a Python app declares itself), keep fail-closed for anything fed to the model, and keep apps one at a time with a lock. REJECT a shared environment with no isolation for third-party code. Our plan has no sandbox entry; add one (see changes).

## Blog: Adding MCP Tools to Reachy Mini (2026-06-03)

Read-in-docs. Remote tools are public Gradio Spaces exposing `/gradio_api/mcp/`; `tool-spaces add <owner/space>` validates the Space, probes the endpoint, discovers tools and writes their ids into the profile's `tools.txt`, "the gatekeeper": a tool is callable only if listed there. Remote tool names are namespaced with a double underscore (`pollen_robotics_reachy_mini_search_tool__search_web`). The registry fails fast on duplicate names. Body-control tools stay local "to keep the trusted core small". The page gives no latency numbers and no data-flow statement, and describes no vetting; vetting exists only in the store backend.

**Stale in places.** The post says only public Spaces and no arbitrary MCP URLs; PR 622 (2026-12-03) added custom URL entries. Its safety rules are the useful part: token from an environment variable, never in the manifest, never the HF token to a custom server, plain HTTP only on private hosts.

**Take.** ADAPT the gate: a per-profile allowlist file plus namespacing and fail-fast on collision. For us a tool is a local call on the hub, so the "remote Space" part is REJECTED.

## Blog: NVIDIA brings agents to life with DGX Spark and Reachy Mini (2026-01-05)

Read-in-docs. Pipecat (audio, video, speech, movement, client UI on port 7860) plus NVIDIA NeMo Agent Toolkit (server on 8001) with a router: a fast text model for small talk, a vision model for questions about the scene, and a ReAct agent with a Wikipedia tool for facts and actions. Models named: Nemotron 3 Nano (30B-A3B), Nemotron Nano 2 VL (13B), router `phi-3-mini-128k-instruct`, speech from ElevenLabs (cloud). Local needs about 65 GB and 28 GB of disk for the two models and a DGX Spark class machine. It runs the simulator by default. No latency, memory or wake-word figures, no session handling, no license statement.

**Take.** WATCH. The three-way router (chat, vision, tools) is a sensible shape for PC5 and P23 on a nearby computer, but ElevenLabs and the hardware are outside our rules and our body. The advice to cap tool steps and confirm before actuation matches EVA 1389.

## Cross-cutting lessons

1. Pollen's direction is a wake word in the daemon, not in the app. Every app then gets it, the audio stays in one place, and a sleeping robot can start any startup app. Our `host/` should score on the daemon stream too (P04).
2. A gate in front of the wake model is what makes it fit a CM4: 15 ms per frame is cheap only if run when someone speaks. Use the sound card's voice flag, then energy, then pre-roll.
3. Licenses for wake models are a trap: openWakeWord's own heads and Pollen's chosen embedding files are CC BY-NC-SA or unclear. Train and host our own head.
4. "Go to sleep" is two things at Pollen now: standby (motors off, daemon and antenna watcher running) and a full stop. The robot should end speech first (PR 621), push a phase event second, then move.
5. Every client needs a conversation phase channel with a reason: ended, sleep, error. Missing it left phones showing live sessions (mobile 116).
6. The newest stock feature (gestures) is a 118 MB local classifier at 62 to 97 ms on a CM4, but its model load froze the app's Python for 1.5 s. Anything loaded after start must not hold the interpreter lock during audio.
7. Third-party code runs unsandboxed on the robot; Pollen moderates only what a phone iframe or the model reads. We need our own line between trusted core and add-ons.
8. First-time setup works without an account up to the Wi-Fi step; the account step is where the cloud begins. Local first boot can keep the BLE half and replace the success signal.
9. Dependency pins break neighbors: one exact `onnxruntime` pin broke Pipecat apps and one `av<19` bound broke Home Assistant. Pin by hash for models, by range for libraries.

## Lessons catalog

Hardware named per row; numbers are labeled. "CM4" means whether it applies to a Compute Module 4 body.

| id | kind | What happened | Numbers | Symptom | Root cause | Workaround or fix and where | CM4 / Local | Plan |
|---|---|---|---|---|---|---|---|---|
| L-02-01 | PERF | Wake word embedding dominates cost | 15 ms per 80 ms frame on a CM4 (author claim in `wake_word.py` docstring); about 90% of cost | Constant CPU while idle if ungated | Embedding model runs every frame | Gate by sound-card speech flag, energy fallback; [PR 1626](https://github.com/pollen-robotics/reachy_mini/pull/1626) | Yes / yes | P04 |
| L-02-02 | PERF | Gate delays first scoring, so phrase start is cut | Pre-roll 24 frames (1.92 s); replay about 450 ms on a CM4 (code comment, claimed) | Missed or late wake on short phrases | Gate opens after speech begins | Keep and replay pre-roll; appsink holds 100 buffers; `wake_word.py:215-226` | Yes / yes | P04 |
| L-02-03 | BUG | openWakeWord scores near zero on onnxruntime 1.27.0 | n/a | Wake word never fires | Library version bug (suspected in the runtime) | Require `onnxruntime>=1.28`; [SDK 1493](https://github.com/pollen-robotics/reachy_mini/issues/1493), [1498](https://github.com/pollen-robotics/reachy_mini/pull/1498) | Yes / yes | P27, P04 |
| L-02-04 | RISK | Wake model licenses are non-commercial or unclear | n/a | Cannot ship Pollen or openWakeWord heads | CC BY-NC-SA heads; feature file license unclear ([oww 348](https://github.com/dscripka/openWakeWord/issues/348)) | Train our own head and feature set we may ship | Yes / yes | P04 |
| L-02-05 | BUG | Short clicks and typing trigger the wake word | 2 false wakes in about 25 min; lite head fired at 0.91 on typing (author, one speaker) | Random wakes at desk | Small head fires near the threshold | Use the full head, threshold 0.85, log near misses; `wake_word.py:34-37` | Yes / yes | P04 |
| L-02-06 | LESSON | Wake accuracy claims are single-speaker | 93% caught (PR 1626, claimed); 91% recall, 0 false in 75 min (issue 514, claimed, custom model) | Overconfident numbers | Small test sets | Our 20-phrase, 2-distance plus 30 min television test | Yes / yes | P04 |
| L-02-07 | WORKAROUND | Python 3.12 has no tflite wheels for openWakeWord | n/a | Install backtracks to an old version | Optional dependency without wheels | Install `--no-deps` plus onnxruntime, ONNX path only ([issue 514](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/514)) | Yes / yes | P27 |
| L-02-08 | RISK | Wake word thresholds that pass in a quiet room fail under TTS | none given | Self-trigger while speaking | Robot's voice reaches microphone | Echo cancellation test and a post-playback drain (our 450 ms) ([1384](https://github.com/pollen-robotics/reachy_mini/issues/1384)) | Yes / yes | P04 |
| L-02-09 | LESSON | Wake placed in daemon, not app, by Pollen | n/a | App must be started to hear a wake word | Design decision, 2026-08-05 and 2026-12-08 | Daemon `--wake-word`; re-arm when an app exits (PR 1626) | Yes / yes | P04, P12 |
| L-02-10 | BUG | Goodbye cut off by the sleep call | Sleep began 11.5 s after `response.done` on a 15 s goodbye after fix (author, logs only) | Robot stops mid-sentence and sleeps | `go_to_sleep` ran at the tool call | Wait for audio end, mute mic, 30 s cap; [PR 621](https://github.com/pollen-robotics/reachy_mini_conversation_app/pull/621) | Yes / yes | P12 |
| L-02-11 | LESSON | Deaf during the goodbye is a trade-off | n/a | "Wait, stay awake" is ignored | Chosen in PR 621 | Document it; our P12 could keep a local "stop" word | Yes / yes | P12 |
| L-02-12 | BUG | Phone keeps showing a live conversation after sleep | n/a | Phone stuck on live view | No end signal | `conversation.phase ended/sleep` ([PR 587](https://github.com/pollen-robotics/reachy_mini_conversation_app/pull/587)); mobile [issue 116](https://github.com/pollen-robotics/reachy_mini_mobile_app/issues/116) still open | Local: yes | P12, P20 |
| L-02-13 | PERF | Gesture classifier match time | 62 ms (user turn), 97 ms (robot sentence), 18 ms + 3.6 ms per token, CM4, measured by the author in a live session | None; first audio unchanged at 141 ms median over 87 turns | One thread, off the event loop | PR 614 `gestures.py:259-300` | Yes / yes | P10, PC7 |
| L-02-14 | PERF | Gesture model load blocks the interpreter | 1.3 s to 0.4 s with an optimized memory-mapped model; app audio fell 1.55 s behind for about 3.4 s (author, robot) | Greeting stutters, late speech | ONNX session creation holds the lock | Load at startup from disk; [PR 630](https://github.com/pollen-robotics/reachy_mini_conversation_app/pull/630) | Yes / yes | P10, P03 |
| L-02-15 | LESSON | Model is 118 MB int8 and can leave partial downloads up to 96 MB | 118 MB disk | Storage fills on a robot with 14 GB | Interrupted download | Remove `.incomplete` under file locks (`gestures.py:77-95`) | Yes / yes | P27 |
| L-02-16 | LESSON | Classifier below p 0.05 picks randomly; forced picks give fear 30% | 30% of neutral sentences (author's test) | Odd negative gestures | Low-confidence outputs | Calm nod and thinking look fill-ins (`gestures.py:36-43`) | Yes / yes | P10 |
| L-02-17 | LESSON | Hosted token expiry broke public downloads | n/a | Model download refused | Expired stored token sent to public repos | Download without token (`token=False`) | Local: n/a | P27 |
| L-02-18 | BUG | Session deaf for 35 to 105 s while the mic level arrives | Every 1 to 3 min, stock app 1.0.1, hosted backend, Wireless (user report) | Robot ignores speech | Unknown (suspected server side, unconfirmed) | Dead ends: Wi-Fi power save off, stock profile, add-ons off, TV off; [issue 574](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/574) open | Maybe / watch our brain | P20 |
| L-02-19 | WORKAROUND | External watcher sends `say` when no audio follows a response | 2 of 2 silent turns recovered (user) | Silent turn | No-response tool call ends a turn | Request one follow-up when a reply has no audio ([issue 560](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/560)) | Yes / yes | PC1, PC7 |
| L-02-20 | BUG | Greeting plays while muted and repeats after unmute | n/a | Surprise greeting | State not gated | Open ([issue 559](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/559)) | Yes / yes | P17 |
| L-02-21 | BUG | Head tracking overrides head moves when not speaking | n/a | Look and dance head parts do nothing | Layer priority | Open ([issue 629](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/629), [526](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/526)) | Yes / yes | P09, P10 |
| L-02-22 | BUG | 100 Hz breathing target causes micro head vibrations | 100 Hz (issue claim) | Head buzz | High-rate `set_target` | Open ([issue 224](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/224)) | Yes / yes | P13 |
| L-02-23 | PERF | Local VAD freezes antennas at speech start; knocks ignored | 160 ms minimum speech, 400 ms silence (code) | Robot reacts to clicks otherwise | Server VAD is late | Silero ONNX, pinned hash; [PR 569](https://github.com/pollen-robotics/reachy_mini_conversation_app/pull/569) | Yes / yes | PC1, P05 |
| L-02-24 | LESSON | Side talk and coughs interrupt the robot | n/a | Answers to the wrong people | Server VAD owns turns | Pluggable turn gate proposed, not merged ([issue 608](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/608)) | Yes / yes | PC1 |
| L-02-25 | BUG | App fails after reboot on daemon 1.9.0 | n/a | App crash loop | Version skew (`reachy_mini.io.jsonrpc` missing) | [Issue 541](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/541) | Yes / yes | P19 |
| L-02-26 | BUG | Upgrade to v1.1 dropped installed tool Spaces | n/a | Tools vanish after update | Manifest migration missed a file | [Issue 597](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/597) | Local: yes | P19 |
| L-02-27 | FIX | Redundant stop-current-app requests treated as success | n/a | False errors on sleep ([599](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/599)) | Daemon stops the app first | Commits 3d3fb31 and 92fcfac | Yes / yes | P12 |
| L-02-28 | LESSON | Idle choice is weighted random | 60/16/16/8 percent (code) | Pleasant variety | Design | `idle_policy.py:55-60` | Yes / yes | P13 |
| L-02-29 | PERF | Home Assistant polls every 30 s | 30 s (code) | Stale state, no live conversation view | Polling design | Use pushed events for ours | Local: yes | P24 (status) |
| L-02-30 | BUG | Home Assistant integration fails to load after core upgrade | HA 2026.10 shipped av 19 (user report) | Integration down | Pinned wheel needs `av<19` | [Issue 7](https://github.com/pollen-robotics/reachy_mini_homeassistant/issues/7); PR 8 | Local: n/a | P19 |
| L-02-31 | LESSON | Sleep has two meanings (standby and deep stop) | n/a | Wake from HA differs by sleep type | Daemon 1.9 added standby | [PR 14](https://github.com/pollen-robotics/reachy_mini_homeassistant/pull/14) open | Yes / yes | P12 |
| L-02-32 | RISK | Auto-discovery needs a daemon mDNS record that older daemons lack | n/a | Device not found | Branch-only feature at the time | Manual IP entry ([issue 1](https://github.com/pollen-robotics/reachy_mini_homeassistant/issues/1)) | Yes / yes | P18 |
| L-02-33 | LESSON | Phone to robot IP by BLE then HTTP probe | 5 s probe, 10 s tick, 45 s join wait (docs) | Right IP, wrong network | AP isolation or phone on cellular | HTTP probe is the real test; no mDNS | Yes / yes | P18 |
| L-02-34 | BUG | BLE setup frozen, white screen, dropped on connect | iOS 0.11.3 and earlier (issues 100, 102, 106, 92) | Setup fails | Platform permission and scan bugs | Fixed in later releases | Local: yes if we ship a phone app | P18 |
| L-02-35 | BUG | `WIFI_STATUS` right after key exchange can return the last reply | retry 3 times (docs) | Shows "not on Wi-Fi" wrongly | Stale response characteristic | Read again until mode or SSID present | Yes / yes | P18 |
| L-02-36 | RISK | Wizard success needs a Hugging Face account | n/a | Local-only users cannot finish | Success signal is the HF central listing | Use robot-reported join as success | Local: yes | P17, P18 |
| L-02-37 | RISK | Wi-Fi power save on the robot suspected for stalls | 3% loss to router, 10% to the Hub before fix (user, one robot) | Lag and drops | Default power save | Turning it off did not cure issue 574 | Yes / yes | P18 |
| L-02-38 | RISK | Python apps are unsandboxed and share one environment | n/a | Bad app can break robot or other apps | Single venv, full process rights | `busy` refusal during installs; no isolation | Yes / yes | P22 |
| L-02-39 | WORKAROUND | Phone cannot open app web UI over HTTP | n/a | Link opens only on LAN | iOS mixed content, Android cleartext ban | System browser plus LAN address (`ROBOT_APPS.md` gap 3) | Local: yes | P17 |
| L-02-40 | RISK | Apps that release media drop the phone session | n/a | Session lost without notice | Media server stops | Open (`ROBOT_APPS.md` gap 2) | Yes / yes | P20 |
| L-02-41 | RISK | Store mints OpenAI keys server-side | n/a | Cloud call from the phone path | Design | Keep out of our path | Local: reject | P22 |
| L-02-42 | LESSON | Exact dependency pin broke another framework's install | onnxruntime 1.27.0 vs Pipecat range (issue) | Apps cannot install | Strict pin on a core dependency | Range `>=1.27,<2` ([PR 1498](https://github.com/pollen-robotics/reachy_mini/pull/1498)) | Yes / yes | P27 |
| L-02-43 | LESSON | Remote tool names are namespaced and collisions fail fast | n/a | Tool shadowing avoided | Design | Registry check (blog) | Yes / yes | P07 |
| L-02-44 | RISK | Blog says no arbitrary MCP URLs; app now allows them | n/a | Docs lag code | PR 622 | Token from environment, HF token never sent | Local: partly | P07 |
| L-02-45 | LESSON | Plan-only issues can close with no code | 7 issues, 9 days | False sign of a feature | Maintainer triage | Check for linked pull requests before citing | n/a | n/a |
| L-02-46 | RISK | NVIDIA path depends on cloud speech and big GPUs | about 65 GB and 28 GB disk for models (article, claimed) | Not usable on a body | Design | Watch only | No | n/a |

## Changes to our plan

- **P04 Wake word.** Change: score on the daemon stream; gate with the sound card speech flag and an energy fallback; keep a 1.9 s pre-roll; hash-pin the shared feature models; log near misses; train our own head with a license we may ship; require `onnxruntime>=1.28`. Proof: `bash scripts/verify.sh robot-wake` with the existing pass lines, plus the gate: during 30 minutes of television speech the embedding runs on under 40 percent of frames, and one CPU-core use stays at or under 25 percent (read from `/proc/<pid>/stat`).
- **P12 Sleep and wake.** Change: on sleep request, finish the reply audio (30 s cap), mute capture, push a phase event with a reason, then move; keep standby (motors off, process warm) separate from a full stop. Proof: `bash scripts/verify.sh robot-wake-sleep`: on a 10 s goodbye the sleep move begins within 1.5 s of the last audio sample and never before it; the phone or status client receives `ended` with reason `sleep` within 1 s of the move.
- **P10 Emotions and dances and PC7 Motion with speech.** Change: evaluate a small local classifier that picks one recorded move per sentence, with a confidence threshold and calm fill-ins; load it before the first audio. Proof: new test `gesture-latency` on the CM4: median match at or under 100 ms, model load at or under 1 s, and microphone audio lag during load under 200 ms (measure the capture queue).
- **PC1 Turn-taking and P20 Errors.** Change: a reply that has only no-response tool calls must trigger one follow-up; add a deaf-session detector (user level above a threshold for 5 s with no speech start) that restarts the session once. Proof: inject a silent-reply case and a deaf window; pass: audible reply within 3 s, recovery line once.
- **P17 and P18 First boot and network.** New entry needed, "P30 First-time setup without an account". Build: Bluetooth provisioning with serial-suffix PIN, sealed Wi-Fi password, hotspot-is-not-online rule, HTTP probe as the "same network" test, a completed flag stored on the robot. Proof: `bash scripts/verify.sh robot-setup`: from a factory image, join a test network with a wrong password then the right one; pass: wrong password returns to the pick step within 45 s, success is reported by the robot with no account and no outbound request to any host outside the home network (packet capture list is empty).
- **P22 Animations and community content and P27 Libraries.** New entry needed, "P31 Add-on sandbox and local catalog": signed local app list, block list on the hub, one add-on at a time, a separate environment per add-on, models and libraries hash-pinned. Proof: an add-on with a bad signature is refused; two concurrent installs, the second refused with `busy`; add-on process cannot write outside its directory.
- **P24 status surface.** Change: expose pushed events (awake, speech, direction, volume, active app, conversation phase) so a Home surface needs no polling. Proof: a client receives a change within 1 s of the event for each field, against Pollen's 30 s polling as the comparison.
- **P19 Updates.** Change: migrate user data (tools, settings) across versions and refuse an app and daemon combination known to be incompatible. Proof: update from a test build with tools and settings, then verify all are present.
- **P07 Tools.** Change: a per-profile allowlist as the gate, namespaced names, fail on duplicates; no remote tools. Proof: duplicate-name registration fails at load with a message naming both tools.
