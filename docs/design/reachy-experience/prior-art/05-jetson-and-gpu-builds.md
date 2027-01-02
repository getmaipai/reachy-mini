---
title: Prior art 05, Jetson and GPU-box builds
type: reference
audience: developer
---

Eleven efforts put the Reachy Mini brain on a nearby GPU. Only two used the Compute Module 4 body over the LAN, and they land at 2.5 to 3.5 s. Warm all-on-board Jetson loops reach 1.34 s. Recurring faults: dead mics, USB resets, memory budgets, motor noise heard as speech.

## Projects reviewed

| Project | Link | Verdict | One line |
|---|---|---|---|
| NVIDIA reachy-mini-jetson-assistant and Jetson AI Lab tutorial | [NVIDIA repo](https://github.com/NVIDIA-AI-IOT/reachy-mini-jetson-assistant), [Jetson tutorial](https://www.jetson-ai-lab.com/tutorials/reachy-mini-jetson-assistant) | ADAPT | Whole loop on an 8 GB Orin Nano, single-writer 100 Hz motion controller; wired Lite only |
| amarrmb/reachy-mini | [amarrmb repo](https://github.com/amarrmb/reachy-mini) | ADAPT | The one repo where the robot's own board does I/O and a LAN GPU box does STT, TTS and LLM |
| dwain-barnes/reachy-mini-gguf-assistant | [gguf repo](https://github.com/dwain-barnes/reachy-mini-gguf-assistant) | WATCH | Fork of NVIDIA's; one audio-native Gemma model replaces STT; Gemma terms are not OSI |
| jimenezcarrero/reachy-ventunoq | [ventunoq repo](https://github.com/jimenezcarrero/reachy-ventunoq) | ADOPT lessons | Best bug record: dead mic, motor whine, NPU stalls, a watchdog |
| FyrbyAdditive/Sparky | [Sparky repo](https://github.com/FyrbyAdditive/Sparky) | ADAPT | Cloud-to-local swap table, audio buffer design, per-stage benchmark log |
| abonillabeeche/reachy-mini-selfhosted-realtime | [selfhosted repo](https://github.com/abonillabeeche/reachy-mini-selfhosted-realtime) | ADAPT | Wireless CM4 to a GPU cluster over the realtime WebSocket; closest to our route A |
| kamjin3086/reachy-mini-sts-pipeline | [sts-pipeline repo](https://github.com/kamjin3086/reachy-mini-sts-pipeline) | WATCH | AMD Strix Halo, 0.97 s steady state, honest debug record; robot is a Lite on a Mac |
| HP, NVIDIA, HF, Pollen blog | [HP post](https://huggingface.co/blog/curtburk/reachy-voice-agent) | ADOPT lessons | CM4 posts audio to a GB10 box; the failure list is the value |
| AWS Strands on Jetson Thor series | [part 5](https://builder.aws.com/content/3KSJnrk4fvddSZLTAZIC4HBjT8R/reachy-mini-x-strands-agent-on-jetson-thor-part-the-voice-assistant-loop-wake-look-speak), [Thor repo](https://github.com/chiwaichan/chiwaichan-reachy-mini-strands-agent-jetson-thor) | ADAPT | Per-wake agent, single camera and mic owner, call budget |
| Seeed wiki local voice LLM | [Seeed guide](https://wiki.seeedstudio.com/local_voice_llm_on_recomputer_jetson_for_reachy_mini/) | REJECT | Push-to-talk, no numbers, model mismatch in its own steps |
| NVIDIA and HF "brings agents to life" | [NVIDIA post](https://huggingface.co/blog/nvidia-reachy-mini) | WATCH | Routing idea is useful; default setup calls hosted endpoints |

How I read: README and docs, then code where it mattered, then issues. Labels used below: read-in-code, read-in-docs, claimed (author states it, no evidence in the repo), measured (author shows a log or script), unknown. I ran nothing. Of the 14 AWS parts I read 1, 2, 3, 4, 5, 10, 11 and 12 as pages; 6 and 13 only by title; 7, 8, 9 and 14 only through the repo README, which documents the same features.

## End-to-end latency per stage

All hardware is named. "Brain" is the machine that runs STT, LLM and TTS. None of these numbers is ours; none was reproduced.

| Build (brain hardware, robot body) | VAD or end of turn | STT | LLM first token or chunk | TTS first audio | End of speech to first sound | Label |
|---|---|---|---|---|---|---|
| NVIDIA Jetson assistant (Orin Nano 8 GB, wired Lite), software only, warm median of 3 | Silero 26 ms | 444 ms | 206 ms | 595 ms compute | 1.07 s first audio ready, 1.34 s complete; excludes mic, speaker, camera, motion | measured by authors (README.md:289-300) |
| Same, live human turn with camera and VLM | not stated | 0.5 s | VLM 1.8 s | not stated | 2.1 s total VLM time; ten camera requests 1.52 to 1.76 s | measured by authors (README.md:301-303) |
| gguf-assistant (Orin Nano Super 8 GB), audio sent straight to Gemma 4 E2B | not stated | none | text 794 ms; spoken WAV 1.19 s; spoken plus frame 1.6 s | 24 kHz client returned real audio, time not given | no full turn measured; README says "No latency table yet" | measured over SSH, no live mic (README.md:109-155) |
| ventunoq (Arduino VENTUNO Q, 16 GB, NPU) | not stated | language ID by Whisper about 0.5 s | Gemma 4 E4B 10.5 tok/s decode, 370 tok/s prompt | Piper 4 to 10 times real time | about 4.4 s | claimed for real visitors (README.md "How a sentence travels"); decode rates in lab-notebook/m6-models.md |
| Sparky (two DGX Sparks, Lite on USB to a bot host) | local Silero plus smart-turn | streaming, interim results | agent TTFT 172 ms, router 130 ms; chitchat first chunk 0.41 s median after speculative start | Kokoro 402 ms | about 0.85 s estimated | measured with scripts/bench.py, sum is an estimate (deploy/BENCHMARKS.md) |
| selfhosted-realtime (DGX Spark cluster over WiFi, wireless CM4 body) | 150 to 600 ms STT plus turn detection | included | 1.2 to 1.3 s first chunk | 1.3 to 1.5 s remaining text plus TTS | 3.3 to 3.5 s to full audio ready | author's runbook, no script (docs/09-infrastructure-and-runbook.md) |
| sts-pipeline (Strix Halo, Lite via Mac) | not stated | 0.085 s | 0.05 s steady, 16.97 s cold | 0.84 s steady, 12 to 14 s cold | 0.97 s steady, about 29 s cold | measured with scripts/bench_sts_pipeline.py (docs/03:104-107) |
| HP blog (HP ZGX Nano GB10, wireless CM4) | 1 s chunks, 3 silent chunks, so +3 s on every utterance | Whisper | Llama 3.1 8B AWQ on vLLM | Piper | under 2.5 s, no per-stage table | claimed |

Reading the table: the two builds that put a CM4 body on a LAN (selfhosted-realtime, HP) land at 2.5 to 3.5 s. Every sub-1.5 s result had the microphone on the brain's own box or a wired Lite. The robot link is not what costs the time; end-of-turn detection and the first LLM chunk are (3 s of silence rule in HP; 1.2 s first chunk in selfhosted-realtime). Our P06 budget (1.5 s median, 2.5 s 95th percentile) is reachable only with a streaming first chunk and a short quiet wait.

## Memory, swap and thermal numbers

| Hardware | Budget facts | Label |
|---|---|---|
| Jetson Orin Nano 8 GB | 7.6 GB usable unified memory; VLM 2.2 GB as Q4_K_M versus 6.6 GB at FP16; 223 MB free with 2 GB swap in use at baseline; headless saves 0.7 GB; 8 GB NVMe swapfile "required" | Jetson AI Lab tutorial (claimed), SETUP.md:103-114 (read-in-docs) |
| Same, VLM tuning | 1024-token context, BATCH=128 UBATCH=128, prompt-cache RAM limit 0 to leave memory for CUDA STT and TTS | README.md:127, 305 |
| Orin Nano Super 8 GB, two GGUF models | 4.0 GiB GPU, 6.8 GiB total, 0.6 GiB headroom; context never above 2048; dropping the torch import for Silero would free about 0.6 GiB; Pocket TTS on CPU costs about 19 s a sentence | gguf README.md:178-216, docs/FORK_PLAN.md item 7 |
| VENTUNO Q, 16 GB | 2.7 GB available with the whole stack running; 1.0 GB when an idle TTS server stayed up, below their 1.5 GB floor; speech-to-speech venv 1.6 GB; models 5.7 GB | lab-notebook/m6-models.md:50, m1-s2s.md:21-26 (measured) |
| Jetson Thor | Cosmos Reason 2 2B about 5 GB; weights pinned to cuda:0 in fp16 | AWS part 4, docs/local-models.md |
| DGX Spark (Sparky) | engine carries about 30 GB host overhead beyond its GPU fraction; OOM at fraction 0.65 with a simultaneous start; trimmed to 0.38 and the engine went from 100 GB to 80 GB, swap zero | deploy/BENCHMARKS.md (measured) |
| Reachy CM4 body | face recognition (YuNet plus SFace) "too heavy alongside the daemon on the CM4" so disabled; plan figure of 2.4 GB and 2.5 cores free is ours | selfhosted-realtime docs/09; plan route section |

Thermal: no project in this cluster reports a temperature or throttle event. NVIDIA's tutorial says thermal and power mode are not covered; the gguf setup.sh only prints a tip to run `nvpmodel -m 2` and `jetson_clocks` (setup.sh:190-191). ventunoq has a "hot" LED face (docs/img/led-hot.gif) but I did not find what drives it. Treat thermal as unknown for all of them. Our P24 stays the only plan item that measures it.

## NVIDIA reachy-mini-jetson-assistant and the Jetson AI Lab tutorial

**What it is.** Apache-2.0, 46 stars, last push 2026-11-14. A voice and vision assistant for a Reachy Mini Lite wired by USB to a Jetson Orin Nano 8 GB. Everything runs on the board; no network.

**How it works.**
- Models: faster-whisper small.en on CUDA fp16, a llama.cpp server with Gemma 4 E2B Q4_K_M (README Quick Start) or Cosmos-Reason2-2B, Kokoro on ONNX CUDA, Silero VAD, YuNet face detection (config/settings.yaml, read-in-code).
- Audio: 16 kHz, 2 channels, 32 ms chunks, 600 ms silence ends an utterance, 250 ms lookback, utterances under 0.8 s dropped, WebRTC echo cancellation on (config/settings.yaml audio and vad).
- TTS chunking: first chunk after 3 words, later chunks up to 8 words (tts section).
- Robot: SDK in `no_media` mode so the app owns camera and audio; `automatic_body_yaw: false`; antenna rest bias of about 10 degrees to stop idle gearbox shake (reachy section).
- Motion: one thread, `motion-100hz`, is the only writer of motor targets (app/movement_manager.py:4, 28-29, 95). Face tracking runs at 15 Hz and sets targets; the controller smooths them each tick (factor 0.38, send threshold 0.25 degrees, settled threshold 0.40 degrees, lines 29-31). A Pollen recorded move layers on top; tracking keeps priority and the gesture is scaled down to 55 percent at the edges of tracking range (lines 308-318). Final body yaw is clamped to 50 degrees (line 34).

**Findings.**
- The single-writer pattern solves two known fights (tracker versus gesture, and gesture versus idle). It maps to our "one writer" rule in P09 and PC7. Evidence: movement_manager.py:4-8.
- The motion loop skips sends when nothing changed (lines 270-282). That is a CPU saver we want on a CM4.
- Build is the cost: a patched ONNX Runtime and a source-built CTranslate2 because the pip wheels are CPU-only on Jetson. The repo ships a SBOM and checksums (packaging/releases/...). This is Jetson-specific and does not apply to us.
- udev rule in the tutorial matches vendor `2e8a`, product `000a`, mode 0666, symlink `/dev/reachy_mini`. Sparky, ventunoq and the AWS series match different ids (`1a86:55d3` motor serial, `38fb:*` audio and camera). The ids differ across hardware revisions; do not copy one rule. Unknown which revision NVIDIA's author owned.
- Issue [#3](https://github.com/NVIDIA-AI-IOT/reachy-mini-jetson-assistant/issues/3): a user got the assistant running against a wireless CM4 with the daemon's WebRTC media proxied through a locally built GStreamer 1.28.2 (see also [pollen-robotics/reachy_mini#1062](https://github.com/pollen-robotics/reachy_mini/issues/1062)). An NVIDIA collaborator replied that only the wired Lite is validated and a WebRTC camera and audio backend is not implemented. The issue is open.
- Issues #1 and #2 are install failures (pygobject build deps, flashed Jetson missing JetPack). Both closed.

**Problems and fixes.** CPU wheels on Jetson; OOM during compile (needs 8 GB swap, or `--parallel 2` without it, docs/JETPACK_7_2_SETUP.md:119-131); `LD_LIBRARY_PATH` must include `~/.local/lib` or CTranslate2 cannot find CUDA (tutorial); `dialout` group change needs a reboot (SETUP.md:81-97); a port 8090 or `/dev/video0` still held by an old process (tutorial).

**Take.** ADAPT the single-writer controller shape, the skip-if-unchanged send, and the layering rule. WATCH the wireless issue. REJECT the Jetson build chain. Code quality: tests exist (pytest.ini, tests dir not read in full), three agent skills for setup, deploy and debug.

## amarrmb/reachy-mini

**What it is.** Apache-2.0, 4 stars, one commit (2026-05-01). About 400 lines on top of amarrmb/jetson-assistant (not read; a separate repo). Two topologies: embodied (robot's own board does I/O, Jetson Thor does inference) and standalone (Jetson does everything, robot is a WebSocket motion endpoint). Nine motion tools and five character profiles.

**How the robot talks to the GPU box (embodied, read-in-code).**
- The orchestrator runs on the robot's own board. configs/pi-orchestrator.yaml: STT and TTS go to a remote `jetson-assistant serve` on port 8080; the LLM call goes directly from the robot to a vLLM OpenAI-compatible endpoint on port 8001, because the server's chat endpoint does not pass tools yet (lines 12-20).
- Handoff of the sound card and camera: `scripts/run-on-pi.sh` calls the daemon's `POST /api/media/release` before starting and `POST /api/media/acquire` on exit through a trap (lines 28-42). The mic is then read directly from `hw:0,0`, because the daemon's `reachymini_audio_src` node "is dead silent unless the daemon's own capture pipeline is producing" (config comment).
- Playback goes through the daemon's shared dmix node `plug:reachymini_audio_sink` so two processes can play; the board's default ALSA PCM is exclusive (run-on-pi.sh lines 54-60).
- Turn tuning: WebRTC VAD aggressiveness 3, `silence_timeout_ms: 250`, `max_listen_time_s: 5.0`, `echo_grace_s: 0.4`, barge-in on with RMS threshold 0.15, always listening with no wake word, LLM tokens streamed so TTS starts early.
- Wire shape from the fork patch (local-fork-patches/local_audio.py): STT is a multipart POST of a WAV with an 8 s total timeout (lines 279-283); TTS is a JSON POST that returns a WAV, resampled to the app's 24 kHz output, 15 s timeout (lines 412-429). So the robot-to-box protocol is plain HTTP with whole-utterance WAV bodies, not a stream.

**Findings.**
- The patch README says the board's CPU is far too slow for local speech: distil-whisper over 170 s for a 2 s clip and Kokoro "8x real-time" (local-fork-patches/README.md). The slowdown wording is ambiguous; I read it as eight times slower than real time. Claimed, no log. The README calls the board a Pi5; Pollen and our own AGENTS.md say the wireless body has a CM4. Treat the hardware label as unverified.
- The fork's local LLM path ignored tools: the model wrote `(play_emotion("happy"))` as text and motors never moved. Fix: wire tool calling; vLLM needs `--enable-auto-tool-choice --tool-call-parser hermes` (README, docker-compose.thor-serve.yml:41-46). The same patch adds an English-only constraint (Qwen2.5-VL leaked Chinese in short answers) and an alias map from "happy" to Pollen names like `cheerful1`. Our P10 and P07 need the same alias table.
- vLLM on Thor takes about 5 minutes to load and may restart once from CUDA graph memory; `gpu-memory-utilization 0.3`, `max-model-len 4096` (compose file).
- No issues, no tests for the orchestrator beyond tests/test_e2e.py and tests/test_motion_manager.py (names only; not read). No latency number is reported.

**Take.** ADAPT: the media release and acquire handoff, direct `hw:0,0` capture, the shared dmix playback node, and whole-WAV HTTP as a baseline protocol. REJECT: running a Python orchestrator that duplicates the daemon app; our host is the app. Flag: the license is Apache-2.0 but the project depends on jetson-assistant, which I did not review.

## dwain-barnes/reachy-mini-gguf-assistant

**What it is.** Apache-2.0 fork of NVIDIA's repo (fork point `4a029df`, FORK.md), one author, pushed 2026-09-01. Replaces faster-whisper, Cosmos and Kokoro with two GGUF models on llama.cpp: Gemma 4 E2B (UD-Q2_K_XL plus an mmproj that handles both image and audio) and Pocket TTS on a `llama-tts-server`.

**Findings.**
- Audio-native turn: one `/v1/chat/completions` message with an `input_audio` part and an `image_url` part, 16 kHz mono 16-bit WAV in base64 (docs/FORK_PLAN.md items 1-2). Phase 0 passed on real hardware. The idea avoids transcription error, but the reply to a typed transcript chip is produced after the answer by asking the model again, a design that yields to the next utterance (README.md:84-96).
- Measured on an Orin Nano Super: 27 s to load both models, 794 ms text first token at 12.5 tok/s, 1.19 s first token for spoken WAV, 1.6 s for spoken plus frame, and a distractor test showed the model ignoring a frame when asked a maths question (README.md:109-130).
- Hardware revision notes worth keeping (SETUP.md:129-154): the mic array enumerates under the camera's USB name (`38fb:1002`, listed as "Reachy Mini Camera"); this unit exposes no USB speaker at all; the audio interface sometimes fails to enumerate on first plug and a second plug fixes it, called a USB enumeration race.
- Unmeasured: the post-reply transcript pass, barge-in, the live mic and speaker path in that phase. The README says so itself.
- Risks: Gemma terms are not OSI (README.md:290); Pocket TTS is CC-BY-4.0 so attribution is required; the pinned llama.cpp commit `9f0d017` is asserted at start (FORK_PLAN item 6), which is brittle but honest. Zero stars, no issues.

**Take.** WATCH audio-native models. For us they would remove an STT stage but also remove the transcript that conduct rules and logs (PC3, PC6) read. REJECT for now. ADAPT the "drop caches before each CUDA load" and "health-gate each server in a strict start order" practices if our hub starts several model servers.

## jimenezcarrero/reachy-ventunoq

**What it is.** Apache-2.0, one commit (2026-11-01), by a Claude Code-assisted build. A Reachy Mini Lite character ("Calabacita") whose whole mind runs on one Arduino VENTUNO Q (16 GB, NPU): Gemma 4 E4B on the NPU, Hugging Face speech-to-speech unmodified, Whisper for language, Piper for speech, a 2 fps person detector, and an LED matrix on the board's microcontroller for the face. Privacy rules are strict: nothing stored, nobody recognized (README "Privacy").

**The mic fix, in order (lab-notebook/m1-audio.md, hardware-tested).**
1. First capture returned exact digital zeros (minus 180 dBFS) before, during and after playback.
2. The SDK's udev rule was missing; USB control reads failed with EACCES. Installing it let the board's control reads work.
3. Reading the audio chip showed every DSP servicer read failing ("Read attempt exceeds 100 times", status 64 then 68) while the application servicer answered. Firmware 2.1.2.
4. Power-cycling the robot did not help because the audio board is powered over USB; unplugging the USB cable did. After that all DSP reads worked and the mic read minus 27 dBFS in a noisy room.
5. After the re-plug, PipeWire picked the camera microphone as default source. Lesson: never rely on the default source; resolve the node by name in code.
6. Software recovery was written (tools/audio_recover.py: chip reboot, then USB port reset, about 5 s each, tested). Firmware 2.1.4 ("mic silent after usb reset") was prepared as the root-cause fix (m5-firmware-steps.md): `dfu-util` from the SDK's bundled file, sha256 listed, rollback to 2.1.2 documented, 2.1.4 adds 6 dB input gain.
7. Speaker volume was 20 dB too low until the card's master PCM control was set to 100 percent the way the SDK daemon does at start; the volume resets after any USB event so the app restores it each session.

**Other findings (README "Things that went bump in the night", measured on hardware).**
- Motor whine at about minus 18 dBFS read as speech with up to 98 percent confidence; 13 false visitors in an empty dark room, all right after a move. Fix: close the mic during a move and demand a full second of speech over a move (tools/live_talk.py).
- The robot interrupted herself 14 times in 14 replies by hearing her own voice; first voice ran at 0.8 times real time so stories stopped mid-word; switched to Piper at 4 to 10 times real time.
- A helper process failed silently: `pw-cat` 1.0.5 has no `--raw`, the player quit at once with its error hidden, and every log said conversation succeeded.
- The NPU model stalls: 18 in 2800 requests, about 1 in 156; /health stays ok, 0 percent CPU, threads wait in `fastrpc_wait_for_completion`. Slot polling every 2 s with a 12 s no-token rule cut recovery from 135 s to 33 s, and only the model restarts while her voice and session stay up; she covers with riddles (lab-notebook/m10-freeze.md). Root cause unknown.
- A hardware watchdog (`RuntimeWatchdogSec`) was suspected of board freezes and removed (README table).
- Vendor docs disagreed with the device tree on the side button GPIO (69 versus 79) and neither worked at first (README).
- Model choice: LFM3 was fastest (26.8 tok/s) but looped; Gemma 4 E4B at 10.5 tok/s won on quality; Catalan needed a Whisper language pass (README).
- Whisper wrote "la cremosa" for "Lacrimosa", so the intent pattern accepts the misheard family (README).

**Take.** ADOPT as lessons for P03, P25, P20, P24. The deliverable is a short diagnostic procedure: if capture is all zeros, read the chip's DSP parameters before blaming cables, then unplug USB, then check firmware 2.1.4. ADAPT the "close the mic while moving" gate into PC7 and P09. The stall-detector pattern (watch the work slot, not the response) belongs on the hub's brain server (P20).

## FyrbyAdditive/Sparky

**What it is.** Apache-2.0, one author, 117 animations, pushed 2026-07-10. A fully offline fork of NVIDIA's brevdev reference on two DGX Sparks ("magi" for speech and search, "shodan" for all LLM work) linked by 200 GbE. The robot is a Lite on USB to a bot host (a DGX Spark, or a Mac or Linux machine on the same LAN running Sparky.app).

**Cloud-to-local swap table (README, read-in-docs).**

| Capability | Upstream (cloud) | Sparky (local) |
|---|---|---|
| Speech to text | ElevenLabs | Nemotron streaming ASR NIM plus sortformer diarization |
| Text to speech | ElevenLabs | Kokoro-82M, 67 voices |
| Agent, chat, vision | Nemotron text plus VLM, hosted | one multimodal Qwen3.6-35B-A3B NVFP4 with multi-token prediction on vLLM |
| Router | phi-3-mini, hosted | same Qwen engine, prefix-cached, plus deterministic pre-routes |
| Wikipedia tool | wikipedia.org | offline txtai index, about 9 GB |
| Web search | none | self-hosted SearXNG, off by default, panel toggle |

**Findings (deploy/BENCHMARKS.md, measured by the author unless stated).**
- Audio path rules that came from failures: PortAudio never reopens a dead stream after one host error, so a self-healing transport was written (bot/services/local_audio.py); PipeWire capture of the Reachy 16 kHz USB device stalled about every 10 s while raw ALSA capture never failed, so the mic is read straight from ALSA and only output goes through PipeWire (deploy/pipewire/51-reachy-output-only.conf pins the card profile).
- Output buffering that finally stopped stutter: 100 ms device buffers, 300 ms pre-roll per utterance, pause the stream after 1 s idle and never feed silence (a feeder that fills gaps also fills mid-sentence gaps). If stutter returns, move TTS off the machine with the robot; the cost over the link is about 1 ms.
- Echo handling is `ECHO_MODE=gate`: mic silenced while the robot speaks, no barge-in (.env.template:48-50). Honest and simple.
- Speculative chitchat: start the chat answer while the router is still classifying, cancel the loser: first chunk 1.08 s to 0.41 s median. Movement requests skip the router (saves 130 ms or more). Vision prefetches the camera frame at speech onset, so grab and encode leave the critical path.
- Memory: the engine needs about 30 GB host overhead beyond its GPU share; sizing it to fit boot storms, not steady state, avoided a userspace OOM.
- Process lesson recorded: `rsync --relative` silently left a stale main.py and three "staged tests" ran an old configuration; hash-verify every deploy.
- Face tracking: YuNet at about 8 fps on the camera, plus voice direction read from the XVF3800 chip over USB so the head turns toward a voice before a face is seen (README). udev rule uses `1a86:55d3` and `38fb` with mode 0666 (deploy/udev/99-reachy-mini.rules).

**Take.** ADAPT the output buffer design for the body's playback (P01, P06), speculative start and router bypass for the hub (P07), and the deploy hash check for our scripts. Wire the swap table into the hub requirements list below. Risk: an NVIDIA hosted-endpoint default upstream; Sparky removed it. Not tested on a CM4.

## abonillabeeche/reachy-mini-selfhosted-realtime

**What it is.** Apache-2.0 license file (the index says "other"), one commit, pushed 2026-12-09. The nearest thing to our route A: Pollen's conversation app on a wireless CM4 in its realtime mode, pointed at a self-hosted Hugging Face speech-to-speech server over `ws://<node>:31765/v1/realtime`, with a hybrid text LLM plus out-of-band VLM for the camera tool.

**Architecture (read-in-docs).** Robot daemon plus app on the CM4; WebSocket to the s2s pod (Parakeet TDT for speech, Smart Turn v3.2 for end of turn, then a chat-completions LLM, then Kokoro). The camera tool `robot/external-tools/camera_vlm.py` posts a frame to a vLLM VLM and returns text, so the chat model never sees an image and the VLM never sees a tool schema. Current live state: Qwen3-Next 80B FP8 on vLLM for chat, Qwen2.5-VL 7B for vision, on a multi-node RKE2 cluster (docs/09).

**Findings.**
- Latency on the real CM4 body over WiFi: 3.3 to 3.5 s, split in the table above (author's number, docs/09).
- Problems on the robot, with fixes (docs/07 and docs/09):
  - The app forwards every mic frame to the server with no echo suppression. With an external speaker that causes self-interruption. Patch `huggingface_realtime-mic-echo-gate.patch` mutes the mic for the reply audio duration plus a hardware latency constant.
  - The app's voice allowlist held only Qwen3-TTS names and silently replaced Kokoro voices with a missing one, so TTS 404ed and nothing was spoken. Patch `config-kokoro-voices.patch`, or symlink the voice file.
  - `wake_up()` is a choreographed 2 s move with a 20 degree roll each way and a sound; the head snapped on every app restart. Patch uses `enable_motors()` then `goto_target(INIT_HEAD_POSE, duration=5.0)`.
  - Rapid daemon restarts wedged the Dynamixel bus (motors enabled, goto does nothing, `ready=False`); only a reboot fixed it.
  - Daemon 1.14 rejects a move while another runs; over REST the call still returns 200 with an id and the rejection shows only on the move websocket. Check `/api/move/running`.
  - `play_sound` returns 404 for a missing file since 1.14, and uploaded sounds in `/tmp/reachy_mini_sounds` vanish on a daemon update.
  - SDK updates overwrote their motion tweaks because the tweaks patch files inside the wheel; a re-apply script exists (`robot/reapply-sdk-tweaks.sh`).
  - After a reboot, `check_reachymini_asoundrc()` can move audio back to the built-in speaker; DAC volume can also reset.
  - Daemon telemetry (PostHog EU) is on by default since 1.13 and has a PUT endpoint to turn it off (docs/09). That conflicts with our "nothing leaves the home" rule and should be checked on our own robot.
  - A small chat LLM treats a tool call as a whole reply and says nothing; the `go_to_sleep` tool was triggered by casual sign-offs and had to be removed from the tool list.
  - Stray "Happy mode" dance loop ran for weeks because a PID file lived in a temp directory that macOS purges.
  - Face greeting (YuNet plus SFace on the CM4) was too heavy beside the daemon, so it is disabled.
- Dead ends: the `faster-qwen3-tts` backend failed on Blackwell with thousands of "no device code for arch 750" lines; Kokoro worked. pip's CUDA 13 torchaudio versus CUDA 12 container; `hf-xet` anonymous 401s (docs/07 section 1 to 3). All are server-side and do not touch our body, but they show how fragile a bundled GPU stack is.

**Take.** ADAPT as the first stand-in server design for route A: the event set is the OpenAI-realtime shape, so one hub endpoint serves stock chat app and later our host. ADOPT the echo-gate idea, the slow wake, and the "check `/api/move/running`" rule for P09 and P12. Their code patches live inside Pollen's wheel and are fragile; do not copy that technique, since our host owns its loop. Unreviewed risk: the repo holds example robot credentials by convention (`root` is Pollen's default per docs/09); I found no secrets in the tree.

## kamjin3086/reachy-mini-sts-pipeline

**What it is.** The index flags the license as "other"; the LICENSE is CC-BY-4.0 for docs and scripts, third-party code keeps its own terms. Two days of free time on AMD Strix Halo (gfx1151, ROCm 7.13) running Paraformer-zh, Gemma 4 E4B on llama-swap and lemonade, Qwen3-TTS and DeepFilterNet, behind the same `/v1/realtime` WebSocket on port 8765. The robot is a Lite controlled from a Mac, not a CM4.

**Findings.**
- Steady-state perceived latency is STT 0.085 s plus LLM 0.05 s plus TTS 0.84 s, about 0.97 s; cold start is about 29 s, dominated by TTS CUDA graph capture (12 to 14 s) and model load (about 17 s). A warmup request after server start moves that off the user (docs/03:81-113, 259-292). Seven LLMs were compared; the NPU-backed ones were slower.
- Debug record (docs/04): the server logged a client connect and then nothing for speech. The cause was a combination: the audio path on the Mac side never sent mic data to the WebSocket, so VAD never fired; CPU-only Kokoro made it feel dead; Qwen3-TTS failed on ROCm without a special wheel. They fixed it in a fork of the app and did not find one bug. Lesson for us: log both ends, and show an "audio frames received" counter on the hub endpoint.
- Real fixes are all toolchain: HSA override breaks ROCm 7.13; deepfilternet needs a torchaudio shim; numpy pinned at 1.26.4; `speech_to_speech/paraformer_handler.py:56` calls an MPS function unconditionally (README known issues).
- Disabled live transcription in production so partial Chinese subtitles are not sent to the LLM as repeated user turns (README).

**Take.** WATCH. Take the cold-start warmup rule and the "perceived latency is a sum of three stage numbers" framing for our bench. Do not copy the toolchain. Copying CC-BY text is allowed with attribution; we should not need to.

## HP, NVIDIA, Hugging Face and Pollen: "Building a Fully Local Voice AI Agent on a Reachy Mini"

**What it is.** A blog post (2026-04-06) by HP, NVIDIA, Hugging Face and Pollen staff. A Reachy Mini on its CM4 posts microphone audio to an HP ZGX Nano (GB10, 128 GB unified memory) running Whisper, Llama 3.1 8B AWQ on vLLM, and Piper in one Docker container. License of any code not stated.

**Protocol and format (read-in-docs).** `POST /process` over HTTP on the LAN; the reply is a WAV. Capture with `arecord -D reachymini_audio_src -f S16_LE -r 16000 -c 2 -t raw`, stereo because mono failed on this hardware. Chunking: 1-second chunks, speech starts when RMS passes 400 on 16-bit PCM, stop after 3 silent chunks, send the accumulated buffer as one body. Playback: float32 arrays through `push_audio_sample()`. Port, headers and error handling are not given. Silence detection alone adds about 3 s to every turn; startup is about 2 minutes to greeting, plus about 15 s of motor priming.

**The list of failures.** The post does not number eight lessons cleanly; the problems it names are:
1. The SDK's GStreamer device monitor could not see the mic inside the daemon's subprocess (the arecord workaround above).
2. Motors accepted commands and did not move on first launch; a start, stop, wait, start cycle fixed it; numpy arrays for antennas worked better than lists.
3. Variables in `/etc/environment` were invisible to the app in the daemon's subprocess; they patched the server address into the app source with `sed` and call that fragile.
4. Apps that failed at import logged "App finished" with no traceback; they ran the import by hand in the apps venv over SSH.
5. A stale server address broke the GTC demo; fix: log every config value at startup.
6. Venue WiFi had client isolation that blocks device-to-device traffic; they used a mobile hotspot.
7. Network assumptions are the most common failure of a multi-device demo.
8. Robot integration took days; the AI pipeline worked first try.

**Take.** ADOPT lessons 1, 4, 5, 6 and 7 for P18, P20 and P17: a startup line that prints the hub address, a link check that says "client isolation" if the hub answers ping but not the port, and a visible import failure. REJECT the 1-second chunk plus 3-silence rule: it costs 3 s a turn and our PC1 asks for 700 ms start.

## AWS Strands Agent on Jetson Thor series (Chiwai Chan, 14 parts)

**What it is.** A series and repo (license not stated in the repo files I listed; the index lists none) driving a Lite through a Strands agent on a Jetson Thor. Default brain is `nemotron-3-nano:30b` on Ollama (so $0 and offline), Bedrock Nova 2 Lite is opt-in. Vosk wake word, Piper speech with espeak-ng fallback, Cosmos Reason 2 2B for vision (docs/local-models.md).

**Findings.**
- Daemon launched with `--no-media --no-wake-up-on-start` so the controller owns the head and the mic stays free for `arecord` (parts 3 and 5). Audio is raw 16 kHz mono signed 16-bit read in 4000-byte chunks; Vosk `vosk-model-small-en-us-0.15` is about 40 MB on CPU; "reachy" is not in Vosk's lexicon so the match is on homophones `reachy, reach, richie, ritchie, reachie, reaches`, scanning partial results too (part 3).
- A new agent is built per wake and destroyed afterward, so idle cost is zero; a `ModelCallBudget` hook caps model calls at 12; one worker thread owns the head and a wake heard mid-task is ignored; backlog audio is dropped by restarting the mic (part 5).
- Camera and mic media bus (README feature 16): one broker owns each single-opener device and republishes over a Unix socket; wire format is a 4-byte length then `[seq u64][ts f64][body]`; camera publishes 640x480 JPEG at 30 fps, mic publishes 100 ms PCM chunks; each subscriber has a depth-3 queue and the broker drops that subscriber's oldest frame when it is slow; a crashed consumer does not stall others (README.md:687-748). MJPG capture matters: the default YUYV is capped near 5 fps on this camera versus 30 or more (claimed, README).
- Face tracking at about 10 Hz with a Haar cascade on a 320x240 grayscale frame, deadband 0.06, yaw clamp plus or minus 55 degrees and pitch plus or minus 22 (part 10).
- Hardware bring-up (part 2): self-test thresholds for head (7 degrees, 6 mm), body (0.05 rad), antennas (0.15 rad), camera (pixel standard deviation above 1.0), mic (RMS above 5e-4); a command that returns without error does not prove motion, so every check reads the state back. Silent mic with a healthy control plane is [pollen-robotics/reachy_mini#845](https://github.com/pollen-robotics/reachy_mini/issues/845): the mic ribbon often installed upside down ("Main Board" text up), or flash firmware 2.1.3. Fresh hosts show `root root` device nodes until the udev rule is installed (`1a86:55d3`, `38fb:1001`, `38fb:1002`).
- Cosmos on Thor: loading with `device_map="auto"` offloaded weights; pinning `{"": "cuda:0"}` in fp16 fixed it (part 4). Model about 5 GB; a warm server avoids a cold start per look.
- Telemetry to AWS IoT Core uses a one-thread executor with a 5 s publish bound and "must never stall a robot action or the keep-alive" (part 12). That is a cloud path; our rules reject it.

**Take.** ADAPT: the broker-owns-the-device pattern is what our host should offer if a second consumer ever needs mic or camera (P14, P03); per-wake agent teardown fits "optional feature costs nothing when off" (PC5); the call budget fits P07; the self-test thresholds seed `verify-robot.sh`. REJECT AWS cloud paths. Unknown: parts 6 to 9, 13 and 14 as pages.

## Seeed wiki, local voice LLM on reComputer Jetson

Vendor guide, read-in-docs. A reComputer Mini J501 on JetPack 6.2 with a Lite on USB-A, Ollama, Coqui TTS and FunASR; the R key starts recording and S stops it. The guide pulls `llama3.2-vision:11b` but launches with `qwen2.5:7b`, never pulls the second, names no ASR model, and gives no memory, latency or troubleshooting. TTS is a Chinese demo voice. REJECT as a source of numbers; WATCH for the Home Assistant page in the index, which is another row.

## NVIDIA and Hugging Face "NVIDIA brings agents to life"

Blog (2026-01-05). Pipecat bot on port 7860 plus a NeMo Agent Toolkit API on port 8001. A router (`phi-3-mini`, temperature 0) sends each query to `other`, `chit_chat` or `image_understanding`; a ReAct agent has one tool, `wikipedia_search`. Defaults call hosted NVIDIA endpoints and ElevenLabs, so the setup needs two API keys and is not local. The simulator is the default robot. No protocol, no latency, about 65 GB of disk for the reasoning model and 28 GB for vision. A commenter asked for local DGX Spark steps and got none. Sparky exists because of this gap. WATCH only for the three-way router; Sparky shows it works locally.

## Cross-cutting lessons

**What a hub on the same LAN would have to provide (from these builds).**
1. One endpoint, one contract. The two real CM4 builds use either a realtime WebSocket (`/v1/realtime`, selfhosted-realtime) or plain HTTP with whole WAVs (`/process`, amarrmb, HP). Stock Pollen chat already speaks the first, so a hub that speaks the OpenAI realtime events serves stock and ours (plan route A).
2. Audio on the wire: 16 kHz, 16-bit, stereo at the card (HP and Sparky both note the card wants 2 channels; mono failed in HP's capture), mono after downmix. Reply audio at the TTS native rate with a header the client reads, never hardcoded (gguf FORK_PLAN item 3: "read sample rate from the WAV header").
3. A streamed first chunk. Every sub-1.5 s result streams tokens into TTS by sentence or by 3 to 8 words (NVIDIA tts section; amarrmb `stream_llm`). Whole-reply HTTP is acceptable only as a baseline.
4. End of turn on the hub, not 3 s of silence on the robot (HP). Sub-second turn detection (Smart Turn v3.2 in selfhosted-realtime; Silero 600 ms in NVIDIA).
5. Warm everything. Cold starts were 17 s LLM, 12 to 14 s TTS graph, 5 minutes vLLM load (sts-pipeline, amarrmb). The hub needs a warmup after boot and a "ready" state the robot can read before it greets.
6. Tool calling that works with the chosen model: vLLM tool parser flags, a model that speaks as well as calls, and an alias table for emotion names (amarrmb, selfhosted-realtime).
7. A stall detector on the model server by watching the slot, plus partial restart (ventunoq, 12 s no-token rule).
8. Memory sized for boot storms, not steady state (Sparky OOM at fraction 0.65). A hub that serves STT, LLM and TTS at once needs a per-service budget file.
9. Network readiness: a heartbeat with a deadline, client-isolation detection, and a logged config line at start (HP, plan P18).
10. No outbound calls: swap table from Sparky is the checklist (STT, TTS, LLM, router, wiki, search).

**Body-side lessons that recur (3 or more projects).**
- Mic is silent, then fixed by USB unplug, udev, cable or firmware: ventunoq, AWS part 2, HP, Pollen #845, plus gguf's enumeration race. Four of eleven. P03 and P25 need a standard diagnostic.
- The default audio source or card changes after a re-plug or reboot: ventunoq (PipeWire picks the camera mic), selfhosted-realtime (asoundrc rewritten), Sparky (PipeWire capture stalls every 10 s).
- Volume resets after USB events or reboot: ventunoq, selfhosted-realtime, plus the plan's known 62 percent reset.
- Echo and self-interruption: ventunoq (14 of 14), selfhosted-realtime, Sparky (gate mode), NVIDIA (WebRTC AEC). A mic gate keyed to playback duration is the most common cure.
- Motors sound like speech: ventunoq measured it. Nobody else tried to detect it. It will hit a CM4 body that listens during moves (PC7).
- One writer of motor targets: NVIDIA controller, AWS `_busy` event, selfhosted-realtime "one move at a time". P09 should state it as a rule and test it.
- Daemon API traps: rejected moves return 200 (selfhosted-realtime), media release needed before direct capture (amarrmb), `--no-media` mode (NVIDIA, AWS).

**Loop rates seen.** 100 Hz motion controller with 15 Hz tracking (NVIDIA); about 10 Hz tracking with 0.12 s moves (AWS); about 8 fps face detection (Sparky); 2 fps person detection (ventunoq); 50 Hz in the stock daemon per the plan (M01). A 100 Hz Python loop on a CM4 is unproven: no project ran one on that board. It needs a CPU measurement before we copy it (new entry).

**Dead ends.** Running STT or TTS on the robot board (amarrmb numbers); CPU Kokoro for a live voice (sts-pipeline, gguf at 19 s a sentence); on-device face recognition on the CM4 (selfhosted-realtime); AEC on a PipeWire capture path (Sparky); NPU models being slower than GPU (sts-pipeline); a fast model that loops (ventunoq LFM3); patching files inside the SDK wheel (selfhosted-realtime, wiped by update).

**Licenses and reuse.** Apache-2.0: NVIDIA, amarrmb, gguf, ventunoq, Sparky, selfhosted-realtime. CC-BY-4.0: sts-pipeline docs and scripts. Not OSI: Gemma Terms of Use (gguf and ventunoq both load Gemma). NVIDIA models (Nemotron, Cosmos) carry NVIDIA's own model terms; I did not read them, so unknown. Ideas and measured numbers are free to cite; copy no code.

## Lessons catalog

Fields: hardware and label are in the numbers column. "CM4" means the lesson applies to the wireless body; "Local" means MaiPai Local.

| id | kind | What happened | Numbers | Symptom | Root cause | Workaround or fix, where | CM4 / Local | Plan id |
|---|---|---|---|---|---|---|---|---|
| L-05-01 | PERF | Warm Jetson loop measured stage by stage | VAD 26 ms, STT 444 ms, LLM TTFT 206 ms, TTS 595 ms, first audio 1.07 s (Orin Nano 8 GB, measured) | none, it is fast | GPU for every stage | NVIDIA README.md:289-300 | No / reference only | P06 |
| L-05-02 | PERF | Vision prefill dominates a VLM turn | VLM TTFT 1.8 s, ten requests 1.52 to 1.76 s (Orin Nano, measured) | pause after "what do you see" | image tokens | 1024 context, small batch (README.md:127, 303) | Brain side / yes | P14 |
| L-05-03 | PERF | CM4 body over WiFi to a GPU cluster | 3.3 to 3.5 s end of speech to full audio; 1.2 to 1.3 s first LLM chunk (claimed by author, CM4 wireless) | slow answer | end-of-turn plus LLM first chunk plus TTS tail | docs/09; stream and shorten | Yes / yes | P06, PC1 |
| L-05-04 | PERF | Fixed 1 s chunks and 3 silent chunks | +3 s per turn (claimed, HP blog, CM4) | robot answers late every time | silence rule | do not copy; hub end-of-turn | Yes / yes | PC1, P05 |
| L-05-05 | PERF | Cold start of the brain | LLM 16.97 s, TTS graph 12 to 14 s, total about 29 s, vLLM 5 min (measured, Strix Halo; claimed, Thor) | first request hangs | model load and graph capture | warmup after boot (sts-pipeline docs/03:259-292) | Hub / yes | P20, P17 |
| L-05-06 | PERF | Speculative start of the chat answer | first chunk 1.08 s to 0.41 s median (measured, DGX Spark pair) | faster replies | router in the critical path | start chat while routing; deterministic pre-route for moves (deploy/BENCHMARKS.md) | Hub / yes | P07 |
| L-05-07 | PERF | Local speech on the robot board is far too slow | distil-whisper over 170 s for 2 s clip; Kokoro "8x real-time" (claimed, board labeled Pi5) | no reply | CPU | offload to the LAN box (amarrmb local-fork-patches/README.md) | Yes / confirms route | route A |
| L-05-08 | PERF | NPU model decode is slow | Gemma 4 E4B 10.5 tok/s, prompt 370 tok/s; LFM3 26.8 tok/s (measured, VENTUNO Q) | first sound about 4.4 s (claimed) | NPU speed | sentence-by-sentence TTS, nod while waiting (README) | No / reference | PC7 |
| L-05-09 | PERF | Audio-native model skips STT | spoken WAV first token 1.19 s versus text 794 ms (measured over SSH, Orin Nano Super) | none | no transcript stage | gguf FORK_PLAN | Brain / watch | P05 |
| L-05-10 | PERF | YUYV camera capture capped, MJPG fast | about 5 fps versus 30 or more (claimed, Thor host camera) | choppy tracking | pixel format | force MJPG (thor README.md:687-748) | Check camera path / yes | P14 |
| L-05-11 | PERF | Motion loop at 100 Hz with skip-if-unchanged | 100 Hz tick, 0.25 degree send threshold (read-in-code, Orin Nano) | none reported | design | movement_manager.py:28-34, 270-282 | CPU cost on CM4 unknown / adapt | P09 |
| L-05-12 | PERF | Output stutter from GPU contention | Kokoro bursts the GPU to 96 percent during speech (measured, GB10) | stutter | TTS and other work share GPU | 100 ms buffers, 300 ms pre-roll, pause idle stream, never feed silence (BENCHMARKS.md) | Yes / yes | P01, P06 |
| L-05-13 | BUG | Mic returns exact zeros | minus 180 dBFS (measured, Lite, firmware 2.1.2) | robot deaf | audio chip DSP stalled; power only via USB | unplug USB; firmware 2.1.4; tools/audio_recover.py (ventunoq m1-audio.md, m5-firmware-steps.md) | Yes / yes | P03, P25 |
| L-05-14 | BUG | Silent mic with healthy control plane | RMS below 5e-4 (read-in-docs) | deaf, DOA frozen | mic ribbon upside down | reseat; firmware 2.1.3 ([Pollen #845](https://github.com/pollen-robotics/reachy_mini/issues/845)) | Yes / yes | P03, P25 |
| L-05-15 | BUG | Fresh host: device nodes root only | Errno 13 on chip init (read-in-docs) | silent mic | no udev rule | install rule, replug (AWS part 2) | Body has its own image; check / yes | P03, P17 |
| L-05-16 | BUG | Audio interface does not enumerate on first plug | unknown rate (Orin Nano Super, Lite) | no mic or speaker | USB enumeration race | unplug and replug (gguf SETUP.md:151) | Wired Lite; USB hub on CM4 shares eyes board / watch | P15, P03 |
| L-05-17 | BUG | Default audio source changes after re-plug | one event (measured) | wrong mic, quiet room | PipeWire picks camera mic | resolve node by name in code (ventunoq m1-audio.md) | Yes / yes | P03 |
| L-05-18 | BUG | PipeWire capture stalls | about every 10 s (measured, Sparky host) | speech cut outs | PipeWire capture of 16 kHz USB card | capture from ALSA, output through PipeWire (BENCHMARKS.md) | Check CM4 audio stack / yes | P03 |
| L-05-19 | BUG | PortAudio never reopens a dead stream | one error is permanent (measured) | permanent silence | library behavior | self-healing transport; 8 s watchdog (bot/services/local_audio.py) | Yes if we use PortAudio / yes | P20 |
| L-05-20 | BUG | Volume 20 dB low, resets after USB events | 20 dB (measured, ventunoq) | quiet speaker | card master control not at 100 | set like the daemon, restore each session (m1-audio.md) | Yes / yes | P02 |
| L-05-21 | BUG | Hidden helper error made a silent reply | one run, every log "success" (ventunoq README) | no sound, logs say fine | `pw-cat` has no `--raw`; stderr hidden | surface helper errors; end-to-end test with loopback | Yes / yes | P20 |
| L-05-22 | BUG | Robot interrupted herself | 14 of 14 replies (measured, ventunoq) | cuts off mid-sentence | hears own voice | mic closed while talking or moving; chip AEC | Yes / yes | PC1, P25 |
| L-05-23 | BUG | Self-interruption on external speaker | not given (docs/09) | cuts herself off | app sends mic frames unconditionally | mute for reply duration plus latency (selfhosted patch) | Yes / yes | PC1, P25 |
| L-05-24 | BUG | Motor whine read as speech | minus 18 dBFS, 98 percent confidence, 13 false visitors (measured, Lite) | wakes up for nobody | VAD hears servo noise | close mic during moves; one second of speech over a move | Yes / yes | PC7, P09 |
| L-05-25 | BUG | Motors accept commands and do not move on first launch | once per launch (claimed, HP) | no motion | startup state | stop and start cycle; numpy arrays for antennas | Yes / yes | P12, P17 |
| L-05-26 | BUG | Wedged motor bus after rapid daemon restarts | not given | goto does nothing, `ready=False` | bus state | reboot (selfhosted docs/09) | Yes / yes | P12, P20 |
| L-05-27 | BUG | Rejected move returns 200 | daemon 1.14 (read-in-docs) | gesture never plays, no error | async rejection | check `/api/move/running` and move websocket | Yes / yes | P09 |
| L-05-28 | BUG | Head snaps on app restart | 2 s goto plus 20 degree roll (read-in-docs) | startled head | choreographed `wake_up()` | enable motors then 5 s goto (patch) | Yes / yes | P12 |
| L-05-29 | BUG | Daemon sound upload lost, 404 on missing file | daemon 1.14 (read-in-docs) | silent cue | files in `/tmp` cleared on update | re-upload and retry on 404 (face_service.py) | Yes / yes | P01, P26 |
| L-05-30 | BUG | NPU model stall | 18 in 2800, about 1 in 156 (measured, VENTUNO Q) | long silence | unknown, waits in `fastrpc_wait_for_completion` | slot poll every 2 s, 12 s no-token rule, restart model only (m10-freeze.md) | Brain side / yes | P20 |
| L-05-31 | BUG | Board freezes, watchdog suspected | not given | whole board dead | `RuntimeWatchdogSec` suspected, not proven | turn it off (README) | No / watch | P24 |
| L-05-32 | BUG | Local LLM wrote tool calls as text | one build (claimed) | motors never move | model path had no tool support | enable tool calling; vLLM `--tool-call-parser hermes` (amarrmb patch README) | Brain / yes | P07 |
| L-05-33 | BUG | Small chat model says nothing after a tool call | about half the time (author, llama3.1 8B) | silent reply with a gesture | model treats tool call as full reply | prompt rule helps half the time; use a stronger model | Brain / yes | P07, PC2 |
| L-05-34 | BUG | Casual sign-off triggers sleep | recurring (docs/07) | robot folds down mid-chat | permissive tool description | remove `go_to_sleep` from tools | Brain / yes | P12, PC3 |
| L-05-35 | BUG | Voice not in allowlist silently replaced | one build | no speech, TTS 404 | hardcoded voice list | patch list or symlink (selfhosted docs/07) | Stock app only / watch | P06 |
| L-05-36 | BUG | Model leaks other-language text | short answers (claimed, Qwen2.5-VL) | wrong language | model bias | English-only line in every profile (amarrmb prompts patch) | Brain / yes | P21 |
| L-05-37 | BUG | Emotion names differ from model guesses | "happy" versus `cheerful1` (read-in-code) | no gesture | name mismatch | alias table plus suffix match (amarrmb play_emotion patch) | Yes / yes | P10 |
| L-05-38 | BUG | Intent words misheard | "la cremosa" for Lacrimosa; "reachy" not in Vosk lexicon (read) | command ignored | recognizer vocabulary | accept misheard family; match homophones (ventunoq; AWS part 3) | Yes / yes | P04, P05 |
| L-05-39 | BUG | Agent run-away and wake while busy | cap 12 model calls (read-in-code) | long loops, double wakes | unbounded loop | call budget; single worker ignores wake mid-task (AWS part 5) | Hub / yes | P07, PC5 |
| L-05-40 | BUG | Silent app crash at import | "App finished" with no trace (claimed, HP) | app never starts, no log | import errors swallowed | run import by hand; log config at start | Yes / yes | P17, P20 |
| L-05-41 | BUG | Env vars invisible in daemon subprocess | `/etc/environment` not seen (claimed, HP) | app uses stale or no address | subprocess environment | configuration file read by our host, printed at start | Yes / yes | P17, P18 |
| L-05-42 | BUG | Stale hub address broke a live demo | one demo (claimed, HP) | no connection | old IP | print config; resolve by name; discovery | Yes / yes | P18 |
| L-05-43 | RISK | Client isolation on venue WiFi | one venue (claimed, HP) | nothing connects | access point blocks device-to-device | hotspot; ping-versus-port check | Yes / yes | P18 |
| L-05-44 | BUG | Single-opener camera and mic | V4L2 and ALSA open once (read-in-docs) | "camera in use" | two readers | one broker per device over a Unix socket; depth-3 queues (thor README.md:687-748) | Yes if second consumer / optional | P14, P03 |
| L-05-45 | BUG | Tracker fights a task for the head | design (read-in-docs) | jitter, wrong pose | two writers | single writer; tracker pauses on `_busy` (NVIDIA; AWS part 10) | Yes / yes | P09, PC7 |
| L-05-46 | WORKAROUND | SDK update wiped local tweaks | one update, 1.11 to 1.15.1 (read-in-docs) | head motion back to defaults | tweaks patched inside the wheel | re-apply script; better: own the loop in our host | Yes / yes | P09, P19 |
| L-05-47 | RISK | Daemon telemetry on by default | since 1.13 (read-in-docs) | none visible | PostHog EU heartbeat | `PUT /api/telemetry` to disable | Yes / yes, conflicts with privacy rule | P19, P20 |
| L-05-48 | RISK | Face recognition too heavy on the CM4 | YuNet plus SFace (claimed) | CPU contention | CM4 compute | disabled; offload to hub | Yes / yes | P23 |
| L-05-49 | BUG | Memory exhaustion on 8 GB Jetson | 223 MB free, 2 GB swap (claimed) | OOM kills | three models plus UI | 8 GB NVMe swap, 1024 context, headless saves 0.7 GB | No / hub budget idea | P24 |
| L-05-50 | BUG | Engine overhead beyond GPU share | about 30 GB host overhead; OOM at fraction 0.65 (measured, DGX Spark) | userspace killed at boot | simultaneous bring-up | smaller fraction, fewer seqs; budget for boot storm | No / hub budget | P20 |
| L-05-51 | BUG | Weights offloaded to CPU in unified memory | 5 GB model (read-in-docs, Thor) | very slow VLM | `device_map="auto"` | pin cuda:0, fp16 (AWS part 4) | No / hub | P14 |
| L-05-52 | WORKAROUND | CPU-only pip wheels on Jetson; CUDA mismatch | ctranslate2 pip is CPU-only (claimed) | slow STT | wheel build | build from source, pinned wheels with SBOM | No / hub only | none |
| L-05-53 | WORKAROUND | GPU stack version traps | CUDA 13 vs 12.9, nvJitLink, sm_120 (read-in-docs) | import errors | container versus pip libs | `unset LD_LIBRARY_PATH`, cu129 wheels | No / hub only | none |
| L-05-54 | BUG | Stale deploy ran a phantom configuration | three tests invalid (measured, Sparky) | tests pass on old code | `rsync --relative` left stale file | hash-verify every deploy | Yes / yes | P17 |
| L-05-55 | BUG | Stray background dance loop for weeks | since 2026-10-06 (docs/09) | robot dances unprompted | PID file purged from temp dir | state in a persistent path; adopt and kill strays | Yes / yes | P13 |
| L-05-56 | WORKAROUND | Wired Lite revision without USB speaker | one unit (gguf SETUP.md:146) | no sound out | revision | output via host audio | Not our body / no | none |
| L-05-57 | RISK | Gemma license not OSI | Gemma Terms (gguf README.md:290) | none | license | check terms before shipping the model | Hub / yes | P07 |
| L-05-58 | RISK | Voice model attribution required | CC-BY-4.0 Pocket TTS (gguf THIRD-PARTY) | none | license | credit in docs | Hub / yes | P06 |
| L-05-59 | RISK | Hosted endpoints by default | NVIDIA key and ElevenLabs key (NVIDIA/HF blog) | cloud calls | setup default | Sparky removes them (swap table) | Hub / reject | P20 |
| L-05-60 | BUG | Orin build runs out of memory | needs 8 GB swap or `--parallel 2` (read-in-docs) | compiler killed | large translation units | swap during build (docs/JETPACK_7_2_SETUP.md:119-131) | No / none | none |
| L-05-61 | BUG | Dead ends on speech models | Qwen3-TTS runtime on ROCm and Blackwell (read-in-docs) | thousands of arch errors | no device code | Kokoro instead | No / hub | P06 |
| L-05-62 | LESSON | Integration took days, the AI worked first try | days versus one try (claimed, HP) | n/a | body is the hard part | spend effort on body tests | Yes / yes | route A |
| L-05-63 | LESSON | Log both ends; count audio frames received | one 2-day hunt (read-in-docs, sts-pipeline docs/04) | server says connected, nothing happens | audio path not sending | hub counter visible on page | Yes / yes | P20 |
| L-05-64 | LESSON | Short turns, one sentence, no markdown | prompt text (read-in-code) | none | spoken output | system prompt rules (NVIDIA settings.yaml) | Brain / yes | PC2 |
| L-05-65 | LESSON | Reasoning text must not be spoken | `<think>` blocks (read-in-code) | robot reads its reasoning | reasoning model | strip before TTS; thinking off (AWS, HF blog) | Brain / yes | P07 |

Recurring small issues across projects (3 or more): silent or zero mic (L-05-13 to 16), echo and self-interruption (L-05-22, 23, and Sparky gate mode), volume reset (L-05-20), tool calls without speech (L-05-32, 33), model server stalls or cold start (L-05-5, 30), unwritten network assumptions (L-05-41 to 43).

## Changes to our plan

- **Route A (local brain section):** add a hub requirements list: one `/v1/realtime` endpoint, 16 kHz audio, WAV header read for reply rate, streamed first chunk, warmup and a ready flag, tool-parser support, slot-watch stall detector, memory budget file. Proof: a stand-in server logs the events the CM4 sends, then `scripts/verify.sh robot-link` against it; pass if one turn reaches first audio in 2.5 s or less at the 95th percentile on the real robot over Wi-Fi.
- **P03 and P25:** add a "mic is silent" diagnostic: read the audio chip's DSP parameters and firmware, check the udev nodes, then unplug USB, then firmware 2.1.4. Proof: with the DSP stall reproduced or faked, the diagnostic prints a named cause in 10 s; a real capture after the fix has RMS above 5e-4.
- **P03:** resolve the capture device by name, never by default, and test after a replug. Proof: replug the audio USB, then `verify.sh robot-mic` still reads the Reachy chip, not the camera mic.
- **P09 and PC7:** state the single-writer rule and test it; add "close the mic during a move" with the full-second rule. Proof: 60 s of repeated moves in a quiet room produce zero false speech events; move calls return a failure when the daemon rejects them (checked through `/api/move/running`).
- **P09 (new sub-item):** measure the CPU cost of a 100 Hz loop with skip-if-unchanged on the CM4 before copying NVIDIA's controller. Proof: top shows the host under 15 percent of one core at idle and 30 percent while tracking, with `/api/state/full` sampled at 50 Hz showing no gaps over 40 ms.
- **P01 and P06:** adopt the output buffer rules: 100 ms device buffers, about 300 ms pre-roll, pause rather than feed silence. Proof: 20 replies with the GPU box loaded show no gap over 150 ms inside a sentence.
- **P07:** a per-wake call budget (12 calls), an alias table for emotion names, and a test that a tool call and speech arrive together. Proof: T1 run with a fake model that returns a tool call with no text; the host plays one default spoken line.
- **P18:** add client-isolation detection (ping answers, port does not) and a startup line that prints the hub address. Proof: block the port only; host says so within 15 s.
- **P20:** a stall detector that watches the brain's progress, not the reply, with a 12 s limit and a spoken fallback. Proof: SIGSTOP the stand-in brain mid-turn; the robot speaks the fallback within 15 s and recovers after restart.
- **P24:** keep the CM4 health reader; add an entry to record any temperature seen during a 30-minute conversation soak because no project reports one. Proof: log CPU temperature and throttle flags every 5 s for 30 minutes; pass if no throttle and the peak is recorded in the result file.
- **P19 and P20:** check the daemon's telemetry setting on our robot and turn it off in our install. Proof: `GET /api/telemetry` returns disabled after boot.
- **New entry N-05-01 (host memory and CPU budget with the brain remote):** measure what the CM4 uses while it only does mic, speaker, camera and motion, with the brain on the hub. Proof: free memory above 1.5 GB and one core free during a 10-turn script.Pollen issue 845
Eleven efforts put the Reachy Mini brain on a nearby GPU. Only two used the Compute Module 4 body over the LAN, and they land at 2.5 to 3.5 s. Warm all-on-board Jetson loops reach 1.34 s. Recurring faults: dead mics, USB resets, memory budgets, motor noise heard as speech.

## Projects reviewed

| Project | Link | Verdict | One line |
|---|---|---|---|
| NVIDIA reachy-mini-jetson-assistant and Jetson AI Lab tutorial | [NVIDIA repo](https://github.com/NVIDIA-AI-IOT/reachy-mini-jetson-assistant), [Jetson tutorial](https://www.jetson-ai-lab.com/tutorials/reachy-mini-jetson-assistant) | ADAPT | Whole loop on an 8 GB Orin Nano, single-writer 100 Hz motion controller; wired Lite only |
| amarrmb/reachy-mini | [amarrmb repo](https://github.com/amarrmb/reachy-mini) | ADAPT | The one repo where the robot's own board does I/O and a LAN GPU box does STT, TTS and LLM |
| dwain-barnes/reachy-mini-gguf-assistant | [gguf repo](https://github.com/dwain-barnes/reachy-mini-gguf-assistant) | WATCH | Fork of NVIDIA's; one audio-native Gemma model replaces STT; Gemma terms are not OSI |
| jimenezcarrero/reachy-ventunoq | [ventunoq repo](https://github.com/jimenezcarrero/reachy-ventunoq) | ADOPT lessons | Best bug record: dead mic, motor whine, NPU stalls, a watchdog |
| FyrbyAdditive/Sparky | [Sparky repo](https://github.com/FyrbyAdditive/Sparky) | ADAPT | Cloud-to-local swap table, audio buffer design, per-stage benchmark log |
| abonillabeeche/reachy-mini-selfhosted-realtime | [selfhosted repo](https://github.com/abonillabeeche/reachy-mini-selfhosted-realtime) | ADAPT | Wireless CM4 to a GPU cluster over the realtime WebSocket; closest to our route A |
| kamjin3086/reachy-mini-sts-pipeline | [sts-pipeline repo](https://github.com/kamjin3086/reachy-mini-sts-pipeline) | WATCH | AMD Strix Halo, 0.97 s steady state, honest debug record; robot is a Lite on a Mac |
| HP, NVIDIA, HF, Pollen blog | [HP post](https://huggingface.co/blog/curtburk/reachy-voice-agent) | ADOPT lessons | CM4 posts audio to a GB10 box; the failure list is the value |
| AWS Strands on Jetson Thor series | [part 5](https://builder.aws.com/content/3KSJnrk4fvddSZLTAZIC4HBjT8R/reachy-mini-x-strands-agent-on-jetson-thor-part-the-voice-assistant-loop-wake-look-speak), [Thor repo](https://github.com/chiwaichan/chiwaichan-reachy-mini-strands-agent-jetson-thor) | ADAPT | Per-wake agent, single camera and mic owner, call budget |
| Seeed wiki local voice LLM | [Seeed guide](https://wiki.seeedstudio.com/local_voice_llm_on_recomputer_jetson_for_reachy_mini/) | REJECT | Push-to-talk, no numbers, model mismatch in its own steps |
| NVIDIA and HF "brings agents to life" | [NVIDIA post](https://huggingface.co/blog/nvidia-reachy-mini) | WATCH | Routing idea is useful; default setup calls hosted endpoints |

How I read: README and docs, then code where it mattered, then issues. Labels used below: read-in-code, read-in-docs, claimed (author states it, no evidence in the repo), measured (author shows a log or script), unknown. I ran nothing. Of the 14 AWS parts I read 1, 2, 3, 4, 5, 10, 11 and 12 as pages; 6 and 13 only by title; 7, 8, 9 and 14 only through the repo README, which documents the same features.

## End-to-end latency per stage

All hardware is named. "Brain" is the machine that runs STT, LLM and TTS. None of these numbers is ours; none was reproduced.

| Build (brain hardware, robot body) | VAD or end of turn | STT | LLM first token or chunk | TTS first audio | End of speech to first sound | Label |
|---|---|---|---|---|---|---|
| NVIDIA Jetson assistant (Orin Nano 8 GB, wired Lite), software only, warm median of 3 | Silero 26 ms | 444 ms | 206 ms | 595 ms compute | 1.07 s first audio ready, 1.34 s complete; excludes mic, speaker, camera, motion | measured by authors (README.md:289-300) |
| Same, live human turn with camera and VLM | not stated | 0.5 s | VLM 1.8 s | not stated | 2.1 s total VLM time; ten camera requests 1.52 to 1.76 s | measured by authors (README.md:301-303) |
| gguf-assistant (Orin Nano Super 8 GB), audio sent straight to Gemma 4 E2B | not stated | none | text 794 ms; spoken WAV 1.19 s; spoken plus frame 1.6 s | 24 kHz client returned real audio, time not given | no full turn measured; README says "No latency table yet" | measured over SSH, no live mic (README.md:109-155) |
| ventunoq (Arduino VENTUNO Q, 16 GB, NPU) | not stated | language ID by Whisper about 0.5 s | Gemma 4 E4B 10.5 tok/s decode, 370 tok/s prompt | Piper 4 to 10 times real time | about 4.4 s | claimed for real visitors (README.md "How a sentence travels"); decode rates in lab-notebook/m6-models.md |
| Sparky (two DGX Sparks, Lite on USB to a bot host) | local Silero plus smart-turn | streaming, interim results | agent TTFT 172 ms, router 130 ms; chitchat first chunk 0.41 s median after speculative start | Kokoro 402 ms | about 0.85 s estimated | measured with scripts/bench.py, sum is an estimate (deploy/BENCHMARKS.md) |
| selfhosted-realtime (DGX Spark cluster over WiFi, wireless CM4 body) | 150 to 600 ms STT plus turn detection | included | 1.2 to 1.3 s first chunk | 1.3 to 1.5 s remaining text plus TTS | 3.3 to 3.5 s to full audio ready | author's runbook, no script (docs/09-infrastructure-and-runbook.md) |
| sts-pipeline (Strix Halo, Lite via Mac) | not stated | 0.085 s | 0.05 s steady, 16.97 s cold | 0.84 s steady, 12 to 14 s cold | 0.97 s steady, about 29 s cold | measured with scripts/bench_sts_pipeline.py (docs/03:104-107) |
| HP blog (HP ZGX Nano GB10, wireless CM4) | 1 s chunks, 3 silent chunks, so +3 s on every utterance | Whisper | Llama 3.1 8B AWQ on vLLM | Piper | under 2.5 s, no per-stage table | claimed |

Reading the table: the two builds that put a CM4 body on a LAN (selfhosted-realtime, HP) land at 2.5 to 3.5 s. Every sub-1.5 s result had the microphone on the brain's own box or a wired Lite. The robot link is not what costs the time; end-of-turn detection and the first LLM chunk are (3 s of silence rule in HP; 1.2 s first chunk in selfhosted-realtime). Our P06 budget (1.5 s median, 2.5 s 95th percentile) is reachable only with a streaming first chunk and a short quiet wait.

## Memory, swap and thermal numbers

| Hardware | Budget facts | Label |
|---|---|---|
| Jetson Orin Nano 8 GB | 7.6 GB usable unified memory; VLM 2.2 GB as Q4_K_M versus 6.6 GB at FP16; 223 MB free with 2 GB swap in use at baseline; headless saves 0.7 GB; 8 GB NVMe swapfile "required" | Jetson AI Lab tutorial (claimed), SETUP.md:103-114 (read-in-docs) |
| Same, VLM tuning | 1024-token context, BATCH=128 UBATCH=128, prompt-cache RAM limit 0 to leave memory for CUDA STT and TTS | README.md:127, 305 |
| Orin Nano Super 8 GB, two GGUF models | 4.0 GiB GPU, 6.8 GiB total, 0.6 GiB headroom; context never above 2048; dropping the torch import for Silero would free about 0.6 GiB; Pocket TTS on CPU costs about 19 s a sentence | gguf README.md:178-216, docs/FORK_PLAN.md item 7 |
| VENTUNO Q, 16 GB | 2.7 GB available with the whole stack running; 1.0 GB when an idle TTS server stayed up, below their 1.5 GB floor; speech-to-speech venv 1.6 GB; models 5.7 GB | lab-notebook/m6-models.md:50, m1-s2s.md:21-26 (measured) |
| Jetson Thor | Cosmos Reason 2 2B about 5 GB; weights pinned to cuda:0 in fp16 | AWS part 4, docs/local-models.md |
| DGX Spark (Sparky) | engine carries about 30 GB host overhead beyond its GPU fraction; OOM at fraction 0.65 with a simultaneous start; trimmed to 0.38 and the engine went from 100 GB to 80 GB, swap zero | deploy/BENCHMARKS.md (measured) |
| Reachy CM4 body | face recognition (YuNet plus SFace) "too heavy alongside the daemon on the CM4" so disabled; plan figure of 2.4 GB and 2.5 cores free is ours | selfhosted-realtime docs/09; plan route section |

Thermal: no project in this cluster reports a temperature or throttle event. NVIDIA's tutorial says thermal and power mode are not covered; the gguf setup.sh only prints a tip to run `nvpmodel -m 2` and `jetson_clocks` (setup.sh:190-191). ventunoq has a "hot" LED face (docs/img/led-hot.gif) but I did not find what drives it. Treat thermal as unknown for all of them. Our P24 stays the only plan item that measures it.

## NVIDIA reachy-mini-jetson-assistant and the Jetson AI Lab tutorial

**What it is.** Apache-2.0, 46 stars, last push 2026-11-14. A voice and vision assistant for a Reachy Mini Lite wired by USB to a Jetson Orin Nano 8 GB. Everything runs on the board; no network.

**How it works.**
- Models: faster-whisper small.en on CUDA fp16, a llama.cpp server with Gemma 4 E2B Q4_K_M (README Quick Start) or Cosmos-Reason2-2B, Kokoro on ONNX CUDA, Silero VAD, YuNet face detection (config/settings.yaml, read-in-code).
- Audio: 16 kHz, 2 channels, 32 ms chunks, 600 ms silence ends an utterance, 250 ms lookback, utterances under 0.8 s dropped, WebRTC echo cancellation on (config/settings.yaml audio and vad).
- TTS chunking: first chunk after 3 words, later chunks up to 8 words (tts section).
- Robot: SDK in `no_media` mode so the app owns camera and audio; `automatic_body_yaw: false`; antenna rest bias of about 10 degrees to stop idle gearbox shake (reachy section).
- Motion: one thread, `motion-100hz`, is the only writer of motor targets (app/movement_manager.py:4, 28-29, 95). Face tracking runs at 15 Hz and sets targets; the controller smooths them each tick (factor 0.38, send threshold 0.25 degrees, settled threshold 0.40 degrees, lines 29-31). A Pollen recorded move layers on top; tracking keeps priority and the gesture is scaled down to 55 percent at the edges of tracking range (lines 308-318). Final body yaw is clamped to 50 degrees (line 34).

**Findings.**
- The single-writer pattern solves two known fights (tracker versus gesture, and gesture versus idle). It maps to our "one writer" rule in P09 and PC7. Evidence: movement_manager.py:4-8.
- The motion loop skips sends when nothing changed (lines 270-282). That is a CPU saver we want on a CM4.
- Build is the cost: a patched ONNX Runtime and a source-built CTranslate2 because the pip wheels are CPU-only on Jetson. The repo ships a SBOM and checksums (packaging/releases/...). This is Jetson-specific and does not apply to us.
- udev rule in the tutorial matches vendor `2e8a`, product `000a`, mode 0666, symlink `/dev/reachy_mini`. Sparky, ventunoq and the AWS series match different ids (`1a86:55d3` motor serial, `38fb:*` audio and camera). The ids differ across hardware revisions; do not copy one rule. Unknown which revision NVIDIA's author owned.
- Issue [#3](https://github.com/NVIDIA-AI-IOT/reachy-mini-jetson-assistant/issues/3): a user got the assistant running against a wireless CM4 with the daemon's WebRTC media proxied through a locally built GStreamer 1.28.2 (see also [pollen-robotics/reachy_mini#1062](https://github.com/pollen-robotics/reachy_mini/issues/1062)). An NVIDIA collaborator replied that only the wired Lite is validated and a WebRTC camera and audio backend is not implemented. The issue is open.
- Issues #1 and #2 are install failures (pygobject build deps, flashed Jetson missing JetPack). Both closed.

**Problems and fixes.** CPU wheels on Jetson; OOM during compile (needs 8 GB swap, or `--parallel 2` without it, docs/JETPACK_7_2_SETUP.md:119-131); `LD_LIBRARY_PATH` must include `~/.local/lib` or CTranslate2 cannot find CUDA (tutorial); `dialout` group change needs a reboot (SETUP.md:81-97); a port 8090 or `/dev/video0` still held by an old process (tutorial).

**Take.** ADAPT the single-writer controller shape, the skip-if-unchanged send, and the layering rule. WATCH the wireless issue. REJECT the Jetson build chain. Code quality: tests exist (pytest.ini, tests dir not read in full), three agent skills for setup, deploy and debug.

## amarrmb/reachy-mini

**What it is.** Apache-2.0, 4 stars, one commit (2026-05-01). About 400 lines on top of amarrmb/jetson-assistant (not read; a separate repo). Two topologies: embodied (robot's own board does I/O, Jetson Thor does inference) and standalone (Jetson does everything, robot is a WebSocket motion endpoint). Nine motion tools and five character profiles.

**How the robot talks to the GPU box (embodied, read-in-code).**
- The orchestrator runs on the robot's own board. configs/pi-orchestrator.yaml: STT and TTS go to a remote `jetson-assistant serve` on port 8080; the LLM call goes directly from the robot to a vLLM OpenAI-compatible endpoint on port 8001, because the server's chat endpoint does not pass tools yet (lines 12-20).
- Handoff of the sound card and camera: `scripts/run-on-pi.sh` calls the daemon's `POST /api/media/release` before starting and `POST /api/media/acquire` on exit through a trap (lines 28-42). The mic is then read directly from `hw:0,0`, because the daemon's `reachymini_audio_src` node "is dead silent unless the daemon's own capture pipeline is producing" (config comment).
- Playback goes through the daemon's shared dmix node `plug:reachymini_audio_sink` so two processes can play; the board's default ALSA PCM is exclusive (run-on-pi.sh lines 54-60).
- Turn tuning: WebRTC VAD aggressiveness 3, `silence_timeout_ms: 250`, `max_listen_time_s: 5.0`, `echo_grace_s: 0.4`, barge-in on with RMS threshold 0.15, always listening with no wake word, LLM tokens streamed so TTS starts early.
- Wire shape from the fork patch (local-fork-patches/local_audio.py): STT is a multipart POST of a WAV with an 8 s total timeout (lines 279-283); TTS is a JSON POST that returns a WAV, resampled to the app's 24 kHz output, 15 s timeout (lines 412-429). So the robot-to-box protocol is plain HTTP with whole-utterance WAV bodies, not a stream.

**Findings.**
- The patch README says the board's CPU is far too slow for local speech: distil-whisper over 170 s for a 2 s clip and Kokoro "8x real-time" (local-fork-patches/README.md). The slowdown wording is ambiguous; I read it as eight times slower than real time. Claimed, no log. The README calls the board a Pi5; Pollen and our own AGENTS.md say the wireless body has a CM4. Treat the hardware label as unverified.
- The fork's local LLM path ignored tools: the model wrote `(play_emotion("happy"))` as text and motors never moved. Fix: wire tool calling; vLLM needs `--enable-auto-tool-choice --tool-call-parser hermes` (README, docker-compose.thor-serve.yml:41-46). The same patch adds an English-only constraint (Qwen2.5-VL leaked Chinese in short answers) and an alias map from "happy" to Pollen names like `cheerful1`. Our P10 and P07 need the same alias table.
- vLLM on Thor takes about 5 minutes to load and may restart once from CUDA graph memory; `gpu-memory-utilization 0.3`, `max-model-len 4096` (compose file).
- No issues, no tests for the orchestrator beyond tests/test_e2e.py and tests/test_motion_manager.py (names only; not read). No latency number is reported.

**Take.** ADAPT: the media release and acquire handoff, direct `hw:0,0` capture, the shared dmix playback node, and whole-WAV HTTP as a baseline protocol. REJECT: running a Python orchestrator that duplicates the daemon app; our host is the app. Flag: the license is Apache-2.0 but the project depends on jetson-assistant, which I did not review.

## dwain-barnes/reachy-mini-gguf-assistant

**What it is.** Apache-2.0 fork of NVIDIA's repo (fork point `4a029df`, FORK.md), one author, pushed 2026-09-01. Replaces faster-whisper, Cosmos and Kokoro with two GGUF models on llama.cpp: Gemma 4 E2B (UD-Q2_K_XL plus an mmproj that handles both image and audio) and Pocket TTS on a `llama-tts-server`.

**Findings.**
- Audio-native turn: one `/v1/chat/completions` message with an `input_audio` part and an `image_url` part, 16 kHz mono 16-bit WAV in base64 (docs/FORK_PLAN.md items 1-2). Phase 0 passed on real hardware. The idea avoids transcription error, but the reply to a typed transcript chip is produced after the answer by asking the model again, a design that yields to the next utterance (README.md:84-96).
- Measured on an Orin Nano Super: 27 s to load both models, 794 ms text first token at 12.5 tok/s, 1.19 s first token for spoken WAV, 1.6 s for spoken plus frame, and a distractor test showed the model ignoring a frame when asked a maths question (README.md:109-130).
- Hardware revision notes worth keeping (SETUP.md:129-154): the mic array enumerates under the camera's USB name (`38fb:1002`, listed as "Reachy Mini Camera"); this unit exposes no USB speaker at all; the audio interface sometimes fails to enumerate on first plug and a second plug fixes it, called a USB enumeration race.
- Unmeasured: the post-reply transcript pass, barge-in, the live mic and speaker path in that phase. The README says so itself.
- Risks: Gemma terms are not OSI (README.md:290); Pocket TTS is CC-BY-4.0 so attribution is required; the pinned llama.cpp commit `9f0d017` is asserted at start (FORK_PLAN item 6), which is brittle but honest. Zero stars, no issues.

**Take.** WATCH audio-native models. For us they would remove an STT stage but also remove the transcript that conduct rules and logs (PC3, PC6) read. REJECT for now. ADAPT the "drop caches before each CUDA load" and "health-gate each server in a strict start order" practices if our hub starts several model servers.

## jimenezcarrero/reachy-ventunoq

**What it is.** Apache-2.0, one commit (2026-11-01), by a Claude Code-assisted build. A Reachy Mini Lite character ("Calabacita") whose whole mind runs on one Arduino VENTUNO Q (16 GB, NPU): Gemma 4 E4B on the NPU, Hugging Face speech-to-speech unmodified, Whisper for language, Piper for speech, a 2 fps person detector, and an LED matrix on the board's microcontroller for the face. Privacy rules are strict: nothing stored, nobody recognized (README "Privacy").

**The mic fix, in order (lab-notebook/m1-audio.md, hardware-tested).**
1. First capture returned exact digital zeros (minus 180 dBFS) before, during and after playback.
2. The SDK's udev rule was missing; USB control reads failed with EACCES. Installing it let the board's control reads work.
3. Reading the audio chip showed every DSP servicer read failing ("Read attempt exceeds 100 times", status 64 then 68) while the application servicer answered. Firmware 2.1.2.
4. Power-cycling the robot did not help because the audio board is powered over USB; unplugging the USB cable did. After that all DSP reads worked and the mic read minus 27 dBFS in a noisy room.
5. After the re-plug, PipeWire picked the camera microphone as default source. Lesson: never rely on the default source; resolve the node by name in code.
6. Software recovery was written (tools/audio_recover.py: chip reboot, then USB port reset, about 5 s each, tested). Firmware 2.1.4 ("mic silent after usb reset") was prepared as the root-cause fix (m5-firmware-steps.md): `dfu-util` from the SDK's bundled file, sha256 listed, rollback to 2.1.2 documented, 2.1.4 adds 6 dB input gain.
7. Speaker volume was 20 dB too low until the card's master PCM control was set to 100 percent the way the SDK daemon does at start; the volume resets after any USB event so the app restores it each session.

**Other findings (README "Things that went bump in the night", measured on hardware).**
- Motor whine at about minus 18 dBFS read as speech with up to 98 percent confidence; 13 false visitors in an empty dark room, all right after a move. Fix: close the mic during a move and demand a full second of speech over a move (tools/live_talk.py).
- The robot interrupted herself 14 times in 14 replies by hearing her own voice; first voice ran at 0.8 times real time so stories stopped mid-word; switched to Piper at 4 to 10 times real time.
- A helper process failed silently: `pw-cat` 1.0.5 has no `--raw`, the player quit at once with its error hidden, and every log said conversation succeeded.
- The NPU model stalls: 18 in 2800 requests, about 1 in 156; /health stays ok, 0 percent CPU, threads wait in `fastrpc_wait_for_completion`. Slot polling every 2 s with a 12 s no-token rule cut recovery from 135 s to 33 s, and only the model restarts while her voice and session stay up; she covers with riddles (lab-notebook/m10-freeze.md). Root cause unknown.
- A hardware watchdog (`RuntimeWatchdogSec`) was suspected of board freezes and removed (README table).
- Vendor docs disagreed with the device tree on the side button GPIO (69 versus 79) and neither worked at first (README).
- Model choice: LFM3 was fastest (26.8 tok/s) but looped; Gemma 4 E4B at 10.5 tok/s won on quality; Catalan needed a Whisper language pass (README).
- Whisper wrote "la cremosa" for "Lacrimosa", so the intent pattern accepts the misheard family (README).

**Take.** ADOPT as lessons for P03, P25, P20, P24. The deliverable is a short diagnostic procedure: if capture is all zeros, read the chip's DSP parameters before blaming cables, then unplug USB, then check firmware 2.1.4. ADAPT the "close the mic while moving" gate into PC7 and P09. The stall-detector pattern (watch the work slot, not the response) belongs on the hub's brain server (P20).

## FyrbyAdditive/Sparky

**What it is.** Apache-2.0, one author, 117 animations, pushed 2026-07-10. A fully offline fork of NVIDIA's brevdev reference on two DGX Sparks ("magi" for speech and search, "shodan" for all LLM work) linked by 200 GbE. The robot is a Lite on USB to a bot host (a DGX Spark, or a Mac or Linux machine on the same LAN running Sparky.app).

**Cloud-to-local swap table (README, read-in-docs).**

| Capability | Upstream (cloud) | Sparky (local) |
|---|---|---|
| Speech to text | ElevenLabs | Nemotron streaming ASR NIM plus sortformer diarization |
| Text to speech | ElevenLabs | Kokoro-82M, 67 voices |
| Agent, chat, vision | Nemotron text plus VLM, hosted | one multimodal Qwen3.6-35B-A3B NVFP4 with multi-token prediction on vLLM |
| Router | phi-3-mini, hosted | same Qwen engine, prefix-cached, plus deterministic pre-routes |
| Wikipedia tool | wikipedia.org | offline txtai index, about 9 GB |
| Web search | none | self-hosted SearXNG, off by default, panel toggle |

**Findings (deploy/BENCHMARKS.md, measured by the author unless stated).**
- Audio path rules that came from failures: PortAudio never reopens a dead stream after one host error, so a self-healing transport was written (bot/services/local_audio.py); PipeWire capture of the Reachy 16 kHz USB device stalled about every 10 s while raw ALSA capture never failed, so the mic is read straight from ALSA and only output goes through PipeWire (deploy/pipewire/51-reachy-output-only.conf pins the card profile).
- Output buffering that finally stopped stutter: 100 ms device buffers, 300 ms pre-roll per utterance, pause the stream after 1 s idle and never feed silence (a feeder that fills gaps also fills mid-sentence gaps). If stutter returns, move TTS off the machine with the robot; the cost over the link is about 1 ms.
- Echo handling is `ECHO_MODE=gate`: mic silenced while the robot speaks, no barge-in (.env.template:48-50). Honest and simple.
- Speculative chitchat: start the chat answer while the router is still classifying, cancel the loser: first chunk 1.08 s to 0.41 s median. Movement requests skip the router (saves 130 ms or more). Vision prefetches the camera frame at speech onset, so grab and encode leave the critical path.
- Memory: the engine needs about 30 GB host overhead beyond its GPU share; sizing it to fit boot storms, not steady state, avoided a userspace OOM.
- Process lesson recorded: `rsync --relative` silently left a stale main.py and three "staged tests" ran an old configuration; hash-verify every deploy.
- Face tracking: YuNet at about 8 fps on the camera, plus voice direction read from the XVF3800 chip over USB so the head turns toward a voice before a face is seen (README). udev rule uses `1a86:55d3` and `38fb` with mode 0666 (deploy/udev/99-reachy-mini.rules).

**Take.** ADAPT the output buffer design for the body's playback (P01, P06), speculative start and router bypass for the hub (P07), and the deploy hash check for our scripts. Wire the swap table into the hub requirements list below. Risk: an NVIDIA hosted-endpoint default upstream; Sparky removed it. Not tested on a CM4.

## abonillabeeche/reachy-mini-selfhosted-realtime

**What it is.** Apache-2.0 license file (the index says "other"), one commit, pushed 2026-12-09. The nearest thing to our route A: Pollen's conversation app on a wireless CM4 in its realtime mode, pointed at a self-hosted Hugging Face speech-to-speech server over `ws://<node>:31765/v1/realtime`, with a hybrid text LLM plus out-of-band VLM for the camera tool.

**Architecture (read-in-docs).** Robot daemon plus app on the CM4; WebSocket to the s2s pod (Parakeet TDT for speech, Smart Turn v3.2 for end of turn, then a chat-completions LLM, then Kokoro). The camera tool `robot/external-tools/camera_vlm.py` posts a frame to a vLLM VLM and returns text, so the chat model never sees an image and the VLM never sees a tool schema. Current live state: Qwen3-Next 80B FP8 on vLLM for chat, Qwen2.5-VL 7B for vision, on a multi-node RKE2 cluster (docs/09).

**Findings.**
- Latency on the real CM4 body over WiFi: 3.3 to 3.5 s, split in the table above (author's number, docs/09).
- Problems on the robot, with fixes (docs/07 and docs/09):
  - The app forwards every mic frame to the server with no echo suppression. With an external speaker that causes self-interruption. Patch `huggingface_realtime-mic-echo-gate.patch` mutes the mic for the reply audio duration plus a hardware latency constant.
  - The app's voice allowlist held only Qwen3-TTS names and silently replaced Kokoro voices with a missing one, so TTS 404ed and nothing was spoken. Patch `config-kokoro-voices.patch`, or symlink the voice file.
  - `wake_up()` is a choreographed 2 s move with a 20 degree roll each way and a sound; the head snapped on every app restart. Patch uses `enable_motors()` then `goto_target(INIT_HEAD_POSE, duration=5.0)`.
  - Rapid daemon restarts wedged the Dynamixel bus (motors enabled, goto does nothing, `ready=False`); only a reboot fixed it.
  - Daemon 1.14 rejects a move while another runs; over REST the call still returns 200 with an id and the rejection shows only on the move websocket. Check `/api/move/running`.
  - `play_sound` returns 404 for a missing file since 1.14, and uploaded sounds in `/tmp/reachy_mini_sounds` vanish on a daemon update.
  - SDK updates overwrote their motion tweaks because the tweaks patch files inside the wheel; a re-apply script exists (`robot/reapply-sdk-tweaks.sh`).
  - After a reboot, `check_reachymini_asoundrc()` can move audio back to the built-in speaker; DAC volume can also reset.
  - Daemon telemetry (PostHog EU) is on by default since 1.13 and has a PUT endpoint to turn it off (docs/09). That conflicts with our "nothing leaves the home" rule and should be checked on our own robot.
  - A small chat LLM treats a tool call as a whole reply and says nothing; the `go_to_sleep` tool was triggered by casual sign-offs and had to be removed from the tool list.
  - Stray "Happy mode" dance loop ran for weeks because a PID file lived in a temp directory that macOS purges.
  - Face greeting (YuNet plus SFace on the CM4) was too heavy beside the daemon, so it is disabled.
- Dead ends: the `faster-qwen3-tts` backend failed on Blackwell with thousands of "no device code for arch 750" lines; Kokoro worked. pip's CUDA 13 torchaudio versus CUDA 12 container; `hf-xet` anonymous 401s (docs/07 section 1 to 3). All are server-side and do not touch our body, but they show how fragile a bundled GPU stack is.

**Take.** ADAPT as the first stand-in server design for route A: the event set is the OpenAI-realtime shape, so one hub endpoint serves stock chat app and later our host. ADOPT the echo-gate idea, the slow wake, and the "check `/api/move/running`" rule for P09 and P12. Their code patches live inside Pollen's wheel and are fragile; do not copy that technique, since our host owns its loop. Unreviewed risk: the repo holds example robot credentials by convention (`root` is Pollen's default per docs/09); I found no secrets in the tree.

## kamjin3086/reachy-mini-sts-pipeline

**What it is.** The index flags the license as "other"; the LICENSE is CC-BY-4.0 for docs and scripts, third-party code keeps its own terms. Two days of free time on AMD Strix Halo (gfx1151, ROCm 7.13) running Paraformer-zh, Gemma 4 E4B on llama-swap and lemonade, Qwen3-TTS and DeepFilterNet, behind the same `/v1/realtime` WebSocket on port 8765. The robot is a Lite controlled from a Mac, not a CM4.

**Findings.**
- Steady-state perceived latency is STT 0.085 s plus LLM 0.05 s plus TTS 0.84 s, about 0.97 s; cold start is about 29 s, dominated by TTS CUDA graph capture (12 to 14 s) and model load (about 17 s). A warmup request after server start moves that off the user (docs/03:81-113, 259-292). Seven LLMs were compared; the NPU-backed ones were slower.
- Debug record (docs/04): the server logged a client connect and then nothing for speech. The cause was a combination: the audio path on the Mac side never sent mic data to the WebSocket, so VAD never fired; CPU-only Kokoro made it feel dead; Qwen3-TTS failed on ROCm without a special wheel. They fixed it in a fork of the app and did not find one bug. Lesson for us: log both ends, and show an "audio frames received" counter on the hub endpoint.
- Real fixes are all toolchain: HSA override breaks ROCm 7.13; deepfilternet needs a torchaudio shim; numpy pinned at 1.26.4; `speech_to_speech/paraformer_handler.py:56` calls an MPS function unconditionally (README known issues).
- Disabled live transcription in production so partial Chinese subtitles are not sent to the LLM as repeated user turns (README).

**Take.** WATCH. Take the cold-start warmup rule and the "perceived latency is a sum of three stage numbers" framing for our bench. Do not copy the toolchain. Copying CC-BY text is allowed with attribution; we should not need to.

## HP, NVIDIA, Hugging Face and Pollen: "Building a Fully Local Voice AI Agent on a Reachy Mini"

**What it is.** A blog post (2026-04-06) by HP, NVIDIA, Hugging Face and Pollen staff. A Reachy Mini on its CM4 posts microphone audio to an HP ZGX Nano (GB10, 128 GB unified memory) running Whisper, Llama 3.1 8B AWQ on vLLM, and Piper in one Docker container. License of any code not stated.

**Protocol and format (read-in-docs).** `POST /process` over HTTP on the LAN; the reply is a WAV. Capture with `arecord -D reachymini_audio_src -f S16_LE -r 16000 -c 2 -t raw`, stereo because mono failed on this hardware. Chunking: 1-second chunks, speech starts when RMS passes 400 on 16-bit PCM, stop after 3 silent chunks, send the accumulated buffer as one body. Playback: float32 arrays through `push_audio_sample()`. Port, headers and error handling are not given. Silence detection alone adds about 3 s to every turn; startup is about 2 minutes to greeting, plus about 15 s of motor priming.

**The list of failures.** The post does not number eight lessons cleanly; the problems it names are:
1. The SDK's GStreamer device monitor could not see the mic inside the daemon's subprocess (the arecord workaround above).
2. Motors accepted commands and did not move on first launch; a start, stop, wait, start cycle fixed it; numpy arrays for antennas worked better than lists.
3. Variables in `/etc/environment` were invisible to the app in the daemon's subprocess; they patched the server address into the app source with `sed` and call that fragile.
4. Apps that failed at import logged "App finished" with no traceback; they ran the import by hand in the apps venv over SSH.
5. A stale server address broke the GTC demo; fix: log every config value at startup.
6. Venue WiFi had client isolation that blocks device-to-device traffic; they used a mobile hotspot.
7. Network assumptions are the most common failure of a multi-device demo.
8. Robot integration took days; the AI pipeline worked first try.

**Take.** ADOPT lessons 1, 4, 5, 6 and 7 for P18, P20 and P17: a startup line that prints the hub address, a link check that says "client isolation" if the hub answers ping but not the port, and a visible import failure. REJECT the 1-second chunk plus 3-silence rule: it costs 3 s a turn and our PC1 asks for 700 ms start.

## AWS Strands Agent on Jetson Thor series (Chiwai Chan, 14 parts)

**What it is.** A series and repo (license not stated in the repo files I listed; the index lists none) driving a Lite through a Strands agent on a Jetson Thor. Default brain is `nemotron-3-nano:30b` on Ollama (so $0 and offline), Bedrock Nova 2 Lite is opt-in. Vosk wake word, Piper speech with espeak-ng fallback, Cosmos Reason 2 2B for vision (docs/local-models.md).

**Findings.**
- Daemon launched with `--no-media --no-wake-up-on-start` so the controller owns the head and the mic stays free for `arecord` (parts 3 and 5). Audio is raw 16 kHz mono signed 16-bit read in 4000-byte chunks; Vosk `vosk-model-small-en-us-0.15` is about 40 MB on CPU; "reachy" is not in Vosk's lexicon so the match is on homophones `reachy, reach, richie, ritchie, reachie, reaches`, scanning partial results too (part 3).
- A new agent is built per wake and destroyed afterward, so idle cost is zero; a `ModelCallBudget` hook caps model calls at 12; one worker thread owns the head and a wake heard mid-task is ignored; backlog audio is dropped by restarting the mic (part 5).
- Camera and mic media bus (README feature 16): one broker owns each single-opener device and republishes over a Unix socket; wire format is a 4-byte length then `[seq u64][ts f64][body]`; camera publishes 640x480 JPEG at 30 fps, mic publishes 100 ms PCM chunks; each subscriber has a depth-3 queue and the broker drops that subscriber's oldest frame when it is slow; a crashed consumer does not stall others (README.md:687-748). MJPG capture matters: the default YUYV is capped near 5 fps on this camera versus 30 or more (claimed, README).
- Face tracking at about 10 Hz with a Haar cascade on a 320x240 grayscale frame, deadband 0.06, yaw clamp plus or minus 55 degrees and pitch plus or minus 22 (part 10).
- Hardware bring-up (part 2): self-test thresholds for head (7 degrees, 6 mm), body (0.05 rad), antennas (0.15 rad), camera (pixel standard deviation above 1.0), mic (RMS above 5e-4); a command that returns without error does not prove motion, so every check reads the state back. Silent mic with a healthy control plane is [pollen-robotics/reachy_mini#845](https://github.com/pollen-robotics/reachy_mini/issues/845): the mic ribbon often installed upside down ("Main Board" text up), or flash firmware 2.1.3. Fresh hosts show `root root` device nodes until the udev rule is installed (`1a86:55d3`, `38fb:1001`, `38fb:1002`).
- Cosmos on Thor: loading with `device_map="auto"` offloaded weights; pinning `{"": "cuda:0"}` in fp16 fixed it (part 4). Model about 5 GB; a warm server avoids a cold start per look.
- Telemetry to AWS IoT Core uses a one-thread executor with a 5 s publish bound and "must never stall a robot action or the keep-alive" (part 12). That is a cloud path; our rules reject it.

**Take.** ADAPT: the broker-owns-the-device pattern is what our host should offer if a second consumer ever needs mic or camera (P14, P03); per-wake agent teardown fits "optional feature costs nothing when off" (PC5); the call budget fits P07; the self-test thresholds seed `verify-robot.sh`. REJECT AWS cloud paths. Unknown: parts 6 to 9, 13 and 14 as pages.

## Seeed wiki, local voice LLM on reComputer Jetson

Vendor guide, read-in-docs. A reComputer Mini J501 on JetPack 6.2 with a Lite on USB-A, Ollama, Coqui TTS and FunASR; the R key starts recording and S stops it. The guide pulls `llama3.2-vision:11b` but launches with `qwen2.5:7b`, never pulls the second, names no ASR model, and gives no memory, latency or troubleshooting. TTS is a Chinese demo voice. REJECT as a source of numbers; WATCH for the Home Assistant page in the index, which is another row.

## NVIDIA and Hugging Face "NVIDIA brings agents to life"

Blog (2026-01-05). Pipecat bot on port 7860 plus a NeMo Agent Toolkit API on port 8001. A router (`phi-3-mini`, temperature 0) sends each query to `other`, `chit_chat` or `image_understanding`; a ReAct agent has one tool, `wikipedia_search`. Defaults call hosted NVIDIA endpoints and ElevenLabs, so the setup needs two API keys and is not local. The simulator is the default robot. No protocol, no latency, about 65 GB of disk for the reasoning model and 28 GB for vision. A commenter asked for local DGX Spark steps and got none. Sparky exists because of this gap. WATCH only for the three-way router; Sparky shows it works locally.

## Cross-cutting lessons

**What a hub on the same LAN would have to provide (from these builds).**
1. One endpoint, one contract. The two real CM4 builds use either a realtime WebSocket (`/v1/realtime`, selfhosted-realtime) or plain HTTP with whole WAVs (`/process`, amarrmb, HP). Stock Pollen chat already speaks the first, so a hub that speaks the OpenAI realtime events serves stock and ours (plan route A).
2. Audio on the wire: 16 kHz, 16-bit, stereo at the card (HP and Sparky both note the card wants 2 channels; mono failed in HP's capture), mono after downmix. Reply audio at the TTS native rate with a header the client reads, never hardcoded (gguf FORK_PLAN item 3: "read sample rate from the WAV header").
3. A streamed first chunk. Every sub-1.5 s result streams tokens into TTS by sentence or by 3 to 8 words (NVIDIA tts section; amarrmb `stream_llm`). Whole-reply HTTP is acceptable only as a baseline.
4. End of turn on the hub, not 3 s of silence on the robot (HP). Sub-second turn detection (Smart Turn v3.2 in selfhosted-realtime; Silero 600 ms in NVIDIA).
5. Warm everything. Cold starts were 17 s LLM, 12 to 14 s TTS graph, 5 minutes vLLM load (sts-pipeline, amarrmb). The hub needs a warmup after boot and a "ready" state the robot can read before it greets.
6. Tool calling that works with the chosen model: vLLM tool parser flags, a model that speaks as well as calls, and an alias table for emotion names (amarrmb, selfhosted-realtime).
7. A stall detector on the model server by watching the slot, plus partial restart (ventunoq, 12 s no-token rule).
8. Memory sized for boot storms, not steady state (Sparky OOM at fraction 0.65). A hub that serves STT, LLM and TTS at once needs a per-service budget file.
9. Network readiness: a heartbeat with a deadline, client-isolation detection, and a logged config line at start (HP, plan P18).
10. No outbound calls: swap table from Sparky is the checklist (STT, TTS, LLM, router, wiki, search).

**Body-side lessons that recur (3 or more projects).**
- Mic is silent, then fixed by USB unplug, udev, cable or firmware: ventunoq, AWS part 2, HP, Pollen #845, plus gguf's enumeration race. Four of eleven. P03 and P25 need a standard diagnostic.
- The default audio source or card changes after a re-plug or reboot: ventunoq (PipeWire picks the camera mic), selfhosted-realtime (asoundrc rewritten), Sparky (PipeWire capture stalls every 10 s).
- Volume resets after USB events or reboot: ventunoq, selfhosted-realtime, plus the plan's known 62 percent reset.
- Echo and self-interruption: ventunoq (14 of 14), selfhosted-realtime, Sparky (gate mode), NVIDIA (WebRTC AEC). A mic gate keyed to playback duration is the most common cure.
- Motors sound like speech: ventunoq measured it. Nobody else tried to detect it. It will hit a CM4 body that listens during moves (PC7).
- One writer of motor targets: NVIDIA controller, AWS `_busy` event, selfhosted-realtime "one move at a time". P09 should state it as a rule and test it.
- Daemon API traps: rejected moves return 200 (selfhosted-realtime), media release needed before direct capture (amarrmb), `--no-media` mode (NVIDIA, AWS).

**Loop rates seen.** 100 Hz motion controller with 15 Hz tracking (NVIDIA); about 10 Hz tracking with 0.12 s moves (AWS); about 8 fps face detection (Sparky); 2 fps person detection (ventunoq); 50 Hz in the stock daemon per the plan (M01). A 100 Hz Python loop on a CM4 is unproven: no project ran one on that board. It needs a CPU measurement before we copy it (new entry).

**Dead ends.** Running STT or TTS on the robot board (amarrmb numbers); CPU Kokoro for a live voice (sts-pipeline, gguf at 19 s a sentence); on-device face recognition on the CM4 (selfhosted-realtime); AEC on a PipeWire capture path (Sparky); NPU models being slower than GPU (sts-pipeline); a fast model that loops (ventunoq LFM3); patching files inside the SDK wheel (selfhosted-realtime, wiped by update).

**Licenses and reuse.** Apache-2.0: NVIDIA, amarrmb, gguf, ventunoq, Sparky, selfhosted-realtime. CC-BY-4.0: sts-pipeline docs and scripts. Not OSI: Gemma Terms of Use (gguf and ventunoq both load Gemma). NVIDIA models (Nemotron, Cosmos) carry NVIDIA's own model terms; I did not read them, so unknown. Ideas and measured numbers are free to cite; copy no code.

## Lessons catalog

Fields: hardware and label are in the numbers column. "CM4" means the lesson applies to the wireless body; "Local" means MaiPai Local.

| id | kind | What happened | Numbers | Symptom | Root cause | Workaround or fix, where | CM4 / Local | Plan id |
|---|---|---|---|---|---|---|---|---|
| L-05-01 | PERF | Warm Jetson loop measured stage by stage | VAD 26 ms, STT 444 ms, LLM TTFT 206 ms, TTS 595 ms, first audio 1.07 s (Orin Nano 8 GB, measured) | none, it is fast | GPU for every stage | NVIDIA README.md:289-300 | No / reference only | P06 |
| L-05-02 | PERF | Vision prefill dominates a VLM turn | VLM TTFT 1.8 s, ten requests 1.52 to 1.76 s (Orin Nano, measured) | pause after "what do you see" | image tokens | 1024 context, small batch (README.md:127, 303) | Brain side / yes | P14 |
| L-05-03 | PERF | CM4 body over WiFi to a GPU cluster | 3.3 to 3.5 s end of speech to full audio; 1.2 to 1.3 s first LLM chunk (claimed by author, CM4 wireless) | slow answer | end-of-turn plus LLM first chunk plus TTS tail | docs/09; stream and shorten | Yes / yes | P06, PC1 |
| L-05-04 | PERF | Fixed 1 s chunks and 3 silent chunks | +3 s per turn (claimed, HP blog, CM4) | robot answers late every time | silence rule | do not copy; hub end-of-turn | Yes / yes | PC1, P05 |
| L-05-05 | PERF | Cold start of the brain | LLM 16.97 s, TTS graph 12 to 14 s, total about 29 s, vLLM 5 min (measured, Strix Halo; claimed, Thor) | first request hangs | model load and graph capture | warmup after boot (sts-pipeline docs/03:259-292) | Hub / yes | P20, P17 |
| L-05-06 | PERF | Speculative start of the chat answer | first chunk 1.08 s to 0.41 s median (measured, DGX Spark pair) | faster replies | router in the critical path | start chat while routing; deterministic pre-route for moves (deploy/BENCHMARKS.md) | Hub / yes | P07 |
| L-05-07 | PERF | Local speech on the robot board is far too slow | distil-whisper over 170 s for 2 s clip; Kokoro "8x real-time" (claimed, board labeled Pi5) | no reply | CPU | offload to the LAN box (amarrmb local-fork-patches/README.md) | Yes / confirms route | route A |
| L-05-08 | PERF | NPU model decode is slow | Gemma 4 E4B 10.5 tok/s, prompt 370 tok/s; LFM3 26.8 tok/s (measured, VENTUNO Q) | first sound about 4.4 s (claimed) | NPU speed | sentence-by-sentence TTS, nod while waiting (README) | No / reference | PC7 |
| L-05-09 | PERF | Audio-native model skips STT | spoken WAV first token 1.19 s versus text 794 ms (measured over SSH, Orin Nano Super) | none | no transcript stage | gguf FORK_PLAN | Brain / watch | P05 |
| L-05-10 | PERF | YUYV camera capture capped, MJPG fast | about 5 fps versus 30 or more (claimed, Thor host camera) | choppy tracking | pixel format | force MJPG (thor README.md:687-748) | Check camera path / yes | P14 |
| L-05-11 | PERF | Motion loop at 100 Hz with skip-if-unchanged | 100 Hz tick, 0.25 degree send threshold (read-in-code, Orin Nano) | none reported | design | movement_manager.py:28-34, 270-282 | CPU cost on CM4 unknown / adapt | P09 |
| L-05-12 | PERF | Output stutter from GPU contention | Kokoro bursts the GPU to 96 percent during speech (measured, GB10) | stutter | TTS and other work share GPU | 100 ms buffers, 300 ms pre-roll, pause idle stream, never feed silence (BENCHMARKS.md) | Yes / yes | P01, P06 |
| L-05-13 | BUG | Mic returns exact zeros | minus 180 dBFS (measured, Lite, firmware 2.1.2) | robot deaf | audio chip DSP stalled; power only via USB | unplug USB; firmware 2.1.4; tools/audio_recover.py (ventunoq m1-audio.md, m5-firmware-steps.md) | Yes / yes | P03, P25 |
| L-05-14 | BUG | Silent mic with healthy control plane | RMS below 5e-4 (read-in-docs) | deaf, DOA frozen | mic ribbon upside down | reseat; firmware 2.1.3 ([Pollen #845](https://github.com/pollen-robotics/reachy_mini/issues/845)) | Yes / yes | P03, P25 |
| L-05-15 | BUG | Fresh host: device nodes root only | Errno 13 on chip init (read-in-docs) | silent mic | no udev rule | install rule, replug (AWS part 2) | Body has its own image; check / yes | P03, P17 |
| L-05-16 | BUG | Audio interface does not enumerate on first plug | unknown rate (Orin Nano Super, Lite) | no mic or speaker | USB enumeration race | unplug and replug (gguf SETUP.md:151) | Wired Lite; USB hub on CM4 shares eyes board / watch | P15, P03 |
| L-05-17 | BUG | Default audio source changes after re-plug | one event (measured) | wrong mic, quiet room | PipeWire picks camera mic | resolve node by name in code (ventunoq m1-audio.md) | Yes / yes | P03 |
| L-05-18 | BUG | PipeWire capture stalls | about every 10 s (measured, Sparky host) | speech cut outs | PipeWire capture of 16 kHz USB card | capture from ALSA, output through PipeWire (BENCHMARKS.md) | Check CM4 audio stack / yes | P03 |
| L-05-19 | BUG | PortAudio never reopens a dead stream | one error is permanent (measured) | permanent silence | library behavior | self-healing transport; 8 s watchdog (bot/services/local_audio.py) | Yes if we use PortAudio / yes | P20 |
| L-05-20 | BUG | Volume 20 dB low, resets after USB events | 20 dB (measured, ventunoq) | quiet speaker | card master control not at 100 | set like the daemon, restore each session (m1-audio.md) | Yes / yes | P02 |
| L-05-21 | BUG | Hidden helper error made a silent reply | one run, every log "success" (ventunoq README) | no sound, logs say fine | `pw-cat` has no `--raw`; stderr hidden | surface helper errors; end-to-end test with loopback | Yes / yes | P20 |
| L-05-22 | BUG | Robot interrupted herself | 14 of 14 replies (measured, ventunoq) | cuts off mid-sentence | hears own voice | mic closed while talking or moving; chip AEC | Yes / yes | PC1, P25 |
| L-05-23 | BUG | Self-interruption on external speaker | not given (docs/09) | cuts herself off | app sends mic frames unconditionally | mute for reply duration plus latency (selfhosted patch) | Yes / yes | PC1, P25 |
| L-05-24 | BUG | Motor whine read as speech | minus 18 dBFS, 98 percent confidence, 13 false visitors (measured, Lite) | wakes up for nobody | VAD hears servo noise | close mic during moves; one second of speech over a move | Yes / yes | PC7, P09 |
| L-05-25 | BUG | Motors accept commands and do not move on first launch | once per launch (claimed, HP) | no motion | startup state | stop and start cycle; numpy arrays for antennas | Yes / yes | P12, P17 |
| L-05-26 | BUG | Wedged motor bus after rapid daemon restarts | not given | goto does nothing, `ready=False` | bus state | reboot (selfhosted docs/09) | Yes / yes | P12, P20 |
| L-05-27 | BUG | Rejected move returns 200 | daemon 1.14 (read-in-docs) | gesture never plays, no error | async rejection | check `/api/move/running` and move websocket | Yes / yes | P09 |
| L-05-28 | BUG | Head snaps on app restart | 2 s goto plus 20 degree roll (read-in-docs) | startled head | choreographed `wake_up()` | enable motors then 5 s goto (patch) | Yes / yes | P12 |
| L-05-29 | BUG | Daemon sound upload lost, 404 on missing file | daemon 1.14 (read-in-docs) | silent cue | files in `/tmp` cleared on update | re-upload and retry on 404 (face_service.py) | Yes / yes | P01, P26 |
| L-05-30 | BUG | NPU model stall | 18 in 2800, about 1 in 156 (measured, VENTUNO Q) | long silence | unknown, waits in `fastrpc_wait_for_completion` | slot poll every 2 s, 12 s no-token rule, restart model only (m10-freeze.md) | Brain side / yes | P20 |
| L-05-31 | BUG | Board freezes, watchdog suspected | not given | whole board dead | `RuntimeWatchdogSec` suspected, not proven | turn it off (README) | No / watch | P24 |
| L-05-32 | BUG | Local LLM wrote tool calls as text | one build (claimed) | motors never move | model path had no tool support | enable tool calling; vLLM `--tool-call-parser hermes` (amarrmb patch README) | Brain / yes | P07 |
| L-05-33 | BUG | Small chat model says nothing after a tool call | about half the time (author, llama3.1 8B) | silent reply with a gesture | model treats tool call as full reply | prompt rule helps half the time; use a stronger model | Brain / yes | P07, PC2 |
| L-05-34 | BUG | Casual sign-off triggers sleep | recurring (docs/07) | robot folds down mid-chat | permissive tool description | remove `go_to_sleep` from tools | Brain / yes | P12, PC3 |
| L-05-35 | BUG | Voice not in allowlist silently replaced | one build | no speech, TTS 404 | hardcoded voice list | patch list or symlink (selfhosted docs/07) | Stock app only / watch | P06 |
| L-05-36 | BUG | Model leaks other-language text | short answers (claimed, Qwen2.5-VL) | wrong language | model bias | English-only line in every profile (amarrmb prompts patch) | Brain / yes | P21 |
| L-05-37 | BUG | Emotion names differ from model guesses | "happy" versus `cheerful1` (read-in-code) | no gesture | name mismatch | alias table plus suffix match (amarrmb play_emotion patch) | Yes / yes | P10 |
| L-05-38 | BUG | Intent words misheard | "la cremosa" for Lacrimosa; "reachy" not in Vosk lexicon (read) | command ignored | recognizer vocabulary | accept misheard family; match homophones (ventunoq; AWS part 3) | Yes / yes | P04, P05 |
| L-05-39 | BUG | Agent run-away and wake while busy | cap 12 model calls (read-in-code) | long loops, double wakes | unbounded loop | call budget; single worker ignores wake mid-task (AWS part 5) | Hub / yes | P07, PC5 |
| L-05-40 | BUG | Silent app crash at import | "App finished" with no trace (claimed, HP) | app never starts, no log | import errors swallowed | run import by hand; log config at start | Yes / yes | P17, P20 |
| L-05-41 | BUG | Env vars invisible in daemon subprocess | `/etc/environment` not seen (claimed, HP) | app uses stale or no address | subprocess environment | configuration file read by our host, printed at start | Yes / yes | P17, P18 |
| L-05-42 | BUG | Stale hub address broke a live demo | one demo (claimed, HP) | no connection | old IP | print config; resolve by name; discovery | Yes / yes | P18 |
| L-05-43 | RISK | Client isolation on venue WiFi | one venue (claimed, HP) | nothing connects | access point blocks device-to-device | hotspot; ping-versus-port check | Yes / yes | P18 |
| L-05-44 | BUG | Single-opener camera and mic | V4L2 and ALSA open once (read-in-docs) | "camera in use" | two readers | one broker per device over a Unix socket; depth-3 queues (thor README.md:687-748) | Yes if second consumer / optional | P14, P03 |
| L-05-45 | BUG | Tracker fights a task for the head | design (read-in-docs) | jitter, wrong pose | two writers | single writer; tracker pauses on `_busy` (NVIDIA; AWS part 10) | Yes / yes | P09, PC7 |
| L-05-46 | WORKAROUND | SDK update wiped local tweaks | one update, 1.11 to 1.15.1 (read-in-docs) | head motion back to defaults | tweaks patched inside the wheel | re-apply script; better: own the loop in our host | Yes / yes | P09, P19 |
| L-05-47 | RISK | Daemon telemetry on by default | since 1.13 (read-in-docs) | none visible | PostHog EU heartbeat | `PUT /api/telemetry` to disable | Yes / yes, conflicts with privacy rule | P19, P20 |
| L-05-48 | RISK | Face recognition too heavy on the CM4 | YuNet plus SFace (claimed) | CPU contention | CM4 compute | disabled; offload to hub | Yes / yes | P23 |
| L-05-49 | BUG | Memory exhaustion on 8 GB Jetson | 223 MB free, 2 GB swap (claimed) | OOM kills | three models plus UI | 8 GB NVMe swap, 1024 context, headless saves 0.7 GB | No / hub budget idea | P24 |
| L-05-50 | BUG | Engine overhead beyond GPU share | about 30 GB host overhead; OOM at fraction 0.65 (measured, DGX Spark) | userspace killed at boot | simultaneous bring-up | smaller fraction, fewer seqs; budget for boot storm | No / hub budget | P20 |
| L-05-51 | BUG | Weights offloaded to CPU in unified memory | 5 GB model (read-in-docs, Thor) | very slow VLM | `device_map="auto"` | pin cuda:0, fp16 (AWS part 4) | No / hub | P14 |
| L-05-52 | WORKAROUND | CPU-only pip wheels on Jetson; CUDA mismatch | ctranslate2 pip is CPU-only (claimed) | slow STT | wheel build | build from source, pinned wheels with SBOM | No / hub only | none |
| L-05-53 | WORKAROUND | GPU stack version traps | CUDA 13 vs 12.9, nvJitLink, sm_120 (read-in-docs) | import errors | container versus pip libs | `unset LD_LIBRARY_PATH`, cu129 wheels | No / hub only | none |
| L-05-54 | BUG | Stale deploy ran a phantom configuration | three tests invalid (measured, Sparky) | tests pass on old code | `rsync --relative` left stale file | hash-verify every deploy | Yes / yes | P17 |
| L-05-55 | BUG | Stray background dance loop for weeks | since 2026-10-06 (docs/09) | robot dances unprompted | PID file purged from temp dir | state in a persistent path; adopt and kill strays | Yes / yes | P13 |
| L-05-56 | WORKAROUND | Wired Lite revision without USB speaker | one unit (gguf SETUP.md:146) | no sound out | revision | output via host audio | Not our body / no | none |
| L-05-57 | RISK | Gemma license not OSI | Gemma Terms (gguf README.md:290) | none | license | check terms before shipping the model | Hub / yes | P07 |
| L-05-58 | RISK | Voice model attribution required | CC-BY-4.0 Pocket TTS (gguf THIRD-PARTY) | none | license | credit in docs | Hub / yes | P06 |
| L-05-59 | RISK | Hosted endpoints by default | NVIDIA key and ElevenLabs key (NVIDIA/HF blog) | cloud calls | setup default | Sparky removes them (swap table) | Hub / reject | P20 |
| L-05-60 | BUG | Orin build runs out of memory | needs 8 GB swap or `--parallel 2` (read-in-docs) | compiler killed | large translation units | swap during build (docs/JETPACK_7_2_SETUP.md:119-131) | No / none | none |
| L-05-61 | BUG | Dead ends on speech models | Qwen3-TTS runtime on ROCm and Blackwell (read-in-docs) | thousands of arch errors | no device code | Kokoro instead | No / hub | P06 |
| L-05-62 | LESSON | Integration took days, the AI worked first try | days versus one try (claimed, HP) | n/a | body is the hard part | spend effort on body tests | Yes / yes | route A |
| L-05-63 | LESSON | Log both ends; count audio frames received | one 2-day hunt (read-in-docs, sts-pipeline docs/04) | server says connected, nothing happens | audio path not sending | hub counter visible on page | Yes / yes | P20 |
| L-05-64 | LESSON | Short turns, one sentence, no markdown | prompt text (read-in-code) | none | spoken output | system prompt rules (NVIDIA settings.yaml) | Brain / yes | PC2 |
| L-05-65 | LESSON | Reasoning text must not be spoken | `<think>` blocks (read-in-code) | robot reads its reasoning | reasoning model | strip before TTS; thinking off (AWS, HF blog) | Brain / yes | P07 |

Recurring small issues across projects (3 or more): silent or zero mic (L-05-13 to 16), echo and self-interruption (L-05-22, 23, and Sparky gate mode), volume reset (L-05-20), tool calls without speech (L-05-32, 33), model server stalls or cold start (L-05-5, 30), unwritten network assumptions (L-05-41 to 43).

## Changes to our plan

- **Route A (local brain section):** add a hub requirements list: one `/v1/realtime` endpoint, 16 kHz audio, WAV header read for reply rate, streamed first chunk, warmup and a ready flag, tool-parser support, slot-watch stall detector, memory budget file. Proof: a stand-in server logs the events the CM4 sends, then `scripts/verify.sh robot-link` against it; pass if one turn reaches first audio in 2.5 s or less at the 95th percentile on the real robot over Wi-Fi.
- **P03 and P25:** add a "mic is silent" diagnostic: read the audio chip's DSP parameters and firmware, check the udev nodes, then unplug USB, then firmware 2.1.4. Proof: with the DSP stall reproduced or faked, the diagnostic prints a named cause in 10 s; a real capture after the fix has RMS above 5e-4.
- **P03:** resolve the capture device by name, never by default, and test after a replug. Proof: replug the audio USB, then `verify.sh robot-mic` still reads the Reachy chip, not the camera mic.
- **P09 and PC7:** state the single-writer rule and test it; add "close the mic during a move" with the full-second rule. Proof: 60 s of repeated moves in a quiet room produce zero false speech events; move calls return a failure when the daemon rejects them (checked through `/api/move/running`).
- **P09 (new sub-item):** measure the CPU cost of a 100 Hz loop with skip-if-unchanged on the CM4 before copying NVIDIA's controller. Proof: top shows the host under 15 percent of one core at idle and 30 percent while tracking, with `/api/state/full` sampled at 50 Hz showing no gaps over 40 ms.
- **P01 and P06:** adopt the output buffer rules: 100 ms device buffers, about 300 ms pre-roll, pause rather than feed silence. Proof: 20 replies with the GPU box loaded show no gap over 150 ms inside a sentence.
- **P07:** a per-wake call budget (12 calls), an alias table for emotion names, and a test that a tool call and speech arrive together. Proof: T1 run with a fake model that returns a tool call with no text; the host plays one default spoken line.
- **P18:** add client-isolation detection (ping answers, port does not) and a startup line that prints the hub address. Proof: block the port only; host says so within 15 s.
- **P20:** a stall detector that watches the brain's progress, not the reply, with a 12 s limit and a spoken fallback. Proof: SIGSTOP the stand-in brain mid-turn; the robot speaks the fallback within 15 s and recovers after restart.
- **P24:** keep the CM4 health reader; add an entry to record any temperature seen during a 30-minute conversation soak because no project reports one. Proof: log CPU temperature and throttle flags every 5 s for 30 minutes; pass if no throttle and the peak is recorded in the result file.
- **P19 and P20:** check the daemon's telemetry setting on our robot and turn it off in our install. Proof: `GET /api/telemetry` returns disabled after boot.
- **New entry N-05-01 (host memory and CPU budget with the brain remote):** measure what the CM4 uses while it only does mic, speaker, camera and motion, with the brain on the hub. Proof: free memory above 1.5 GB and one core free during a 10-turn script.
