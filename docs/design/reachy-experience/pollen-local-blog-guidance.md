---
title: "What Pollen's local Reachy Mini post means for MaiPai Local"
type: reference
audience: developer
---
# What Pollen's local Reachy Mini post means for MaiPai Local

Pollen's fully local path is the same open server that runs their hosted service, so most of the stock feel is reproducible off the cloud. Our body should speak its protocol, keep wake word and conduct rules on the body, and change four plan entries.

> **Not available yet.** This page is about MaiPai Local, the full local AI for Reachy Mini. It is not ready and has not been tested on a robot. What works today is [MaiPai Agent](../../dev/agent/index.md).

## Sources and labels

Read on 2026-12-09. Nothing from these projects was run. Raw files were read with `gh api` and `curl`.

| Short name | Source | Version read |
|---|---|---|
| Post | Hugging Face blog "Reachy Mini goes fully local" (`huggingface/blog`, `local-reachy-mini-conversation.md`), dated 2026-05-27 by the fetch summary | main branch |
| Pollen post | "Reachy Mini talks with an open realtime voice", pollen-robotics.com, 2026-07-15 | as served |
| Deep dive | Space `HuggingFaceM4/hugging-voice`, "An Open Realtime Voice You Can Actually Run Yourself", 2026-07-09 (its `llms.txt` and `app/src/content/article.mdx`) | Space commit `01bf900b` |
| Demo | Space `smolagents/hf-realtime-voice`, the browser demo the deep dive embeds | as served 2026-12-08 |
| `s2s/` | `huggingface/speech-to-speech`, Apache-2.0 | commit `5bb55d0eab` (2026-12-09) |
| `app/` | `pollen-robotics/reachy_mini_conversation_app` | commit `2679150eef` (2026-12-08). The robot runs 1.3.1, so line numbers may differ there |

Labels: **post** means stated in the Post, **deep dive** means stated in the deep dive, **code** means read in `s2s/` or `app/`, **inferred** means my reasoning from those. `H/` is `host/maipai_body/`. Map IDs (C02, S05) point at the [experience map](experience-map.md); plan IDs (P05, PC1) at the [build and prove plan](build-and-prove-plan.md).

## 1. What the post claims

**Architecture (post).** A cascade, VAD then STT then LLM then TTS, in the `speech-to-speech` package. It serves a WebSocket at `/v1/realtime` that "speaks the same protocol Reachy Mini already knows". The robot's app is pointed at it with "edit connection" in its settings page. Cascades are called "the most flexible option" and, "with the right pieces", the fastest.

**Components (post).**

| Stage | Choice | Reason given |
|---|---|---|
| VAD | Silero VAD v5 | Tiny, accurate, runs on CPU, the default in open voice agents |
| STT | Parakeet-TDT 0.6B v3 | Streaming-friendly, very fast, great English |
| LLM | Gemma 4 E4B (`ggml-org/gemma-4-E4B-it-GGUF`) in `llama-server` | The LLM "has the most impact on latency and overall performance" |
| TTS | Qwen3-TTS | Expressive, low latency, multilingual, custom voices |

**LLM options (post).** Separate process over the Responses API: llama.cpp with Gemma 4 E4B; vLLM 0.21.0 or later with `Qwen/Qwen3-4B-Instruct-2507`, `--enable-auto-tool-choice`, `--tool-call-parser qwen3_coder`, `--default-chat-template-kwargs '{"enable_thinking":false}'`, `--max-model-len 32768` and optional MTP (`--speculative-config '{"method":"qwen3_next_mtp","num_speculative_tokens":1}'`); HF Inference Endpoints; HF Inference Providers (`Qwen/Qwen3.6-35B-A3B:deepinfra`); OpenAI (`gpt-5.4`). In process: MLX with `mlx-community/Qwen3-4B-Instruct-2507-bf16`, or Transformers with `Qwen/Qwen3-4B-Instruct-2507`.

**Stated design choices (post).**

