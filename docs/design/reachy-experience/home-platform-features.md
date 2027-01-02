---
title: "MaiPai Home platform features that the Reachy plan implies"
type: reference
audience: developer
---
The Reachy plan implies 32 MaiPai Home features: voice, people, memory, language, quiet, commands, conduct, personas, tools, vision and workflows. Home builds each once for every client, and a bot keeps only its body half. Each row names existing Home code, what is missing, the client contract, any rule change and the build order. Nothing here is built.

# MaiPai Home platform features that the Reachy plan implies

> **Not available yet.** This page plans work for MaiPai Home and for MaiPai Local on Reachy Mini. None of it is built, and none of it has run on a robot. What works today is [MaiPai Agent](../../dev/agent/index.md).

## How to read this page

Status: a planning document, written 2026-12-11. It changes no code. Home, the Stack and commons were read only: the Home repo at its main checkout, commons at `origin/main` commit `532d35ed8`, the Stack's `docs/components.md`, and the org `SAFETY.md` and `PLATFORM.md` in `.github/docs`.

| Short name | Meaning |
|---|---|
| `HOME/` | `backend/src/` in the Home repo, unless the path starts with `docs/` or `frontend/` |
| `BH/` | commons `bot-host/src/maipai_bot_host/` |
| `SPEC/` | commons `spec/` |
| HFnn | A feature in section 2 |
| Pn | A cross-cutting piece in section 3 |
| HSn | A Home slice in section 4, at most one day each |
| H1 to H10, HP1 to HP17, Q1 to Q10, SC1 to SC9, LS1 to LS6 | Slice ids from the [daily plan](daily-plan.md), the [people and sources design](people-and-sources-design.md), the [quiet mode design](quiet-mode-design.md), the [spoken command design](spoken-commands-design.md) and the [language switching design](language-switching-design.md) (numbered 1 to 6 there) |
| Experience-map ids (C04, MR10, LG04) | Rows of the [experience map](experience-map.md) |
| STK, VC, CH, AP, RB | StackChan; voice chat (browser and phone); written chat; apps (Go, TV, others); any future bot |

Three designs landed in the same folder while this page was written, and are read here for their tier tables, registry record, per-tier model choice and slices: the [spoken command design](spoken-commands-design.md), the [language research page](language-research.md). None of the three is built, and the commons proposals in them have not been sent.

## 1. The principle and the line between Home and a bot

By and large, every intelligence feature is a Home feature, built once in the hub so that robots (Reachy, StackChan, future bots), chat, voice chat and apps all use it. A bot is a thin client. It supplies a body half (hardware control, sensors, a wake word, a capability flag, a client contract) and talks to Home. This is the owner's principle of 2026-12-11.

