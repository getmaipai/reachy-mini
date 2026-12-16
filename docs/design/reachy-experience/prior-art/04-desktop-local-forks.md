---
title: Prior art 04, desktop and PC local forks of the Reachy Mini conversation app
type: reference
audience: developer
---

Twelve efforts run local models beside the robot. Three keep Pollen's app unmodified and swap only the voice server; the rest rewrite the loop and lose stock behavior. Best measured first audio: 0.86 s on two RTX 3090s; Macs reach 0.6 to 4 s. Several offline claims failed an audit. Reviewed 2026-12-09.

## Projects reviewed

| Project | Link | Verdict | One line |
|---|---|---|---|
| tysonthomas9/local-assistant | [local-assistant page](https://github.com/tysonthomas9/local-assistant) | ADOPT | Stock app, daemon and robot unmodified; local Realtime server; best logs and a syscall-level privacy audit |
| reijinarudo/reachy-rose | [reachy-rose page](https://github.com/reijinarudo/reachy-rose) | ADOPT (config, lessons) | Stock app on a CM4 robot pointed at a Mac mini; the memory budget guide is the best sizing document found |
| Ana Paula Gomes post | [Gomes post page](https://www.anapaulagomes.me/post/2026/11/reachy-mini-local-voice-and-images/) | ADOPT (method) | Own 18-event Realtime server (about 1 GB), app untouched, look tool for images; server code not published |
| jnnorthway/reachy_assistant | [reachy_assistant page](https://github.com/jnnorthway/reachy_assistant) | ADAPT | Fork of the current stock app: sleep that keeps listening, tuned turn detection, look-then-photo tool |
| mrjonathanm/hermes-sts-server | [hermes-sts-server page](https://github.com/mrjonathanm/hermes-sts-server) | ADAPT (ideas) | Realtime server that forwards robot tools back to the app; embedding tool router; no license file |
| alex-audible/ReachyChatOffline | [ReachyChatOffline page](https://github.com/alex-audible/ReachyChatOffline) | ADAPT (measurements) | Own app on MLX; p50 271 ms compute; tools written but not wired in |
| MisterRat/Reachy_Mini_Local_Studio | [Reachy_Mini_Local_Studio page](https://github.com/MisterRat/Reachy_Mini_Local_Studio) | WATCH | Desktop studio, push to talk, forked daemon with access token and offline mode |
| phola/reachy-brain | [reachy-brain page](https://github.com/phola/reachy-brain) | WATCH | Alpha Mac loop; README latency leaves out a 2 s silence wait |
| Pocket-science/reachy-mlx-vlm | [reachy-mlx-vlm page](https://git.ddq.nl/Pocket-science/reachy-mlx-vlm) | WATCH | Bracket-tag tools, trigger-word gating of camera and emotions |
| dwain-barnes/reachy_mini_conversation_app_local | [reachy_mini_conversation_app_local page](https://github.com/dwain-barnes/reachy_mini_conversation_app_local) | REJECT | Fork with tools and barge-in removed from the local path; README claims differ from code |
| n1ur0/reachy-mini-chat-app | [reachy-mini-chat-app page](https://github.com/n1ur0/reachy-mini-chat-app) | REJECT | Single-commit dump; Portuguese and one cloned celebrity voice hard-coded |
| alexhegit/ReachyMiniChat | [ReachyMiniChat page](https://github.com/alexhegit/ReachyMiniChat) | WATCH | Simulator-first emotion demos on a 0.6B model; three of eight versions call Microsoft's Edge-TTS cloud |

Evidence labels: read-in-code, read-in-docs, claimed (author states it, nothing backs it), measured (author logged it), unknown. Clones were read only; nothing was run. Stock row ids come from [experience-map.md](../experience-map.md), plan ids from [build-and-prove-plan.md](../build-and-prove-plan.md).

## Latency and memory, claimed versus measured

Time is end of the person's speech to first audio unless stated. "Silence wait" is included only where marked.

| Project | Hardware and models | Latency | Memory | Label and who measured |
|---|---|---|---|---|
| local-assistant | 2 x RTX 3090, Ryzen 9 5900X, 62 GB RAM; gemma4:26b, Parakeet 0.6B v3, Qwen3-TTS 1.7B | 0.86 s steady, 4 of 4 turns; mean 858 ms over 9 turns, max 1.4 s. Parts: turn model 48 ms, STT 25 ms, LLM 0.68 to 0.78 s, TTS 30 ms, plus 0.17 s output buffer. Image turn 3.9 to 4.4 s | LLM about 20 GB on GPU 0, speech about 7 GB on GPU 1 | measured by the author from the server log and the app's `Turn latency` line (`LOCAL_CONVERSATION.md`, "Not picking up sounds" and "Live test with gemma4") |
| local-assistant (hosted baseline) | Pollen's hosted backend, same PC | 2.0 to 2.4 s to reply text; image turn 4.4 s | n/a | measured, same log method (`LOCAL_CONVERSATION.md`, "Baseline to beat") |
| reachy-rose | Mac mini M4 24 GB; Qwen3-VL-4B Q6_K, Parakeet, Kokoro | about 4 s, of which 1.8 s is the silence wait; the other 2.2 s not split | 8 to 9 GB in use; free memory fell from 61 to 36 percent over a long session | measured by the author, one Mac, no repeat counts (`docs/running-rose-locally.md` sections 1 and 2) |
| Ana Paula Gomes | MacBook M4 16 GB; Silero, Parakeet Ultra, Kokoro, cloud text LLM | 2.9 s with a test client (1.2 s of it until the server closes the turn); 1.4 to 1.9 s with text already in; 0.9 to 1.25 s from transcript to first LLM text in live use | voice server up to 1 GB; vision 1.3 to 3.2 GB when loaded | measured by the author in the post |
| Ana Paula Gomes (vision) | qwen2.5vl:3b on Ollama | 0.7 s warm, 8 s cold; first look in a conversation 10 s total | 1.3 to 3.2 GB | measured, same post |
| Ana Paula Gomes (stock s2s trial) | Hugging Face speech-to-speech on the 16 GB Mac | TTS 14 to 56 s per sentence at default chunk size | 4.8 GB (peak 5.3) with Qwen3-TTS; 6.6 GB with Kokoro; froze the Mac | measured, same post |
| ReachyChatOffline | M3 Max 96 GB; Gemma 4 E2B or E4B QAT 4-bit, Parakeet, Kokoro | compute p50 271 ms (E2B) and 331 ms (E4B), n=30; full path p50 590 ms, n=15 (E2B) | 7.5 GB (speed) and 12.5 GB (quality), a sum of component sizes | measured on the big machine; target M3 24 GB not measured (`docs/PERFORMANCE.md` sections 3 and 4). README says "under a second": claimed |
| ReachyChatOffline (later default) | Chatterbox-turbo 8-bit | TTS about 0.7 to 0.8 s | unknown | claimed (README flags table); the measured 271 ms used Kokoro |
| phola/reachy-brain | M3 Max 36 GB; Whisper, Gemma 4 26B MoE 4-bit, Kokoro ONNX | "about 3 s": STT 0.5 s, LLM 0.8 s, TTS 1.7 s. The code waits 2.0 s of silence first (`hermes_brain.py:60`), so the sum leaves that out. LLM 69 tok/s | unknown | claimed. PLAN.md says Whisper small at about 1.6 s, the README says distil-large-v3 at 0.5 s |
| mlx-vlm | Mac, about 32 GB; Qwen3-ASR 1.7B, Gemma 4 26B-A4B bf16, Spark-TTS | "3 to 6 s" | about 30 GB disk, 32 GB RAM advised | claimed (README) |
| dwain-barnes | Jetson Nano Super 8 GB; Phi-3-mini, Distil-Whisper, Kokoro | "under 3 s" | "about 3 GB peak" | claimed, no log in the repo (README "Expected performance") |
| hermes-sts-server | AMD Radeon 8060S, Fedora; OmniVoice TTS | TTS only: 3.5 to 4.4 s per sentence at 32 steps; 1.77 s at 12 steps. Service idle 590 to 650 MiB, 1.25 to 1.35 GiB while speaking | as left | measured by the author (`docs/resource-usage.md`) |
| n1ur0, Studio, ReachyMiniChat | various | none stated | none stated | unknown |

Reading across: a unified-memory Mac needs 7.5 to 9 GB for a 4B to E4B stack and 3 to 4 s for first audio. A GPU box with a warm 26B model reaches under 1 s. Ana Paula Gomes' cloud text model adds 0.9 to 1.25 s and leaves the home, so it fails our rule, but her voice-side numbers hold for a local text model too.

## tysonthomas9/local-assistant

**What it is.** A launcher and configuration repo (Apache-2.0, created 2026-09-26, last commit 2026-10-03, one open draft PR, issues off) for a Reachy Mini Lite over USB. The README says it patches nothing: Pollen's app, daemon and the Hugging Face speech-to-speech server are cloned beside it and run unmodified (`README.md` "Architecture", "How the third-party code fits"). It adds 19 tools, 30 profile folders, a wake gate, two assistants (Jarvis and Marvin) and a privacy audit.

**How it works.** The app's own `local` connection mode points at `ws://127.0.0.1:8765/v1/realtime` (`LOCAL_CONVERSATION.md`, "Current setup"). Behind it: Silero, Smart Turn, Parakeet TDT 0.6B v3, Ollama `reachy-gemma4` (gemma4:26b, 32k context, thinking off), Qwen3-TTS 1.7B voice "Aiden". The app sends `input_image`; the server forwards it to the vision model as `image_url`. Tools arrive through the app's `EXTERNAL_TOOLS_DIRECTORY` and profiles through `EXTERNAL_PROFILES_DIRECTORY`, both read-in-docs.

**Findings.**
- It is the only project that proves route A in our plan ("Decide the route to a local brain") on real hardware, with the stock tool list (17 tools) and camera. Evidence: "Live test with gemma4" and the 28-check suite `local_backend/tests/test_local_stack.py` (58 `def test` lines).
- The privacy audit found six leaks the author did not expect (`LOCAL_CONVERSATION.md`, "Network" table, "Phase 5"): the session allocation call, onnxruntime telemetry to Azure on port 443, an NLTK download from raw.githubusercontent.com on every server start, a YuNet face model download on first `head_tracking`, a dataset refresh of emotions and dances every 24 hours, and the app UI and daemon signalling listening on all interfaces. Verified by `strace -f -e trace=connect`: only 127.0.0.1, nscd and a GPU socket remained.
- The audio board hides the user while the robot speaks. Playing speech and recording gave -39.9 dBFS during playback against -35.1 quiet. The board's echo cancellation removes the robot's own voice, and its post-processing also gates the user (`LOCAL_CONVERSATION.md`, "Live test and the second review"). This is the barge-in problem for stock row C04 and C05 on the XVF3800.
- Wake gate (`local_backend/reachy_wake.py:1-40`): closed gate keeps only a 1.5 s ring buffer; on detection it sends the buffer, then keeps a window open while the person talks, a reply is generated, or for 10 s after playback ends. It counts from the playback clock, not the end of generation, because the audio keeps playing seconds after generation ends. sherpa-onnx keyword spotter: 18 of 21 clean "Hey Reachy" clips, 17 of 21 at 10 dB noise, 0 false alarms in 4.6 minutes, about 1.4 percent of one core (synthetic clips, measured by the author). "Hey Richie" also triggers.
- Qwen3.6-35B-A3B ignored tools: 0 of 8 `dance` calls at three temperatures; gemma4:26b made 8 of 8 and 6 of 6 (`LOCAL_CONVERSATION.md`, "First live test with qwen3.6"). Thinking mode cost seconds until `reasoning_effort=none` was sent (1.45 s total with no answer against 0.29 s).
- The default sentence batch of 3 held first audio back; setting `--stream_batch_sentences 1` and `--thresh 0.45 --min_speech_ms 256` fixed "not picking up sounds" (9 of 16 segments had been discarded). The cost is easier triggers from a TV.

**Problems and fixes.** Another session loaded models on the same GPUs and the speech server then failed to load TTS (out of memory); the launcher now loads the LLM first and puts speech on the GPU with most free memory. Parakeet mangles the robot's name ("Lee Chi", "Linksy") and "Hey Jarvis" ("eight jar is"). Parakeet v3 covers 25 European languages, so Kannada came out as English words.

**Code quality.** Tests are real (25 to 28 checks, a captured request fixture, a real camera frame). Docs are long and honest about mistakes. Not a Compute Module 4 target: the author's robot is a Lite on USB.

**License.** Apache-2.0 for the repo. Models: Parakeet TDT v3 is CC-BY-4.0 (per the reachy-rose credits table); Gemma 4, Qwen3-TTS, Qwen3.6 and the sherpa model licenses were not checked. openWakeWord's bundled wake words (`hey_jarvis`, `hey_marvin`) are, as far as I recall, non-commercial; verify before use.

**Take.** ADOPT the architecture (stock app, `local` mode, hub-side server), the leak list as a test script, the wake window rule, and `reasoning_effort=none`. AVOID the multi-session GPU sharing without a lock, and the 3-sentence TTS batch.

## reijinarudo/reachy-rose

**What it is.** MIT-licensed configuration plus a 497-line guide (created and last pushed 2026-10-09, one commit, issues off) for a Reachy Mini Wireless (Raspberry Pi CM4, 4 GB, robot software 1.9.0) whose brain runs on a Mac mini M4 with 24 GB. A teaching robot for a Georgia nonprofit; her sibling Aiden stays on a cloud backend.

**How it works.** Two systemd drop-ins on the robot set `HF_REALTIME_CONNECTION_MODE=local` and `HF_REALTIME_WS_URL=ws://<mac>.local:8765/v1` (`robot/local-brain.conf`) and an external profile directory (`robot/profile.conf`). On the Mac: llama-server with Qwen3-VL-4B-Instruct Q6_K on port 8080, and speech-to-speech 0.2.9 in `--mode realtime` with Parakeet and Kokoro (`mac/com.example.reachy-voice.plist`). Seven tools (`camera`, `head_tracking`, `move_head`, `remember`, `forget`, `go_to_sleep`, `idle_do_nothing`); dance and emotion tools were removed because idle motion risked tipping the robot over.

**Findings.**
- Memory budget rule: any setup leaving under 3 percent free is disqualified. Qwen3-30B-A3B at 4-bit ran at about 55 tokens/s alone and crashed the Mac once the voice stack loaded (guide section 2).
- A 27B dense model gave 6.5 tokens/s generating and 22 tokens/s reading, over 12 s for 80 tokens. A thinking model spent four minutes reasoning before one invented answer (guide section 3).
- Thinking needs the template switch (`--chat-template-kwargs '{"enable_thinking":false}'`); `--reasoning-budget 0` did not stop it (guide section 5).
- 6,000 tokens of tool definitions added by a chat program slowed replies; the persona costs about 2,200 tokens per turn. A stable prompt prefix lets llama-server reuse its cache; a clock line near the top forces a full reread (section 4).
- Silence wait 1.8 s (`--min_silence_ms 1800`) is 45 percent of the 4 s delay; the author never tested lower values. Aiden on cloud uses 500 ms.
- Name-gated listening: the persona replies exactly `...` to speech not addressed to her, and a patch to Kokoro's handler makes `...` silent. The two only work together (section 5). Four patches live inside the speech pipeline's environment and vanish when it is rebuilt.
- On the 4B model, "what do you see?" without a camera call produced an invented room. When told to turn the camera on first, the answer was accurate. Status: open (section 5).
- Memory across days is a JSON facts file read by a tool, which adds nothing to turns that do not use it. Aiden's nightly summary is pasted into every turn.
- Persona rewritten from abstract rules to concrete example replies for the small model; rules and prohibitions did not move it (section 5).

**Risks.** The speech server binds `0.0.0.0` on port 8765 over plain `ws://` with no authentication (`mac/com.example.reachy-voice.plist`); anyone on the Wi-Fi can talk to the model and read its replies. The voice shift needs praat-parselmouth, GPL-3.0 or later, installed separately. `contact@` addresses and a person's name appear in the README; do not copy.

**License.** MIT for the repo; Qwen3-VL-4B Apache-2.0, Kokoro-82M Apache-2.0, Parakeet CC-BY-4.0 (the repo's own credits table).

**Take.** ADOPT the sizing method and the prompt-stability rule. ADAPT the silent reply: ours should be a protocol-level "no reply" the server understands, not a `...` string plus a TTS patch (violates "one definition"). REJECT the open port.

## Ana Paula Gomes: Reachy Mini with local voice and image

**What it is.** A personal blog post dated 2026-11-27 (no license stated; code not published; a follow-up post on Brazilian Portuguese is promised). A PhD researcher builds a hybrid: audio and images stay on a 16 GB MacBook M4; only text goes to a cloud model (Claude, GPT-6 Luna, DeepSeek were tried). The cloud text step fails our "nothing leaves the home" rule, but the voice side is local and the lesson set is the closest match to route A.

**How it works.** The official app, unchanged, in `local` mode. Her own server speaks 18 of about 45 Realtime events: 5 the app sends and 13 the server sends (the same count the post gives for Hugging Face's speech-to-speech). Pieces: Silero VAD (1.3 MB, 32 ms chunks, 0.5 s of silence ends the turn), Parakeet Ultra (a post-trained Parakeet TDT 0.6B v3, 740 MB), a wake-name filter that accepts any of Parakeet's spellings and then keeps the conversation open for 5 minutes, a text LLM, and Kokoro 82M (about 200 MB), spoken sentence by sentence. Camera: the server drops every `input_image` and logs it; an external `look` tool takes the photo and asks qwen2.5vl:3b on Ollama, so only a description returns.

**Findings.**
- Four paths tried before: a Hermes fork (worked, custom fork); a local backend inside the app, 1,062 added lines across 10 files, voice about 650 MB (worked, but "every Pollen update would require reapplying everything"); Hugging Face speech-to-speech on the Mac (4.8 to 6.6 GB, froze the Mac, TTS 14 to 56 s per sentence at default chunk size, and the Kokoro path failed because the app asks for a Qwen voice and the handler tried to load that voice file); and the hosted or remote server (ruled out). A dead-end list worth keeping.
- The Realtime contract drifts: `conversation.item.created` became `conversation.item.added` plus `conversation.item.done`. Nothing broke because the app listens to neither, "but this is the kind of change that can break the server without warning".
- Conversation state lives in the server; a restart wipes it though the app reconnects alone.
- Speaches imitates the protocol but lacks `response.cancel`, which the app uses for interruption; Speaches' own docs list `response.cancel` and `conversation.item.truncate` as unsupported client events and say interruption handling is unfinished ([Speaches realtime page](https://speaches.ai/usage/realtime-api)). The Speaches page also warns that without a dedicated microphone the TTS output is transcribed in a feedback loop.
- Parakeet cannot be forced to one language; "Mini" was heard as "Minnie" or a Slavic word. Kokoro offers three Brazilian Portuguese voices.
- Her own pointer to Hugging Face's [Reachy Mini goes fully local](https://huggingface.co/blog/local-reachy-mini-conversation) post: no latency or memory numbers; it advises `enable_thinking: false`, vLLM 0.21 or later for tool-call streaming, two llama.cpp slots (`-np 2`) so an interruption does not block, and a LAN address instead of `127.0.0.1` when the app runs on the robot. The Hugging Voice Space she cites did not return readable text through my fetch, so its 18-event list was not checked here.

**Take.** ADOPT the protocol-subset approach and the conformance idea (below). ADOPT the `look` tool pattern: the server drops stock `input_image` and a tool returns text. ADAPT the 5-minute open window against stock C01 (always open) and our wake-word rule.

## jnnorthway/reachy_assistant

**What it is.** An Apache-2.0 fork of the current Pollen app (created 2026-05-08, last push 2026-10-24, 6 commits ahead and 17 behind upstream by the compare API on 2026-12-09, issues off). The index calls it "local VAD, barge-in, memory"; those come from stock, not this fork. What it adds is a character, "Kevin", and robot behavior (compare: 31 changed files).

**How it works.** The stock app, defaults to the Hugging Face connection, with `HF_REALTIME_WS_URL` pointing at a local server in local mode (`README.md` configuration). Additions: `sleep_mode.py` (406 lines), tools `look_direction`, `twist_body`, `wake_up`, `jump_scare`, `get_time`, `get_location`, a systemd unit (`kevin.service`) that enables motors and plays the wake animation before the app, and Kevin's own turn detection.

**Findings.**
- Turn detection for this profile: `threshold 0.65`, `silence_duration_ms 600`, `prefix_padding_ms 300`, with the comment "Kevin was cutting in on short pauses and treating brief noise as speech" (`src/reachy_mini_conversation_app/huggingface_realtime.py`, `server_turn_detection`). These are the only concrete stock-side numbers for a Realtime server's VAD that I found. The stock session sets none (C02).
- Sleep that keeps listening: while asleep it sends `session.update` with `create_response: false` and `interrupt_response: false`, so the server still transcribes, the app checks the transcript for "wake up" (`quiet_transcript_action`), and nothing speaks unasked. A sticky phrase check, tested in `tests/test_sleep_phrases.py` (144 lines).
- Local barge-in tuned against knocks: start probability raised to 0.75 and hold 0.6, plus 160 ms minimum voiced time (`audio/local_vad.py` diff). Stock was 0.6 and 0.45 (C05).
- `look_direction` turns, waits for the motion to finish, then takes the picture, because a photo taken during the move showed the wrong view. The prompt forces `look_direction` for left, right, up, down, and `camera` for straight ahead.
- Tests added: awake pose (252 lines), sleep phrases, look direction, move head.

**Problems.** Behind upstream by 17 commits; a fork that diverges. The commit trailer shows an AI tool co-author. No latency or memory data.

**Take.** ADAPT the sleep-listens-quietly design, the 0.65/600/300 starting values for our server, and the look-then-photo order. This project keeps stock behavior and adds to it.

## mrjonathanm/hermes-sts-server

**What it is.** A 14,000-line Python plus React backend (created 2026-07-17, one commit, no license file, issues off) that the Reachy app talks to over `ws://127.0.0.1:8765/v1/realtime`. Chinese first (Sherpa SenseVoice STT, Qwen3-TTS or OmniVoice TTS, Kokoro), with an admin console, local SQLite memory, web search and an optional "Hermes Agent" LLM backend. Primary target Fedora with an AMD Vulkan GPU.

**Findings.**
- The server emits 13 event types (`response.created`, `response.output_audio.delta`, `response.function_call_arguments.done`, `input_audio_buffer.speech_started`, and so on) and accepts `response.cancel`; on `speech_started` while speaking it cancels processing with reason `barge_in` (`hermes_sts/realtime.py:230-233`, `:302-304`). Smoke scripts `ws_cancel_smoke.py` and `ws_turn_smoke.py` test it.
- Robot tools are not run in the server; they are forwarded to the app, so the server stays free of hardware (README "Tool forwarding").
- A tool-intent router scores each transcript against a list of positive and negative phrases per tool with an embedding model (`BAAI/bge-small-zh-v1.5`, adds 260 to 300 MiB) and decides whether to offer a tool at all (`hermes_sts/tool_intent_router.py`, `tool_intents.json`). Negative phrases ("do not shake your head", "what does shake head mean") block false calls. A pending-intent manager holds a risky action until a spoken confirmation (`pending_tool_intent.py`). It also patches around ASR mishearings of "dance" in Chinese (`tools.py:478-484`). This is a measurable answer to "small model ignores or over-calls tools".
- OmniVoice TTS runs as a per-request subprocess: 3.5 to 4.4 s per sentence at 32 steps; each lower step count cut time (12 steps, 1.77 s); a resident worker saved 0.7 to 1.2 s in tests but was unreliable and is off by default.
- Voice clone reference audio came from a "Mozilla Data Collective workflow"; license of those clips is not stated (`hermes_sts/assets/voices/*/SOURCE.md`).

**Problems.** No license, so we may use ideas and numbers only. Scope far beyond a Reachy server (admin UI, voice studio). Chinese tool phrases only. Unit tests exist for core, memory, intents and voice (7 files); no robot test.

**Take.** ADAPT the tool forwarding, the negative-phrase list idea and the confirmation hold; REJECT the admin console and per-request TTS subprocess.

## alex-audible/ReachyChatOffline

**What it is.** An Apache-2.0 Mac app (created 2026-06-17, last push 2026-09-23, 5,300 lines, README says 0 stars). Voice loop in MLX with a streaming "cascade with overlap": speech to text during speech, LLM on the final transcript, TTS on the first clause. It uses the daemon's REST API only (`src/reachy_chat/robot/client.py`), not Pollen's app.

**Findings.**
- Measured numbers are the best documented for a Mac: compute p50 271 ms and 331 ms; full path p50 590 ms (`docs/PERFORMANCE.md`). Method note: time from the end of speech, warm, not the sum of parts. A cold benchmark gave E4B 275 ms where the warm cache gave 53 ms (section 5).
- Gemma 4 thinking is on by default and emits a long block; `enable_thinking=False` fixes it. Kokoro's istftnet crash was an upstream mlx-audio bug patched in `src/reachy_chat/tts/kokoro_fix.py`. Orpheus-3B was unusable (real-time factor 2.23). Chatterbox-turbo q4 gave near silence because only 41 percent of the vocoder weights matched (`docs/FUTURE_WORK.md`).
- Emotions: a keyword and sentiment mapper picks one of 81 recorded moves from the reply text after it is spoken (`src/reachy_chat/robot/expression.py`); the model is not asked. The file header says the pipeline does not use function calling. `tools.py` defines schemas "modelled on the official app's tools" but nothing in `pipeline/` calls them (grep finds no use), so camera, dance and volume by request are not available.
- Vision loads a second copy of the model through mlx-vlm because one model for chat and vision caused problems (README "Status").
- Barge-in is "parked on the `feature/barge-in` branch" that is not on the remote. Its own research note says the robot's XVF3800 hides the robot's voice so barge-in "just works", which local-assistant's measurement (above) contradicts for the user's voice.
- Look-at-speaker uses the mic direction (`/api/state/doa`) on a separate loop (stock row L06 says stock ignores it).
- Turn-taking: Silero v6 plus Smart-Turn v3 end-of-turn model; wake word via livekit-wakeword.

**License.** Apache-2.0; Gemma 4 is stated Apache-2.0 in `docs/architecture.md` (claimed); Chatterbox and Parakeet not checked here.

**Take.** ADAPT the measurement method (warm, from end of speech, n=30) and Smart-Turn as an end-of-turn candidate. REJECT the post-hoc keyword emotion mapper (violates stock C-row behavior where the model chooses; also no "wants a reply" rule).

## MisterRat/Reachy_Mini_Local_Studio

**What it is.** A desktop app (Apache-2.0, created 2026-12-01, pushed 2026-12-09; PyInstaller for Windows, macOS, Linux; 46 test functions; 5,100 lines) that chats with a Reachy Mini through any OpenAI-compatible server, with push-to-talk, an MCP server (14 tools), and a daemon swap over SSH to the author's fork ([MisterRat/reachy_mini](https://github.com/MisterRat/reachy_mini)).

**Findings.**
- It rewrites the loop: request and response, push-to-talk, a maximum of 6 tool rounds per turn (`web/src/agent.ts:12`), images stripped from old turns to save context (`agent.ts:90-111`). Tools: `move_head`, `move_antennas`, `turn_body`, `look`, `get_pose`, `wake_up`, `go_to_sleep`, `play_emotion`. No turn-taking, no barge-in, no wake word.
- The daemon fork adds an access token for other devices (the robot itself never needs one), an offline mode, remote relay and idle behaviors (off by default, "never wakes a sleeping robot", gives the robot back the moment anyone commands it); commit trailers show an AI co-author. Stock daemon commands over the LAN are unauthenticated: this fork's token is a direct answer, and a risk row for us.
- The swap backs up `/venvs/mini_daemon` to the robot, verifies, and restores itself on failure; with the fork installed, the robot's own Update button is blocked because it would silently put Pollen's daemon back. The same hazard applies to our installer.
- It logs in over SSH with Pollen's default `pollen` and `root` passwords, filled in by default (README "Robot software").

**Take.** WATCH. ADAPT the backup-verify-rollback pattern for P19 (updates). REJECT replacing the daemon, the cloud relay and the push-to-talk loop for MaiPai Local.

## phola/reachy-brain

**What it is.** An alpha Mac loop (MIT per README, no LICENSE file; created and pushed 2026-04-06; 6 stars; 1,300 lines in 4 files): mic over WebRTC, Whisper, Gemma 4 26B MoE (MLX, 4-bit), Kokoro ONNX, head expressions over the daemon's HTTP API.

**Findings.**
- Voice detection by the board's own flag: `/api/state/doa` `speech_detected` polled every 0.15 s, plus an RMS gate (`hermes_brain.py:59-61`, `:109-112`, `:499-526`). Ends a turn after 2.0 s of quiet. Reported as helping against a dishwasher.
- The README says Whisper distil-large-v3 takes about 0.5 s; PLAN.md says small at about 1.6 s and then a persistent server; both appear. The "3 s total" excludes the 2 s wait.
- Whisper hallucinated on noise; fixed by forcing English and an ASCII filter. Echo: mic flush plus a cooldown after the robot speaks.
- History is 10 turns, max 150 tokens a reply (`hermes_brain.py:70`, `:166`). No tools, camera is a roadmap item.
- A private LAN address is hard-coded at `hermes_brain.py:41`; ours must never do that.

**Take.** WATCH. The hardware speech flag as a cheap pre-gate is worth a test on our robot (P03, P05). Nothing to copy.

## Pocket-science/reachy-mlx-vlm

**What it is.** MIT, Norbert Schmidt, git.ddq.nl (a Gitea host; the README's github.com address returns not found; the GitHub copy is `zilogo/reachy-mlx-vlm`, listed in the index). One commit 2026-05-12. A Mac loop: Qwen3-ASR-1.7B 8-bit, Gemma 4 26B-A4B bf16 vision model, Spark-TTS 0.5B. No issues on the Gitea API.

**Findings.**
- Tools are bracket tags in the reply (`[nod]`, `[dance]`, `[photo]`, `[emotion:NAME]`), parsed out and run alongside TTS, because the local MLX stack lacked function calling. The README itself says to use the official app for real-time turn-taking.
- Gating by trigger words: the camera frame is passed only when the person says a look word; emotion tags are dropped unless the person used an emotion word (`conversation.py:298-311`). Reason given: with a camera attached the model invented "you look tired" every turn, and with emotions free it emoted on every reply. Follow-up questions capped near one in three turns; one-word replies mirror one-word acknowledgments.
- Energy VAD with threshold 0.06 and 1.2 s of silence (`conversation.py:191-192`); a repetition filter drops transcripts of runaway repeated words. History 10 turns. The loop blocks while the robot speaks (`time.sleep` chunk pacing at `conversation.py:486`), so no interruption.
- Helper scripts need `sshpass` with the default `pollen` and `root` passwords.

**Take.** WATCH. The trigger-word gates are hacks next to stock prompts (C-rows on conduct), but the lessons about unprompted mood comments and emotion overuse apply to any small model (PC3).

## dwain-barnes/reachy_mini_conversation_app_local

**What it is.** An Apache-2.0 fork (18 stars, one commit 2025-12-22, issues off) of muellerzr's local fork of the app, for a Jetson Nano Super 8 GB. README: Distil-Whisper, Ollama or LM Studio, Kokoro via FastRTC, SmolVLM2.

**Findings (code against README).**
- Full local mode uses energy VAD (RMS above 0.01, 0.8 s of silence, 0.3 s minimum speech) and then a blocking chain: whole utterance to text, the whole reply from the LLM, the whole reply into TTS, then audio queued (`local_audio.py:63-146`, `openai_realtime.py:504-600`, `:1146-1175`). No streaming, no interruption: nothing in the local path cancels playback.
- Tools are advertised in the README table but the local call has no tools: "Call local LLM (no tool support - using base instruct model)" (`openai_realtime.py:527`) and tools are set to empty in local mode (`openai_realtime.py:823-825`). So no dance, no camera, no head tracking from voice.
- Leftover docstrings name GLM-ASR-Nano, Qwen via vLLM and Chatterbox (`openai_realtime.py:760-770`), so the text describes another design than the code.
- The 3 s and 3 GB figures are claimed with no log. No tests for the local path beyond one Realtime test file.

**Take.** REJECT as code and as evidence. It shows what happens when the Realtime handler is rewritten and stock tools are dropped: the product layer disappears.

## n1ur0/reachy-mini-chat-app

**What it is.** Apache-2.0, one commit on 2026-07-18, issues off, README is the app template. The handler `local_llama_handler.py` (731 lines) replaces the Hugging Face handler: ten-vad (threshold 0.5, 800 ms), a Qwen3-ASR-1.7B subprocess, two llama.cpp servers, a Qwen3-TTS subprocess.

**Findings.**
- Splits models: Gemma 4 E2B text with tools on port 8081, a vision model (Cosmos-Reason2-2B) on 8080 without tool definitions, because "they cause Cosmos to loop" (`local_llama_handler.py:45-50`, `:543`). Every utterance attaches a camera frame when the camera is on (`:480-491`), so privacy and load cost apply every turn.
- The whole reply is generated, then spoken, in one audio blob (`:496-518`); a 30 to 40 s model load happens in the subprocess at start (`:119`).
- Portuguese is hard-coded (`:163`, `:526`) and the TTS clones one named public figure's voice from `~/jj_ref.wav` (`qwen_subprocess.py:124`); a reference clip and consent are not in the repo. An empty `CosyVoice` folder and `MUJOCO_LOG.TXT` are committed.
- The repo's `plan.md` is about scaffolding tools and is unrelated to local models. No tests.

**Take.** REJECT. Only the split-model idea (text with tools, vision without) is worth noting; stock sends one picture per tool call (K-rows) and our hub can do the same.

## alexhegit/ReachyMiniChat

**What it is.** Apache-2.0 simulator-first demos (created 2026-01-17, last commit 2026-05-13, 17 stars, one open issue "Turn this into an installable Reachy Mini app?"). Eight scripted versions of an emotion and dance controller driven by a 0.6B Ollama model (`qwen3:0.6b`), faster-whisper small on CPU, and TTS from eSpeak, Edge-TTS or Piper.

**Findings.**
- `emo_v5` to `emo_v7` use Edge-TTS, which sends text to Microsoft's cloud, so only `emo_v4` (eSpeak) and `emo_v8` (Piper, `models/en-us-blizzard_lessac-medium.onnx`) meet "nothing leaves the home". The README title says offline.
- Emotion and dance actions are chosen from the LLM reply and the 81-move recorded library; a `--gentle` flag limits moves to a curated set with longer durations. `emo_v3` starts moves from partial streamed text.
- `utils/latency_harness.py` exists; no results are published. The Chinese Piper voice's model card lists its data license as "Unknown" (`models/MODEL_CARD`), a licensing flag; 128 MB of `.git` history includes model files.
- The author runs on an AMD Ryzen AI Max+ 395 with ROCm; nothing was measured on a robot body.

**Take.** WATCH. The curated gentle move set is a small useful idea for P10. REJECT Edge-TTS.

## Cross-cutting lessons

**Which approaches keep stock behavior intact and which rewrite it.**

| Approach | Projects | Stock app on robot | Stock tools, gestures, idle, sway, barge-in |
|---|---|---|---|
| Swap only the voice server (Realtime protocol) | local-assistant, reachy-rose, Ana Paula Gomes, hermes-sts-server | unchanged | kept; local-assistant and Ana Paula Gomes prove tools and camera |
| Fork the app, keep its structure | jnnorthway | modified, tracks upstream with lag | kept and extended |
| Fork the app, rewrite the handler | dwain-barnes, n1ur0 | rewritten | lost (no tools, no streaming, no barge-in) |
| New app on the daemon API | ReachyChatOffline, phola, mlx-vlm, ReachyMiniChat, Studio | not used | rewritten from scratch; each re-solves wake, sway, idle badly or not at all |

1. The protocol is the seam. Four efforts changed nothing in Pollen's app and got tools, camera and gestures free. Every rewrite lost something and none caught up with stock conduct. Route A in our plan is confirmed; route B is the long, risky one.
2. The Realtime contract is OpenAI's, it drifts, and the stand-in servers differ in event coverage (18 events at Hugging Face and Ana Paula Gomes, no `response.cancel` at Speaches). We need our own conformance test against the events the stock app actually uses (see "Changes to our plan").
3. Thinking mode is the most repeated cause of long silences: Gemma 4, Qwen3.6, a 27B model (four minutes). Every project that fixed it used `enable_thinking=false` or `reasoning_effort=none`, and they differ by server (Ollama ignores `chat_template_kwargs`; llama-server needs the template kwarg).
4. Small models fail at tools in the same ways: ignore the tool and write "[dances]", invent a room instead of calling the camera, over-emote, call tools in the wrong turn. Fixes found: a short tool list (7 of 17), concrete example replies, a stable prompt prefix, trigger or intent gates outside the model (hermes-sts, mlx-vlm), and a model swap (qwen3.6 to gemma4 gave 0 of 8 to 8 of 8 `dance` calls).
5. Most reported latency is unmeasured or leaves out the silence wait. The two honest numbers (local-assistant 0.86 s, ReachyChatOffline 271 ms compute) use the end-of-speech clock and name the machine. We should copy that clock and the repeat count (n=30).
6. Turn timing is the first thing people tune: 0.45 versus 0.6 threshold, 256 versus 384 ms minimum speech, 600 ms versus 1.8 s silence, 1 versus 3 sentences before TTS. It is never right at first.
7. Wake by name is common (Rose, Ana Paula Gomes, local-assistant), always with a window that stays open after a reply. The window must follow playback, not generation.
8. Echo and the board's gate: barge-in on the real robot is unproven. Local-assistant measured the board silencing the user during playback; ReachyChatOffline assumed it does not. Test on the robot before planning barge-in on stock row C04.
9. Offline claims need a trace. Local-assistant found six leaks in software that says offline (telemetry, dataset refresh, a package index download). Our own telemetry blocker is one more.
10. Open ports: Rose binds the model server to all interfaces without a token; Studio's fork added a token because the stock daemon has none.
11. Licenses: repos are mostly Apache-2.0 or MIT, but several model and data licenses are unclear (Chinese voice data "Unknown", cloned celebrity voice, GPL parselmouth, wake-word model terms to verify, unlicensed hermes-sts). Verify each model before we ship it.

## Lessons catalog

Hardware named per row. "Applies" says Compute Module 4 body / MaiPai Local.

| id | kind | what happened | numbers | symptom | root cause | workaround or fix and where | applies | plan entry |
|---|---|---|---|---|---|---|---|---|
| L-04-01 | LESSON | Swapping only the Realtime server keeps all stock tools, camera and gestures | 17 tools worked on gemma4:26b (measured, 2 x RTX 3090) | none; behaves like stock | the app depends on the protocol, not the vendor | `HF_REALTIME_CONNECTION_MODE=local`, `HF_REALTIME_WS_URL` ([local-assistant `LOCAL_CONVERSATION.md`](https://github.com/tysonthomas9/local-assistant), [rose `robot/local-brain.conf`](https://github.com/reijinarudo/reachy-rose)) | yes / yes (route A) | Route A section |
| L-04-02 | PERF | Silence wait is the largest block of delay in one setup | 1.8 s of 4 s (measured, Mac mini M4 24 GB) | slow answers | `--min_silence_ms 1800` chosen for unrecorded reasons | lower in steps; never tested by the author (`docs/running-rose-locally.md` s5) | server side / yes | P05 |
| L-04-03 | PERF | Warm first audio under one second with a 26B model | 0.86 s, 4 of 4 turns (measured, 2 x RTX 3090); STT 25 ms, LLM 0.68 to 0.78 s | quick reply | warm cache, thinking off, 1-sentence TTS batch | `--stream_batch_sentences 1`, Ollama keep-alive pings, reasoning none | hub-dependent / yes | P05, P06, P07 |
| L-04-04 | PERF | A bigger TTS batch held back first audio | LLM share 0.68 to 0.78 s was mostly the 3-sentence wait (measured) | first word late | `stream_batch_sentences=3` | set to 1 (`LOCAL_CONVERSATION.md`, "Not picking up sounds") | yes / yes | P06 |
| L-04-05 | BUG | Short utterances never reached the recognizer | 9 of 16 segments discarded, 64 to 352 ms voiced against a 384 ms minimum (measured) | "not picking up my voice" | `--thresh 0.6`, `--min_speech_ms 384` on this robot's mic | threshold 0.45, minimum 256 ms; cost is TV pickup | yes (robot mic) / yes | P05 |
| L-04-06 | BUG | Qwen3.6-35B-A3B ignored tools | `dance` 0 of 8 at three temperatures; gemma4:26b 8 of 8 (measured) | robot writes "[dances]" and does nothing | model choice, not the request | swap model; replay captured request 6 to 8 times per variant | n/a / yes | P07 |
| L-04-07 | PERF | Thinking mode adds silence | 1.45 s with no answer against 0.29 s (measured, Ollama); four minutes on a 27B (measured, Mac) | long pause before every reply | template default; `chat_template_kwargs` ignored by Ollama; `--reasoning-budget 0` did not stop it | `reasoning_effort=none` (Ollama), `enable_thinking=false` template kwarg (llama-server); Gemma 4 needs `enable_thinking=False` | n/a / yes | P07 |
| L-04-08 | RISK | "Offline" software made outside calls | six paths found: telemetry to Azure, NLTK index download, face-model download, 24 h dataset refresh, session allocation, all-interface UI and signalling (measured by `strace`) | none visible | defaults in dependencies | `ORT_DISABLE_TELEMETRY=1`, symlink NLTK data, `HF_HUB_OFFLINE=1`, `--dataset-update-interval 0`, bind to 127.0.0.1 (`LOCAL_CONVERSATION.md` "Phase 5") | yes / yes | New: offline audit, next to the telemetry blocker |
| L-04-09 | BUG | Audio board gated the user while the robot spoke | -39.9 dBFS during playback against -35.1 quiet (measured, XVF3800 on a Lite) | cannot interrupt the robot | board post-processing | stopgap 1.5 s pause between passages, which the owner rejected; a wake-phrase event pauses reading (`LOCAL_CONVERSATION.md` "second review") | yes (same board) / yes | PC1, P25 |
| L-04-10 | LESSON | Barge-in assumed to "just work" on the robot without a test | claimed only (research note) | unknown | untested assumption, contradicts L-04-09 | test with robot recordings before building | yes / yes | PC1 |
| L-04-11 | FIX | Wake window kept open from the wrong clock | window counted from end of generation while audio still played and the mic was suppressed | bare "Hey Jarvis" answered at length; follow-up missed | measured clock error | count from the playback clock; 10 s follow-up (`reachy_wake.py:1-40`) | yes / yes | P04 |
| L-04-12 | PERF | Keyword spotter accuracy and cost | 18 of 21 clean, 17 of 21 at 10 dB noise, 0 false alarms in 4.6 min, about 1.4 percent of one core (measured, synthetic clips, desktop CPU) | missed or extra wakes; "Hey Richie" triggers | phrase given as text, no training | boost 2.0, 8 paths, threshold 0.15; full-precision model (int8 missed a third) | CPU cost unmeasured on CM4 / yes | P04 |
| L-04-13 | LESSON | Parakeet mishears the robot's name and short words | "Lee Chi", "Linksy", "Minnie", "eight jar is" (measured) | wake fails | no vocabulary bias; cannot force language | spelling list per name (Ana Paula Gomes); a name that Parakeet spells reliably | n/a / yes | P04, P21 |
| L-04-14 | RISK | Parakeet v3 covers 25 European languages only | Kannada came out as English words (measured) | wrong text for other languages | model coverage | Whisper large-v3 considered, not tested | n/a / yes | P21 |
| L-04-15 | PERF | 4B to E4B stack memory on a unified-memory Mac | 8 to 9 GB of 24 GB (Rose, measured); 7.5 GB speed and 12.5 GB quality (ReachyChatOffline, sum of parts) | stutter or crash below 3 percent free | model plus KV cache plus speech models | 3 percent free rule; measure after a ten-minute talk | hub only / yes | Route A sizing, P27 |
| L-04-16 | BUG | Stock speech-to-speech too heavy for a 16 GB Mac | 4.8 GB (peak 5.3) with Qwen3-TTS, 6.6 GB with Kokoro; TTS 14 to 56 s per sentence at default chunk size (measured) | machine froze | full server plus big TTS, default chunk | write a smaller server (about 1 GB) | hub only / yes | Route A |
| L-04-17 | BUG | Kokoro failed because the app asks for a Qwen voice | handler tried to load a voice file that did not exist | no speech | voice name mismatch in the session config | smaller own server that maps voices | yes / yes | P06 |
| L-04-18 | RISK | The Realtime contract changes without notice | `conversation.item.created` became `.added` and `.done` | none yet | OpenAI owns the protocol | conformance test against the events the app uses | yes / yes | New RA1 |
| L-04-19 | RISK | Some stand-in servers lack `response.cancel` | Speaches lists it unsupported | robot talks over you | incomplete server | require cancel in the conformance test | yes / yes | New RA1, PC1 |
| L-04-20 | LESSON | Server state is lost on restart | conversation history only in the connection | forgets mid-talk after a restart | design | persist per-session history in the hub | yes / yes | P29 |
| L-04-21 | LESSON | Small models reply with confident inventions about the camera | cold "what do you see" gave an invented room (measured by author) | wrong description | model answers without calling the tool | tell the model to call the camera first; a tool-intent gate (hermes-sts) | n/a / yes | P14, P07 |
| L-04-22 | FIX | A photo taken during a head turn showed the wrong view | not measured | picture of the wrong side | image captured before motion ended | wait for the move, then capture (`look_direction`, jnnorthway) | yes / yes | P14 |
| L-04-23 | PERF | Vision model cold start is slow | 0.7 s warm, 8 s cold; first look 10 s total (measured, qwen2.5vl:3b, M4) | long wait on first "look" | model unloaded after 5 minutes | keep-alive or tell the person | hub only / yes | P14 |
| L-04-24 | PERF | Picture turn adds seconds | image turn 3.9 to 4.4 s against 0.86 s text (measured, 3090) | slow answer when looking | image prefill and a larger model | send a picture only when a tool asks (stock K-rows) | hub only / yes | P14 |
| L-04-25 | BUG | A vision model looped when given tool definitions | no count | endless output | model-specific (Cosmos-Reason2-2B) | send tools to the text model only (`local_llama_handler.py:543`) | hub only / maybe | P07 |
| L-04-26 | WORKAROUND | `...` as a silent reply needs a TTS patch | four Kokoro patches vanish when the environment is rebuilt | "asterisk" spoken; sound for dots | model output markup | a protocol-level no-reply and text filter in our server | n/a / yes | P06, PC3 |
| L-04-27 | LESSON | Concrete example replies work on small models; rules and prohibitions do not | no count | persona ignored | small Qwen models | rewrite persona as examples (`running-rose-locally.md` s5) | n/a / yes | P08, PC6 |
| L-04-28 | PERF | Prompt size slows every turn | 6,000 tokens of tool definitions in one chat program; persona about 2,200 tokens (measured count) | slow first token | tools and persona are re-read each turn | 7-tool list; stable prefix so the cache holds; no clock at the top | hub only / yes | P07, PC6 |
| L-04-29 | FIX | Turn detection tuned for a character that cut in | threshold 0.65, 600 ms silence, 300 ms padding (code values) | robot answers brief noise and short pauses | server VAD defaults | `server_turn_detection` in jnnorthway's `huggingface_realtime.py` | n/a / yes | P05, PC1 |
| L-04-30 | FIX | Local barge-in triggered on knocks | start 0.75, hold 0.6, 160 ms minimum (code); stock 0.6 and 0.45 | robot ducks on a knock | threshold too low | raise start threshold (`audio/local_vad.py`) | yes / yes | PC1 |
| L-04-31 | LESSON | Sleep that still listens needs the server told not to reply | `session.update` with `create_response` and `interrupt_response` false | asleep robot talks, or never wakes | server answers every transcript | switch turn detection flags on sleep (jnnorthway) | yes / yes | P12 |
| L-04-32 | PERF | 4 s to 590 ms depends on the end-of-turn model | endpoint adds about 300 ms (measured, M3 Max) | late answers | silence window plus semantic end-of-turn check | Smart-Turn v3 with a short silence window | CPU cost unmeasured on CM4 / yes | P05 |
| L-04-33 | LESSON | Warm versus cold benchmarks differ by 5 times | E4B 275 ms cold against 53 ms warm (measured) | wrong plan | fresh cache each call | always measure in-conversation | n/a / yes | P05 proof method |
| L-04-34 | BUG | MLX TTS and vocoder bugs | Kokoro `broadcast_shapes` crash (mlx-audio #786); chatterbox q4 near silence (41 percent weights matched); Orpheus-3B real-time factor 2.23 | crash or silence | upstream bugs or layout mismatch | patch (`kokoro_fix.py`); drop engine | Mac only / maybe | P06 |
| L-04-35 | WORKAROUND | Vision needs a second model copy on MLX | not measured | memory doubles | single model failed for chat plus vision | accept or use a separate small vision model | Mac only / maybe | P14 |
| L-04-36 | RISK | Open model server on the LAN | `--ws_host 0.0.0.0`, plain `ws://`, no token | anyone on Wi-Fi can talk to it | default bind | token or loopback tunnel; ssh `-R` forward shown in jnnorthway's README | yes / yes | P18, new RA1 |
| L-04-37 | RISK | Stock daemon commands are unauthenticated on the LAN | fork adds a token that other devices need | none until abused | stock design | token check (`signaling_guard.py`, `middleware.py` in the fork) | yes / yes | P18, P20 |
| L-04-38 | RISK | Default SSH credentials in helper scripts | `pollen` and `root` | none | stock image defaults | our installer must not rely on them | yes / yes | P19 |
| L-04-39 | LESSON | Updates can silently undo a swap | fork blocks the Update button for this reason | robot reverts to stock | stock updater | back up, verify, roll back on failure (`daemon_swap.py`) | yes / yes | P19 |
| L-04-40 | BUG | GPU contention killed speech | speech server failed TTS load after another process took both GPUs (measured) | silent robot | Ollama picks GPU itself | load LLM first, give speech the GPU with most free memory | hub only / yes | Route A, P20 |
| L-04-41 | BUG | Processes that kill themselves | `pgrep -f` matched its own shell, so `kill` hit the wrapper and the real server survived; editing a running launcher broke cleanup | stale server holding GPU | pattern and bash script reading | anchored patterns; do not edit running scripts | hub only / yes | P20 |
| L-04-42 | PERF | Tool latency adds up | web search 2.7 to 3.9 s (measured, home Mac with cloud search) | pause after "searching" | external call | speak an acknowledgment first (stock C-rows); local-only tools | n/a / yes | P07 |
| L-04-43 | RISK | Per-request TTS subprocess is slow | 3.5 to 4.4 s per sentence; resident worker unreliable | long wait | model start per request | resident worker or fewer steps (12 steps 1.77 s, quality cost) | hub only / maybe | P06 |
| L-04-44 | LESSON | Gate emotions and mood talk for small models | model emoted every reply and said "you look tired" | odd, repetitive behavior | small-model habits | trigger words (mlx-vlm), cap follow-up questions near one in three | n/a / yes | PC3, P10 |
| L-04-45 | RISK | Dead ends worth recording | s2s on 16 GB; Orpheus-3B; chatterbox q4; Hermes fork; in-app local backend (reapply every update); Speaches for interruption; qwen3.6 for tools | various | various | do not retry without new facts | n/a / n/a | Route A |
| L-04-46 | RISK | README claims differ from code | "tools" listed, none run (`openai_realtime.py:527`); "offline" with Edge-TTS cloud; latency "3 s" with a 2 s wait left out | surprise | marketing text | read code before trusting any claim in the index | n/a | review method |
| L-04-47 | RISK | Voice clone and data license problems | named public figure cloned; Chinese voice data "Unknown"; clips from a data collective with no license note | none | no consent or license check | do not ship cloned voices without written consent | n/a / yes | P06 |
| L-04-48 | WORKAROUND | The robot's name is rarely recognized, so users change it | Rose, Jarvis, Marvin, Kevin | wake fails with "Reachy" | ASR vocabulary | pick a wake name the recognizer spells reliably, keep a spelling list | yes / yes | P04 |

## Changes to our plan

- **Route A section ("Decide the route to a local brain").** Mark route A as proven by others: local-assistant on Realtime with 17 tools and camera, Rose on a CM4 robot (claimed). Keep our own proof first: a stand-in server that logs events. Proof: `bash scripts/verify.sh route-a-log` prints the set of event types the stock app sends in one 3-minute session and fails if any is absent from our server's list.
- **NEW RA1, Realtime server conformance.** A script that replays a recorded stock session against our hub server and checks every event the app uses, including `response.cancel`, tool call and tool output items, and `input_image` handling. Proof: pass when the app runs 20 scripted turns with no reconnect and the event list matches a stored fixture; rerun when the stock app version changes (L-04-18, L-04-19).
- **P05 Speech to text and end of turn.** Start values from jnnorthway (0.65 threshold, 600 ms, 300 ms padding) and local-assistant (0.45 threshold, 256 ms minimum speech); try Smart-Turn v3. Proof: the replay tool at gaps of 0.3, 0.5, 0.7 s with the 20-prompt script: no cut-off at 0.5 s, median end of speech to final text at most 500 ms on the hub; measure on robot recordings, not clean audio.
- **P06 Text to speech.** First sentence spoken after 1 sentence, not 3. Proof: median end of speech to first audio at most 1.5 s on the hub (stock plan number stays), plus a count of "asterisk" or dot-only sounds over 50 replies equal to zero.
- **P07 Model turn and tools.** Add a thinking-off check per server and model, and a tool-call score on the 12 scripted prompts; pick the model by that score before tuning prompts (qwen3.6 versus gemma4 gap). Add a negative-phrase list per tool from hermes-sts as an option. Proof: `bash scripts/verify.sh conduct-tools`; pass at 12 of 12, and no reply with a reasoning block.
- **P04 Wake word.** Wake window follows the playback clock; wake names tested against the recognizer. Proof: 21 clean and 21 noisy "wake name plus request" clips: at least 17 each, zero false wakes in 5 minutes of other speech; a bare wake word followed by a 3 s pause is not answered at length.
- **PC1 Turn-taking.** Before building barge-in, measure the board's gating on our robot: play 10 s of speech, record the mic, compare with a quiet baseline. Proof: report dBFS during playback against quiet; if the gap exceeds 3 dB, plan "wake phrase to interrupt" instead of voice interruption.
- **P12 Sleep and wake.** Sleep keeps transcribing and replies only to a wake phrase (create_response off). Proof: while asleep, 20 spoken sentences produce zero audio frames; "wake up" starts the wake motion within 2 s.
- **P14 Camera.** Wait for the motion to end before the capture for directional looks; keep one picture per tool call. Proof: look-left command: the head yaw is within 5 degrees of target when the frame is stamped.
- **P18 Network and P20 Errors.** The hub server binds to the home network only with a token, never open and unauthenticated. Proof: a connection without the token is refused (HTTP 401 or close code), and a port scan from a second device shows only the documented port.
- **NEW offline audit (next to the telemetry blocker).** Run the hub and robot under a connect trace for a 30-minute session. Proof: every `connect()` is to the home network or a local socket; list kept in the doc; rerun on each dependency bump.
- **P19 Updates.** Back up, verify and roll back on failure, and warn that the stock Update button reverts our changes. Proof: simulate a failed install; the robot returns to the previous version without a person.
- **P29 Memory.** Keep session state in the hub so a server restart does not wipe the conversation. Proof: restart the server mid-conversation; the next turn refers to the earlier one.
- **P21 Languages and P27 Libraries.** Record Parakeet v3's 25 languages and the licenses to verify before shipping: Gemma 4, Qwen3-TTS, Qwen3-ASR, Spark-TTS, SenseVoice, wake-word models (openWakeWord's bundled ones, sherpa KWS), Chatterbox, parselmouth (GPL). Proof: a table in the docs with the license text link for each model we ship; none unchecked.
