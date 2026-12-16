---
title: "Conversation"
type: reference
audience: developer
---
# Conversation

How the stock conversation app (`reachy_mini_conversation_app` 1.3.1) turns your voice into a reply. Paths are relative to that package. `hf` means `huggingface_realtime.py`.

## The big picture

The robot is a thin client.

- It streams microphone audio to a hosted speech-to-speech service and plays back the audio it gets.
- It runs **no** speech-to-text, **no** language model and **no** text-to-speech itself.
- The only models on the robot are a small voice detector (Silero), a face detector (YuNet, in the daemon) and a gesture classifier (a small MiniLM). The conversation itself is entirely in the cloud.
- The protocol is the OpenAI Realtime API over a websocket, through the stock `openai` Python library (`hf:15, 1249`).

This is the part of the robot that is **not local AI**.

## The service

| Fact | Value |
|---|---|
| Backends | Only one: `huggingface` (`config.py:90`). Older settings are ignored with a warning |
| Language model | Not named by the robot. The service picks it. We do not know which |
| Speech models | Comments name Qwen3-ASR (hearing) and Qwen3-TTS (voices). The transcription model label `gpt-4o-transcribe` in the session is only a compatibility label (`hf:533`) |
| Server stages | The reply metadata lists `vad_decision`, `stt`, `llm`, `tts_ttfa`, `e2e`, `hold` and `smart_status` (`hf:154-162`). So the service runs voice detection, transcription, the model and speech synthesis internally and presents one realtime stream |
| Connection modes | `deployed` (default) and `local` (`config.py:97-98, 106`) |

**Deployed mode.** The robot first calls a session allocator at a fixed Hugging Face Space URL (`config.py:99`, the environment override is deliberately ignored). It sends `POST` with a bearer token (if one is saved) and the robot's hardware ID, waits up to 10 seconds, and gets back a `connect_url` ending in `/realtime` (`hf:1683-1715`). Then it opens the websocket there.