The org [platform plan](https://github.com/getmaipai/.github/blob/main/docs/PLATFORM.md) says a robot is complete without a hub. It also says a purchased body (Reachy Mini, 2026-09-27) is a connected body whose turns the hub runs. This plan follows the second statement for Reachy. MaiPai Agent and the Stock option stay as they are.

### Who owns what

| Lives in | What always goes there | Examples |
|---|---|---|
| Home (always) | Anything that decides what to say, to whom, in which language, with what memory, under which rule | Who is speaking, memory, language choice, quiet policy, command arbitration, conduct and safety, personas, tool choice, vision understanding, workflows, retention, notices to adults |
| The bot (always) | Anything that touches the body or must act within 100 ms with the hub or the brain down | Motors, eyes, antennas, wake word, clip player, volume hold, hush reflex, stop word, motor and heat guards, camera and microphone capture, face boxes, direction angle, voice detection for ducking, body tool executors |
| Commons (shared library) | Anything two or more bots or Home need to agree on, in one definition | Record shapes in `SPEC/`, vocabularies, the capability registry, client-side parsers and session code in `BH/`, canned-clip rendering, the gesture picker, the conduct floor file, test fixtures that both sides replay |

### Rules

1. **One definition.** A feature that decides something lives in Home. A bot never copies it for speed, and Home never reaches into a body.
2. **Reflexes stay in the body.** The hush, the stop word, the wake word, the volume hold, offline clips and motor safety stay in the body because they must work with the hub down. A reflex carries no policy and stores nothing about a person.
3. **A bot sends evidence, never verdicts.** Direction, face boxes and embeddings, lip activity, speech flags and the played position go up. Home decides who spoke, what it was and whether to answer. Motor and heat faults are the one body verdict.
4. **A feature needs a flag.** Each client declares capability names. Home and shared pages hide a feature for a client without the flag; they never half-turn it on.
5. **Shape first.** A new message or record goes into `SPEC/` and gets a tag before Home or a bot uses it. A name not in the capability registry is refused, so new names go into commons first.
6. **Additive contracts.** A contract change adds fields and messages. Home serves the old and the new shape for one release.
7. **Data stays on the hub.** Embeddings, names and facts about people are encrypted on the hub. A bot host stores none of them under the Home brain.
8. **Prove on a dev hub first.** Each Home slice passes a typed-turn or replay proof on a dev hub (`bun run dev`, never port 8787) before a robot proof.
9. **An off feature costs nothing.** A feature that records or watches people is off by default per robot, imports nothing and uses no memory until an admin turns it on.
10. **Owner gates.** Every `RULES.md` change, safety-gate change and live-hub ship is the owner's. Rows below mark them.

### What each brain option gets

| Option | Gets | Does not get |
|---|---|---|
| Stock | No MaiPai behavior. | All MaiPai features |
| Local Mini and Own | The conduct floor file, the minimal tools and local fixed commands that the plan already has; no new intelligence feature is planned for them | People, face, memory, language policy, personas, vision, workflows |
| Home | Every row in section 2, for every client that declares the flag | A feature whose flag the client lacks |

Owner question: should three decision engines exist twice, once in Home (TypeScript) and once in commons `bot-host` (Python)? This applies to quiet, spoken-command arbitration and language policy; one definition remains the design preference. They are the quiet ladder (HF07, Q1 to Q3), the command arbiter (HF06, SC1 to SC3) and the language policy (HF19, LS1). Each pair replays one fixture set in `SPEC/fixtures`, so the two cannot drift.

## 2. The feature table

### The contract today and the names proposed

Already built (E): a device token for the robot session; `POST /api/turn/stream` with surface `robot`, `speaker_evidence` and `present`; the speech-in WebSocket `/api/stt/stream`; speech out at `/api/tts`; `POST /api/devices/me/attention`, `/me/vision`, `/me/people`, `/me/checkin`, `/me/state`, `/me/events` and `/me/assets`; and the robot channel WebSocket (`HOME/lib/deviceCommands.ts`, `SPEC/schemas/robot-channel-frame.schema.json`, `device-command.schema.json`). Down to the robot, the commands include `mute`, `unmute`, `offer`, `play_move`, `dance`, `notify_gesture`, `announce`, `alarm_set`, `timer_set`, `timer_stop`, `settings_changed` and `asset_changed`. Up from it: `ack`, `offer_answer`, `offer_snooze`, `heartbeat` and `alarm_action`.

In the contract column, "up" is client to Home and "down" is Home to client. Names in backticks that are not marked (E) are proposed.

Capability names that exist in the commons registry: `camera`, `canned_clips`, `child_gate`, `egress_guard`, `health_panel`, `motion`, `own_brain`, `persistent_journal`, `resource_guard`, `speaker_id`, `wake_word`. Names proposed, to go into commons first:

| Proposed name | Plain meaning |
|---|---|
| `voice_session` | The client streams microphone audio to Home and plays reply audio over the session contract |
| `barge_in` | The client ducks its own playback on speech onset and stops on Home's confirmation |
| `spoken_commands` | The client runs body reflexes and answers command results |
| `quiet_mode` | The client has the hush seam and shows the quiet state |
| `people_memory` | The client sends face and voice evidence for people memory (already proposed as P1 in the people design) |
| `source_events` | The client reports direction, screens and playback evidence |
| `language_policy` | The client shows and honors the language state and reports its voices |
| `body_tools` | The client declares body tools and executes them |
| `ambient_sound` | The client posts short audio for sound-event classification |

### Features

Sizes are Home-side estimates in days of work, not measured: S is under 2 days, M is 2 to 5, L is over 5. "Rule" says whether an owner-approved `RULES.md` or safety-gate change is needed; RC1 to RC6 are the six rule changes in section 8 of the people design.

#### A. Session, turn-taking and spoken control

| ID | Feature | Matches | Home today, and what Home needs | Spec records | Client contract | Flag | Also helps | Rule | Size | Depends on | Slice |
|---|---|---|---|---|---|---|---|---|---|---|---|
| HF01 | **Robot voice session.** A Reachy session with the purchased-body profile, the client's capability and tool lists, host placement (the user's computer or a hub sidecar), a warm start with a silent request after a restart | U09, C07, C08, C39, C40, C45, C48, W02, S02 | `HOME/routes/turn.ts` (surface `robot`, `deviceId`, `speaker_evidence`, `present`); `HOME/lib/robotHost.ts` (runs a StackChan Bot app as a sidecar, no Reachy host); `HOME/lib/robotCompanion.ts` (controls level per robot); `HOME/lib/turnMachine/warmup.ts` and `HOME/lib/prefixPrewarm.ts` (cache warm-up). **Extend:** a Reachy device profile, the `hello` frame, host placement, a silent warm request | Existing `device`, `robot-state`, `conversation-turn`; new `robot-hello` | up `hello{capabilities, tools, moves, voices, languages, clock}`; down `hello.ack{profile, settings, session_id}`; up `session.end` | `voice_session` | STK, RB | None | M | P1, P5 | H1; Reachy 29 |
| HF02 | **Turn-taking.** A soft end of turn at 32 ms with a 1000 ms grace, a speculative start inside the grace, a duck to 25 percent on onset, a stop on the service's confirmation, cancel by generation counter | C01 to C05, C09, S05, L03 | `HOME/lib/sttSession.ts` (endpointing), `HOME/lib/sileroVad.ts`, `HOME/routes/stt.ts` (`/stream`), `HOME/lib/speculation.ts` (held speculative start, STT-SMARTTURN-01), `docs/design/full-duplex-speed-2026-11-11.md`. **Extend:** endpoint values per surface, `duck` and `stop` events carrying a generation, partial transcripts (the first about 0.6 s after onset, `FIRST_PARTIAL_S`, then every 0.5 s) | Existing `stt-wire-event`, `turn-stream-event`; new events `speech.onset`, `speech.duck`, `speech.stop` | up audio frames (16 kHz mono) with `played_ms`; down `partial`, `final`, `stop{generation}`; local body ducks on onset | `voice_session`, `barge_in` | VC, STK | None | M | P3, P5 | H4; Reachy 32, 35 |
| HF03 | **Heard-prefix history.** History keeps only the words the person heard; after a cut, the model learns what was left unsaid | C04, C45 | `HOME/lib/interruptedReply.ts` (DUPLEX-06: the unheard text rides into the next turn only, memory only; the stored reply stays the heard prefix). **Extend:** accept the client's played position instead of estimating it | New field `played_ms` or `heard_text` on the turn request | up `playback.position{turn_id, played_ms}` on every flush | `barge_in` | VC, STK | None | S | HF02 | H4b |
| HF04 | **Voices and speech style.** Reply speech in the character's voice, per sentence and streamed; a whisper style for the quiet ask; no spoken filler on the stock-parity profile | C46, C40, V02, V04, PZ03, PZ13 | `HOME/routes/tts.ts`, `HOME/lib/voiceForSpeech.ts` (robot voice chain), `HOME/lib/starterVoices.ts`, `HOME/lib/voiceLibrary.ts`, `HOME/lib/voiceResolve.ts`, `HOME/lib/whisperTurns.ts` (WHISPER-01), `HOME/lib/voiceCues.ts` (REG-02), `HOME/lib/ttsCapabilities.ts`, `HOME/lib/quickReaction.ts` (VOICE-QUICK-01, a spoken filler). **Extend:** quick reaction off per profile (C40 says stock speaks no filler), a whisper style, sentence chunks to the client | Existing `voice-library-entry`, `SPEC/voice/speech-sounds.json` | down `speech.chunk{turn_id, seq, audio, sentence_end}`, `speech.end`; up `speech.cancel` | `voice_session` | VC, STK, AP | None | M | P5, HF01 | H8; Reachy 38 |
| HF05 | **Attentive listening.** Answer when addressed with no wake word: face toward the robot, distance, side talk, media audio, and a follow-up window per person | C01, C06, X10, X13 | `HOME/lib/attentiveListening.ts` (`decideAttention`), `POST /api/devices/me/attention`, `HOME/settings/robotAttentiveKeys.ts` (`robot.attentive.*`), `robot.follow_up.seconds`, `person.robot.may_address`, `HOME/lib/robotPeople.ts`, `docs/design/attentive-listening-2026-12-08.md`. **Extend:** take the source gate result (HF13); stay quieter than the turn allows, never louder | New `attention-frame` (the shape lives only in code and the design today) | up `attention{facing, distance_m, face_count, speaker_person_id, side_talk, media_audio, robot_speaking, spoke}`; down `{speak, reason}` (E) | `camera`, `voice_session` | STK, RB | None | S | P1, P6 | ATTENTIVE-01 (built); HP8 |
| HF06 | **Spoken-command arbitration.** One registry and one arbiter decide, per heard phrase, whether it is a command or only the same word in ordinary speech. Three layers: a body guard (duck on onset, stop word), a transcript grammar, and a model judge that offers the commands as one `run_command` tool in the normal turn. Four tiers by consequence; five outcomes (`act`, `act_undo`, `ask`, `pass`, `drop`) | C23, C25, VO3, L05, U07, AP2 | `HOME/lib/commands.ts` and `HOME/routes/commands.ts` (household "when I say X, do Y", exact match), `HOME/lib/forgetCommand.ts`, `HOME/lib/deviceCommands.ts`, `HOME/lib/quickTimers.ts`, `HOME/lib/sttSession.ts` (partials); `BH/link/commands.py` (eight fixed offline commands), `BH/speech/kws.py` (spotter, 320 ms chunk), `BH/brain/intent_router.py` (Mini only). **New:** the arbiter in Home passing the commons fixtures; `forgetCommand.ts` and `commands.ts` move behind the registry (P7) | New `SPEC/schemas/spoken-command.schema.json` and `SPEC/fixtures/spoken-commands/*.jsonl` (proposals, not sent) | up `partial` and `final` transcripts plus flags `robot_speaking`, `robot_moving`, `alarm_ringing`, `muted`, `asleep`, wake hits; down `command{id, args, owner, outcome}` before the turn runs, else the turn; up `reflex.done{id}` | `spoken_commands` | STK, VC, AP | None; the distress phrases go through HF23, and "forget me" by confirmation question is open question 3 | L | P3, P7, HF02; HF13 for the source class | SC1 to SC9 (SC1 and SC2 in commons first) |
| HF07 | **Quiet mode.** "Be quiet" hushes within 2 s; a ladder of 10 minutes, 1 hour, until morning; a whispered ask before speaking again; state per robot shown on every client; alarms and safety lines pass | None in stock; touches C04, U12, L05, X05 | `household.quiet_hours.*`, `person.quiet_hours.*` and `quietHours()` in `HOME/lib/notifications.ts`; the `quiet_here` alarm action in `HOME/lib/deviceCommands.ts`; `HOME/lib/whisperTurns.ts`. No spoken quiet state exists. **New:** a Home read-only mirror of body-owned quiet state, plus a hook before speech that drops output while the robot keeps hearing, the ask policy. The body keeps the hush reflex | New `quiet-state` (stage, until, started_by, listen_level); `SPEC/fixtures/quiet-ladder.json` shared with the body core | down `quiet.state{stage, until, listen_level}`; up `quiet.request{source}` (voice, touch or dashboard), `quiet.answer{yes, no or silence}`; replies gain `priority: safety` | `quiet_mode` | STK, VC, AP | **Yes:** the distress list and the alarm pass-through need a safety review | L | P3, P4, P5, P6, P7, HF04, HF23 | Q1 to Q10 (Q8 is the Home adapter) |
| HF08 | **Household voice commands on a robot.** "When I say X, do Y", authored in Home settings, becomes registry rows at tier 1, whole form only, with a corpus check that refuses a phrase that fires too often in everyday speech | None in stock; nearest AN14, AN16 | `HOME/lib/commands.ts`, `HOME/routes/commands.ts` (exact phrase match, two fixed action shapes; its header says it is not a spec record and does not sync to robots). **Extend:** write the rows into the registry, run on the robot surface, add a body-action shape, apply age gates | New `command` record (promote from code), stored as registry rows | down `command{id, args}` as HF06 | `spoken_commands` | STK, VC | None | S | P7 | SC7 (household edits) |