- `llama-server -hf ggml-org/gemma-4-E4B-it-GGUF -np 2 -c 65536 -fa on --swa-full`. Two slots so "a quick interruption" does not block; 64k shared context; flash attention; full sliding-window cache for faster prompt processing on Gemma.
- vLLM older than 0.21.0 boots but fails "as soon as the assistant tries to call a tool".
- Thinking off: "every thinking token is latency the user hears as silence".
- MTP is optional but has "a great impact on end-to-end latency".
- Defaults were "optimized for multilingual"; a single language could use faster models.
- Engine on a laptop, app on the robot: bind the engine to a LAN address, type the laptop's address into the robot's settings.
- Why self-host: privacy, no API fees, swap any stage.

**Hardware, latency and memory (post).** None. The post gives no hardware list, no latency and no memory figure. Install is `brew` or `winget` for llama.cpp and `uv pip install speech-to-speech`.

**Numbers from the deep dive (hosted service, production logs).** Last detected speech to first audio 1.13 s P50, 1.19 s P95, 1.65 s P99, 2.95 s max. Parakeet 30 ms P50, 45 ms P95. LLM stream open on Cerebras 0.20 s P50, 0.33 s P95. Qwen3-TTS time to first audio 130 ms P50, 150 ms P95, about 4.8 times realtime, 4 users per GPU instance. Turn end: `--min_silence_ms 32` and `speculative_reopen_ms` 1000 ms, so the median is grace plus TTS (1.00 s + 0.13 s). LLM: Gemma 4 31B on Cerebras. Cost $0.25 an hour against about $3 an hour on GPT-realtime; 9,000 robots, 15k hours a month.

**Memory (code, `s2s/README.md:447`, `:471`).** With the default speech models, budget 24 GB of unified memory on a Mac or 16 GB of VRAM on NVIDIA; about 8 GB of that is the speech pipeline. The Gemma 4 E4B Q4_0 weights are about 4.6 GB.

## 2. What Pollen's own code shows that the post does not say

- **The hosted service is this same server.** The `s2s` README says the pipeline "runs in production as the conversation backend for thousands of Reachy Mini robots" (`s2s/README.md:21`). The app's nine voices are the "Qwen3-TTS CustomVoice speaker catalog from the deployed Hugging Face backend" (`app/.../config.py:52-63`). This answers the map's "Not determined: the service side" for model family and turn settings.
- **The hosted STT may not be Parakeet now.** The app's language list comment says "Qwen3-ASR hears these and more" and offers Chinese, Japanese and Korean (`config.py:76-88`). The demo names `nvidia/NVIDIA-Nemotron-3.5-Transcribe-30B-A4B` as its STT. Which STT the robot fleet uses today: unknown.
- **Defaults differ from the post and from production.** Code defaults: `thresh` 0.6, `min_speech_ms` 384, `min_silence_ms` 64, `speech_pad_ms` 500, `speculative_reopen_ms` 800, Smart Turn v3.2 on, incomplete turns held up to 2000 ms (`arguments_classes/vad_arguments.py`). Production per the deep dive: 32 ms and 1000 ms. The deep dive calls 1000 ms "by default"; the code says 800. The package default LLM is now `Qwen/Qwen3.5-4B`, not the post's models (`arguments_classes/language_model_base_arguments.py:12`).
- **The robot depends on a protocol extension.** The app asks for `{"type": "audio/pcm", "rate": None}`, a "Hugging Face extension for native-rate PCM", so audio stays 16 kHz both ways (`huggingface_realtime.py:117-125`, `:530-540`). A strict OpenAI Realtime server expects 24 kHz; the demo uses 24 kHz. So "any compatible server" is true for `s2s`, not proven for others.
- **Session shape the robot sends.** `turn_detection` is `server_vad` with `interrupt_response=True` and nothing else (`huggingface_realtime.py:536`). No `semantic_vad`: the server has no such mode (`grep` finds none). `session.update` with a language the STT does not cover is refused by default (`stt_unsupported_language="reject"`, `arguments_classes/module_arguments.py:23-28`). Inferred: picking Chinese in the app against a default local server gets an `error` event, which the app only logs (map U01), so the robot goes quiet.
- **Local mode is only the voice loop.** `HF_REALTIME_CONNECTION_MODE=local` skips the allocator and dials `HF_REALTIME_WS_URL` with the configured token or a dummy key (`huggingface_realtime.py:1667-1680`, `:166-176`). Everything else still goes out: the daemon's telemetry (N06), `get_time`'s public IP lookup, the 118 MB gesture model and Silero download on first use, and remote tools in public Spaces (`app/.env.example`, `app/README.md:128`, `:224-227`). The Pollen MCP post confirms remote tools keep running in the Space.
- **The server has no login.** `serve` binds `127.0.0.1`; `--host 0.0.0.0` "expose[s] the unauthenticated API" (`arguments_classes/realtime_server_arguments.py:8-12`). Issue #956 (open) asks for an API key. The optional LLM proxy also has no authentication.
- **One robot per server by default.** `num_pipelines` is 1; a second connection gets `session_limit_reached` (`arguments_classes/module_arguments.py:137-143`).
- **Protocol coverage.** 5 client and 13 server events in the deep dive; the README now also lists `conversation.item.truncate` and `.retrieve` (`s2s/README.md:398`). Truncate cuts history to what was heard. No `conversation.item.truncated` reply is sent.
- **Rough edges named in open issues.** #433 (duck before confirming a barge-in, open), #968 (a malformed frame ends the session), #969 (`"audio": null` drops the audio config), #296 (AMD GPU), #312 (Responses path ignores reasoning controls on some providers, closed with a Chat Completions backend). Post comments report weak Italian, unusable latency on AMD Strix Halo, and ask whether the LLM interface is stable.
- **No Raspberry Pi path.** CI covers Linux x86 and Apple Silicon. `Dockerfile.arm64` is a CUDA image. Qwen3-TTS runs on GGML or CUDA on Linux and MLX on macOS (`s2s/README.md:262`). Running any default stage on a CM4: unknown, and unlikely for TTS.

