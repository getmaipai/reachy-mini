---
title: "Stack model backlog: the models, engines and endpoints the Reachy and Home work needs"
type: reference
audience: developer
---

Twenty-one Stack items that the Reachy and Home designs imply: models, engines and endpoints for recognition, language, sound, vision and presets. Each has a model, an API, a budget and a proof. The Stack itself could not be read, so its facts are second hand and section 1 lists what to verify.

# Stack model backlog

> **Not available yet.** This page is a plan for MaiPai Local with the MaiPai Home brain. Nothing here is built or tested on a robot. What works today is [MaiPai Agent](../../dev/agent/index.md).

Prefixes: `STACK/` is the Stack repository, `HOME/` the Home repository, `BH/` commons `bot-host/src/maipai_bot_host/`. Every number is marked published (a source page), per design (quoted from another page in this folder), computed (arithmetic from a published figure) or unmeasured. Nothing here was run.

## 1. The layering rule and the Stack's structure

### What this page could and could not read

| Source | Status |
|---|---|
| `people-and-sources-design.md` (all sections, including 6, 11, 12), `language-switching-design.md`, `quiet-mode-design.md`, `daily-plan.md` (Home track, compatibility, model ledger), `lessons-learned.md` (2.4, 2.12), `wake-word-license.md` | Read in full or for the named sections |
| `language-research.md`, `spoken-commands-design.md` | Appeared in the folder while this page was written (other sessions, still in progress). Read for model tables, recommendations, the pipeline and the command layers; their numbers may change |
| The Stack, Home and commons repositories | Not read. The session's permission rules refused every read outside this worktree, so only the top-level folder names of the Stack were listed (`backend/`, `admin-ui/`, `docs/`, `scripts/`, `data/`, `patches/`). Every Stack fact below comes from this folder's designs, with their line references, and is tagged "per design" |
| `STACK/docs/components.md`, the model registry, the preset files, the route table, the unload code, `SYSTEM-PI-01` | Not read. Item SM16 and the budget in section 3 carry "verify" marks for them |

Step 0 of the build order (section 4) is a half-day read of the Stack that fills every "verify" cell and corrects this page.

### The three layers

| Layer | Owns | Never owns |
|---|---|---|
| 1. Stack (`getmaipai/stack`) | Every model and engine, the registry, installation, serving, memory budgets, unload policy, presets and the API in front of them | A gallery of people, a threshold that means "same person", a language policy, a conduct rule |
| 2. MaiPai Home (`getmaipai/home`) | Features and logic built on those models: recognition matching and galleries (`HOME/backend/src/lib/voiceMatch.ts`, `biometricPrints.ts`), people registration and aging, language policy, quiet mode and command arbitration, conduct, memory | A model file, an engine, a runtime |
| 3. Bots (Reachy, StackChan, later ones) | A body half: capture, motion, the host seam, the wake word on the robot | A recognition model or any embedding. Reachy's host runs beside the hub and keeps no biometric data (`people-and-sources-design.md` section 6) |

The deciding test for any item: does it need a new model, a new engine or a new endpoint? Then it is a Stack item and Home consumes it. Voice recognition, face recognition and people registration are Home features over Stack models; none is robot code. Frame-rate logic that joins signals (tracks, binding, the source map, the verdict) is not a model, so it stays in Reachy's host and Home.

### How a model becomes a component

Rows marked "per design" come from this folder's pages. Rows marked "verify" were not read.

| Step | What it is | Where | Status |
|---|---|---|---|
| 1. Registry entry | A pinned revision with checksum, license, size and the role it fills (`stt`, `tts`, `chat`, `judge`, `vision`, embeddings). Shown in a generated component catalog | `STACK/docs/components.md` (catalog); the registry source under `STACK/backend/` | Catalog per design (`components.md:29-37`). Registry source path: verify |
| 2. Installer | Downloads the pinned weights and records the checksum; a preset lists what a profile installs | `STACK/backend/`, `STACK/scripts/` | Verify |
| 3. Engine | The runtime that loads the weights. Known: a sherpa-onnx worker in the `stt` role (speech to text, voice activity, speaker embedding, offline diarization), MLX builds for chat and some voices, a picture model served on demand | `STACK/docs/dev.md:1222-1224`, `STACK/docs/integrations.md:1161` | Per design. Engine file paths: verify |
| 4. Route | The API in front of the engine. Known: `POST /v1/audio/speaker-embedding`; OpenAI-compatible speech and transcription routes (per design, `daily-plan.md` row S2 and `language-switching-design.md`) | `STACK/docs/api/` | Per design. Full route table and ports: verify |
| 5. Preset | A profile by memory tier (p16, p32, p64, p128 per design) listing the components it starts. A `mini` preset (S1) and a Pi preset (`SYSTEM-PI-01`) are named in the brief and the plan | `STACK/docs/components.md`, preset files | Contents of every preset: verify |
| 6. Unload policy | Which components stay resident and which free memory when idle | `STACK/backend/`, `STACK/docs/dev.md` | Verify. Item SM01 asks for it to be visible and per-feature |
| 7. Home client | Home calls the Stack through its own clients | `HOME/backend/src/lib/stt.ts`, `sttSession.ts`, `voiceMatch.ts`, `starterVoices.ts`, `voiceLibrary.ts`, `voiceResolve.ts` | Per design |

Every backlog row below names which of steps 1 to 6 it needs. Adding a model is the same seven steps; skipping the route or the preset leaves a model nobody can reach.

### What the Stack serves today, per design

