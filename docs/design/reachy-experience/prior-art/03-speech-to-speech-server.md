---
title: "Prior art: the Hugging Face speech-to-speech realtime server"
type: reference
audience: developer
---

The `speech-to-speech` server is the open voice backend Pollen's stock app and the local post point at. This review adds code-level facts to the blog guidance: exact events, defaults, limits, measured numbers, and what breaks. Its VAD, Smart Turn and a small English TTS might fit a Compute Module 4. Its default STT, LLM and Qwen3-TTS need a nearby computer.

> **Not available yet.** This page is about MaiPai Local, the full local AI for Reachy Mini. It is not ready and has not been tested on a robot. What works today is [MaiPai Spark](../../../dev/spark/index.md).

## Sources and labels

Read on 2026-12-09. Nothing was run, installed or imported. `s2s/` is a shallow clone of `huggingface/speech-to-speech` at `5bb55d0` (2026-12-09, Apache-2.0, version 1.1.0 on PyPI since 2026-10-24). `hv/` is the Space `HuggingFaceM4/hugging-voice` at `01bf900` (2026-07-10). Labels: **code** (read in source), **docs** (read in README or docs), **claimed** (a maintainer or blog states it, no log or method shown), **measured** (the author names hardware and method), **unknown**. Evidence is `path:line` or a link. This file extends [the blog guidance](../pollen-local-blog-guidance.md) and does not repeat it; its sections 1 to 3 hold the model list, defaults and the Space summary. Plan IDs point at the [build and prove plan](../build-and-prove-plan.md).