**Local mode.** The robot connects straight to `ws://<host>:<port>/v1/realtime`, default port 8765 (`config.py:113, 284-286`). It needs `HF_REALTIME_CONNECTION_MODE=local` and `HF_REALTIME_WS_URL`. This is the hook for local AI. See [Rebuild guide](rebuild-guide.md#where-the-local-brain-plugs-in).

WebRTC is not used between the robot and the service. WebRTC appears only for a phone controlling the robot.

## Audio path

**Microphone to service** (`console.py:1136-1154`, `hf:1556-1598`):

1. The daemon's pipeline records 16 kHz, 2-channel float audio from the sound card (the card has already canceled echo and noise).
2. A thread named `microphone-reader` reads it in blocks of up to about 20 ms. The first second after start is thrown away while the card settles.
3. The app keeps channel 0, converts float to 16-bit integers, base64 encodes it and sends `input_audio_buffer.append`.
4. If the microphone is muted from the settings page, nothing is sent.
5. Every send has a 5 second timeout. On timeout the socket is torn down so the reconnect path runs (`hf:84, 1590-1596`).

**Service to speaker** (`console.py:1181-1249`, `hf:1427-1457`):

1. Each `response.output_audio.delta` carries a piece of 16-bit audio. The app pushes it onto a queue tagged with the current "epoch" number.
2. A play loop pulls pieces and discards any with an old epoch (this is how barge-in works).
3. In the default paced mode the loop cuts each piece into 20 ms chunks and pushes each chunk 0.1 s ahead of its slot, so the speaker queue stays short and can be flushed fast. Without local voice detection it pushes the whole piece at once.
4. The daemon plays the chunks and, at the same moment, feeds them to the head-sway code (see [Movement](movement-and-vision.md#speech-sway)).

Wire format both ways: 16 kHz, mono, 16-bit. The session declares the type `audio/pcm` with no rate, a Hugging Face extension meaning "native 16 kHz" (`hf:116-125, 529-539`).

## Why replies feel fast

All verified in the code:

- One websocket stays open. There is no per-turn connection and no upload of a finished recording.
- No transcribing or speech synthesis on the robot, so no model load time on a weak CPU.
- Each audio piece plays as soon as it arrives, with no minimum buffer (`hf:1427-1457`).
- The session is configured once. The greeting is requested the moment the session is ready.
- The service reports its own stage times back with every reply (`speech_to_speech.turn_latency`), and the app logs its own: `Turn latency: first audio delta N ms after user transcript`.
- Start-up overlap: the heavy library imports (about 1.6 s on this CPU) load on a side thread while the robot connects. The audio-chip tuning runs alongside the 1-second warm-up. The voice detector loads in a thread. The gesture model loads only after the first reply has played, so it cannot starve audio.
- Several tool results are returned in one batch with one request for a spoken reply.

**Measured on our robot:** 13 logged turns showed first audio 8 to 945 ms after the final transcript (median 57 ms). The clock starts at the final transcript, and the reply is usually created about 1 ms later, so the service is already writing the answer before the transcript is final. The time from the end of your sentence to the transcript is not in these numbers.

There is no cached or pre-written reply anywhere in the code.

## Turn-taking

**The service decides when you are done.** The session sets only `turn_detection = server_vad` with `interrupt_response = true` (`hf:536`). The robot sends no threshold, no silence length, no padding and no "eagerness". The service's own defaults apply, and they are not in the robot's code. We do not know them.

How the robot follows a turn:

- `input_audio_buffer.speech_started`: you started. The latency clock resets, playback is interrupted, the robot enters its listening pose (`hf:1294-1301`).
- `input_audio_buffer.speech_stopped`: you stopped (`hf:1303-1306`).
- `conversation.item.input_audio_transcription.delta`: partial text, shown on the settings page after a 0.5 s debounce.
- `conversation.item.input_audio_transcription.completed`: final text. The service starts the reply on its own.
- Only one response is active at a time. A worker queue serializes requests and retries up to 5 times, 0.5 s apart, if the service says a response is still active (`hf:1003-1083`).

**"Patience."** There is no waiting logic in the robot. The `hold` and `smart_status` fields hint that the service may wait through a pause to see if you are still talking. We cannot confirm this from the robot's code. The only local patience is a 400 ms hold in the voice detector that keeps the head in its listening pose through short pauses.

### The local voice detector

A Silero VAD model (ONNX, one CPU thread, about 2 ms per 32 ms chunk) runs on the robot (`audio/local_vad.py`):

- 512-sample (32 ms) chunks, speech if probability is at least 0.5.
- Needs 160 ms of speech to start, holds for 400 ms of silence before stopping.
- It does **not** end turns. It only drives the head's listening pose and ducks the speaker (below).

It is downloaded on first run from a pinned GitHub commit and checked against a SHA-256.

## Barge-in

When you speak over the robot (`hf:417-452`, `console.py:1084-1107`):

1. The service sends `speech_started`.
2. `_interrupt_playback()` runs. It cancels any gesture, sets the speaker gain to 0, tells the movement code it is no longer speaking, and records the current response IDs in a "discarded" list. Later audio and transcript pieces for those IDs are skipped.
3. The app does **not** send `response.cancel`. The service cancels on its own because `interrupt_response = true`.
4. The play queue is flushed. The log says `User intervention: flushing player queue`. The epoch number goes up so every queued chunk becomes stale. The daemon's speaker queue is cleared in a worker thread.
5. Gain returns to 1.0 and the next `response.created` clears the interrupted flag.

The app never sends `conversation.item.truncate`, so the service is not told how much audio you actually heard.

**Soft barge-in (ducking).** While the robot speaks, the local voice detector runs in a stricter mode (enter at 0.6, stay at 0.45). When it thinks you are talking, the speaker gain drops to 0.25. It never cancels by itself. The comment explains why: stopping waits for the service's voice detection, so loud background speech cannot drop the turn (`hf:1608-1625`).

Explicit interrupts from the phone or settings page use `conversation.interrupt`, which also sends `response.cancel`.

## Language

- **Setting:** `REALTIME_TRANSCRIPTION_LANGUAGE`, default `auto`. It can also be saved per personality.
- **Where it goes:** into the session's transcription language (`hf:532-535`), and, when not `auto`, a prompt suffix: "Speak only {Language}, starting with your first greeting, whatever language these instructions are written in" (`prompts.py:57-67`). The service forces hearing and speaking into that language but cannot force the model's reply, which is why the prompt line exists.
- **Offered languages (10):** English, French, Spanish, German, Italian, Portuguese, Russian, Chinese, Japanese, Korean (`config.py:77-88`).
- **Switching:** the settings page calls `language.set`. The app saves it and **restarts the whole session** with new instructions. The old conversation is not carried over.
- **Auto:** code on the robot does no language detection. Pollen's hosted speech and language service chooses the recognition language, model reply language and speech voice. The owner observed on 2026-12-11 that the robot switched to the person's language by itself and later switched back. The mechanism is remote and unknown. The default personality says to "switch languages only if explicitly told," but that prompt rule does not prevent switching in practice.
- **Voices:** nine fixed voices (Aiden, Ryan, Dylan, Eric, Ono_Anna, Serena, Sohee, Uncle_Fu, Vivian), default Aiden. Voice belongs to the personality, not the language (`config.py:53-63`).

## Context: what it knows

The system prompt is built once per session (`prompts.py:37-72`), in this order:

1. The memory block, if memory is on and facts exist: "Things you remember about the user (use this context naturally, do not recite the list verbatim):" followed by one bullet per fact.
2. The active personality's text (see [Personality and tools](personality-and-tools.md)).
3. The language line, when not `auto`.

**Conversation history** lives on the service for the life of one websocket session. The robot never re-sends earlier turns. It keeps its own list of 200 events only to redraw the settings page. After a reconnect or restart the history is empty (inferred; there is no replay code). Only saved memory survives.

**Memory** (`memory.py`):

- File `memory.v1.json` in `~/.config/reachy_mini/conversation_app/`.
- Up to 60 facts, 280 characters each, newest first, exact duplicates dropped, written atomically.
- The model writes with the `remember` tool and removes with `forget`. The tool description forbids saving passwords, addresses, payment details and health diagnoses.
- There is no search. All facts go into the prompt at session start. A new fact reaches the prompt at the next session or after a refresh.
- Switch off with `REACHY_MINI_MEMORY_ENABLED`.

### Camera and vision

The robot does not stream video to the model. It sends a picture only when the model calls the `camera` tool (`tools/camera.py`):

1. The tool grabs the latest frame as a JPEG.
2. The text result sent to the model says `image_attached: true`.
3. The app sends the picture as a separate user message with an `input_image` item (a base64 data URL), then asks for a reply (`hf:1157-1186, 1230-1232`).

The camera is on by default. `--no-camera` forces it off, and the settings page can toggle it.

So "knowing what is in the room" means: the microphone is always on, the camera is used on request, the clock and robot status come from tools, and facts about you come from the memory file.

### Tool calls

A model tool call starts a background task and does not block speech. See [Personality and tools](personality-and-tools.md#how-tool-calls-run).

## Session lifecycle

**Start (`main.py:113-374`).**

1. Start the import warm-up thread.
2. Load settings: `.env`, the saved startup personality, `settings.json` (which wins over `.env`).
3. Connect to the daemon. If the head is in the sleep pose, enable the motors and wake up.
4. Create the movement manager and tool dependencies. Read an NFC tag if present.
5. Build the realtime handler and the audio stream. Mount the settings API early so the page loads fast.
6. Load tools. On failure fall back to the default personality.
7. Start the movement manager and enable head sway. Start the inactivity thread and stop poller.
8. Launch the stream: open recording and playback, start the handler, start the record loop, and after a 1-second warm-up start the play loop.

**Connect and reconnect** (`hf:884-900`, `console.py:898-954`).

- On a dropped connection: up to 3 retries with delay `2^(n-1) + random(0..0.5)` seconds, each with a fresh session from the allocator.
- On any other failure: the stream waits 5 seconds and starts again, forever, while the settings page stays up.
- States shown to the page: `not_started`, `waiting_for_config`, `connecting`, `connected`, `disconnected`, `restart_required`.

**Idle and sleep.**

- After 180 seconds of no activity the app picks a small action itself (see [Movement](movement-and-vision.md#idle-behavior)). It does not ask the model.
- The app times out after 1,440 minutes (24 hours) of no activity, then runs the sleep path. Set `REACHY_MINI_APP_TIMEOUT_MINUTES` to change it (0 or less turns it off).
- The sleep path (`main.py:265-318`): let the goodbye finish (up to 30 s), tell the page the conversation ended, stop head sway, stop the movement manager, call `goto_sleep`, ask the daemon to stop the app.
- A stop from the phone or dashboard closes the stream but does **not** put the robot to sleep.

**Shutdown.** Stop recording and playback, then cancel tasks, stop movement, disable sway, close the media, disconnect.

## Settings

| Setting | Default |
|---|---|
| `HF_REALTIME_CONNECTION_MODE` | `deployed` (or `local`) |
| `HF_REALTIME_WS_URL` | none (needed for local mode) |
| `HF_TOKEN` | none. Falls back to the saved `hf auth login` token |
| `REALTIME_TRANSCRIPTION_LANGUAGE` | `auto` |
| `REACHY_MINI_MEMORY_ENABLED` | true |
| `REACHY_MINI_CAMERA_ENABLED` | true |
| `LOCAL_VAD_ENABLED`, `LOCAL_BARGE_IN_ENABLED` | true (paced playback needs both) |
| `GESTURES_ENABLED`, `GESTURES_LEVEL` | true, `when_sure` |
| `REACHY_MINI_APP_TIMEOUT_MINUTES` | 1440 |
| `REACHY_MINI_INSTANCE_PATH` | `~/.config/reachy_mini/conversation_app` |
| `REACHY_MINI_CUSTOM_PROFILE` | none (default personality) |

Files the app reads or writes under the instance path: `.env`, `settings.json`, `startup_settings.json`, `memory.v1.json`, `profile_toolsets.json`, `profile_voices.json`, `installed_tool_spaces.json`, `user_personalities/`.

The settings page is served on port 7860 and talks to the app through JSON-RPC (`conversation.status|say|interrupt|history|mic`, `language.get|set`, `memory.*`, `gestures.*`, `personalities.*`, `voices.*`, `profile_tools.*`, `vision.*`, `tool_spaces.*`, `rfid.*`).

## Not determined

- Which language model the service runs, and the service's voice-detection settings.
- Whether the service truncates its stored reply on barge-in.
- How `auto` language detection and language switching work inside the service.
- The exact microphone block size and the JPEG size sent to the model.