| Role | Models | Source |
|---|---|---|
| `chat` | Qwen3 8B (4.68 GB) on the three smaller profiles; a 35B Qwen4 on the largest | `components.md:29-37` |
| `judge` | Qwen3 4B | `components.md:29-37` |
| `vision` | `qwen3-vl-4b` on demand, on the 128 GB profile only | `components.md:35` |
| `stt` | Moonshine Tiny English on p16 and p32; Parakeet TDT v2 English on p64 and p128 | `language-switching-design.md` section 4 |
| `tts` | Pocket TTS English (CC-BY-4.0, 0.20 GB weights, 0.77 GB runtime on an M4 Pro 24 GB); Chatterbox Turbo on p64; VoxCPM2 on p128 | `language-switching-design.md` section 5 |
| Speaker embedding | TitaNet-small through sherpa-onnx, `POST /v1/audio/speaker-embedding`; Home's allow-list names `nemo-titanet-small-v1` | `integrations.md:1161`; `HOME/backend/src/lib/biometricPrints.ts:52-55` |
| Diarization | Offline, segmentation 3.0 through sherpa-onnx; real-time factor 0.068 and 2.2 GB peak on a Mac Studio (measured by the Stack) | `dev.md:1224` |
| Wake word | A `hey-maipai-v2` head | `daily-plan.md` decision 12 |
| Installed beside the STT engine | Silero VAD, a zipformer small audio tagging model (0.10 GB, Apache-2.0, through sherpa-onnx) and Smart Turn; Parakeet TDT v3 (25 European languages) is pinned and starts only when chosen | `language-research.md` (reads of the Stack catalog) |
| Not served | An omni model, an audio-language model, a face model, a language identifier, a liveness model. No route for the tagger is known | `people-and-sources-design.md` section 12; `language-research.md` |

## 2. The backlog

Twenty-one items, numbered in build order. "Phase 2" items wait for a bake-off or a benchmark and are not part of the first release. Table 2a says what to run, table 2b says how to reach it and how to prove it. Size of work: S is one day or less, M is two to three days, L is a week or more.

### 2a. Capability, model and runtime