## 3. What the hugging-voice Space shows

The `hugging-voice` Space is an article, not an app: an Astro research template (`README.md`, `Dockerfile` with node and nginx). Its live demo is an iframe to `smolagents-hf-realtime-voice.hf.space`, the `s2s/demo` browser client.

- **Architecture (deep dive).** OpenAI compatibility "lives at the edge". A FastAPI server keeps a pool of `PipelineUnit`s; each client claims one with its own queues, cancel state and chat. `RealtimeService` maps events both ways. Inbound audio is resampled to 16 kHz and cut into 512-sample (32 ms) chunks.
- **Models (demo `CONTEXT.md`).** Silero VAD, `NVIDIA-Nemotron-3.5-Transcribe-30B-A4B`, `google/gemma-4-31B-it` as a vision-language model, `Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice`, on HF Inference Endpoints. The deep dive's own list is Parakeet, Gemma 4 31B and Qwen3-TTS.
- **Turn-taking (deep dive).** One silent 32 ms frame soft-ends the turn. STT and the LLM start at once; output is held for a 1000 ms reopen grace. Speech inside the grace reopens the turn and discards the response. Effective endpointing is about 1 s, "but the models do their work during it". Shrinking the grace "makes the system interrupt the user".
- **Interruption.** `CancelScope` stamps every chunk with a generation number; a cancel bumps the counter and stale output is dropped. A cancel with nothing playing is a no-op, so a cough cannot swallow the next reply. The demo ducks playback to 25% on a browser Silero v6 candidate, restores after 64 ms of quiet, and lets server VAD confirm, "following Reachy's local barge-in approach". It sends `conversation.item.truncate` with the played sample count.
- **Prompt and personality.** The demo default is "You are a friendly voice assistant." with voice Aiden. It sends a hidden greeting request at connect; its reason: it "warms the same prompt prefix used by the first spoken turn". Tools: web search through a server proxy, and a camera snapshot.
- **Languages (deep dive).** Officially 7: English, French, German, Spanish, Italian, Portuguese, Russian, the overlap of Parakeet's 25 European languages, Gemma's 35-plus and Qwen3-TTS's 10.
- **How it differs.** From the Post: production uses a 31B model on fast hosted hardware and tuned turn settings; the Post's laptop path uses E4B and code defaults. From the stock app: the demo uses 24 kHz through the OpenAI Agents SDK, the robot 16 kHz through the extension; the demo has a noise gate; the robot adds a gesture model, idle moves and 17 tools.

## 4. Decision table