| Project | Link | Verdict | One line |
|---|---|---|---|
| speech-to-speech server | [huggingface/speech-to-speech](https://github.com/huggingface/speech-to-speech) | ADAPT | Realtime protocol, soft end plus reopen grace and CancelScope are the best open design; run it on the nearby computer, not the CM4 |
| troed fork | [troed/speech-to-speech](https://github.com/troed/speech-to-speech) | WATCH | Wake word and MCP tools inside the server; GitHub frozen 2026-07-31, work moved elsewhere |
| Hugging Voice Space | [HuggingFaceM4/hugging-voice](https://huggingface.co/spaces/HuggingFaceM4/hugging-voice) | ADOPT (numbers) | Only source of production latency by stage; its STT claim is stale |
| Pollen blogs (two) | [local post](https://huggingface.co/blog/local-reachy-mini-conversation), [Pollen post](https://pollen-robotics.com/reachy-mini/blog/open-realtime-voice/) | WATCH | Recipes and flags; covered in the guidance, not re-read here |
| AI Engineer Europe 2026 talk | [page](https://www.ai.engineer/talks/0jeZfjJMfmo-reachy-mini-300-open-source-robot-you) | WATCH | Summary only; transcript did not load; some numbers contradict the Space |

## speech-to-speech server (huggingface/speech-to-speech)

### What it is

A Python 3.11 to 3.14 package. `serve` runs a FastAPI and uvicorn process that speaks an OpenAI Realtime subset over WebSocket and WebRTC, with the models in the same process or an external LLM server (`s2s/README.md:292-300`, `s2s/src/speech_to_speech/api/openai_realtime/README.md:1-16`). The README says it "runs in production as the conversation backend for thousands of Reachy Mini robots" (`s2s/README.md:21`, claimed). Size: 112,000 lines of Python including tests, 159 test files, CI on Linux x86 (Python 3.11 to 3.14, full pytest) and an install smoke test on Apple Silicon and Linux (`s2s/.github/workflows/ci.yml:43-63`, `:132-171`, code). CI pins `@openai/agents` 0.21.0 and runs the stock WebSocket and WebRTC transports against the server (`api/openai_realtime/README.md:231-257`, docs). Latest tag v1.1.0; main moves daily and carries 40 or more open PRs.

### Routes, ports and auth

Port 8765, host `127.0.0.1` by default (`arguments_classes/realtime_server_arguments.py:8-13`, code). Routes (`api/openai_realtime/websocket_router.py:786-1051`, code):

| Route | Use |
|---|---|
| `WS /v1/realtime` | Events. Accepts subprotocol `realtime` if offered. No auth |
| `GET /v1/realtime/capabilities` | Per pipeline STT, TTS and conversation languages; no slot used |
| `GET /v1/usage`, `GET /v1/pool` | Aggregate counters; slot state `idle`, `active`, `draining`, `stuck` |
| `POST /v1/realtime/calls`, `DELETE .../{call_id}` | WebRTC SDP offer and hangup; Opus 48 kHz |
| `/v1/chat/completions`, `/v1/responses` | LLM proxy, only with `--enable_llm_proxy` |

No route is authenticated. `--host 0.0.0.0` is the documented way to expose it, and the help text says so (`realtime_server_arguments.py:10-12`). Issue [#955](https://github.com/huggingface/speech-to-speech/issues/955) and PR [#956](https://github.com/huggingface/speech-to-speech/pull/956) (both open) add an optional shared key. The blog guidance cites #956 as an issue; it is the PR. A full second connection gets an `error` event of type `session_limit_reached` and WebSocket close code 1008 (`websocket_router.py:796-805`). `--num_pipelines` defaults to 1, and each pipeline has its own VAD, STT, LLM and TTS handlers and conversation (`arguments_classes/module_arguments.py:38-44`, docs).

### Events the server accepts (code)

Ten client event types are parsed (`api/openai_realtime/service.py:129-140`). The README lists six; four more exist in code.

| Event | Notes |
|---|---|
| `input_audio_buffer.append` | Base64 PCM16. Bad base64 is logged and dropped with no error (`handlers/audio.py:318-322`). Rejected on WebRTC (`invalid_event_for_transport`) |
| `input_audio_buffer.commit` | Not in the README table. Error `input_audio_buffer_commit_empty` if nothing is buffered (`handlers/audio.py:379-397`) |
| `output_audio_buffer.clear` | WebRTC only; flushes unplayed audio and removes its length from history |
| `session.update` | Deep merge into the session. Transcription session types refused (`invalid_session_type`) |
| `conversation.item.create`, `.delete`, `.retrieve`, `.truncate` | `truncate` sends no `conversation.item.truncated` reply (`websocket_router.py:640-644`) |
| `response.create`, `response.cancel` | Per-response `instructions`, `tool_choice`, `reasoning`, `audio.output.voice` |

Any other `type`, or a payload that fails validation, gets `unknown_or_invalid_event` (`websocket_router.py:557-562`). The error types found in code: `session_limit_reached`, `unknown_or_invalid_event`, `invalid_session_type`, `invalid_request_error`, `invalid_event_for_transport`, `input_audio_buffer_commit_empty`, `conversation_already_has_active_response`, `invalid_input_item`, `tool_choice_not_supported`, and the later-added `function_call_output_pending`, `invalid_conversation_item`, `conversation_item_not_found`, `tool_followup_already_answered` (docs). Server events: the thirteen in the guidance plus `output_audio_buffer.cleared`, `conversation.item.retrieved`, and these extensions: `speech_to_speech.input_audio_transcription.snapshot` and `speech_to_speech.reasoning.delta` (both opt-in through `session.extensions`), `speech_to_speech.output_audio.visemes` (with `--enable_visemes`), and the `speech_to_speech.turn_latency` key inside `response.done` metadata.

### Session config the server honors

`session.update` is validated against the OpenAI SDK types (`openai==3.48.0` pinned, `pyproject.toml`). The server then reads a narrow set (code):

| Field | Honored | Evidence |
|---|---|---|
| `audio.input.turn_detection.threshold` | Yes, must be 0 to 1 (PR #965 adds the check; today any number is accepted and echoed, issue [#964](https://github.com/huggingface/speech-to-speech/issues/964)) | `VAD/vad_handler.py:268-270` |
| `...turn_detection.silence_duration_ms` | Yes, sets the VAD minimum silence | `vad_handler.py:271-273` |
| `...interrupt_response`, `create_response` | Yes | `runtime_config.py:151-175` |
| `...min_interruption_words`, `false_interruption_timeout_ms` | Yes, extensions | `runtime_config.py:61-71` |
| `...turn_detection.type` | No. `semantic_vad` and null are not honored (issue [#908](https://github.com/huggingface/speech-to-speech/issues/908)) | `runtime_config.py` reads only the flags above |
| `audio.output.voice` | Applied to Qwen3-TTS only if it is a listed speaker; otherwise ignored with a server log warning | `TTS/qwen3_tts_handler.py:524-566` |
| `audio.input.transcription.language` | Checked against STT and TTS coverage; refused or, with `--stt_unsupported_language auto`, set to `auto` | `handlers/session.py:53-100` |
| `audio.{input,output}.format.rate` | Used to resample; `None` means 16 kHz | `handlers/audio.py:336-340`, `:588-596` |
| `reasoning.effort` | `none`, `minimal`, `low`, `medium`, `high`, `xhigh`; ignored by the local transformers and mlx-lm backend | `api/openai_realtime/README.md:645-650` |
| `tools`, `tool_choice` | Yes; a merge bug dropped them in October (closed [#669](https://github.com/huggingface/speech-to-speech/issues/669), reported by the conversation app with 17 tools) | issue text |

### Audio formats and chunking (code)

The pipeline rate is 16 kHz PCM16 mono (`service.py:121`). Input is decoded, resampled with a stateful streaming resampler, and cut into 512-sample chunks (32 ms, 1,024 bytes) for the VAD; a remainder under 512 samples is held for the next append (`handlers/audio.py:343-372`). Output leaves the pipeline at 16 kHz and is resampled to the client's requested rate per response (`audio.py:588-613`). The robot's `{"type":"audio/pcm","rate":None}` therefore gets 16 kHz both ways with no resample on either side; a client that asks for 24 kHz triggers a resample in both directions. The Qwen3-TTS handler emits 512-sample blocks (`arguments_classes/qwen3_tts_arguments.py`, `qwen3_tts_blocksize`), i.e. 32 ms deltas. The packaged client asks for 24 kHz (`api/openai_realtime/audio_client.py:213`), so the stock robot app is the unusual 16 kHz path. Message size limits: none set in the router (code; uvicorn defaults apply, unknown).

### Turn detection, soft end and reopen (code)

Defaults (`arguments_classes/vad_arguments.py`): `thresh` 0.6, `min_speech_ms` 384, `min_silence_ms` 64, `speech_pad_ms` 500, `min_speech_continuation_ms` 192, `speculative_reopen_ms` 800, `unanswered_reopen_ms` 7000, `smart_turn` on, `smart_turn_threshold` 0.5, `smart_turn_max_wait_ms` 2000, `smart_turn_incomplete_delay_ms` 600, `barge_in_ms` 0 (meaning 384). Hosted values per the Space are 32 ms and 1000 ms (claimed by the authors; `hv/app/src/content/article.mdx:157-159`).

How it plays out: Silero ends a segment after `min_silence_ms`, the turn "soft-ends", STT and the LLM start at once, and the first assistant text is held until a deadline. If Smart Turn v3.2 says complete, the hold is `speculative_reopen_ms`; if incomplete, STT waits 600 ms and the hold is up to 2000 ms (`README.md:864-880`, docs). Speech inside the window reopens the same item as a new revision and discards in-flight output (`pipeline/speculative_turns.py:1-60`: phases `LISTENING`, `SOFT_ENDED`, `ANSWERING`, `CLOSED`). The server holds `input_audio_buffer.speech_stopped` and the final transcript until the turn can no longer reopen, so a client never sees a stop followed by a restart (docs, README line 880 area).

Two traps. Issue [#824](https://github.com/huggingface/speech-to-speech/issues/824) shows the grace is anchored after Smart Turn finishes, not at the last speech, and that both settings are a floor on first audio; the maintainer agreed the names mislead. And issue [#978](https://github.com/huggingface/speech-to-speech/issues/978) (open, PR #979) shows that a threshold of 0.15 or lower never ends a segment, because silence is "probability below threshold minus 0.15" (`VAD/vad_iterator.py:101,114,122`, per the issue). Nothing then reaches STT. Our VAD tuning for a noisy room must stay above 0.2.

Smart Turn: Pipecat's `smart-turn-v3` ONNX file, CPU only, last 8 seconds of audio left-padded, features from a Hugging Face `WhisperFeatureExtractor`, one ONNX thread by default, invoked only at a soft end (`VAD/smart_turn.py:1-140`, code). It logs `inference_ms`; no number is published in the repo (unknown).

### Barge-in (code and docs)

`CancelScope` stamps every output chunk with a generation number; a cancel bumps the counter, stale chunks are dropped, and a cancel with nothing playing is a no-op (`api/openai_realtime/README.md:537-581`). On `speech_started` while a response is active or queued, and `interrupt_response` is on, the order the client sees is `response.output_audio.done`, `response.output_audio_transcript.done`, `response.done` (`status: canceled`, reason `turn_detected`), then `input_audio_buffer.speech_started`. The reason `client_canceled` marks `response.cancel`. History keeps only what was heard: on WebSocket the server assumes real-time playback from send time unless the client sends `conversation.item.truncate` with the played position; on WebRTC the server paces RTP in 20 ms frames and knows exactly what it discarded (docs, lines 259-314). A barge-in needs `min_speech_ms` (384 ms) of speech first, so audible cutoff is at least that late unless the client ducks locally (open issue [#433](https://github.com/huggingface/speech-to-speech/issues/433)).

False-interruption recovery (`--min_interruption_words N`, off by default, merged after issue [#878](https://github.com/huggingface/speech-to-speech/issues/878)) suspends the reply instead of canceling it, transcribes the interrupting turn at once, and resumes from up to 600 ms earlier at a quiet gap if the turn has fewer than N words. Limits in docs: a word like "Stop" is dismissed at N=2; the reply keeps generating while it waits; a client that sends `response.cancel` on every `speech_started` defeats it. The stock Reachy app sends only `interrupt_response=True`, so recovery is off unless we pass it.

### Tool calling (code and docs)

Tools arrive in `session.update`. With a hosted or llama.cpp backend they are passed natively; with the in-process backend they are rendered as Python signatures in `<code>` blocks and parsed with a regex (`api/openai_realtime/README.md:383-399`). Output is `response.function_call_arguments.done` with `call_id`, `name`, `arguments`. The client sends `conversation.item.create` with `function_call_output`, then `response.create` only if the result must be spoken. A running tool does not block conversation: the model sees a stand-in "still running" output and a marked line, a late result is shown as a marked user message, and a second output for one `call_id` is rejected (docs, lines 414-426). A canceled response keeps calls it already announced as `completed`. Risks: the in-process path's tool regex stalled the pipeline on unterminated strings (ReDoS, open issue [#907](https://github.com/huggingface/speech-to-speech/issues/907), PR #910, #914); a mid-conversation `system` item is hoisted into the lead prompt on llama.cpp so the previous turn is spoken again ([#870](https://github.com/huggingface/speech-to-speech/issues/870), open); an immediate `response.create` after `response.cancel` can finish `completed` with no output ([#724](https://github.com/huggingface/speech-to-speech/issues/724), open, cause unknown); open [#760](https://github.com/huggingface/speech-to-speech/issues/760) asks to allow ordinary responses while a call is pending (the docs already describe that behavior, so the issue may be stale).

### Latency instrumentation (code)

Every terminal `response.done` carries `metadata["speech_to_speech.turn_latency"]`, compact JSON of at most 512 characters: `e2e_s`, `hold_s`, `stt_s`, `llm_s`, `llm_first_tts_s`, `llm_total_s`, `llm_rounds`, `tts_ttfa_s`, `vad_decision_s`, `smart_status`, `turn_id`, `turn_revision`, `status`, `version: 2` (`docs/response-latency.md:20-30`). `e2e_s` is estimated speech end to first generated audio. The server log line is the same data. The sample line in the doc (`e2e=2.01s`) is an illustration, not a measurement.

### Models, memory and CPU per stage

| Stage | Default | Size and cost | Label | CM4 |
|---|---|---|---|---|
| VAD | Silero via `torch.hub.load("snakers4/silero-vad:master", trust_repo=True)` (`vad_handler.py:184-189`) | Tiny; sets torch to 1 thread process-wide (issue [#704](https://github.com/huggingface/speech-to-speech/issues/704), closed) | code | Plausible; needs a torch build. Unknown speed on A72 |
| Turn | Smart Turn v3.2 ONNX plus Whisper feature extractor | One ONNX thread; only at soft end | code | Plausible; unmeasured |
| STT | Parakeet TDT 0.6B v3 via nano-parakeet (CUDA, CPU) or MLX | 600M parameters (`parakeet_tdt_arguments.py:9-16`). Reporter measured 0.28 s for 3 s of speech on CPU with 6 threads before the Silero 1-thread effect (#704; CPU model not named) | measured by reporter | No: 600M parameters will not hold 3 s of speech inside a turn on 4 A72 cores with the TTS and LLM present; unproven |
| STT in production | `NVIDIA-Nemotron-3.5-Transcribe-30B-A4B-NVFP4` on vLLM; 20.6 GiB weights; P50 271 ms at 0.25 s, 531 ms at 10 s on a DGX Spark GB10 | PR [#970](https://github.com/huggingface/speech-to-speech/pull/970) | measured by the maintainers | No |
| LLM local | Qwen3.5-4B (transformers, mlx-lm), plan for 24 GB unified or 16 GB VRAM (`README.md:84-90`); or Gemma 4 E4B Q4_0, 4.6 GB file, in llama.cpp (`README.md:447-471`) | "about 8 GB" of the budget is the speech models (`README.md:447`) | claimed | No (4.6 GB file exceeds a 4 GB CM4; speed unknown) |
| TTS | Qwen3-TTS 1.7B CustomVoice, GGML BF16 (`qwen3_tts_arguments.py`), CUDA or Metal; a `+cpu` wheel exists | TTFA 130 ms P50, 4.8x real time on the hosted GPU; talk says 0.8x released to 5.8x optimized, no hardware | claimed by authors from production logs | No for the default; speed on CPU unknown |
| TTS CPU options | Kitten mini 0.8 (80M ONNX, English), Phonon 31M (Apache-2.0, English, GGUF q8), Pocket TTS, Kokoro 82M | Phonon: 4 threads beat 12 on an Apple M3 Pro in local testing (`TTS/README.md:349`) | docs, no Pi number | Candidates; English only; no RTF measured by anyone |

Memory per connection beyond the table: unknown. The deep dive says four users fit one GPU instance because generation runs 4.8x real time (`article.mdx:240`, claimed). Idle CPU: the output send loop polls queues every 10 ms per pipeline, about 100 wakeups per second (open issue [#692](https://github.com/huggingface/speech-to-speech/issues/692), PR #952 stops idle handler threads polling every 100 ms); not measured.

### Outbound calls and telemetry (code)

No analytics, Sentry or phone-home code found (`grep` for telemetry, analytics, sentry, posthog over `src/` and `demo/*.py`: no hits). Startup network use: Hugging Face Hub downloads for every model and Smart Turn (`HF_HUB_OFFLINE=1` after a first run, `README.md:594-620`), `torch.hub.load` of Silero from GitHub `master` with `trust_repo=True` (unpinned code fetch; `vad_handler.py:184-189`), and `nltk.download` of `punkt_tab` and the POS tagger if missing (`s2s_pipeline.py:68-75`). A client-supplied `image_url` that is an `http` URL is fetched by the server with `requests.get` and a 10 s timeout, in the in-process LLM path only (`LLM/utils.py:260-272`, `LLM/language_model.py:1294`); on an exposed server that is a request-forgery path. The demo (not the server) uses Hugging Face OAuth and a per-user duration limiter (`demo/auth.py`) and a Serper or You.com search tool. For MaiPai: pin every model and the Silero code, bake caches into the image, and block egress.

### Voices and languages (code)

Qwen3-TTS CustomVoice default speaker `Aiden`; a name must match a speaker the model reports, case-insensitively (`qwen3_tts_handler.py:541-556`). There is no route that lists voices (routes above). An unknown voice is ignored with a warning, but `session.updated` still echoes what the client asked for, so the echo proves nothing. `GET /v1/realtime/capabilities` lists languages only. Parakeet v3 has multilingual coverage but no selectable session language: its decoder accepts no hint (docs, lines 156-163). Default TTS language is `auto`; `--detect_llm_output_language` switches TTS language from the user's transcript to the assistant's text.

### Model loading and swap

All handlers load at `serve` start and warm up (`TTS/qwen3_tts_handler.py` `warmup`); a first run downloads weights. Mid-session model switching is not implemented (open issue [#547](https://github.com/huggingface/speech-to-speech/issues/547), PR #548). On macOS the MLX lock serializes models; issue [#920](https://github.com/huggingface/speech-to-speech/issues/920) (closed 2026-11-30 area) fixed LLM starvation. Turn-1 cold load of language detectors was removed ([#921](https://github.com/huggingface/speech-to-speech/issues/921)). Python 3.10 dropped 2026-10-01.

### Issues and PRs that matter to a robot

Open: #978 and #964 (VAD thresholds), #968 (PR: a non-JSON WebSocket frame ends the session with no error; today `ws.receive_json()` raises into the generic handler, `websocket_router.py:834-848`), #969 (PR: `"audio": null` in `session.update` ends the session), #955 (auth), #908 (turn_detection type), #878/#565 (cough and backchannel cancels reply; recovery merged, off by default), #824 (grace naming), #747 (microphone input overflow, 13 comments; fix `--local_audio_chunk_size 0`, ALSA 44.1 kHz to 16 kHz conversion), #559 (no signal while a slow backend generates; users speak again and cancel it), #433 (duck before confirming barge-in), #296 (AMD GPU, 12 comments), #870, #724, #907. Closed and useful: #704 (Silero single thread slows CPU STT 2 to 3 times), #703 (Silero state never reset in long sessions: short utterances missed after noise; "a robot that listens for hours"), #669 (tools dropped), #688 (`create_response=false` ignored), #647 (tool follow-up speaks over the user), #775 (canceled HTTP LLM stream blocks next turn), #764 (44.1 kHz TTS resampling took over 1 s per 100 ms of audio), #646 (Qwen3-TTS on mlx 0.32.0 gives silent tails; fixed in mlx 0.32.1), #695 and #686 (call id length and prefix). Merged this week: #972 (fail an STT result that is a runaway repetition), #973 (session falls back to auto language), #953 (aiortc 1.17.1 so WebRTC connects with cryptography 51).

### Tests and code quality

4,295 tests passed in one contributor's run on darwin/arm64 (PR #968 body, measured by contributor); CI runs the whole suite on Linux x86 without a GPU by faking handlers. Real-model coverage is the Big Bench Audio eval (40 or 1,000 questions through VAD, STT, LLM, TTS) and the tool-use conversation eval, both manual (`README.md:929-945`). No ARM Linux CPU CI: `Dockerfile.arm64` starts from `nvidia/cuda:12.8.1` (code), so it is a DGX Spark or Jetson image, not a Pi image. Code is typed (mypy in CI), ruff-formatted, and has a rule for agents (`AGENTS.md`: no merging PRs unprompted). Weak spots: many large files (`handlers/response.py` 1,968 lines, `chat.py` 2,104), flags that change names (`--mode` deprecated), and README claims that drift from code (see Lessons catalog).

### What to take and avoid

- ADOPT the protocol subset as our Route A contract, with a recorded event log as the contract test.
- ADAPT soft end plus reopen grace, CancelScope generation stamping and the `turn_latency` metadata into the body's turn logic and measurement. Do not copy code; reuse the ideas and numbers (Apache-2.0 allows code reuse, but the repo is Python on torch, and our body is lean).
- ADAPT the "heard prefix" history rule: send `conversation.item.truncate` with samples actually played.
- REJECT exposing the server on the LAN unauthenticated, `--enable_llm_proxy`, and unpinned `torch.hub` loads.
- WATCH PR #956 (auth), #979 (VAD fix), #433 (duck first), the tool-follow-up race issues, and Qwen3-TTS licensing (not checked).

## troed fork (troed/speech-to-speech)

A fork of the server for a Star Trek style voice assistant, described as "low latency tool capable" (repo description). Apache-2.0. It is 43 commits ahead and 1,471 behind upstream by the compare API; the last push was 2026-07-31 and the README says all later work lives at an external git host (so nothing newer is visible). Not in the prior-art index. What its commit log shows (read-in-commit-titles, code not read):

- A server-side `WakeWordHandler` wired into the pipeline, with CLI arguments, a design spec, unit tests, chimes for wake and search, and suppression of wake audio before the VAD (2026-07-28).
- An `EchoFilter` plus "disable VAD listening during TTS playback to prevent echo loop" and later barge-in fixes (07-29 to 07-31).
- Server-side tools through an `MCPClientManager` reading `mcp.json`, dynamic tool discovery, and a spoken "Searching" cue during a server-side tool (07-28 to 07-30).
- Offline startup, multi-client support with model singletons, and a native LLM audio path that skips STT (07-31).

Lessons: a person who wants wake word and tools in the server hit the same echo loop (the assistant hearing itself) that the upstream issue #747 shows, and solved it with a text filter plus muting the VAD. The stock Reachy design keeps the wake gate and echo cancellation on the robot; this fork shows the server-side alternative and why it was messy (several rounds of echo and reconnect fixes in four days). Verdict: WATCH, do not depend on it; no source of numbers. Concern: the git history there is frozen, so any reuse would be of ideas only.

## Hugging Voice Space (HuggingFaceM4/hugging-voice)

An Astro article template, not an app; the live demo is an iframe to `smolagents/hf-realtime-voice` (guidance section 3). Authors state numbers "measured from our production logs" (`hv/app/src/content/article.mdx:153`). Production path, claimed-measured by Hugging Face: last speech to first audio 1.13 s P50, 1.19 s P95, P99 1.65 s, max 2.95 s; the tail comes from tool calls and long contexts (`:242-244`). Median is grace window 1.00 s plus TTS first audio 0.13 s. STT is "30 ms P50, 45 ms P95" for Parakeet, even with 15 s utterances; stream open to Cerebras is 0.20 s P50 and 0.33 s P95 (`:155-159`). Qwen3-TTS first audio 130 ms P50, 150 ms P95, 4.8x real time, four users per GPU instance (`:240`). Cost: 15,000 hours a month at $0.25 per hour, down from $3 per hour on gpt-realtime (`:514`). Progressive transcription is yielded every 0.5 s (`:155`), matching the code default `realtime_processing_pause` 0.5 (`vad_arguments.py:83-85`).

Staleness found: the Space is dated 2026-07-10. PR #970 (2026-12-07) says the deployed STT is the 30B Nemotron model, not Parakeet, and measures it at 271 ms P50 for 0.25 s of audio on a DGX Spark and 1.5 to 2.1 times faster on the production RTX PRO 6000. So "30 ms" describes the earlier Parakeet setup. The production LLM is Gemma 4 31B on Cerebras (hosted, `:256`, `:302`), so the 1.13 s figure includes a hosted LLM at about 0.2 s and says nothing about a local 4B model; with the 1.0 s grace and a local LLM slower than the grace, first audio is LLM time plus TTS start, not 1.13 s. The Space also has a design-level point we take: the grace window hides model latency whenever the LLM answers within it, so a slower local LLM costs only the excess.

## AI Engineer Europe 2026 talk

The page loaded; its transcript did not (the page says so), and the YouTube transcript was not reached. Facts from the summary (docs, no transcript): three layers (robot app, the server, hosted inference); STT "every 150 milliseconds"; LLM "Qwen 3.5 27B"; Qwen3-TTS 0.8x to 5.8x real time released versus optimized with CUDA graphs and a static KV cache; 7,500 robots shipped, conversation the most used app; hardware not given for any TTS figure. Two items conflict with the Space: 150 ms versus 0.5 s progressive interval, and a 27B Qwen LLM versus a 31B Gemma. Treat the talk as unreliable for numbers.

## Cross-cutting lessons

1. The measured 1.13 s is a timer, not a model speed. Median latency is the reopen grace plus TTS first audio; a local LLM only matters when it takes longer than the grace. Our target should be set by grace plus the slower of LLM first sentence and TTS first audio on our brain machine.
2. Hosted-model numbers do not transfer. STT (30B Nemotron), LLM (31B on Cerebras) and TTS (1.7B on GPU) in the numbers are all far beyond a home machine; the only local-hardware number for the full cascade anywhere is the README's 16 GB VRAM or 24 GB unified memory budget (claimed).
3. The protocol is narrow on purpose. Ten client events, four turn-detection fields read, one voice rule. A body that sends only the stock app's session shape will work; anything else (`semantic_vad`, null turn detection, `prefix_padding_ms`) silently does nothing.
4. Silent failure is the common mode: an unknown voice is ignored, a bad frame ends the session, a low VAD threshold never ends a turn, `turn_detection.type` is dropped, and an empty transcript after a cough leaves the robot quiet. Our client must assert what it asked for against something the server cannot fake.
5. Long sessions need hygiene. Silero state is never reset mid-session (#703), a robot listens for hours; this is a known weakness on the exact use case we target.
6. Echo is solved at the edge. The stock app does echo cancellation on the robot; the server's own client needs `--echo-cancellation` (WebRTC AEC3) or `--block-mic-during-playback`; the troed fork shows the failure when the server tries.
7. Speculation is the right trade for a home robot: start STT and LLM on a one-frame soft end, hold audio, discard on resume.
8. Auth and network posture are our job. The server has none, fetches code from GitHub at start, and can fetch client-named URLs.

## Lessons catalog

Hardware column: CM4 is the body; ML is MaiPai Local. Y means it applies. "Nearby" means a machine on the home network.

| id | kind | what happened | numbers | symptom | root cause | workaround or fix, where | CM4 / ML | plan entry |
|---|---|---|---|---|---|---|---|---|
| L-03-01 | PERF | Hosted median first audio is grace plus TTS first audio | 1.13 s P50, 1.19 s P95, grace 1.00 s plus TTS 0.13 s; P99 1.65 s, max 2.95 s (hosted GPU, Cerebras LLM; production logs, authors) | A pause of about 1 s before the reply | Timer-paced output gate (confirmed, `article.mdx:238-244`) | Tune `speculative_reopen_ms`; measure with `turn_latency` metadata | N / Y | P05, PC1 |
| L-03-02 | PERF | Production STT and LLM are much larger than the blog says | STT Nemotron 30B NVFP4, 20.6 GiB; 271 ms P50 at 0.25 s on DGX Spark (measured, PR #970); LLM Gemma 4 31B on Cerebras | Local numbers will be slower than 1.13 s | Hosted stack differs from the recipe | Set our own baseline with M-R1 on the brain machine | N / Y | P05, P07 |
| L-03-03 | LESSON | Space STT claim is stale | "30 ms P50" Parakeet (dated 2026-07-10) vs Nemotron deployed (2026-12-07) | Wrong target if copied | Article not updated | Cite PR #970, not the article | N / Y | P05 |
| L-03-04 | LESSON | Talk numbers conflict with the Space | Talk: STT every 150 ms, LLM Qwen 3.5 27B; Space: 0.5 s, Gemma 4 31B | Confusion over what is deployed | Different dates or sloppy summary (suspected) | Ignore talk figures; use code defaults | N / Y | P05 |
| L-03-05 | PERF | README memory plan for the local stack | 16 GB VRAM or 24 GB unified; about 8 GB for speech models; Gemma E4B Q4_0 file 4.6 GB (claimed, `README.md:447-471`) | CM4 cannot host it | Model sizes | Run on the brain machine | N / Y | Route A |
| L-03-06 | RISK | Server has no auth; `--host 0.0.0.0` exposes sessions, usage, pool and the LLM proxy | None | Any LAN device can talk to or drive the robot's brain | No auth by design; issue #955, PR #956 open | Firewall to the robot's address; pin a commit that has the key; do not enable `--enable_llm_proxy` | Y / Y | P18, P20 |
| L-03-07 | RISK | Server fetches Silero from GitHub `master` with `trust_repo=True` at start, plus NLTK data | None | A first start offline fails, or runs unpinned code | `vad_handler.py:184-189`, `s2s_pipeline.py:68-75` | Pre-bake caches, set `HF_HUB_OFFLINE=1`, vendor and pin Silero, block egress | N / Y | P17, N06 |
| L-03-08 | RISK | Server fetches any `http` image URL a client sends (in-process LLM path) | 10 s timeout | A forged request reaches internal hosts | `LLM/utils.py:260-272` | Use a llama.cpp backend, or refuse URL images; auth | N / Y | P14 |
| L-03-09 | BUG | A non-JSON or binary WebSocket frame ends the whole session with no error | Session lost on first frame | Robot goes quiet, no event | `ws.receive_json()` raises into the generic handler (`websocket_router.py:834-848`); PR #968 open | Send only JSON text; reconnect and replay `session.update` on close | Y / Y | P20 |
| L-03-10 | BUG | `session.update` with `"audio": null` ends the session | None | Same as above | Merge skips the validator; PR #969 open | Use `exclude_none` when dumping config | Y / Y | P08 |
| L-03-11 | BUG | VAD threshold 0.15 or lower never ends a segment | None | Robot hears you but never answers | Silence bound is threshold minus 0.15 (issue #978, PR #979 open) | Keep the threshold at 0.3 or above; server clamp when merged | N / Y | P05 |
| L-03-12 | BUG | Out-of-range threshold accepted and echoed | None | Silent misconfiguration | No validation (issue #964, PR #965 open) | Validate on our side | N / Y | P05 |
| L-03-13 | BUG | `turn_detection.type` and null are not honored | None | Manual-commit clients still get auto turns | Field never read (issue #908, open) | Do not rely on manual turns; use `interrupt_response` and `create_response` | N / Y | PC1 |
| L-03-14 | BUG | Unknown voice is ignored; `session.updated` still echoes it | None | Wrong voice while the config says otherwise | Warning only (`qwen3_tts_handler.py:541-556`) | Prove voice by listing speakers on the TTS side; no server route lists them | N / Y | P06 |
| L-03-15 | FIX | Plan proof for voice changes | None | The proof "session.updated echoes the voice" would pass on a lie | See L-03-14 | Replace with an audio hash check or a server log read | N / Y | P06 |
| L-03-16 | LESSON | Chinese, Japanese, Korean and Slavic languages fail on Parakeet; an unsupported `language` is refused | Cohere test: wrong-language runaway 12 of 239 Russian clips (PR #970) | Robot quiet after a language pick | Coverage mismatch | `GET /v1/realtime/capabilities`; `--stt_unsupported_language auto` (PR #973 merged) | N / Y | P21 |
| L-03-17 | PERF | Nemotron says words on non-speech | 53 of 120 ESC-50 clips and 11 of 28 silence or noise clips gave words (Nemotron auto; measured, PR #970) | Robot answers the TV or a dishwasher | STT hallucination on non-speech | Server runaway check (PR #972 merged); our own VAD floor and a no-speech gate | N / Y | P05, P25 |
| L-03-18 | BUG | Silero never reset in a long session | Unquantified | Short utterances missed or cut after loud noise; robot "listens for hours" | Recurrent state reset only at session end (issue #703, closed) | Reset the VAD state after each utterance or at idle; confirm the fix landed in the pinned commit | Y / Y | P04, P05 |
| L-03-19 | PERF | Loading Silero sets torch to 1 thread process-wide | CPU STT 2 to 3 times slower; 0.28 s for 3 s of speech with 6 threads before the effect (reporter, CPU unnamed) | Slow CPU STT | `silero_vad/model.py` calls `torch.set_num_threads(1)` (issue #704, closed) | `--torch_num_threads` option (`module_arguments.py`) | Y / Y | P05 |
| L-03-20 | PERF | Idle CPU from 10 ms queue polling | About 100 wakeups per second per pipeline (code inspection, not profiled) | Battery and heat on a small host | `_send_loop_for` polls (issue #692, open; PR #952) | Run the server on mains-powered hardware; watch the fix | Y / Y | P24 |
| L-03-21 | WORKAROUND | Microphone "input overflow" on Linux | 6 overflows per 75 s fell to 0 | Dropped audio, chopped transcripts | ALSA converting 44.1 kHz to 16 kHz with the default buffer (issue #747) | `--local_audio_chunk_size 0`; native 16 kHz capture | Y / Y | P03 |
| L-03-22 | WORKAROUND | Assistant hears itself and cuts its own reply | None | Self-interruption | No echo cancellation at the speaker | `--echo-cancellation` (WebRTC AEC3, rates must match) or `--block-mic-during-playback` (loses barge-in) (`docs/echo-cancellation.md`); the stock robot cancels on board | Y / Y | P25, PC1 |
| L-03-23 | BUG | Cough or backchannel cancels the reply and nothing follows | None | Robot goes quiet mid-answer | Cancel at `speech_started`, no response for an empty turn (issues #878, #565) | `--min_interruption_words 1` or session field; our client must not send `response.cancel` on every `speech_started` | Y / Y | PC1 |
| L-03-24 | PERF | Barge-in cut-off lags speech onset | At least 384 ms (default `min_speech_ms`; code) | Robot talks over you for a beat | Needs confirmed speech first (issue #433, open) | Duck playback locally on onset (the demo ducks to 25%); `barge_in_ms` | Y / Y | PC1 |
| L-03-25 | LESSON | History must hold only what was heard | Estimate 12 characters per second until measured (docs) | Robot refers to words you never heard | Server cannot see client playback | Send `conversation.item.truncate` with samples played | Y / Y | P07 |
| L-03-26 | BUG | Tool follow-up speaks over the user | None | Robot interrupts | Client sent `response.create` the moment the tool returned (issue #647, closed) | Hold the follow-up until the turn settles; server reports `s2s_tool_input_call_ids` | Y / Y | P07, PC5 |
| L-03-27 | BUG | Immediate `response.create` after `response.cancel` can complete empty | None | Silent turn after a tool exchange | Cause not found (issue #724, open) | Wait for `response.done` before the next create; retry once on an empty completion | Y / Y | P20 |
| L-03-28 | BUG | Mid-conversation `system` item hoisted into the lead prompt on llama.cpp | None | Last assistant turn repeated | History rewrite (issue #870, open) | Announce background events as marked `user` messages, as the docs advise | Y / Y | PC4, PC6 |
| L-03-29 | BUG | Tool-call regex stalls the pipeline on unterminated strings | Whole pipeline stalls | Hang | ReDoS (issue #907, PRs #910, #914 open) | Use a backend with native tool calls (llama.cpp, vLLM) | N / Y | P07 |
| L-03-30 | BUG | Tools dropped on `session.update` | All 17 stock tools lost | LLM never calls a tool | Pydantic `validate_assignment` merge bug (issue #669, closed) | Pin a commit after the fix; assert tool count in `session.updated` | Y / Y | P07 |
| L-03-31 | BUG | `create_response=false` was ignored | None | Duplicate spoken replies | Issue #688, closed | Pin a fixed commit | N / Y | P07 |
| L-03-32 | BUG | canceled HTTP LLM stream blocks the next turn while keep-alives continue | 0.6 s read timeout, comments every 100 ms (synthetic) | Reply delayed or missing after barge-in | Worker held by old stream (issue #775, closed) | Pin a fixed commit | N / Y | PC1 |
| L-03-33 | PERF | 44.1 kHz TTS resampling took over 1 s per 100 ms of audio | 8,821 taps, 160x expansion (reporter script) | Stutter | Zero-stuffing FIR (issue #764, closed) | Use 16 kHz TTS output or the fixed commit | Y / Y | P06 |
| L-03-34 | WORKAROUND | Slow local TTS or LLM gives no sign anything is happening | About 3.7 s of silence in one report | User speaks again and cancels the reply | No progress cue (issue #559, open) | Play a short sound or motion cue on `speech_stopped`; vocal "mm" idea from the maintainer | Y / Y | PC2, P10, P26 |
| L-03-35 | PERF | Mac MLX lock starvation and macOS Qwen3-TTS silent tails | Fixed in mlx 0.32.1 (issue #646) | Silent tails, long vowels | Frozen sampling in mlx 0.32.0 | Pin mlx 0.32.1 or later | N / Y | P06 |
| L-03-36 | LESSON | Config names mislead: both graces also floor time to first audio | Grace counted from the Smart Turn decision | Surprise delays | Naming (issue #824) | Read `hold_s` in metadata, not the flag names | N / Y | P05 |
| L-03-37 | FIX | Latency metadata moved to version 2 | `e2e_s` now from estimated speech end | Old charts disagree | Boundary change (`docs/response-latency.md:48-52`) | Record `version`; parse both | N / Y | S05 |
| L-03-38 | RISK | Fast-moving repo: `--mode` deprecated, flags renamed, 40 open PRs | Version 1.1.0, main changes daily | Breaks on update | Active project | Pin a commit, keep a recorded event log as a contract test | N / Y | P19 |
| L-03-39 | RISK | CM4 has no proven path for any default stage | No stage measured on a Raspberry Pi anywhere in the repo or issues | Unknown | `Dockerfile.arm64` is CUDA (`nvidia/cuda:12.8.1`); CI has no Pi | Measure Silero, Smart Turn, Phonon 31M and Kitten on the CM4 before promising | Y / Y | M-R6 |
| L-03-40 | WORKAROUND | Wake word and tools inside the server cost the troed fork repeated echo and reconnect fixes | 43 commits in four days (2026-07-28 to 07-31) | Server hears its own speech; lost audio after reconnect | Server-side wake gate sits after the echo | Keep the wake gate and echo cancel on the body | Y / Y | P04 |
| L-03-41 | LESSON | No bench numbers for CPU TTS on small boards | Only Apple M3 Pro (Phonon thread test, docs) | Guesswork | None published | Our own bench, same 5 sentences, report real-time factor | Y / Y | P06 |
| L-03-42 | RISK | Qwen3-TTS voice and model license terms not checked | Unknown | Legal risk for packaged voices | Not read | Read before packaging | N / Y | P06 |
| L-03-43 | LESSON | Dead end: lowering `min_speech_ms` for faster barge-in | Short noise opens turns and cancels model work (issue #433) | False interruptions | Wrong lever | Duck first, confirm second | Y / Y | PC1 |
| L-03-44 | LESSON | Dead end: shrinking the grace to cut latency | Authors: it "makes the system interrupt the user" (`article.mdx:242`) | Robot cuts in mid-sentence | Grace is the endpoint | Tune against 20 real pauses, not a benchmark | Y / Y | P05 |
| L-03-45 | LESSON | Dead end: cleaning up echo by muting the VAD during playback | Loses barge-in; fork needed more fixes | Cannot interrupt | Wrong layer | Real AEC on the robot | Y / Y | P25 |

## What can run on a Compute Module 4

Evidence is thin: no stage was measured on a Pi anywhere, so every "plausible" below is unproven.

| Stage | On the CM4 | Evidence |
|---|---|---|
| Capture, resample to 16 kHz, 32 ms framing, local duck and cancel, WebSocket client, wake gate | Yes, already the body's job | The stock app does this on the robot (guidance section 2); `handlers/audio.py:343-372` is the server's side of the same shape |
| Silero VAD | Plausible; confirm the torch-free ONNX build and its speed | Model is tiny (docs); the server's torch load and 1-thread effect (#704) say nothing about A72 speed |
| Smart Turn v3.2 | Plausible if the Whisper feature extractor is replaced by a small numpy version; otherwise it pulls in transformers | `smart_turn.py:64-100` code; ONNX file CPU only, runs once per soft end |
| Parakeet 0.6B or Nemotron 30B STT | No; use the nearby computer | 600M parameters (default), 20.6 GiB (hosted); #704 CPU figure came from a stronger machine |
| LLM 4B class | No | 4.6 GB Q4_0 file vs 1 to 8 GB CM4 RAM; no Pi tokens per second published |
| Qwen3-TTS 1.7B | No | GGML with CUDA or Metal; CPU wheel exists but speed unknown |
| Phonon 31M or Kitten 80M English TTS | Candidates for an offline fallback voice | CPU-only by design (`TTS/README.md:104-124`, `:338-349`); no Pi number |

## Changes to our plan

- **Route A (new, from guidance item 1).** Pin a commit after PR #968, #969, #979 and #956 land, or carry our own checks for each. Proof: a fault test sends a binary frame, `"audio": null`, a 0.1 threshold and a missing key; the robot reconnects and replays `session.update`, and a log shows 0 sessions lost after 3 injected faults.
- **P05 End of turn.** Record `hold_s`, `stt_s`, `llm_first_tts_s`, `tts_ttfa_s` per turn from the `turn_latency` metadata; start with grace 1000 ms and `min_silence_ms` 32. Proof: `bash scripts/verify.sh route-a` prints P50 and P95 of `e2e_s` over 20 turns, and no turn is cut at a 0.5 s mid-sentence pause.
- **P05 and P25.** Add a non-speech gate: Nemotron gave words on 53 of 120 non-speech clips. Proof: play 20 TV and kitchen clips at room volume; at most 1 reply.
- **P04 and P05.** Reset or recreate VAD state during idle (issue #703). Proof: 2 hour soak with a loud noise burst every 5 minutes, then a 1 s "yes"; detected 19 of 20.
- **P06.** Change the voice proof: confirm the voice from server logs or an audio hash, not `session.updated`. Proof: a request for an unlisted speaker fails the check.
- **PC1.** Add a local duck to 25% on VAD onset and a `conversation.item.truncate` with played samples; test `--min_interruption_words 1` with a cough clip. Proof: `bash scripts/verify.sh conduct-turns` shows speaker below 25% within 100 ms of onset, full cancel within 400 ms of `speech_started`, a cough clip resumes the reply.
- **P07.** Hold tool follow-up until the turn settles; assert 17 tools in `session.updated`; wait for `response.done` before the next `response.create`. Proof: 12 scripted tool turns, none speak over a prerecorded user line.
- **P18 and P20.** Treat the server as unauthenticated: LAN firewall to the robot's address, no `--enable_llm_proxy`, no image URLs. Proof: from a second LAN host `curl http://BRAIN:8765/v1/pool` fails.
- **P17 and N06.** Bake all caches; run with `HF_HUB_OFFLINE=1`; vendor Silero. Proof: a 30 minute capture with the server offline from first start shows no packets beyond the robot and router.
- **M-R6 (CM4 tier).** Measure Silero, Smart Turn, Phonon 31M and Kitten 80M on the CM4: peak RSS, real-time factor and first-audio time. Pass: peak RSS under 1 GB each and real-time factor at least 1.5 for TTS. Until then, no CM4 claim.
- **P21.** Offer only languages in `GET /v1/realtime/capabilities`; on `--stt_unsupported_language auto` show a notice. Proof: a forced `zh` request against Parakeet gives a spoken error line.