#### B. People, faces, voices and sources

| ID | Feature | Matches | Home today, and what Home needs | Spec records | Client contract | Flag | Also helps | Rule | Size | Depends on | Slice |
|---|---|---|---|---|---|---|---|---|---|---|---|
| HF09 | **Voice recognition.** Identify who is speaking among enrolled household voices (one to many), with a verdict of known, unknown or tie, and keep no audio | IL09, MR10 (stock has none) | `HOME/lib/biometricPrints.ts` (voice prints, hub-owned enrollment, encrypted), `HOME/routes/voicePrints.ts` (`/enroll`), `HOME/lib/voiceMatch.ts` and `voiceMatchVerdict.ts` (a one-person agree or disagree check, held in memory), the Stack's `speaker-embedding` route (`stack/backend/src/roles.ts`); `BH/speech/voiceprint.py` does CAM++ on a robot. **Extend:** a one-to-many identify call; calibrate TitaNet-small scores (HP10) | Existing `biometric-print`, `household-voice`; new `voice-identify-result` | up the turn's audio (2 s of speech or more), or `voice.embedding{vec, dur_s}`; down `speaker{person_id or null, basis, level}` | `speaker_id` (E) | STK, VC, AP | None for enrolled people | M | P5, P10 | HP10 |
| HF10 | **Face recognition.** Recognize enrolled people from a face embedding, with a margin and agreement over several frames | VI06, K04, IL10, X15 | `HOME/lib/biometricPrints.ts` (FACE-01, hub-owned, encrypted), `HOME/routes/biometricPrints.ts` (`/sync`, `/enrollments`), `HOME/lib/robotPeople.ts`, `HOME/lib/faceModelPins.ts`; `BH/vision/gallery.py` and `BH/link/prints.py` match on the robot against synced prints. **Extend:** a hub-side match call so prints never leave the hub | Existing `biometric-print`; new `face-observation` | up `face.observation{track_id, embedding, box, lip, bearing, size_px, t_ns}`; down `face.verdict{track_id, person_id or null, level}` | `camera` (E) | STK, AP | None for enrolled people | M | P5, P10, P11 | HP1, HP3 |
| HF11 | **Speaker evidence and access.** Join voice, face and direction into one `speaker_evidence`; with two faces in view attach none; cap observed and remote matches at `tentative`; recheck a private reply when the room changes | C06, C17, X14, MR11 | `HOME/lib/turnContext.ts`, `HOME/lib/speakerLine.ts` (names only from confirmed or signed-in evidence), `HOME/lib/turnMachine/speaker.ts`, `speaker_evidence` and `present` in `conversation-turn`; `BH/speaker_evidence.py`, `BH/speaker_fusion.py`. **Extend:** a `source_evidence` object beside it, the cap, the recheck | Extend `conversation-turn` (`source_evidence`), `scene-observation` kinds, `personRef.presence` | up with each turn `speaker_evidence`, `present`, `source_evidence`; down `turn.recheck` | `speaker_id`, `camera` | STK, VC | **Yes:** RC1 to RC6 for the observed cap | M | HF09, HF10, P11 | HP8 |
| HF12 | **Person and source scene model.** One in-memory picture of the room per robot: face tracks, voice tracks, sound sources (person, screen, device, robot self), screens with modes, and a scene sentence for the brain | C06, L06, AU07, AU08, VI07, IL08, IL11 | `HOME/lib/scene.ts`, `HOME/lib/sceneAutoStates.ts` (`mediaPlaying`, `callInProgress`; its comment says no session registry exists), `HOME/lib/sceneSuppression.ts`, `HOME/lib/robotVision.ts` (a 90 s sentence). **New:** tracks and sources in `HOME/lib/sourceMap.ts`, RAM only | Extend `scene-observation`; new `sound-source` | up `perception.sample{t_ns, angle_rad, speech, head_yaw, body_yaw, playing, moving}` at 10 Hz; `face.observation`; down `scene.state`, `look{bearing}` | `source_events`, `camera` | STK, AP | RC1 to RC6 apply to what is stored; the RAM picture follows the no-disk style of RULES.md A1 | L | P5, P11, HF10 | HP1 to HP4 |
| HF13 | **Playback gate and call mode.** Answer only a voice tied to a person in the room or on a call; stay silent for a TV, music or a recording; call mode starts only from the room; a join notice | C06, AU08 (stock has none) | `HOME/routes/turn.ts` has no source test; `HOME/lib/attentiveListening.ts` reads `media_audio` and `callInProgress`. **New:** the source gate in the turn route, a per-robot call mode, the join notice | New `source-evidence`; `presence: remote` | up `source_evidence{class, mode, bearing, screen_id}` per turn; down `call.mode{on or off}`; up `call.request` | `source_events` | STK, AP | **Yes:** a robot that answers a remote person (RC set and the counsel review) | L | P3, P8, P11, HF05, HF11 | HP1, HP5a, HP5b, HP6 to HP8 |
| HF14 | **People memory.** Recognize and remember people who were never enrolled: observed identities in tiers that age out, names and facts attached by speech, corrections win, merge and split, caps and forget | MR10, MR11, K04, PZ15 | Missing: `HOME/lib/peopleMemory.ts`, `HOME/routes/peopleMemory.ts`. Parts exist: encrypted prints (`HOME/lib/biometricPrints.ts`), `HOME/lib/personLifecycle.ts` (erasure), `HOME/lib/memoryJudge.ts`, `HOME/lib/gate/retention.ts`. **New:** tables for observed identities, prints, encounters and sources, and the aging job | New `observed-identity`, `observed-print`, `encounter` | up `face.observation` and `voice.embedding` (HF09, HF10); down `person.hint{person_ref, tier, name}` only at the allowed level | `people_memory` | STK, AP | **Yes:** RC1 to RC6 | L | P8, P9, P10, HF09 to HF12 | HP9 to HP13b |
| HF15 | **People page, pause and notices.** Adults list, merge, split, forget and pause; a first-save notice; a notice to adults when the feature turns on | MR13, MR14 | `frontend/src/apps/people`, `HOME/routes/people.ts`, `HOME/lib/notifications.ts`. **Extend:** the list, merge, split, forget all, pause, and a per-robot admin switch that needs `device.ambient` at `continual` | New `settings-key` entries `people_memory.*` | down `notice{id, text_id}` (the spoken first-save line) | `people_memory` | AP, STK | Part of RC1 to RC6 | M | HF14, P6, P8 | HP14 |
| HF16 | **Remote people on a call.** A caller is a person with presence `remote`, a channel tag and cross-channel match thresholds; nothing is saved before the join notice | None in stock | Missing. Builds on HF13 and HF14 | Extend `observed-identity` (`channel`, `presence`) | As HF13 and HF14 | `people_memory`, `source_events` | STK, AP | **Yes:** RC1 to RC6 plus the counsel review | M | HF13, HF14 | HP15 |
| HF17 | **Ambient sound events.** Classify a sound once (smoke alarm, glass, bark, knock), drop the audio, let the event ride into turns as labeled background; a notable event may become an offer; an emergency takes the fixed alarm path | IL08, HM15 (stock has none) | `HOME/lib/hear.ts`, `hearSampler.ts`, `hearNotify.ts`, `hearStack.ts`, `HOME/lib/safetyAlarm.ts`, `HOME/lib/sceneSuppression.ts`, `HOME/routes/sceneAlerts.ts`, `HOME/settings/ambientKeys.ts` (`device.ambient`), RULES.md Ambient sensing A1 to A4. **Extend:** Reachy posts at most 4 s of audio, gated by a body sound sentry | Existing `scene-observation` (`sound` kind), `SPEC/vocab/sound-events.json` | up `hear.sample{audio of 4 s or less, reason}` or `scene.event{kind, class, score}`; down `scene.alert` through device commands (E) | `ambient_sound` | STK, VC, AP | None: A1 to A4 already govern it; Reachy stays at `none` until an admin turns it on | M | P5, P6, HF26 | SCENE-02c (Home); Reachy 32 |