| ID | Capability | In the Stack today | Recommended model and runtime | License, non-commercial flag | Size and memory loaded | Speed, Mac and Pi-class | Streams |
|---|---|---|---|---|---|---|---|
| SM01 | Residency and status: load on demand per feature, report what is loaded | Unload behavior exists (verify); no per-feature load, no status route known | No model. A registry field `residency` and a status route | n/a | n/a | n/a | n/a |
| SM02 | Non-speech gate and STT quality fields | Silero VAD and Smart Turn are installed beside the engine (per design); no `no_speech_prob`, log-probability or compression field known | Keep Silero VAD (v6.x, ONNX). Add the decoder's own signals to the transcription response. Bench FireRedVAD only if Silero fails the noise fixtures | Silero MIT, no flag. FireRedVAD Apache-2.0 | Silero about 2 MB file, 0.31 M parameters; resident memory unmeasured | Published: Silero under 1 ms a chunk on one CPU thread. Pi-class: unmeasured | Yes, per chunk |
| SM03 | Speaker embedding (hardening) | Exists: TitaNet-small, sherpa-onnx, `POST /v1/audio/speaker-embedding` | Keep TitaNet-small. Bench ReDimNet2 B2 once its weight license and an ONNX export are confirmed | CC-BY-4.0, trained partly on licensed corpora; biometric. No NC flag | 40.3 MB file; resident unmeasured | Mac: unmeasured (HP10 measures; budget 200 ms with match). Pi-class: not run there | No. Clips of 1 to 15 s |
| SM04 | Face detection, landmarks and mouth features | Missing. YuNet runs inside bot-host on the hub today (`BH/vision/watch.py`) | YuNet (ONNX, five landmarks) plus MediaPipe Face Landmarker (478 landmarks, 52 blendshapes, `jawOpen`) | YuNet MIT. Landmarker: framework Apache-2.0 from memory, model card license not on the page: verify before shipping | YuNet 244 KB. Landmarker unknown | YuNet published: 1.45 ms at 160x120 on an Intel CPU. Landmarker unknown; face mesh works at close range only (ROS4HRI note). Mac and Pi-class: unmeasured | Yes (frames) |
| SM05 | Screen and object detector (`tv`, `laptop`, `cell phone`, `person`) | Missing | Bench D-FINE-N (ONNX), MediaPipe EfficientDet-Lite2 and NanoDet-Plus-m on the fixtures; pick by recall | D-FINE Apache-2.0; NanoDet Apache-2.0; MediaPipe model license not on the page. No NC flag found | D-FINE-N 4 M parameters (about 16 MB at float32, computed); NanoDet-Plus-m 2.3 MB | Published: D-FINE-N 2.1 ms on a T4; NanoDet 5.25 ms on an i7; EfficientDet-Lite0 int8 29 ms on a Pixel 6 CPU. Mac and Pi-class: unmeasured | Per frame, at most once a minute idle |
| SM06 | Face embedding | Missing. SFace runs inside bot-host (`BH/vision/embed.py`) | SFace (ONNX, 128 values). Bench AuraFace-v1 | SFace Apache-2.0, training data unknown. AuraFace Apache-2.0, trained on an unnamed commercial set. Biometric. Avoid InsightFace `buffalo` (non-commercial research only) | SFace about 37 MB (from memory). AuraFace unknown | Published: SFace 8.65 ms a face on an Intel CPU. Mac and Pi-class: unmeasured | No. Batch of crops |
| SM07 | Sound event tagging | A zipformer small audio tagging model (0.10 GB, Apache-2.0) is installed through sherpa-onnx (per design); no route known | Serve the installed zipformer tagger first. Bench YAMNet (TFLite, 521 AudioSet classes) only if the installed one is weak on Music, Television and ringtone classes | Zipformer Apache-2.0 (per the Stack catalog); YAMNet Apache-2.0 (listing). No flag | Zipformer 0.10 GB; YAMNet 4.13 MB | Published: YAMNet 12.3 ms a window on a Pixel 6 CPU. Zipformer, Mac and Pi-class: unmeasured | Yes, windowed |
| SM08 | Text language identification | Missing | Lingua restricted to the allowed set (built for short text, 75 languages). Fallback: fastText `lid.176` (126 MB `.bin` or 917 kB `.ftz`) | Lingua Apache-2.0. fastText library MIT, model CC-BY-SA 3.0 (share-alike, flag). CLD3 is a third option | Lingua: Rust core, memory by language set unmeasured; restrict the set | CPU, low cost (per design). Accuracy falls with transcript length; floor of 3 to 4 words or 20 characters | No |
| SM09 | Language and voice capability map | Missing. Voice metadata exists in Home (`voiceLibrary.ts`) | No model. A route that reports what the installed engines support | n/a | n/a | n/a | n/a |
| SM10 | Multilingual speech to text with detected language | English only on p16 to p128 by default; Parakeet TDT v3 is pinned and starts only when chosen (per design) | Home: start Parakeet TDT v3 (int8, sherpa-onnx) for European languages; Qwen3-ASR for Chinese, Japanese and Korean. Mini: Moonshine per-language streaming models picked by SM11. Parakeet v3 returns no language label, so SM08 or SM11 supplies one | Parakeet v3 CC-BY-4.0; Qwen3-ASR Apache-2.0; Moonshine MIT, but older non-English non-streaming Moonshine models are non-commercial; SenseVoice custom license, read first | Parakeet v3 0.63 B parameters; Qwen3-ASR 0.78 B (about 1.6 GB at float16, computed) | Published, self-reported: Qwen3-ASR 0.6B Q8 runs 20 times real time on an M4 Max CPU and 79 times on Metal; Nemotron Unified 50 times. Pi-class: none. One fork reports over 170 s for a 2 s clip with distil-whisper on a Pi 5 board (claimed) | Parakeet: chunked script. Qwen3-ASR: vLLM only |
| SM11 | Spoken language identification | Missing. Whisper's language token is reachable through sherpa-onnx (tiny to medium, per design) | Run both behind one route and let the fixtures pick: Whisper `detect_language` restricted to the allowed set (no new engine), and VoxLingua107 ECAPA (21.2 M parameters). No ONNX build of ECAPA was found: GGUF, Core ML and PyTorch exist, so it needs a new runtime. Avoid MMS-LID. FireRedLID only as a ceiling check | Whisper MIT or Apache-2.0; ECAPA Apache-2.0; FireRedLID Apache-2.0; MMS-LID CC-BY-NC 4.0, non-commercial | Whisper 38 M (tiny) to 809 M parameters; ECAPA GGUF 27 to 85 MB, Core ML 41 MB; FireRedLID 3.55 GB | Self-reported: ECAPA F16 79 ms for a 10 s clip on an M4 Max CPU. Accuracy: 6.7% error on its 1,609-clip dev set; no short-clip figure for English, Spanish or French. The merged language research page selects a single held-out bench | No. Window of 0.8 to 5 s; ECAPA refuses under 0.5 s |
| SM12 | Text to speech voices for new languages | English only on the small profiles (Pocket TTS, Chatterbox Turbo); VoxCPM2 is pinned for p128 and lists 30 languages (per design) | Small profiles: a Pocket TTS pin with its built-in Italian, Spanish, German, Portuguese and French voices (same engine). p128: use VoxCPM2's languages. Second engine: Kokoro-82M (8 languages, thin voices: French has one). Clean Piper voices through sherpa-onnx. Qwen3-TTS (10 languages) as the larger option. Avoid XTTS v2; Chatterbox Multilingual V3 is MIT but the project is retired | Pocket TTS CC-BY-4.0; VoxCPM2 and Kokoro and Qwen3-TTS Apache-2.0; Piper engine GPL-3.0 and each voice has its own license (many descend from a corpus that bars commercial use); XTTS v2 non-commercial | Pocket TTS 100 M, 0.77 GB runtime on an M4 Pro (measured by the Stack); Kokoro 82 M (about 0.33 GB at float32, computed); VoxCPM2 2.3 B | Published: Pocket TTS about 6 times real time on an M4 CPU; Qwen3-TTS 97 ms first packet on a GPU (claimed). Kokoro: claimed 8 times real time on a Pi 5, unmeasured here | Yes, chunked audio where the engine allows it |
| SM13 | Diarization route | Exists offline through sherpa-onnx; route name unknown | Keep segmentation 3.0 plus the speaker embedding of SM03. Do not add pyannote | Segmentation 3.0 license: verify. pyannote weights are gated: avoid. DiariZen weights non-commercial: avoid | 2.2 GB peak (measured, Mac Studio) | Measured: real-time factor 0.068 on a Mac Studio. Pi-class: not run there | No. Finished audio only |
| SM14 | Picture model for scene understanding | `qwen3-vl-4b` on demand, 128 GB profile only | Qwen3-VL 4B on demand on 32 GB and 64 GB too (owner question 21). Smaller option for Mini: SmolVLM2 2.2B or Moondream 2 | Apache-2.0, no flag | 4B at 4 bits is about 2.5 GB (computed, with overhead unmeasured) | Unmeasured on Mac and Pi-class | Token stream only |
| SM15 | Wake word and keyword spotting artifacts | A `hey-maipai-v2` head, license unverified. Bot-host's spotter `BH/speech/kws.py` is a streaming sherpa-onnx model over a closed phrase list (stop at operating point 0.15, 320 ms chunk); its matching is substring-like and its CPU cost on the robot is unverified | A head and a phrase pack trained on clean data, one pack per enabled language; the runtime stays sherpa-onnx or openWakeWord code. The Stack builds, versions and serves the artifact | openWakeWord code Apache-2.0; pretrained heads CC BY-NC-SA 4.0; two feature files have no license | Robot budget 80 MB (per design) | Robot: about 15 ms per 80 ms frame, 21.6 percent of one core (MaiPai Agent, measured). Phrase hit 600 to 800 ms after word onset (per design) | Yes, on the robot |
| SM16 | Mini and Pi presets | `SYSTEM-PI-01` named in the brief, contents unread. `mini` preset (S1) planned | A preset equal to the catalog tiers, Piper through sherpa-onnx, Linux and arm64 | Per member | Tiers run 1.6, 3.5, 6.3 and 10.3 GB (per design, `daily-plan.md` ledger) | Evidence on a Pi: none measured in any source (lesson ML6) | n/a |
| SM17 | `/v1/realtime` route | Missing (planned S2) | No model. A route over the Stack's own stages | n/a | n/a | Pollen's app kept all 17 tools at 0.86 s in a measured Local Mini run (per design) | Yes |
| SM18 | Active speaker detection (phase 2) | Missing | Light-ASD or LR-ASD; PyTorch only today, needs a streaming wrapper and probably an ONNX export | MIT code; weights license not stated: verify | 1.0 M and 0.84 M parameters (about 4 MB at float32, computed) | Published: 4.5 ms a frame on an RTX 3090. Streaming variant about 32 ms a frame on a Xeon with 120 to 320 ms of future context. Mac and Pi-class: unmeasured | Yes, with a streaming wrapper |
| SM19 | Face liveness (phase 2) | Missing | Silent-Face-Anti-Spoofing (80x80 crop, MiniFASNet-class) | Apache-2.0 code; weights license unknown | 0.43 M parameters (about 1.7 MB, computed) | Published: about 20 ms on a phone. Stale since 2020 | No |
| SM20 | Omni model (phase 2) | Missing | Qwen2.5-Omni 7B or MiniCPM-o 2.6 through llama.cpp, only after the HP16b bake-off. Avoid Audio Flamingo 3 and VideoLLaMA2 | Apache-2.0. The two to avoid are non-commercial | MiniCPM-o 2.6 about 7 GB at 4 bits; Qwen2.5-Omni 7B 31 GB at full precision for 15 s of video | No tokens per second published for any of them | Chunked streaming claimed |
| SM21 | Replay or loudspeaker anti-spoofing, and a device-directed speech classifier (hold) | Missing | None. No model works in a room (people design section 12). Device-directed detectors are published by Apple and Amazon with no open weights or data found (spoken commands design) | n/a | n/a | n/a | n/a |