"Ours" cites today's code or plan. Each verdict is checked against `AGENTS.md` (nothing leaves the home, one definition, no MaiPai repo dependency but the `maipai-bot-host` pin, body half and brain half, an off feature costs nothing) and the CM4 (about 2.4 GB and 2.5 cores free with the stock app awake, `docs/dev/stock-robot/resources.md:60`).

| # | Pollen's choice | Why (label) | Ours today | Verdict | Reason | Change |
|---|---|---|---|---|---|---|
| R1 | Cascade of four swappable stages | Flexible, fastest with the right pieces (post) | Hub STT, turn and TTS routes (`H/run_loop.py:57-59`); `stt_url`, `tts_url` (`host/robot.example.toml:21-22`) | ADOPT | Already our shape; lets each tier pick models | None |
| R2 | OpenAI Realtime core subset on `/v1/realtime` | One-line backend swap (deep dive) | Three hub HTTP clients rebuilt per turn (`H/run_loop.py:1152-1154`) | ADAPT | A standard wire is not a MaiPai repo dependency. Hub-only fields (speaker evidence, `react_move`, cue phases, `H/run_loop.py:1192-1221`) need namespaced extension events, spec first | Add a `realtime` brain transport; client code in commons `bot-host`, shape in commons `spec` |
| R3 | 16 kHz with `rate: null` | Keep native rate (code) | 16 kHz capture (L01) | ADAPT | Saves a resample on the CM4; strict servers need 24 kHz | Ask for native rate; fall back to 24 kHz when `session.updated` shows it |
| R4 | Server Silero VAD, 384 ms minimum, `interrupt_response` | Resists noise, deaf to "Ok" (deep dive) | Hub `SttStreamClient`, unread (C02) | ADOPT | Brain-side, costs the robot nothing | Brain owns turn end |
| R5 | Soft end on 32 ms, 1000 ms reopen grace, STT and LLM run inside it | Work hides in the wait (deep dive) | P05 "quiet wait starting at 700 ms" (`build-and-prove-plan.md:91`); `speculative_reply` (`host/robot.example.toml:34-36`) | ADOPT | Measured 1.13 s P50 on the fleet | Replace P05 step 2 |
| R6 | Smart Turn v3.2, on by default | Validates pauses by prosody (code) | `host/bench/replay_endpoint.py` | ADAPT | Not in the post; hosted use unknown | Score on and off with the replay splice test |
| R7 | Parakeet-TDT 0.6B v3 | Fast, 25 European languages (post) | Moonshine via sherpa-onnx (`H/brain_adapters.py:41-45`) | ADAPT | Hub and nearby tiers yes; CM4 speed unknown | Candidate per tier, chosen by bench |
| R8 | Partial transcript every 0.5 s | Robots react early (deep dive) | P05 step 4 | ADOPT | Feeds the react gesture and listen pose | Keep P05 step 4 |
| R9 | LLM in its own process over Responses or Chat Completions | Decouple brain from voice loop (post) | `[llm] url` chat completions (`host/robot.example.toml:5-8`); local model server (`H/app.py:1163-1199`) | ADOPT | Same as ours; Chat Completions streams tools better on some servers (#312) | Keep Chat Completions |
| R10 | Gemma 4 E4B, `-np 2 -c 65536 -fa on --swa-full` | Interruptions, long talks (post) | `history_messages = 8`, `max_tokens` (`host/robot.example.toml:15-17`) | ADAPT | Two slots yes; 64k context costs memory and prefill. The README itself uses `-np 1 -c 8192 --reasoning off` | Two slots, 8k context, pinned GGUF hash |
| R11 | Reasoning off | Thinking is silence (post) | No setting found (`grep reasoning H/`) | ADOPT | Free latency | Send `reasoning_effort: none` or the chat-template flag |
| R12 | MTP speculative decoding | Big latency win (post) | None | ADAPT | Only on vLLM with a GPU | Hub GPU option, measured |
| R13 | Inference Endpoints, Providers, OpenAI, hosted allocator | Zero infra (post) | `brain_route` "hosted" (`H/robot_config.py:132`), meaning unknown here | REJECT | Text leaves the home | Never offer; check what "hosted" means |
| R14 | In-process MLX or Transformers | Lowest friction on a Mac (post) | Local model server on "this computer" | ADAPT | Fine on a nearby Mac; never on the CM4 | Nearby-computer tier only |
| R15 | Qwen3-TTS 1.7B CustomVoice, nine voices, Aiden default | Expressive, multilingual (post) | Piper (`H/brain_adapters.py:47-51`); V02 | ADAPT | Stock voice parity needs it; GPU or Apple Silicon only. Voice license not checked | Offer on hub and nearby tiers; Piper or Kokoro on the robot |
| R16 | Generation-tagged cancel on `speech_started` | Stale audio never leaks (deep dive) | Epoch flush in P06; barge trigger (`H/run_loop.py:1502-1515`) | ADOPT | Matches our epoch idea | Body flushes on `speech_started` |
| R17 | Duck to 25% on local Silero, stop on server confirm | Background speech cannot drop a reply (code) | MISSING (C05) | ADOPT | Small, on the body, Silero already planned | PC1 step 3 |
| R18 | `conversation.item.truncate` with played samples | History holds only heard words (code) | None (C45) | ADOPT | Body knows the played position | Send it on every flush |
| R19 | `min_interruption_words` recovery | A cough does not kill a reply (code) | None | ADAPT | Server option, default off; "Stop" is one word | Test 1 only; keep the local stop word |
| R20 | Tools declared in `session.update`, run by the client, result needs `response.create` | Client decides follow-ups (deep dive) | P07 tool registry; C36 | ADOPT | Body owns body tools | P07 builds on the protocol |
| R21 | Remote tools in public Spaces, IP time zone, web search | Shareable services (Pollen MCP post) | P07 step 4 | REJECT | Leaves the home | Local tools only; opt-in search through the hub |
| R22 | Start-and-notify for long tools | No call left without a result (code) | Alarms (`H/initiative/alarm.py`) | ADOPT | Fits timers and alarms | `[background event]` messages for them |
| R23 | Languages = STT and TTS overlap, `GET /v1/realtime/capabilities` | Honest support (deep dive) | Language packs (`H/i18n_tier1.py`); V04 | ADAPT | Offer only what the server reports | Read capabilities before showing languages |
| R24 | No login, LAN bind, address typed in | Simple (post) | Installer firewall (N05) | ADAPT | An open audio port in the home | Bearer key from pairing, firewall to the robot |
| R25 | One session per pipeline | Isolation (code) | None | ADAPT | Two robots need two units | Hub sizes `num_pipelines` per robot |
| R26 | Latency record in `response.done` metadata | Debug at stage edges (code) | `H/measure/stamps.py`; P06 | ADOPT | Free stage timings | Log it in P06 proofs |
| R27 | Content-free logs by default | Logs leak (code) | Captures refused in repo (`H/seams.py:58`) | ADOPT | Matches privacy rules | Keep `--log_transcripts` off |
| R28 | Client echo cancellation (WebRTC AEC3) | Laptops (code) | XVF3800 hardware AEC | REJECT | The chip does it | None |
| R29 | Visemes | Avatars (code) | None | REJECT | No mouth; extra model | Revisit for the eyes board only |
| R30 | Spoken greeting at connect | Warms the prompt prefix (demo) | Quiet start X03; `keep_warm_seconds` (`host/robot.example.toml:19`) | REJECT | Stray words (MaiPai Agent lesson 9) | Warm with a silent request, never speech |
| R31 | `HF_HUB_OFFLINE=1` after a first run | Offline use (code) | Pinned moves by hash (B06) | ADOPT | Matches download, do not vendor | Pre-fetch pinned models at install |
| R32 | Streaming diarization (Nemotron 3) | Speaker labels (code) | Speaker evidence (`H/run_loop.py:1192`); C06 | ADAPT | Could serve the second-speaker rule; quality unknown | Hub experiment after PC1 |
| R33 | Docker compose: llama.cpp plus server on NVIDIA | One command (code) | None | ADAPT | Good for a nearby GPU box | Nearby-computer guide |
| R34 | Demo STT Nemotron 30B-A4B, Gemma 4 31B | Quality at scale (demo) | None | REJECT | Too large for a home box as a default | Not a default |

Counts: 14 ADOPT, 14 ADAPT, 6 REJECT.

## 5. Where the local path will not give the stock experience

- **Speed.** The stock 1.13 s rests on a 31B model with 0.20 s stream open on Cerebras and TTS on a datacenter GPU (deep dive). A home GPU or Mac with E4B: unknown, and the Post gives no number. The map's "57 ms after the final transcript" (S05) is an artifact: the server holds the final transcript until the reopen grace ends (`s2s/README.md:891-894`), so the person's real wait is about 1.1 s.
- **Turn settings.** Local defaults (64 ms, 800 ms, Smart Turn holding up to 2 s) are not the production ones (32 ms, 1000 ms). A local robot will feel different until set to match.
- **Answer depth.** E4B or a 4B model against Gemma 4 31B. Tool-call reliability of E4B through llama.cpp: unknown. A post comment calls Italian answers weak.
- **Languages.** Seven officially; the app offers ten. With the default `reject`, Chinese, Japanese or Korean fail on Parakeet (inferred: silently on the robot).
- **Voices.** Same nine only when Qwen3-TTS 1.7B CustomVoice runs, which needs CUDA or Apple Silicon. Any CPU or robot tier changes the voice.
- **Turn detection options.** `server_vad` only. No `semantic_vad`, no eagerness. OpenAI's `silence_duration_ms` and `prefix_padding_ms`: not read by the server (`grep` finds them nowhere).
- **Interruption.** Server barge-in needs 384 ms of speech; the stock feel relies on the app's 25% duck to bridge it (C05). Audio effects beyond that: none on the server.
- **"Fully local" is only the voice loop.** Telemetry, IP time zone, gesture model and Silero downloads, and remote tools still go out.
- **Several robots.** One session per server by default.

## 6. Recommended design for the MaiPai Local brain and speech

**Protocol.** Yes: the body speaks the OpenAI Realtime core subset (the 18 events plus `truncate` and `retrieve`), 16 kHz with a 24 kHz fallback. Then `s2s`, a hub service, or any compatible server is a brain with no MaiPai repo dependency. The client lives in commons `bot-host` (shared host code rule) and arrives through the pin. MaiPai-only facts (speaker evidence, age band, react move, cue phase) ride namespaced events defined once in commons `spec`, the way `s2s` adds `speech_to_speech.*` events. A server that ignores them still works, and the body treats every speaker as unknown, which closes the child-sensitive paths by default.

**Boundary.**

| Body (always on the robot) | Brain (server) |
|---|---|
| Daemon audio in and out at 16 kHz, chip AEC | Server VAD and turn end (R4 to R6) |
| Wake word, session open and close | STT, partial transcripts |
| Local Silero for listen pose and 25% duck | LLM with reasoning off, history |
| Paced playback, epoch flush, truncate reports | TTS, voice |
| Tool executors: move, emotion, dance, camera, volume, sleep, status | Tool choice and spoken follow-ups |
| Session config: personality, conduct text, tool descriptions, one definition from `spec` | Hub only: safety floor, memory, people |
| Cue table, offline lines, quiet start, sleep and wake | |

The body sends the session config, as Pollen's app does, so conduct rules travel with the robot to any server. With the Home brain, the hub's safety floor applies on top.

**Model options by tier** (all to be measured; none run yet).

| Tier | VAD and turn | STT | LLM | TTS | Expected wait |
|---|---|---|---|---|---|
| On the robot (CM4) | Silero, fixed quiet wait | Moonshine (today) | MiniCPM5-1B Q4_K_M (M-R6 candidate) | Piper or Kokoro | Unknown; multi-second likely (inferred). Only if M-R1 and M-R6 pass |
| Home hub | `s2s` defaults tuned to 32 ms and 1000 ms, or the hub's own server | Parakeet-TDT 0.6B v3 | Gemma 4 E4B or Qwen3.5-4B in llama.cpp, 2 slots, 8k | Qwen3-TTS 1.7B on a GPU, else Kokoro | 1.5 s target at the median |
| Nearby computer | `s2s serve` | Parakeet | Gemma 4 E4B (Mac 24 GB) or vLLM Qwen3 4B with MTP (NVIDIA 16 GB) | Qwen3-TTS | Unknown; 1.25 s stretch |

**What we keep that Pollen's path lacks.**

- **Wake word (X01).** It opens a Realtime session; the session stays open as stock does (C01) and closes after the quiet timer, which also stops the audio stream. This keeps the privacy page true in a new form: audio goes to your brain machine only while a session is open.
- **Conduct rules.** Pollen's rules live in prompts and tool descriptions (C47). We add refusal and child rules (C15, C17) in the same session config, scored by T1 suites.
- **Quiet start (X03).** The body never sends a greeting `response.create`, which removes MaiPai Agent lesson 9 by design.
- **Sound catalog (X04, X09).** Cues and offline lines play on the body through the daemon; a lost brain is announced, unlike stock (U01).

## 7. Changes to the build and prove plan

In order. Each proof follows the plan's one-command shape.

1. **Route A uses `s2s` itself.** Replace "a server on the hub that speaks the OpenAI Realtime events" with `speech-to-speech serve` on the hub or a nearby computer, pinned to a commit, `--host` on the LAN with firewall rules, and the stock app egress-blocked except to it. Proof: `bash scripts/verify.sh route-a` (new). Pass: the app logs "Using direct Hugging Face realtime endpoint", 20 T3 turns answered, and a 30 minute capture shows no packet beyond the brain machine and router.
2. **Fix the latency baseline (S05, P06).** Measure "last detected speech to first audio" from the `speech_to_speech.turn_latency` metadata, not from the final transcript. Proof: route A prints P50 and P95 of `e2e_s` over 20 turns. First run sets the target; the hosted reference is 1.13 s and 1.19 s.
3. **P05 end of turn.** Replace the 700 ms quiet wait with soft end plus reopen grace, starting at 32 ms and 1000 ms, Smart Turn compared on and off. Proof: `uv run python bench/replay_endpoint.py --gaps 0.3,0.5,0.7` passes with no cut at 0.5 s, and median `hold_s` at most 1.0 s.
4. **New P05b: the Realtime transport in `bot-host`.** Spec events first, then the client. Proof: a contract test against a recorded `s2s` event log replays `session.updated`, a barge-in and a tool call, and sends `truncate` with the played sample count.
5. **PC1 barge-in target.** "Speaker empty within 400 ms" is measured from the server's `speech_started`, not from speech onset, because the server needs 384 ms of speech first. Add: duck to 25% within 100 ms of onset. Proof: `bash scripts/verify.sh conduct-turns` reports both numbers.
6. **P07 tools.** Add `s2s`'s tool-use conversation eval as a T1 check beside `conduct-tools`, and set reasoning off. Proof: 11 of 12 correct and zero replies that promise a call without making it.
7. **P06 voice by tier.** One voice per personality from the server's list; offer the nine stock voices only when Qwen3-TTS reports them. Proof: `session.updated` echoes the chosen voice, and a test fails when a voice the server lacks is offered.
8. **Languages.** Show only what `GET /v1/realtime/capabilities` reports. Proof: against a Parakeet server, Chinese is not offered, and a forced `session.update` with `zh` gives a spoken error line, not silence.

## 8. Open questions and risks

- Which STT and settings the robot fleet uses today: unknown. Parakeet per the deep dive, Qwen3-ASR per an app comment, Nemotron per the demo.
- Qwen3-TTS voice license and the CustomVoice speakers' terms: not checked.
- Whether the hub (TypeScript on Bun) runs `s2s` as a Python service or implements the protocol: Home's call, outside this repo.
- The CM4 tier: no stage of the default stack has a Pi build. Measure with M-R1 and M-R6 before promising it.
- Protocol drift: `s2s` changes fast (`--mode` is already deprecated). Pin a commit and keep a recorded event log as the contract test.
- Privacy wording changes from "after the wake word, what you say goes to your Home" (design 2026-09-27, section 8) to "while a session is open". The owner should approve the new sentence.
- `brain_route = "hosted"` in `H/robot_config.py:132`: meaning not read here; it may break the no-cloud rule.
- Confidence: high for protocol, defaults and code paths (read in code); medium for production numbers (one article); low for any home-hardware latency (no measurement exists).