#### C. Memory and language

| ID | Feature | Matches | Home today, and what Home needs | Spec records | Client contract | Flag | Also helps | Rule | Size | Depends on | Slice |
|---|---|---|---|---|---|---|---|---|---|---|---|
| HF18 | **Long-term memory on the robot surface.** Remember and forget by voice with quiet saves; a memory block at session start; per person; sensitive facts refused in code, not only in text | C18, C43, MR01 to MR14, PZ15, U13 | `HOME/lib/memory.ts`, `memoryJudge.ts`, `memoryIngestion.ts`, `memoryShape.ts`, `HOME/routes/memory.ts`, `HOME/lib/forgetCommand.ts` (a forget is honored or refused, never "Got it" with the record kept), tables `memory_records` and `memory_embeddings` (Stack `embed` role), `HOME/lib/conversationOpening.ts`, `docs/design/memory-ladder-2026-11-03.md`. **Extend:** robot-surface semantics (silent save, no announcement, no 60-fact cap) and person binding from speaker evidence | Existing `memory-record` | None new: the turn carries `speaker_evidence`; down `memory.saved{silent}` optional | None | VC, CH, STK, AP | None | M | HF11, P9 | H6; Reachy 36 |
| HF19 | **Language policy.** The Speak set (default language plus a chosen list) is the strongest guard against a wrong-language reply; Understand is a separate setting. Detect each turn's language from audio and transcript, answer in it with hysteresis, return to the default at once on a clear default turn, honor "speak Spanish", never switch inside a sentence | LG01 to LG10, C20, PZ16, V04 | `HOME/lib/locale.ts` and `supportedLocales.ts` (interface locales en-US, en-GB and es only), `HOME/lib/turnMachine/languageLine.ts` (I18N-C1, adult written turns), `isSafeAutoTranslation` in `locale.ts`. No language detection was found in `backend/src`. The Stack's speech-in models are English; Parakeet v3 is pinned and starts only when chosen (`stack/docs/components.md`, merged language research). **New:** `HOME/lib/languagePolicy.ts`; candidate detector chosen by the merged bench; no lead model until measured, a transcript check (Lingua, at least 3 words), state per speaker | New `language-state`; turn fields `response_language`, `language_source`, `language_confidence`; fixtures in `SPEC/fixtures` | up `final{lang_scores}`; down `language.state{active, default, source}`; up `language.request{lang}` | `language_policy` | STK, VC, CH, AP | **Yes:** a review of crisis and refusal lines in other languages (section 6) | L | P3, P12, HF04, HF20 | LS1 to LS4 |
| HF20 | **Language and voice capability map.** Report the languages the speech-in and speech-out engines serve and which voice speaks each; offer only those; fall back to text on the dashboard when no voice exists; keep one `preferred_language` fact per person. Hearing is split from speaking: Understand (auto or a list) and Speak (English only, English plus a list, or all) are two settings, plus an owner-set `speak_lang` per person ([language design, section 2](language-switching-design.md#2-understand-and-speak)) | LG01, LG07, V02, V04, R23 | `HOME/lib/ttsCapabilities.ts` (nonverbal tags only), `HOME/lib/voiceLibrary.ts`, `voiceResolve.ts`, `voiceCatalog.ts`. The Stack's speech-out is Pocket TTS English on p16 and p32, Chatterbox Turbo (English) on p64 and VoxCPM2 on p128. **New:** a capabilities call; Stack pins for a multilingual speech-in model (Parakeet v3 or Qwen3-ASR) and a voice per language | Extend `voice-library-entry` (languages); new `speech-capabilities` | down `hello.ack{languages, voices}`; up `language.request{lang}` | `language_policy` | VC, CH, STK, AP | None; needs a Stack change | M (Home) plus L (Stack) | P12, HF19 | LS3, LS4; H8 |

#### D. Conduct, safety and character

| ID | Feature | Matches | Home today, and what Home needs | Spec records | Client contract | Flag | Also helps | Rule | Size | Depends on | Slice |
|---|---|---|---|---|---|---|---|---|---|---|---|
| HF21 | **Conduct floor, length and honesty.** Short by default (one to two sentences, under 25 words), kind tone, honest limits, brief tool summaries, one safety sentence; a floor every client gets | C10 to C16, C19, C20, C26, PZ02, PZ24 to PZ36, ML4 | `HOME/lib/persona.ts`, `composer.ts`, `promptPrefix.ts`, `replyConstraints.ts`, `HOME/lib/safety.ts` (output gate), RULES.md Chat turn rules 0, 1 and 10. Missing: a robot-surface stock character preset and the floor file (`SPEC/conduct/floor.json` is a plan, absent from commons today). **Extend:** the preset and a length constraint by surface | New `conduct-floor` | None (brain side) | None | All | **Yes:** a safety-floor change (the H3 owner gate) | M | HF01, P3 | H3; Reachy 31, 21 |
| HF22 | **Age and guest gates on a robot.** An unknown speaker is held to the child band; no follow-up window for a child or unknown speaker; a remote caller at the unknown band; a controls level per robot | C14, C17, X14 | `HOME/lib/ageBand.ts`, `contentCeiling.ts`, `HOME/lib/gate/decide.ts`, `HOME/lib/turnContext.ts` (`effectiveBand()`), `HOME/lib/robotCompanion.ts`, `childDisclosure.ts`, `adultLock.ts`; `BH/child_gate.py`. **Extend:** the remote-caller band; test the gates from a Reachy turn | Existing `content-ceiling`, `person` | down `child_present{bool}` (E); up speaker evidence | `child_gate` (E) | STK, VC | None | S | HF11 | H3; Reachy 31 |
| HF23 | **Safety, crisis and alarm priority.** Crisis lines and sensor alarms use fixed paths that pass quiet mode and the language state | C15, C16, HM15 | `HOME/lib/safety.ts`, `HOME/lib/safetyAlarm.ts` (no model, turn, TTS or package imports), `HOME/lib/alarms.ts`, org `docs/SAFETY.md` (crisis handling cannot be turned off), `SPEC/safety/`. **Extend:** a `priority: safety` flag on replies, a distress phrase list on the hub, fixed clips per language | Extend `turn-stream-event` (`priority`); new `SPEC/safety/distress-phrases.json` | down `speech.chunk{priority: safety}`; down `alarm` (E) | None | All | **Yes:** the distress list and the quiet pass-through | M | P3, P4 | Q6 |
| HF24 | **Personalities and switching.** Stock profiles as Home presets (prompt, voice, tool list, greeting); switching by voice, page or tag; a switch restarts the session; audience floors | V01, V03, C11, C27, C44, PZ01 to PZ23, AN15, AN16 | `HOME/lib/persona.ts`, `HOME/lib/companions.ts`, `companionPersonality.ts`, `companionPersonalityDials.ts`, `characterSheet.ts`, `HOME/routes/companions.ts`, `HOME/lib/robotCompanion.ts` (audience floors all, teen and adult), `SPEC/schemas/companion-pack`. **Extend:** import Pollen's 16 profiles (Apache-2.0 per the daily plan; recheck the license), a per-profile length rule, a session restart on switch, tag codes (`usr_`, `hf_`) mapped to presets | Existing `companion-pack` | down `persona.changed{id, voice}`; up `persona.request{id or tag}` | None | VC, CH, STK, AP | Confirm that the existing audience floor covers profiles with mild profanity or mocking (`mars_rover`, `sorry_bro`) | M | HF21, P4 | H10; Reachy 39 |
| HF25 | **Greeting, goodbye and initiative.** One greeting per session in character or a silent start; never speaks first afterward; the goodbye finishes and cannot be interrupted; initiative only through offers | C28 to C35, U07, PZ08, PZ09, PZ12, X03 | `HOME/lib/robotOffers.ts` (INITIATIVE-01), `HOME/lib/conversationOpening.ts` (NAT-07b, what a conversation may open with), `HOME/lib/quickReaction.ts`. **Extend:** a greeting policy by profile, `go_to_sleep` semantics, a deaf-after-goodbye flag to the client | New fields in `hello.ack` (`greet_mode`) | down `session.greet{mode}`, `session.end{reason}`; up `sleep.done` | `voice_session` | STK | None | S | HF01, HF28, P4 | H5; Reachy 33, 34 |
| HF26 | **Offers, timers and alarms.** The robot says household alarms, timers and offers at a fitting moment, never over a person, with an antenna offer gesture and a spoken answer | X16, C29 | `HOME/lib/robotOffers.ts`, `alarms.ts`, `alarmActions.ts`, `alarmCalls.ts`, `quickTimers.ts`, `reminderActions.ts`, `deviceCommands.ts` (`offer`, `alarm_set`, `timer_set`, `announce`); `BH/initiative/offer.py`, `alarm.py`. Mostly built. **Fix:** the alarm volume floor (code review item 13, per the quiet design) and suppression during a call or quiet | Existing `robot-offer`, `alarm`, `quick-timer` | As built (E): `offer`, `offer_answer`, `offer_snooze`, `alarm`, `timer_*` | `motion` (E) | STK | None | S | HF07, HF13, P4 | INITIATIVE-01 (built); Reachy 33 |
| HF27 | **Emotion and gesture hints.** Each turn carries an act, an emotion and an optional reaction move in the body's own vocabulary; one reaction per turn, after speech | C37, C38, U02, M05 to M07, PZ05, PZ07, LG08 | `HOME/lib/turnSignal.ts` (ACT-01), `SPEC/schemas/turn-signal`, `SPEC/vocab/emotion-map.json`, `SPEC/vocab/presence-states.json`, device commands `play_move`, `notify_gesture`, `dance`. **Extend:** a `react_move` field resolved through the move list in `hello`; the gesture picker (daily plan C9) goes to commons | Extend `turn-signal` (`react_move`); `robot-hello.moves` | down `turn.signal{act, emotion, react_move}`; up `move.done` | `motion` (E) | STK, AP | None | S | HF01, HF28 | H2; C9 |

#### E. Tools, vision, workflows and health

| ID | Feature | Matches | Home today, and what Home needs | Spec records | Client contract | Flag | Also helps | Rule | Size | Depends on | Slice |
|---|---|---|---|---|---|---|---|---|---|---|---|
| HF28 | **Tool surface.** The stock tool behaviors (dance, emotion, head, tracking, camera, sleep, idle, volume, status, time, remember, forget, tasks) plus Home's web search and weather; body tools run on the body; descriptions carry the rules | AP2, IL44 to IL61, C13, C21 to C25, C36, C41, C47, U02, U10, VO3, ML2, ML3 | `HOME/lib/turnMachine/toolGates.ts`, `toolGuidance.ts`, `HOME/lib/household/registry.ts` (one seam for household tools), `HOME/lib/toolBrake.ts`, `toolUndo.ts`, `HOME/lib/deviceCommands.ts`, `SPEC/llm/tool-call-corpus.json`. Missing: a robot tool table. **New:** body tools declared by the client in `hello`, executed as a call and a result | New `body-tool` (name, schema, description, wants_followup) | up `hello.tools[]`; down `tool.call{id, name, args}`; up `tool.result{id, ok, data}` | `body_tools` | STK, RB | None | L | P1, P3 | H2; Reachy 30 |
| HF29 | **Vision understanding.** "What do you see" answered from the current look or one picture per call after the head stops; a short-lived scene sentence while the camera is on; always, on request or off per robot | K01, C22, C42, U13, VI05, VI08 to VI10, IL51 | `HOME/lib/robotVision.ts` (ROBOT-VISION-01), `POST /api/devices/me/vision` (purpose `scene` or `ask`), RULES.md Robot vision R1 to R4, the `robot.vision` setting (`continual`, `on_demand`, `none`), the Stack's `vision` role (`qwen3-vl-4b`, p128 only) and the look capability, `SPEC/schemas/look-result`. **Extend:** the camera tool maps to `purpose: ask` with the question | Existing `look-result` | up `vision.frame{jpeg, purpose, question}`; down `vision.answer{text}` or the tool result | `camera` (E) | STK, AP | **Yes:** R1 and R4 if the model itself sees the picture (the H7 owner gate) | M | HF28, P6 | H7; Reachy 37 |
| HF30 | **Workflows.** Tools that run in the background and report back: timers, reminders, routines, start-and-notify; one spoken follow-up; cancel and status by voice | C36, C40, C41, AP4, IL59 | `HOME/lib/scheduler.ts` (durable jobs), `plugins.ts`, `skills.ts`, `jobs.ts`, `backgroundWork.ts`, `HOME/lib/agentRun/`, `toolBrake.ts`. **Extend:** a background event message to a robot session, `task_status` and `task_cancel` tools, routines spoken through offers | Existing `scheduled-task`, `quick-timer` | down `background.event{job_id, text}`; up `task.cancel{job_id}` | None | VC, STK, AP | None | M | HF26, HF28, P4 | Reachy 30 |
| HF31 | **Robot clips.** Canned lines for a lost brain, heat, a fall and a reconnect, rendered in the household voice and pushed to the robot as assets | X09, U01, T06, C48 | `HOME/lib/robotClips.ts` (306 lines, not read in depth), `HOME/lib/robotAssets.ts`, `/me/assets`, the `asset_changed` command, `SPEC/schemas/robot-asset-manifest`; `BH/speech/offline_clips.py`, `clip_render.py`. **Extend:** a Reachy pack and its event rules | Existing `robot-asset-manifest` | down `asset_changed{id}` (E); up `GET /me/assets/{id}` (E) | `canned_clips` (E) | STK | None | S | HF04, P1 | H9; Reachy 22 |
| HF32 | **Robot health and status.** Battery, heat, motor faults, link state and self-test results reach Home; adults get one notice per outage; `robot_status` answers from the hub | HM01 to HM16, UP3, IL55, HM15 | `HOME/lib/robotCheckin.ts`, `robotOfflineWatch.ts` (one outage notice), `/me/state`, `/me/checkin`, `SPEC/schemas/robot-state`, `health-item`, `robot-self-test-result`, `HOME/lib/healthSnapshot.ts`, `robotSelfTest.ts`, `robotSoftware.ts`. **Extend:** Reachy fields (CPU temperature, throttle flags, motor error, battery once a reading exists) and thresholds that raise notices | Extend `robot-state` | up `state{...}` and `checkin` (E) | `health_panel` (E) | STK | None | M | P4, P8 | Reachy 19, 28 |

Count: 32 features (HF01 to HF32). Features with a rule change for the owner: HF07, HF11, HF12 (stored parts), HF13, HF14, HF15, HF16, HF19, HF21, HF23, HF29.

## 3. Cross-cutting platform pieces

Each piece serves several features. The table is in build order: a later row may use an earlier one, never the reverse.

| Step | Piece | What it is | Home today | Features that depend on it | Size |
|---|---|---|---|---|---|
| P1 | **Client contract and session hello.** One `hello` and `hello.ack` that carry capabilities, tools, moves, voices, languages and clock; the session id; versioning | The tiny contract every client implements first | A device token, `/me/*` routes and the robot channel exist (`HOME/lib/deviceCommands.ts`, `HOME/routes/devices.ts`); no `hello` | HF01, HF05, HF20, HF25, HF27, HF28, HF31 | M |
| P2 | **Proof harness.** The typed-turn suite and a replay harness that feeds recorded scenes to a dev hub with a fake body | Lets every slice prove itself with no robot | `conduct --brain home` is named in the daily plan; fixtures are in the people design | Every row; the first proof for each slice | M |
| P3 | **Voice turn pipeline hooks.** Ordered hooks around a turn: after transcript (language, command arbitration, source gate, addressee), before the model (persona, memory), before speech (quiet, conduct filter, priority), on barge | One place where policy attaches, so no feature edits the route | `HOME/routes/turn.ts` and `HOME/lib/turnMachine/` run the turn; no hook registry | HF02, HF04, HF06, HF07, HF13, HF19, HF21, HF23, HF28 | M |
| P4 | **Event bus to clients.** State pushes over the robot channel: quiet, language, persona, scene, call, notices; plus the presence vocabulary | One way for Home to tell every client what changed | The robot channel WebSocket and `SPEC/vocab/presence-states.json` exist; browsers use their own paths | HF07, HF23, HF24, HF25, HF26, HF30, HF32 | M |
| P5 | **Audio and video session service.** A hub registry of live sessions per client: microphone stream in, reply audio out, barge events, frames and perception samples, with one clock | The missing piece that `HOME/lib/sceneAutoStates.ts` names: "No active duplex/session registry is currently exposed by the hub" | `HOME/lib/sttSession.ts` per request; `HOME/routes/stt.ts`; no registry | HF01, HF02, HF03, HF04, HF07, HF09, HF10, HF12, HF17 | L |
| P6 | **Per-robot policy and settings.** Device-scope keys (`robot.*`, `device.ambient`) and their admin gates, layered over household and person values | Where each feature's switch lives | `HOME/lib/settings.ts`, `settingsRegistry.ts`, `HOME/settings/robotAttentiveKeys.ts`, `ambientKeys.ts` | HF05, HF07, HF15, HF17, HF29 | S per feature |
| P7 | **Command registry.** One record per command, defined once in commons `spec`: tier, armed-when, phrases by language (whole, head, guards), slots, sources, policy, undo, handler, brain support, household edit rights. Quiet, language, sleep, forget and call commands add rows; none adds its own matcher | The shared table HF06 needs, from the spoken command design, section 6 | `HOME/lib/commands.ts` (household only); `BH/link/commands.py` (eight fixed, offline) | HF06, HF07, HF08 | M |
| P8 | **Notifications to adults.** New notice types: first save of a person, call join, people memory turned on, robot offline, safety | The way an adult learns what the robot did | `HOME/lib/notifications.ts`, `notificationTypes.ts`, `notificationCopy.ts`, `HOME/routes/notifications.ts` | HF13, HF14, HF15, HF32 | S |
| P9 | **Retention and forget engine.** One answer to "may this be saved", an aging job, caps, a forget ledger replayed after a restore, erasure with the person | Keeps new data classes bounded | `HOME/lib/gate/retention.ts` (`mayRetain`), `HOME/lib/libraryRetention.ts`, `HOME/lib/personLifecycle.ts`, rule 6a | HF14, HF15, HF18 | M |
| P10 | **Embeddings and biometric storage.** Encrypted stores for voice, face and observed prints; the memory embeddings table | Where vectors live and how they are deleted | `HOME/lib/biometricPrints.ts`, `HOME/lib/secrets.ts`, tables `memory_embeddings`, `episode_embeddings`, `biometricPrints` | HF09, HF10, HF14 | M |
| P11 | **Person and source scene model.** The RAM model of tracks, sources and screens, and the verdict flow of the people design | One model that fuses direction, faces, lips and voices | `HOME/lib/scene.ts` holds scene state only | HF10, HF11, HF12, HF13 | L |
| P12 | **Language policy service.** State per speaker and conversation, the hysteresis rules, the capability map and the person fact | One place that decides the language | `HOME/lib/locale.ts` (interface locale only) | HF19, HF20 | M |

## 4. A proposed order for Home work

Crawl before walk: the contract and the pipe first, then slices that give a robot the stock feel (the H1 to H10 track of the daily plan), then new features, then people memory behind the owner's rule changes. Each slice is at most one day and ends in one proof line on a dev hub. "Bot in parallel" is the tiny client change a bot needs so the slice can be proven end to end; every one is a few functions in the bot host or in commons `bot-host`.

### The first week, named

| Slice | Day | Builds | Proof on a dev hub | Bot in parallel | Owner gate |
|---|---|---|---|---|---|
| HS1 | 1 | The Reachy profile, `hello` and `hello.ack`, the `robot-hello` record (HF01, P1) | A typed-turn suite starts a session and reads the tool and move lists back | Send `hello`; read `hello.ack` | None |
| HS2 | 1 | The replay harness and the typed-turn suite for the Home brain (P2) | A fixture replays and prints one result line | A fake body that plays a fixture | None |
| HS3 | 2 | The pipeline hook registry with an ordered no-op chain (P3) | A test shows hooks fire in order and a failing hook never fails the answer (rule 6) | None | None |
| HS4 | 3 | The robot tool table and body tool calls and results (HF28) | `conduct --brain home --only tools` | Report a `tool.result` for each body tool | None |
| HS5 | 4 | The stock character preset and the length rule for the robot surface (HF21, HF24 first part) | `conduct --brain home --only rules`; the floor change is drafted, not merged | None | The floor change |
| HS6 | 5 | End-of-turn values per surface, `duck` and `stop` events with a generation counter (HF02) | Home's voice-speed bench and typed endpointing proof | Duck and stop on events; send `played_ms` | None |

### Weeks 2 to 4: the stock feel, then the first new features

| Slice | Day | Builds | Proof on a dev hub | Bot in parallel | Owner gate |
|---|---|---|---|---|---|
| HS7 | 6 | The event bus frames: `quiet.state`, `language.state`, `persona.changed`, `scene.state` (P4) | A fake client receives each frame once, in order | Receive and log them | None |
| HS8 | 6 | The heard-prefix report (HF03) | A cut-reply test repairs history | Send `playback.position` on flush | None |
| HS9 | 7 | Memory on the robot surface: silent save, forget, the block (HF18) | `memory --brain home` | None | None |
| HS10 | 8 | Greeting, silent start and the uninterruptible goodbye (HF25) | `conduct --brain home --only initiative` | Honor `session.greet` and `session.end` | None |
| HS11 | 9 | Home's arbiter on the commons registry and its seed fixtures, with the reflex list (HF06, P7; SC1 and SC2 land in commons first) | `commands-arbiter: PASS true_acted>=0.95 mention_acted=0` on the shared fixtures | Run reflexes; send `reflex.done` | None |
| HS12 | 10 | Quiet state, the output-drop hook and `quiet.request` (HF07 first part) | A fake client sees speech dropped and a safety reply pass | Hush seam; show `quiet.state` | The distress list |
| HS13 | 11 | The quiet ladder and the whispered ask (HF07 second part) | The shared `quiet-ladder.json` fixture passes in Home and in the body core | Play the ask clip | None |
| HS14 | 12 | Voices per character, whisper style, filler off by profile (HF04) | `conduct-language --brain home` for voices | Play `speech.chunk` audio | None |
| HS15 | 12 | The Reachy clip pack and its event rules (HF31) | `robot-clips --brain home` | Fetch the assets | None |
| HS16 | 13 | `react_move` on the turn signal (HF27) | The same move as the stock gesture picker on 18 of 20 sentences | Resolve `react_move` against its move list | None |
| HS17 | 14 | Personalities as presets and switching (HF24 second part) | `conduct --brain home --only character` | Send `persona.request` on a tag | None |
| HS18 | 15 | The camera tool on `purpose: ask` (HF29) | `conduct --brain home --only camera` | Send a frame after the head stops | R4 only if the model sees the picture |
| HS19 | 16 | Robot health fields and notices (HF32, P8 part) | A fake state post raises one notice | Post temperature and motor fields | None |
| HS20 | 17 | The alarm volume floor and call or quiet suppression (HF26 fix) | An alarm rings during quiet, then quiet resumes | None | None |
| HS21 | 18 | Background events and `task_status` (HF30) | A timer reports once to a robot session | Show or speak the event | None |

### Weeks 5 to 7: language, then who is speaking

| Slice | Day | Builds | Proof on a dev hub | Bot in parallel | Owner gate |
|---|---|---|---|---|---|
| HS22 | 19 | The speech capability map in `hello.ack` (HF20) | Missing voices never select a wrong voice | Read `languages` and `voices` | None |
| HS23 | 20 | The language policy on transcripts, with a fake brain (HF19, LS1) | Replay cases: real Spanish, "ow", three French turns, return | Show `language.state` | None |
| HS24 | 21 | The audio evidence seam, plus a Stack task for a speech-in model that reports language (LS2) | Score fixtures with disagreement | None | The Stack change |
| HS25 | 22 | `preferred_language` as a person fact (HF20) | Learned only from repeated use | None | None |
| HS26 | 23 | The safety pass-through and the distress list on the hub (HF23) | A distress phrase ends quiet and lifts the speaker | Honor `priority: safety` | The safety review |
| HS27 | 24 | One-to-many voice identify (HF09) | A fixture with three people attributes at 0.9 or better (HP10) | Nothing new: Home hears the same stream | None |
| HS28 | 25 | Hub-side face match and `face.observation` (HF10) | Enrolled faces match; a lookalike does not | Send `face.observation` at 5 Hz | None |
| HS29 | 26 | `source_evidence`, the cap at `tentative`, the recheck (HF11 first part, HP8) | `observed_level=tentative ceiling_open=0` | Send `perception.sample` and `source_evidence` | RC set |
| HS30 | 27 | The source gate v0: drop turns that are not from a person (HF13 first part, HP1) | `tv_only_replies=0 one_person_replies>=5` | Send direction and face boxes | None |
| HS31 | 28 | The RAM scene model with tracks and sources (HF12, HP3, HP4) | `tv_face_replies=0 behind_resolved=1` | Send lip activity and screen boxes | None |
| HS32 | 29 | Explicit call mode and the join notice (HF13 second part, HP5a, HP5b) | `call_replies>=3 movie_replies=0 notice_spoken=1` | Send `call.request` | None |

### Weeks 8 and later: people memory, behind the owner's rule changes

| Slice | Builds | Maps to | Gate |
|---|---|---|---|
| HS33 | Record shapes in commons and encrypted tables (HF14) | HP9 | RC1 to RC6 approved |
| HS34 | Session voice tracks (HF09, HF14) | HP10 | RC set |
| HS35 | Tiers, the aging job, caps (HF14, P9) | HP11 | RC set |
| HS36 | Names, facts, the correction rule, the guest person (HF14) | HP12a | RC set |
| HS37 | Spoken commands for people, disclosure, notices, the forget ledger (HF14, HF15) | HP12b | RC set |
| HS38 | Update gates, anchors, drift gate, rollback (HF14) | HP13a | RC set |
| HS39 | Merge, split, cannot-link pairs (HF14) | HP13b | RC set |
| HS40 | The People page, pause, the admin switch, notices to adults (HF15) | HP14 | RC set |
| HS41 | Remote people in memory (HF16) | HP15 | RC set and counsel review |
| HS42 | Ambient sound events for Reachy (HF17) | SCENE-02c | None; the robot stays at `none` |

The phase 2 items of the people design (the call suggestion, the picture-model cue, the bake-off and active speaker detection, HP6, HP7, HP16a to HP17c) wait until HS32 is proven. The two orders can swap: a team that wants the quiet and command features sooner can run HS11 to HS13 in week 1, because they need only P1, P3 and P7.

## 5. What the Reachy repo keeps

The body half stays here. Everything else in the plan moves to the Home rows above and becomes a contract test or a proof in this repo.

| Area | Stays in the Reachy repo | Where |
|---|---|---|
| Hardware control | The daemon client, motors, torque checks, single writer for the head, motion safety, sleep and wake moves, antennas, touch and knock input, volume hold | `host/maipai_body/bodies/reachy_mini/`, `spark/kit_service.py`; slices 3, 5, 16, 18, 20 |
| Cues and eyes | The eyes board driver and looks, cue sounds, the thinking pose and listening pose, indicator rules | `spark/`, `host/maipai_body/indicator`, `expression`; slices 11, 14, 18 |
| Clip player | The player and the clip pack files; rendering comes from `BH/speech/clip_render.py` and the pack from Home (HF31) | Slice 22 |
| Wake word | The listener, our own phrase head, the license check | `spark/wake_listener.py`; slice 24 |
| Reflexes | The hush seam, the stop word and onset duck, the local fixed commands when the hub is down, the offline ladder, the Stock command gate (`command_handlers.py`, `stock_gate.py` in the spoken command design) | Quiet slices Q1 to Q3; command slices SC3 to SC5; slice 22 |
| Capture and evidence | Microphone capture, camera frames, face boxes and embeddings, direction angle, voice detection for ducking, a sound sentry; all sent up, none interpreted | Slices 14, 32; client contract P1 |
| Body tools | The executors for dance, emotion, head, tracking, sleep, volume, status; the intent-to-move table for Reachy's own move vocabulary | Slice 30 (shrinks to the executors) |
| Guards | Resource, egress and journal guards, the health panel, the root helper | Slices 4, 6, 8, 9, 13, 28 |
| MaiPai Agent kit and deploy | The kit, deploy and rollback scripts, host updates, the installer, the robot drift check | Slices 2, 3, 42 |
| Dashboard hooks | The body-specific pages (health, wake word, eyes) and the brain page; the shell is commons' | Slices 26, 27, 28 |
| Client adapter | The `hello` sender, the session client, the event receiver; shared parsers go into commons `bot-host` | Slice 29 |

### Slices that shrink

| Reachy slice | Becomes | Home rows |
|---|---|---|
| 29 Home, the robot pairs and talks | The `hello` adapter and the typed-turn proof | HF01 |
| 30 Body tools on Home | The body tool executors and the tool suite | HF28, HF27 |
| 31 Conduct and length on Home | The conduct suite only | HF21, HF22 |
| 32 Open session, duck and cues on Home | The duck and stop handling and the cue table | HF02, HF03 |
| 33 Idle and initiative | Body glances and the offer gesture only | HF25, HF26 |
| 34 Goodbye and sleep on Home | The sleep move and the deaf flag | HF25 |
| 35 Room proofs on Home | The room scripts | HF02, HF05 |
| 36 Memory on Home | The memory suite only | HF18 |
| 37 Pictures on Home | Frame capture and the camera suite | HF29 |
| 38 Voices and languages on Home | Voice playback and the language suite | HF04, HF19, HF20 |
| 39 Characters and switching on Home | The tag reader and the persona suite | HF24 |

Leaves the plan for the Home brain: the Reachy-side people module, the notes package (`host/maipai_packages/memory_notes`), the interpreter and language coach packages, and the use of `BH/speech/voiceprint.py` and `BH/vision/gallery.py` for matching. They stay in commons for bots that run without a hub. The seven dashboard language packs in `host/maipai_body/i18n_tier1.py` stay, since they translate the dashboard, not the robot's speech. The Local Mini and Own slices (7, 10, 15, 17, 21, 23) stay as planned and get no new intelligence feature.

## 6. Risks and rule changes for the owner

### Rule and safety changes

Only the owner approves these. Each names the line it touches and what stays fixed.

| # | Change | Where | Rows | What stays fixed |
|---|---|---|---|---|
| RK1 | Recognize and remember people who are not enrolled: the six changes RC1 to RC6 | `docs/design/RULES.md` Ambient sensing A2 ("Audio from a device is never used to identify a person it is not enrolled to recognize"), `docs/dev.md` after the biometric enrollment paragraph | HF11, HF14, HF15, HF16 | Hub-owned encryption, no copy on a robot, a child never consents alone, anyone may revoke their own print, nothing stored without the notice |
| RK2 | A robot that answers a remote person on a call | New rule text; the counsel review in section 8 of the people design | HF13, HF16 | The call always counts as "not alone"; remote evidence caps at `tentative`; only a person in the room starts a call |
| RK3 | A picture the model itself sees on a camera call | `docs/design/RULES.md` Robot vision R4 and the wording of R1 | HF29 | Looked at once and dropped; no picture on disk, in a log or in a backup; the setting per robot decides |
| RK4 | A robot-surface safety floor and the distress phrase list | The H3 floor change; `SPEC/safety/`; org `docs/SAFETY.md` | HF21, HF23, HF07 | Crisis handling cannot be turned off; nothing sexual involving a minor, for anyone |
| RK5 | Spoken replies in other languages, including crisis and refusal lines | `isSafeAutoTranslation` in `HOME/lib/locale.ts` refuses to auto-translate child, teen, crisis, consent, refusal, spoken and robot copy | HF19, HF20, HF23 | A reviewed line per language or a fallback to the default language |
| RK6 | New data classes for observed people and their retention | `HOME/lib/gate/retention.ts`, `SPEC/schemas/data-class`, rule 6a, backup exclusion | HF14 | Aging table, 200-person cap, no embeddings in backups |
| RK7 | A personality list that includes mild profanity and mocking tones | The companion audience floor in `HOME/lib/robotCompanion.ts` | HF24 | A robot's controls level never changes the companion |
| RK8 | A live-hub ship of any of the above | The owner's, in the turn it is asked | All | The dev hub only until then |

### Risks

| # | Risk | Effect | Mitigation |
|---|---|---|---|
| R1 | The Stack's speech-in and speech-out models are English. Parakeet v3 is pinned but starts only when chosen. No model has published accuracy for 0.5 to 3 second clips outside Indian languages | No automatic language switching until a multilingual model and a voice per language are picked and measured | HF20 first; the text-only policy slice HS23 needs no model; keep automatic switching hidden until the fixtures pass |
| R2 | The vision role runs only on p128 | On p16 to p64 a "what do you see" answer comes from the look capability's tags, not a picture model | Say so on the brain page; the people design asks the owner about starting it on p32 and p64 |
| R3 | Latency: identity needs 2 s of speech, and the hub is a network hop away | The first turn from a new voice has no identity | Treat the first turn as unknown (child band), upgrade on the next turn |
| R4 | Hub load: many sessions share one hub and the big model | Memory starvation has happened on this hardware | Batch the heavy proofs; keep the added models under 100 MB; measure before each slice is called done |
| R5 | A hub restart drops RAM state (scene, call mode) | The robot forgets a call or a screen | Rebuild from the next samples; persist only the quiet state, as a device setting |
| R6 | Two quiet implementations drift | The same words do different things in the body and Home | One fixture file replayed by both |
| R7 | Contract churn breaks StackChan | A shared change regresses a shipped bot | Additive messages (rule 6), a StackChan contract test on each commons tag |
| R8 | A privacy mistake with embeddings | A face embedding can be turned back into a rough likeness | Treat as pictures; encrypted; no copy on a robot; the notice and the People page |
| R9 | The Home repo already holds Reachy code from the 2026-09-27 design (Home reaches the robot over SSH and rotates its password: `HOME/lib/robotSsh.ts`, `robotCredentials.ts`, `robotDiscovery.ts`) | It may conflict with decision 5 of the daily plan, where the robot runs the body only and the host runs on a nearby computer | Decide which path stays (open question 1) |

## 7. Gaps and open questions

### Gaps in this pass

- The spoken-command and merged language-research designs were read for their decisions and slices, not line by line. Their commons proposals (`spoken-command.schema.json`, the `quiet_mode` and `spoken_commands` names, the quiet core) have not been sent, so HF06 and HF07 depend on sessions that do not exist yet. The spoken command design also names a slice SC8 on a robot (can a second reader hear audio beside Pollen's app) that this page does not schedule.
- Home has no `docs/SAFETY.md`. The org copy at `.github/docs/SAFETY.md` was read for its headings and its role ruling only. The "per-sentence check" the daily plan names was not found by that name; the output gate is `HOME/lib/safety.ts` and RULES.md rule 10.
- RULES.md Ambient sensing names a `/me/scene` route. It was not found in `HOME/routes/devices.ts` by search, so HF17's route is unconfirmed.
- `HOME/lib/robotClips.ts` (HF31) and `HOME/lib/conversationOpening.ts` (HF25) were read by header only.
- Commons' `spec/` at `origin/main` has no `body`, `conduct`, `privacy`, `parity` or `sound` folder of records, so every "new in `SPEC/`" above starts from nothing. The people design and the daily plan assume some of them.
- No size or latency in this page is measured. Sizes are estimates for planning.
- The StackChan, chat and app clients were read only for which Home routes they share, not for what each one sends.

### Open questions for the owner

1. **Home's older Reachy code.** Keep the SSH and credential path from September (R9), or retire it in favor of a host on the user's computer?
2. **Quiet mode.** For each of quiet, spoken-command arbitration and language policy, should Home and commons maintain two implementations with one shared fixture, or should there be one shared implementation?
3. **Forget me.** The spoken command design recommends a confirmation question, with a repeat of the phrase counting as yes; the people design acts at once and writes a ledger entry. Which holds on a Home robot?
4. **Face matching.** Move matching into Home now (HS28) so prints never sync to a robot, or keep the host-side gallery until people memory ships?
5. **The first Home slice order.** Start with the stock-feel track (HS1 to HS21), or pull quiet and commands (HS11 to HS13) into week 1?
6. **Language.** Which two or three languages first, and which licensed voices exist for them? Is a smaller Stack change (one multilingual speech-in model) acceptable for p16 and p32?
7. **Pollen profiles.** May Home import Pollen's 16 personality profiles as presets, and are the two with mild profanity or mocking tone allowed on adult-only robots?
8. **The picture model.** May a model see a camera picture on request (RK3), or must Home keep to the one-sentence look?
9. **People memory.** Approve RC1 to RC6, or hold all of HS33 to HS41 until the counsel review is arranged?
10. **Capability names and the registry.** Approve the nine proposed names in section 2 and the registry record in `SPEC/` (SC1) so they go into commons first, with Home's TypeScript arbiter held to the same fixtures?

## Designs missing from the original feature index

| Design | Feature | Capability name | Proof page |
|---|---|---|---|
| Addressee detection | Addressed speech and quiet fallback | `addressee_detection` (registry addition required first) | addressee-detection-design.md |
| Full-duplex turn-taking | Floor controller: six overlap actions, truncation, resume, backchannel; local duck and stop continue without Home | `full_duplex` (registry addition required first; replaces the earlier `barge_in` placeholder) | [full-duplex-turn-taking-design.md](full-duplex-turn-taking-design.md) |
| Attention intents | Expiring Home intents and daemon tracker fallback | `attention_intents` (registry addition required first) | attention-and-local-processing-design.md |
| App launch by voice | Resolve installed app IDs through selected brain | `app_launch` (registry addition required first) | apps-and-integrations.md |

These proposed names are not yet valid `capabilities.KNOWN` entries. Existing registry names must be used until commons adds any new names. Duplex slice ids use `DX-` prefixes to avoid collisions with daily-plan H ids and Stack S ids. The four designs and their proof status belong in this index.

## Canonical capability names

The existing registry names are `camera`, `canned_clips`, `child_gate`, `egress_guard`, `health_panel`, `motion`, `own_brain`, `persistent_journal`, `resource_guard`, `speaker_id` and `wake_word`. New feature flags remain proposals until commons adds them to `capabilities.KNOWN`. Use one proposal per feature:

| Feature | Proposed name | Status |
|---|---|---|
| Language policy | `language_policy` | Not registered |
| Ambient sound | `ambient_sound` | Not registered |
| Addressee detection | `addressee_detection` | Not registered |
| Duplex | `barge_in` | Not registered |
| Attention intents | `attention_intents` | Not registered |
| App launch | `app_launch` | Not registered |

No bot should declare these names until commons registers them. Other design pages use the canonical proposal names in this table.