### 2b. API, presets, consumers, proof

Routes are proposals. Names follow the `/v1/audio`, `/v1/vision`, `/v1/text` family the Stack already uses (per design); verify against `STACK/docs/api/` before building.

| ID | API to expose | Presets and tiers | Home features that consume it | Proof test | Size | Risks |
|---|---|---|---|---|---|---|
| SM01 | `GET /v1/engines` returns `[{id, role, loaded, rss_mb, idle_s, residency}]`. `POST /v1/engines/{id}/warm` and `.../unload`. Registry field `residency`: `resident`, `on_demand` with `idle_unload_s`, or `feature_gated` | All | Per-robot people memory switch (off loads nothing, HP14); language switching off disables the identifier (language design section 7); the budget test in section 3 | Contract test: turn a feature off, status shows the model unloaded and `rss_mb` drops; no import when off | M | Unknown what exists; may duplicate admin UI code |
| SM02 | `POST /v1/audio/transcriptions` adds `no_speech_prob`, `avg_logprob`, `compression_ratio`, `speech_s` and `runaway` in `verbose_json`. `POST /v1/audio/vad` returns `[{start_s, end_s, p}]` | All presets including Mini and Pi | Language noise guard (0.70 for 250 ms; drop at log probability under -0.7, no-speech over 0.45, compression over 2.4 per language research), noise hallucination fix (ML1), non-speech gate in `sttSession.ts`, quiet mode hearing, addressee check | Replay the noise and silence clips behind ML1 (53 of 120 and 11 of 28 gave words on one engine): at most 5 words from 148 clips | S | Thresholds differ by STT engine; Home already runs Silero in `sttSession.ts`, so avoid two gates |
| SM03 | Same route. Request adds `segments:[{start_s,end_s}]` and `batch`. Response `{model_id, model_sha256, dim, items:[{embedding, speech_s, quality}]}`; refuse under 1 s with a message that says how long the clip needs to be | Home standard and large | Voice tracks and traces (HP10), voice match for enrolled and observed prints, voice binding, "forget me" | `people-who-speaks`: three speakers attributed at 0.9 or better, no merge; p95 under 200 ms with the match | S | Swapping the model voids stored prints (Home keys prints on `model_id`); CC-BY-4.0 credit |
| SM04 | `WS /v1/vision/faces/stream`: client sends JPEG frames with `t_ns`; server returns `{t_ns, faces:[{box, score, landmarks5, mouth:{open, lip_gap}}]}`. `POST /v1/vision/faces/detect` for one still | Home standard and large; not Mini | Gate v0 (HP1), face classes `in_room`, `on_screen`, `still` (HP3), lip activity `L`, head tracking boxes, quality gates for exemplars | `people-media-v1`: `tv_face_replies=0 two_speakers_attrib>=0.9`; p95 per frame under 50 ms at 5 Hz on a Mac hub (budget, unmeasured) | M | Frame bandwidth (2 to 4 Mbit video) over a paired engine computer; landmarker license; tracks stay in the host |
| SM05 | `POST /v1/vision/detect` with `{image, classes, min_score}` returns `{boxes:[{class, score, box}]}` | Home standard and large | Screen source and mode, `on_screen` face class, idle look-around map, media score `M` | Fixtures `tv-only`, `tv-face`: screen recall at 0.9 or better, no screen on `one-person` | S | Closed set; phones are small; model card license |
| SM06 | `POST /v1/vision/faces/embed` with `{image, faces:[{box, landmarks5}]}` returns `{model_id, model_sha256, dim, items:[{embedding, quality:{width_px, yaw, sharpness}}]}`; batch of up to 8 | Home standard and large | Face match for enrolled and observed prints, exemplar quality gate (64 px, 30 degrees), two-signal updates | Reproduce thresholds 0.363 and margin 0.05 on a fixture; `people-poison`: no impostor exemplar in 20 tries | S | Biometric; vectors can be turned back into rough likenesses, so the route never logs or caches them; model swap voids prints |
| SM07 | `POST /v1/audio/events` returns `{events:[{label, p, start_s, end_s}]}`. `WS /v1/audio/events/stream` takes 16 kHz chunks and returns events per window | Home standard and large; small enough for Mini later | Media score `M` (music 0.2), call score `C` (ringtone and chime 0.1, music and laugh track minus 0.3), cough and laugh veto in the language gate, sound events (SOUND-EVENTS-01, IL08) | `people-media-v2`: `false_replies_per_hour<=1 missed_live<=0.05`; `movie-clip` tags Music | S | Television and Radio tags are weak; SOUND-EVENTS-01 needs the architect ruling that the tagger runs on the hub (change C3) |
| SM08 | `POST /v1/text/language` with `{text}` or `{texts:[...]}` and `languages` (the allowed set) returns `{scores:{es:0.93}, tokens, script}` | All Home presets; Mini optional | Transcript score (weight 0.35 in the language rule), script check (Hangul, kana, Han, Cyrillic, Latin), policy slice 1 | Language design slice 1 fixtures: real Spanish, "ow", three French turns, mixed text | S | Useless under 3 words; correlated with ASR errors; Lingua memory with many languages |
| SM09 | `GET /v1/audio/languages` returns `{stt:[...], lid:[...], tts:{es:[{voice, license}]}}` (same idea as the Wyoming `info` listing of languages per voice) | All presets | Allowed-languages checklist, "no voice installed" notice, automatic switch only when a voice exists (language design sections 5 and 7) | Fake installed and missing voice matrix: no unsupported language selected | S | Must report real support, not a family label |
| SM10 | `POST /v1/audio/transcriptions` accepts `language` (`auto` or a code, so the host can force the session language into decoding) or `languages` (a list used as the decoding set, for the Understand setting) and returns `language`, `language_probability` and `allowed_mass` where the engine has them | Home standard and large; Mini stays English until a measured tier proves otherwise | Language policy audio score (weight 0.50), H8, per-person preferred language | `conduct-language --brain home`: `reply_langs=en,fr,fr,fr,en unsupported_spoken=1` | M | Parakeet v3 confuses close languages on short clips (30 percent of Bulgarian into Polish or Russian in Home Assistant's test); Qwen3-ASR streams only under vLLM; Parakeet v3 gives no label |
| SM11 | `POST /v1/audio/language` with `{file, languages:[allowed], engine?}` returns `{scores, allowed_mass, speech_s, model_id}`; `allowed_mass` low means none of our languages | Home standard and large; Mini after the bench | Same score, as the audio opinion (weight 0.50); out-of-list prompt ("add Spanish?") | Under 0.1 false switches an hour of noise and media; miss rate by language and clip length; decision from last frame in under 1 s | M | A closed set: a cough still gets a language, so SM02 comes first; a new runtime for ECAPA; no short-clip accuracy for our languages |
| SM12 | `POST /v1/audio/speech` adds `language` and `voice` ids, and chunked streaming where the engine allows it. The voice for a reply language comes from SM09 | Home standard and large; small profiles through the Pocket TTS pin and Piper pack (S1) | H8 voices and languages, per-character voices, language slice 3, fallback when no voice exists | Per voice proof by audio hash, not by the echoed name (ML5); per language smoke clip | M | Per-voice licenses; Kokoro French has one voice; thin quality outside English; XTTS excluded |
| SM13 | `POST /v1/audio/diarize` returns `{turns:[{speaker, start_s, end_s, embedding?}]}` | Home large, on demand | Re-check of a finished conversation's voice tracks (people design section 12), the "who said it" link for memory | `three-people`: speaker count 3, real-time factor 0.1 or under, peak 2.5 GB or under | S | 2.2 GB peak can starve a hub that holds large models; keep it unloaded between jobs |
| SM14 | OpenAI-style chat with image content (verify it exists) plus `POST /v1/vision/describe` with `{image, prompt, max_tokens}` | Home large; Home standard on 32 and 64 GB if the owner agrees | Call layout cue (weight 0.15, HP6), screen content guess, camera tool (H7, K01), scene sentence | `people-call-suggest`: `asks_on_movie=0`; `conduct --brain home --only camera`: `invented=0` | M | Owner question 21; invented room views on a cold question (ML3) |
| SM15 | `GET /v1/models/wake` lists artifacts `{id, kind, language, sha256, license, trained_on}`; the file downloads over the household's own link | All presets; the artifact runs on the robot or the hub | Wake word (slice 24), the stop, quiet and resume phrase pack for tier 0 commands (spoken commands layer 0), hearing while quiet, only after a measured on-robot spotter (quiet design L2) | Slice 24 and `commands-guard`: false accepts an hour at 2 or fewer, false rejects 0.10 or fewer, flush p95 700 ms; license record beside the file | M | Substring matching ("stopping by the shop"); training data licenses; CM4 compute; the MaiPai Agent head cannot ship |
| SM16 | None new. A `mini` and a Pi preset in the registry; each lists resident and on-demand members | Mini tiers, Pi | Local Mini and Own bots that have no Home; the same small models for Home | Preset install on arm64 Linux; resident memory under the tier figure; no component outside the preset starts | M | Contents of `SYSTEM-PI-01` unread; no Pi speech numbers exist anywhere |
| SM17 | `WS /v1/realtime` over the Stack's own stages | Mini and standard | Pollen's unchanged app against a local front (CL5, R2, R3) | Recorded-event conformance test (G17) | L | Protocol drift in the hosted API; owns its own scope |
| SM18 | `WS /v1/vision/active-speaker/stream`: 16 kHz audio chunks plus face crops with `t_ns` return `{t_ns, tracks:[{id, score}]}` | Home large, after HP17a | A stronger `L` than mouth landmarks; contested bearings with several faces | `people-asd-bench`: `asd_f1` against `landmark_f1`; stop if no gain. `people-asd`: p95 320 ms or under | L | Weights license; PyTorch becomes a new engine; transfers poorly off film video (TalkNet's author) |
| SM19 | `POST /v1/vision/faces/liveness` with a crop returns `{score}` | Home large | One more vote for `on_screen` over `in_room` | A planted printed face and a screen face score below an in-room face on fixtures | M | Low value: cannot stop a recorded call; camera dependent; stale code |
| SM20 | The chat route with `input_audio` and frames; no new route | Home 64 GB and 128 GB, on demand | A second opinion on the source class, advisory unless it passes the bake-off rule (within 2 points, under 1 s, fits memory) | `people-bakeoff-b` table and the decision rule | L | A strong "yes" bias; benchmarks show omni models fail on who-said-what; memory; no local runtime confirmed for the 30B model |
| SM21 | None. Do not build | None | The screen box plus the media score replace replay detection; the wake word, open-conversation and facing rules replace a classifier | A written decision record; revisit only on a published, licensed result with room recordings or open device-directed weights | none | No benchmark covers a television in a room; text-only addressee voting is weak (20.1 percent equal error rate at the voice assistant) |

## 3. Resource budget

Published file sizes are real; resident memory is not measured for any new item, so the table gives a planning range and SM01 makes the numbers observable. A fixed rule: an optional feature that is off loads nothing and is not imported (AGENTS.md).

### Home preset with every item on

| Order | Component | File size | Resident memory | Policy | Idle unload (proposed) |
|---|---|---|---|---|---|
| 1 | Existing `chat` and `judge` models, the `stt` worker | Per design: 4.68 GB chat, smaller judge | Existing | Resident (today) | Unchanged |
| 2 | Silero VAD (SM02), already installed | About 2 MB | Under 20 MB (guess, unmeasured) | Resident | Never |
| 3 | Speaker embedding TitaNet-small (SM03) | 40.3 MB | Unmeasured | Resident while a robot session is open | 10 minutes after the last session |
| 4 | Face detector and landmarker (SM04) | 0.24 MB plus unknown | Unmeasured | Resident while perception is on for a robot | 1 minute after the stream ends |
| 5 | Face embedding SFace (SM06) | About 37 MB (from memory) | Unmeasured | Resident while perception is on | 10 minutes |
| 6 | Screen detector (SM05) | 2.3 to 16 MB | Unmeasured | On demand per frame, kept warm during look-arounds | 5 minutes |
| 7 | Sound tagger (SM07), already installed | 0.10 GB (zipformer small); YAMNet 4.13 MB if it replaces it | Unmeasured | Resident while perception is on | 1 minute after the stream ends |
| 8 | Text language identifier, Lingua (SM08) | Not stated; fastText fallback 917 kB or 126 MB | Unmeasured; restrict the language set | Resident if on, else not loaded | 30 minutes |
| 9 | Multilingual STT (SM10): Parakeet v3 int8 or Qwen3-ASR | Parakeet 0.63 B parameters; Qwen3-ASR 0.78 B (about 1.6 GB at float16, computed) | Unmeasured | One STT resident at a time, swapped by setting | Never while a session is open |
| 10 | Spoken language identifier (SM11) | Whisper tiny about 75 MB (per design); ECAPA 27 to 85 MB | Unmeasured | On demand | 10 minutes |
| 11 | Multilingual TTS voices (SM12) | Kokoro about 0.33 GB (computed); tens of MB per Piper voice; VoxCPM2 2.3 B parameters | 0.77 GB measured for Pocket TTS on an M4 Pro | The default voice resident; others on demand | 10 minutes |
| 12 | Picture model (SM14) | About 2.5 GB at 4 bits (computed) | Unmeasured | On demand | 10 minutes after the last frame |
| 13 | Diarization (SM13) | Not stated | 2.2 GB peak (measured) | On demand, one job at a time | Immediately after the job |
| 14 | Phase 2: ASD, liveness, omni (SM18, SM19, SM20) | Under 6 MB; 2 MB; about 7 GB at 4 bits for omni | Unmeasured | On demand only | Immediately after the job |

The resident perception set (rows 2 to 8) has known file sizes near 180 MB, most of it the installed tagger, plus the landmarker and Lingua, whose sizes are unknown. Resident memory of a loaded model is usually larger than its file; treat 2x as a planning guess until SM01 reports real figures. The single large item is the picture model, and diarization is the single large spike.

Rules:

1. Load in the order above. Nothing loads before the existing chat and `stt` models are healthy.
2. Memory is checked before a load. If the load would push free memory under the preset's reserve, refuse with a message that names the model to unload, and keep the person-facing path running.
3. A feature switch owns its models. Turning people memory off for a robot unloads rows 4 to 7 within a minute. Turning automatic language switching off unloads rows 8 and 10.
4. Start at one on-demand large item at a time. Diarization and the picture model never run together on a profile under 64 GB.
5. Pi-class presets run only rows 2 and the wake artifact (SM15). Everything heavier stays on the hub. No Pi-class speech figures exist, so every row stays "unmeasured" there.

## 4. Build order

Crawl before walk. Each slice is a day or less and ends in a proof line. "Unblocks" names the Reachy and Home slices (`people-and-sources-design.md` section 9, `language-switching-design.md` section 8, `daily-plan.md`).

| Step | Slice | Items | Unblocks | Proof |
|---|---|---|---|---|
| 0 | Read the Stack: registry, presets, routes, unload code, `SYSTEM-PI-01`. Fix this page | none | Every later row | This page has no "verify" cell left |
| 1 | Engine status and residency, read only first | SM01 (part 1) | The budget test; every optional feature | `GET /v1/engines` lists loaded models and `rss_mb` |
| 2 | Non-speech gate fields | SM02 | Language noise guard, HP1 sanity, quiet hearing | 148-clip replay, at most 5 words |
| 3 | Speaker embedding contract | SM03 | HP10, HP9 prints | Same-speaker and different-speaker fixture scores |
| 4 | Face detection and landmarks, stills only | SM04 (unary) | HP1, HP3 | Box recall on `one-person` |
| 5 | Face detection stream | SM04 (stream) | HP3 lip activity, HP5b | p95 per frame |
| 6 | Screen detector | SM05 | HP3 screen modes, HP4 | `tv_face_replies=0` |
| 7 | Face embedding | SM06 | HP9, HP13a | Threshold reproduction |
| 8 | Sound tagger | SM07 | HP7, HP6 cue, SOUND-EVENTS-01 | `false_replies_per_hour<=1` |
| 9 | Text language identifier (Lingua) and capability map | SM08, SM09 | Language slices 1, 2 and 3 | Fixture state transitions |
| 10 | Feature-gated unload | SM01 (part 2) | HP14 switch, language off switch | Off means unloaded |
| 11 | Multilingual speech to text: start the pinned Parakeet v3, add the language fields, then Qwen3-ASR for CJK | SM10 | Language slice 4, H8 | `reply_langs` proof |
| 12 | Multilingual voices: the Pocket TTS pin first, then p128 and Kokoro | SM12 | H8, language slice 3 | Audio hash per voice |
| 13 | Spoken language identifier: Whisper token first, ECAPA as challenger | SM11 | Language policy audio score | False switches an hour |
| 14 | Diarization route | SM13 | HP10 re-check | `three-people` speaker count |
| 15 | Picture model on smaller presets | SM14 | HP6, H7 | `asks_on_movie=0` |
| 16 | Wake and command artifacts | SM15 | Slice 24, spoken command layer 0 | False accepts an hour |
| 17 | Mini and Pi presets, then the realtime route | SM16, SM17 | Local Mini, Pollen's app on a local front | Preset install; conformance test |
| Phase 2 | Active speaker, liveness, omni | SM18, SM19, SM20 | HP17a to c, HP16b | Each bench or bake-off result |
| Hold | Replay anti-spoofing | SM21 | none | Decision record |

Steps 1 to 8 give Home everything for the people and sources gate and for recognition with no language work. Steps 9 to 13 give the language switch. Neither group waits on the other.

## 5. Interfaces to commons

Proposals only. No commons file is edited from this repository. Each goes to the session that owns commons, lands with a contract test, and is pinned here by tag.

| Proposal | Shape | Why the models imply it |
|---|---|---|
| Capability names in the registry `capabilities.KNOWN` | `language_policy` and `ambient_sound` are proposals only; register each in commons before use. `speaker_id` and `wake_word` already exist | A body or brain that lacks one hides the page and imports nothing |
| `model-identity` record | `{model_id, model_sha256, dim, license, non_commercial, biometric}` | Every embedding response carries it; Home stores it with each print (`BiometricPrint` has `model_id`, `model_sha256`, `dim` today) so a model swap is detectable |
| `language-evidence` record | `{audio:{scores, allowed_mass, speech_s, model_id}, transcript:{scores, tokens, script, model_id}, vad:{p, voiced_s}, decoder:{no_speech_prob, avg_logprob, compression_ratio}}` | The brain event the language policy needs (language design slice 2) |
| `keyword-pack` record | `{language, phrases:[{id, text}], model_id, operating_point}` | One pack per enabled language for the shared command registry (spoken commands design section 6); a language that is off loads nothing |
| `voice-capability-map` record | `{language: [{voice, engine, license}]}` | One shape for SM09, shown by the dashboard and checked by the policy (language design slice 3) |
| `perception-stream` (existing proposal P2) | Adds a `faces` and an `events` channel next to the direction, audio and video channels | SM04 and SM07 are fed by it |
| `face-observation` record | `{t_ns, box, landmarks5, mouth, embedding_ref}` between host and Home | The host sends embeddings and keeps none |
| `source-evidence` and `scene-observation` kinds (existing P3) | `sound_event` already exists; add `source_class` | SM07 output reaches the turn |
| `engine-status` record | `{id, role, loaded, rss_mb, idle_s, residency}` | SM01; lets a bot's dashboard show what the hub holds |

## 6. Licensing and legal flags

Not legal advice. The legal background is in `people-and-sources-design.md` section 8.

| Item | Flag | Action |
|---|---|---|
| Face and voice embeddings | Biometric identifiers under the laws that section 8 lists. A face vector can be turned back into a rough likeness | Registry field `biometric: true` makes the route log no input, keep no copy and send no telemetry; vectors leave only toward Home. Between a paired engine computer and the hub, only the household's encrypted link. Counsel reviews Illinois, Texas and the GDPR household exemption before any storing release (accepted decision 2) |
| TitaNet-small (SM03) | CC-BY-4.0; trained partly on licensed corpora | Credit in the catalog; confirm the corpora terms allow this use |
| SFace, AuraFace (SM06) | SFace training data unknown; AuraFace trained on an unnamed commercial set | Record the unknowns in the registry; bench AuraFace before any switch |
| InsightFace `buffalo`, ECAPA2, DiariZen, AV-HuBERT, MMS LID, XTTS v2, Audio Flamingo 3, VideoLLaMA2 | Non-commercial weights or license | Never enter the registry |
| Wake heads | CC BY-NC-SA 4.0 for pretrained heads and Pollen's `hey_reachy`; the `hey-maipai-v2` head license is unverified | Train a head on clean data; record each training source (`wake-word-license.md`) |
| fastText `lid.176` | CC-BY-SA 3.0 on the model | Lingua (Apache-2.0) is the first choice; share-alike review before packaging fastText |
| Piper voices | Engine GPL-3.0; each voice has its own license; many descend from a corpus that bars commercial use. Clean examples: `de_DE-thorsten` (CC0), `fr_FR-siwis` (CC BY 4.0) | Record the license per voice in SM09; allow only clean voices in the registry |
| Moonshine older models, SenseVoice, Supertonic, Chatterbox Multilingual V3 | Older non-English Moonshine models non-commercial; SenseVoice custom license; Supertonic OpenRAIL-M; Chatterbox MIT but the project is retired | Read each license before any pin; prefer maintained models |
| Parakeet TDT v3 | CC-BY-4.0, credit required | Credit in the catalog |
| MediaPipe Face Landmarker and Object Detector | Model card license not on the fetched pages | Read the model card before SM04 or SM05 ships |
| Light-ASD, Silent-Face-Anti-Spoofing | Code MIT or Apache-2.0; weights license not stated or unknown | A written answer from the authors, or retrain on licensed data, before phase 2 ships |
| pyannote | Weights gated behind a login | Not added; the Stack's own segmentation 3.0 stays |
| Gemma and Qwen3-TTS | Gemma terms are not OSI; Qwen3-TTS terms unread (LI2) | Read before packaging |
| Replay detection | No usable model | Item SM21 stays on hold |

## 7. Open questions

1. **Stack facts.** Who reads the Stack for step 0, with the repository open? This page needs the registry path, the preset files, the route table and `SYSTEM-PI-01` contents. The session that wrote it could not read outside its worktree.
2. **Frame transport.** Should frame-rate face work reach the Stack as a stream (SM04), or should the Stack publish a library that Reachy's host loads on the same machine? The layering rule says the Stack, and the stream costs 2 to 4 Mbit on a paired engine computer.
3. **Who matches.** Confirm that the Stack returns vectors and never holds a gallery, a threshold or a person label. This page assumes so.
4. **Picture model on smaller hubs.** May the Stack start Qwen3-VL on demand on 32 GB and 64 GB (owner question 21)?
5. **Omni bake-off.** Run HP16b before SM20, or skip it (owner question 20)?
6. **Language models.** The merged language research page makes the bench decide between ECAPA and Whisper. Verify Stack routes and model roles before proposing a call.
7. **Pi-class role.** What does `SYSTEM-PI-01` run today, and should it carry the wake artifact and Silero only?
8. **Model swaps.** When a face or voice model changes, Home's stored prints stop matching. Does the Stack version model ids and keep the old model until Home re-enrolls?
9. **Sound tagging scope.** Does the SOUND-EVENTS-01 ruling (change C3) let the hub tagger report glass break and smoke alarm, or only media classes?
10. **Design pages in progress.** `language-research.md` and `spoken-commands-design.md` were still untracked when this page was written. Re-read them before step 0 ends.
11. **Where the command guard runs.** Spoken commands layer 0 may run on the robot or on the hub's stream (unverified CPU cost on the CM4). That decides whether SM15 ships a small robot artifact, a hub model, or both.
