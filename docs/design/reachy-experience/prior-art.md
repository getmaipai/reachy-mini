---
title: Prior art for a fully local Reachy Mini
type: reference
audience: developer
---

# Prior art for a fully local Reachy Mini

Nobody has built a fully local Reachy Mini with the stock experience on the robot itself. The best result keeps Pollen's app unchanged and points it at a local voice server on a second computer (0.86 s measured). Nothing runs the voice loop on the Compute Module 4 (CM4), and every project skipped wake handling, conduct rules or quiet start.

> **Not available yet.** This page is about MaiPai Local, the full local AI for Reachy Mini. It is not ready and has not been tested on a robot. What works today is [MaiPai Agent](../../dev/agent/index.md).

Evidence labels: **measured** (the author names hardware and method), **claimed** (stated, no log), **code** (read in source), **unknown**. Nothing here was run by us. Reviewed 2026-12-09.

## 1. The answer

No. A fully local Reachy with the stock experience has not been built by anyone on the robot's own board. Four efforts (local-assistant, reachy-rose, the Ana Paula Gomes post, hermes-sts-server) run Pollen's conversation app unchanged against a local OpenAI Realtime server, and they keep the stock tools, camera and gestures for free. The best of them measures 0.86 s from end of speech to first audio on two RTX 3090s, but that build needed a privacy audit that found six outbound connections its author did not expect. Whole-loop builds on one board reach 1.07 to 1.34 s only on a wired Lite with a warm Jetson Orin Nano, and the only two builds with a CM4 body over the LAN land at 2.5 to 3.5 s. Pollen's own CM4 measurements cover face tracking (19.1 ms per frame) and a wake word embedding (about 15 ms per 80 ms frame) and nothing else. Missing everywhere: speech to text, a language model or speech output measured on a CM4; a wake word we may ship (every good model is non-commercial); conduct rules for refusals and children (stock has none either); a quiet start; tones for listening and errors; proven barge-in on the real audio chip; and mic quality while the motors move.

## 2. The landscape in one table

Fifty-one efforts were reviewed. Status is "active" for a push after 2026-09-09, "stale" before that, "one-shot" for a single commit. Latency is end of speech to first audio unless noted. Review numbers: 01 platform, 02 apps and wake, 03 server, 04 desktop forks, 05 Jetson and GPU, 06 features, 07 security.

| # | Project | Kind | Replaces | Hardware | Models | Latency (claimed / measured) | License | Status | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| 1 | [Hugging Face "goes fully local"](https://huggingface.co/blog/local-reachy-mini-conversation) | blog | cloud voice backend | laptop or GPU box | Silero v5, Parakeet-TDT 0.6B v3, Qwen3-TTS, Gemma 4 E4B | none stated | not stated | n/a | Follow: the recipe for tier 2 |
| 2 | [huggingface/speech-to-speech](https://github.com/huggingface/speech-to-speech) (03) | server | STT, LLM, TTS, VAD | Mac 16 GB+, GPU | as above, Smart Turn v3.2 | 1.13 s median is a timer (reopen grace); hosted 30B STT, 31B LLM | Apache-2.0; some weights NC | active | Adapt: protocol and turn design; not on the CM4 |
| 3 | [troed/speech-to-speech](https://github.com/troed/speech-to-speech) (03) | fork | adds server-side wake and MCP | server | as upstream | none | Apache-2.0 | frozen 2026-07-31 | Watch: shows why server-side wake gets messy |
| 4 | [Pollen open realtime voice](https://pollen-robotics.com/reachy-mini/blog/open-realtime-voice/) and [Hugging Voice](https://huggingface.co/spaces/HuggingFaceM4/hugging-voice) (03) | blog, Space | hosted voice | datacenter GPU | 30B STT, 31B LLM on Cerebras, 1.7B TTS | production 1.13 s (stage numbers) | Apache-2.0 engine | n/a | Adopt the numbers; they do not transfer to a home |
| 5 | [reachy_mini_conversation_app](https://github.com/pollen-robotics/reachy_mini_conversation_app) v1.3.1 (02) | app | the stock experience | robot CM4 | gesture classifier MiniLM-L12 118 MB | first audio 141 ms median over 87 turns (hosted); gesture match 62 to 97 ms on CM4, measured by author | Apache-2.0 | active | Adapt: the behavior spec; reject the hosted default |
| 6 | [pollen-robotics/reachy_mini](https://github.com/pollen-robotics/reachy_mini) 1.16.0 (01) | SDK, daemon | motors, audio, camera | CM4 | YuNet face model | 36% to 32% of a core after IMU fix (claimed) | Apache-2.0 | active | Adopt semantics, adapt transport |
| 7 | [reachy_mini_daemon_rs](https://github.com/pollen-robotics/reachy_mini_daemon_rs) (01) | daemon | Python daemon | CM4 | ONNX Runtime 27 MB | idle 19% vs 34.8% of a core; start 0.5 s vs 6.5 s, measured by author | Cargo says Apache-2.0, no LICENSE file | active | Watch: unreleased, hand-started |
| 8 | [reachy_mini_gst](https://github.com/pollen-robotics/reachy_mini_gst) (01, 06) | elements | motion mixer, face tracker | CM4 | YuNet 2026may | 19.1 ms per frame, about half a core for the pipeline, measured by Pollen | none stated | active | Adopt the numbers; copy no code |
| 9 | [reachy_mini_signalling](https://github.com/pollen-robotics/reachy_mini_signalling) (01) | service | WebRTC signalling | robot | none | none | not read | active | Reject: relay needs a cloud account |
| 10 | [Daemon wake word PR 1626](https://github.com/pollen-robotics/reachy_mini/pull/1626) and app issues 514, 617 (02) | draft PR | antenna-only wake | CM4 | openWakeWord feature models plus a head | about 15 ms per 80 ms frame on CM4; 93% catch, 2 false wakes in 25 min (author) | NC weights unsettled | draft 2026-12-07 | Adopt the design, train our own model |
| 11 | [Reachy EVA issues 1384 to 1390](https://github.com/pollen-robotics/reachy_mini/issues/1384) (02, 06) | design | wake-gated sessions | robot | openWakeWord | none | n/a | closed, plan only | Adapt: 30 s session, one gesture per turn |
| 12 | [reachy_mini_homeassistant](https://github.com/pollen-robotics/reachy_mini_homeassistant) (02, 07) | integration | home control | any LAN | none | polls five REST routes every 30 s | Apache-2.0 per prior draft; index says other | stale (2026-10-29) | Adapt: entity list; no auth on any route |
| 13 | [reachy_mini_mobile_app](https://github.com/pollen-robotics/reachy_mini_mobile_app) (02, 07) | phone app | first-boot setup | phone | none | none | not read | active | Adapt BLE setup; reject the account gate |
| 14 | [reachy_mini_api](https://github.com/pollen-robotics/reachy_mini_api) and app store (02) | cloud API | app store | cloud | none | none | not read | active | Watch: cloud only |
| 15 | [Adding MCP Tools](https://pollen-robotics.com/reachy-mini/blog/adding-mcp-tools/) (02) | blog | tool Spaces | cloud Spaces | none | none | n/a | out of date after PR 622 | Adapt: `tools.txt` gate |
| 16 | [NVIDIA brings agents to life](https://huggingface.co/blog/nvidia-reachy-mini) (05) | blog | agent routing | DGX Spark | Pipecat, router, ElevenLabs TTS | none | not stated | n/a | Watch: default calls hosted endpoints |
| 17 | [tysonthomas9/local-assistant](https://github.com/tysonthomas9/local-assistant) (04) | wrapper | the hosted backend | Lite plus 2 x RTX 3090, 62 GB RAM | gemma4:26b, Parakeet, Qwen3-TTS 1.7B | 0.86 s over 4 of 4 turns, max 1.4 s, measured | Apache-2.0 | stale (2026-10-03) | Adopt: best proof and best audit |
| 18 | [reijinarudo/reachy-rose](https://github.com/reijinarudo/reachy-rose) (04) | config | the hosted backend | Wireless CM4 plus Mac mini M4 24 GB | Qwen3-VL-4B, Parakeet, Kokoro | about 4 s, of which 1.8 s is the silence wait, measured | MIT | one-shot | Adopt: sizing method |
| 19 | [Ana Paula Gomes post](https://www.anapaulagomes.me/post/2026/11/reachy-mini-local-voice-and-images/) (04) | blog | the hosted backend | MacBook M4 16 GB | Silero, Parakeet Ultra, Kokoro, qwen2.5vl:3b; cloud text LLM | 2.9 s test client; 0.9 to 1.25 s transcript to first LLM text, measured | no code published | 2026-11-27 | Adopt method; the cloud LLM fails our rule |
| 20 | [jnnorthway/reachy_assistant](https://github.com/jnnorthway/reachy_assistant) (04) | fork of stock app | sleep, barge-in, memory | Mac | Silero v6.2.1 | none | Apache-2.0 | active | Adapt: tuned turn detection; fork lags upstream |
| 21 | [mrjonathanm/hermes-sts-server](https://github.com/mrjonathanm/hermes-sts-server) (04) | server | the hosted backend | AMD Radeon 8060S | SenseVoice, OmniVoice, Kokoro | TTS only: 1.77 s at 12 steps, measured | none (no license file) | one-shot | Adapt ideas only |
| 22 | [alex-audible/ReachyChatOffline](https://github.com/alex-audible/ReachyChatOffline) (04) | new app | the conversation app | M3 Max 96 GB | Gemma 4 E2B or E4B, Parakeet, Kokoro | p50 271 ms compute, 590 ms full path (n=15); README says "under a second" | Apache-2.0 | stale (2026-09-23) | Adapt: the measuring method |
| 23 | [MisterRat/Reachy_Mini_Local_Studio](https://github.com/MisterRat/Reachy_Mini_Local_Studio) (04) | desktop app | the loop and the daemon | desktop | any OpenAI-compatible | none | Apache-2.0 | active | Watch: backup-verify-rollback pattern |
| 24 | [phola/reachy-brain](https://github.com/phola/reachy-brain) (04) | new app | the loop | M3 Max 36 GB | Whisper, Gemma 4 26B MoE, Kokoro | "about 3 s", leaves out a 2.0 s silence wait | MIT per README, no file | stale | Watch |
| 25 | [Pocket-science/reachy-mlx-vlm](https://git.ddq.nl/Pocket-science/reachy-mlx-vlm) (04) | new app | the loop | Mac 32 GB | Qwen3-ASR 1.7B, Gemma 4 26B-A4B, Spark-TTS | "3 to 6 s" (claimed) | MIT | stale | Watch: trigger-word gates |
| 26 | [dwain-barnes/reachy_mini_conversation_app_local](https://github.com/dwain-barnes/reachy_mini_conversation_app_local) (04) | fork | the handler | Jetson Nano Super 8 GB | phi-3-mini, Distil-Whisper, Kokoro | "under 3 s", "3 GB" (claimed) | Apache-2.0 | abandoned (2025-12-22) | Reject: tools and barge-in removed |
| 27 | [n1ur0/reachy-mini-chat-app](https://github.com/n1ur0/reachy-mini-chat-app) (04) | fork | the handler | local GPU | Gemma 4 E2B, Qwen3-ASR, Qwen3-TTS | none | Apache-2.0 | one-shot | Reject: hard-coded language, cloned celebrity voice |
| 28 | [alexhegit/ReachyMiniChat](https://github.com/alexhegit/ReachyMiniChat) (04) | demos | emotion control | Ryzen AI Max+ 395 | qwen3:0.6b, faster-whisper small | none published | Apache-2.0 | stale | Watch; three of eight versions use a cloud TTS |
| 29 | [NVIDIA reachy-mini-jetson-assistant](https://github.com/NVIDIA-AI-IOT/reachy-mini-jetson-assistant) (05) | app | whole loop | Orin Nano 8 GB, wired Lite | faster-whisper, Gemma 4 E2B or Cosmos-Reason2-2B, Kokoro | 1.07 s first audio ready, 1.34 s complete, warm median of 3, software only, measured | Apache-2.0 | active | Adapt: one-writer controller |
| 30 | [amarrmb/reachy-mini](https://github.com/amarrmb/reachy-mini) (05) | app | STT, TTS, LLM on a box | CM4 body plus Jetson Thor | vLLM LLM | none; says CM4 STT took over 170 s for 2 s of audio (claimed) | Apache-2.0 | one-shot | Adapt: media release handoff |
| 31 | [dwain-barnes/reachy-mini-gguf-assistant](https://github.com/dwain-barnes/reachy-mini-gguf-assistant) (05) | fork | STT | Orin Nano Super 8 GB | Gemma 4 E2B takes audio | 794 ms text, 1.19 s spoken WAV, no live mic | Gemma terms not OSI | not stated | Watch |
| 32 | [jimenezcarrero/reachy-ventunoq](https://github.com/jimenezcarrero/reachy-ventunoq) (05) | whole mind | everything | one Arduino VENTUNO Q 16 GB | Gemma 4 E4B on NPU, Whisper, Piper | about 4.4 s (claimed); decode 10.5 tok/s | Apache-2.0 | one-shot | Adopt lessons: best bug record |
| 33 | [FyrbyAdditive/Sparky](https://github.com/FyrbyAdditive/Sparky) (05) | whole stack | cloud to local swap | two DGX Sparks | Nemotron ASR, Qwen3.6-35B-A3B, Kokoro | about 0.85 s, sum of stages (estimate) | Apache-2.0 | stale (2026-07-10) | Adapt: swap table |
| 34 | [abonillabeeche/reachy-mini-selfhosted-realtime](https://github.com/abonillabeeche/reachy-mini-selfhosted-realtime) (05) | server plus patches | the hosted backend | Wireless CM4 plus DGX Spark cluster | Parakeet, Smart Turn, Qwen3-Next 80B, Kokoro | 3.3 to 3.5 s to full audio, measured by author | Apache-2.0 file | one-shot (2026-12-09) | Adapt: closest to our route |
| 35 | [kamjin3086/reachy-mini-sts-pipeline](https://github.com/kamjin3086/reachy-mini-sts-pipeline) (05) | server | the hosted backend | Strix Halo, Lite on a Mac | Paraformer-zh, Gemma 4 E4B, Qwen3-TTS | 0.97 s steady, 29 s cold, measured with a script | CC-BY-4.0 docs | stale | Watch: warmup rule |
| 36 | [HP and NVIDIA blog](https://huggingface.co/blog/curtburk/reachy-voice-agent) (05) | blog | whole loop | CM4 plus HP ZGX Nano | Whisper, Llama 3.1 8B AWQ, Piper | "under 2.5 s" (claimed); capture rule adds 3 s | not stated | 2026-04-06 | Adopt lessons; reject the 3-silent-chunk rule |
| 37 | [AWS Strands on Jetson Thor](https://github.com/chiwaichan/chiwaichan-reachy-mini-strands-agent-jetson-thor) (05) | series | agent and loop | Jetson Thor, Lite | Vosk, Nemotron 30B, Piper, Cosmos 2B | not stated | not stated | active (2026-10) | Adapt: per-wake agent, device broker |
| 38 | [Seeed wiki, Jetson guide](https://wiki.seeedstudio.com/local_voice_llm_on_recomputer_jetson_for_reachy_mini/) (05) | guide | the loop | reComputer J501 | llama3.2-vision, qwen2.5:7b, FunASR | none | not stated | 2026-01-06 | Reject: push to talk, steps contradict |
| 39 | [ravediamond/baby-reachy-mini-companion](https://github.com/ravediamond/baby-reachy-mini-companion) (06) | fork | adds alerts | Mac or Jetson Orin NX | YAMNet, YOLO, Silero, Qwen3-VL | Mac 6.0 s; Jetson NX 2.86 s first audio (author) | Apache-2.0 | stale (2026-02-15) | Adapt: alerts from code |
| 40 | [gweakliem/reachy-echo](https://github.com/gweakliem/reachy-echo) (06) | new app | wake, timers | Pi 3B+ with a Lite | openWakeWord, Vosk, Piper | Vosk 2 to 4 s per command (claimed) | none | stale (2026-06-06) | Watch: timer state machine |
| 41 | [thc1006/reachy-mini-agent](https://github.com/thc1006/reachy-mini-agent) (06) | brain on CM4 | the loop | CM4 body plus 3090 | Qwen3-8B, faster-whisper, Kokoro, Mem0 | "sub-second" (claimed) | Apache-2.0 | stale (2026-06-21) | Adapt: ADR-0007 memory knobs |
| 42 | [suharvest/reachy-claw](https://github.com/suharvest/reachy-claw) (06) | app | the loop | Jetson Orin NX | sherpa-onnx, SCRFD, ArcFace | "sub-200 ms" excludes the LLM (claimed) | MIT | stale (2026-07-28) | Adapt: USB audio self-heal |
| 43 | [Hey Reachy wake word](https://huggingface.co/YannisTevissen/hey-reachy-wakeword) (06) | model | none | Pi 5 numbers | openWakeWord head, 200 KB | 82% clean, 33% at 3 dB (author, synthetic) | CC BY-NC-SA 4.0 | n/s | Adapt recipe, reject model |
| 44 | [andyjmorgan/reachy-wake-word](https://github.com/andyjmorgan/reachy-wake-word) (06) | model | none | any | openWakeWord head | 98.15% accuracy, 0.53 false wakes per hour on validation features | Apache-2.0 | n/s | Adapt: 128 experiments |
| 45 | [qdrant-labs/reachy-edge-memory](https://github.com/qdrant-labs/reachy-edge-memory) (06) | demo | memory, people | CM4 plus laptop | embedded vector store, YOLO26n, moonshine-tiny | detector about 0.6 s per frame on 2 cores (claimed) | Apache-2.0 | active (2026-10-14) | Adapt: on-robot embedded memory |
| 46 | [Gaurav-Gosain/reachy_vision](https://github.com/Gaurav-Gosain/reachy_vision) (06) | binary | face tracker | CM4 | libfacedetection INT8 | 30 fps (claimed) | none | n/s | Watch: control law only |
| 47 | [Anima conversation app](https://huggingface.co/spaces/danielritchie/anima_conversation_app) (index) | Space | emotion from spoken words | n/s | n/s | none | not stated | n/s | Watch: only the page was read, so no evidence |
| 48 | [JFrog write-up and six advisories](https://jfrog.com/blog/reachy-http-request-hijacks-ai-robot/) (07) | security | n/a | daemon | n/a | n/a | n/a | 2026-11-03 | Adopt: threat model |
| 49 | [nlm/reachy-mini-sdk-go](https://github.com/nlm/reachy-mini-sdk-go) (07) | client | n/a | any | none | none | MIT | active | Adapt: protocol notes |
| 50 | Home Assistant voice satellite Spaces (djhui5710, domotick, artfix0, lichao622; cuichaobaobao/reachy_mini_ha_voice) (index, snippet only) | Spaces | wake and voice | robot or satellite | openWakeWord, microWakeWord | none | not read | n/s | Watch: ESPHome pattern, unverified |
| 51 | Community MCP servers (jackccrawford, agentculture) and the Edge Impulse and openWakeWord wake word Spaces (index, snippet only) | repos, Spaces | tool access, wake word | any | Edge Impulse on 2.5 h synthetic data | none | MIT (MCP) | n/s | Watch: unverified |

## 3. Architectures people chose

| Architecture | Projects | What it keeps | Cost and evidence |
|---|---|---|---|
| A. Stock app unchanged, local realtime server | local-assistant, reachy-rose, Gomes, hermes-sts, Pollen's own `local` mode | Tools, camera, gestures, idle, sway, local VAD duck, profiles | Best measured latency (0.86 s). Needs a second machine. Six leaks audited out in one build. Server has no auth by default; rose bound it to all interfaces |
| B. Forked app with local models | jnnorthway (keeps structure); dwain-barnes, n1ur0 (rewrite the handler) | Only what the fork keeps | A rewrite lost tools, streaming and barge-in. A 1,062-line fork broke on every upstream update |
| C. GPU box beside a CM4 body | selfhosted-realtime, HP post, amarrmb, thc1006 | The body half stays on the robot | 2.5 to 3.5 s. The wire is not the cost: end-of-turn rules and the first LLM chunk are |
| D. Whole mind on one board | NVIDIA (Orin Nano), ventunoq, gguf, AWS (Thor) | One box, no network | 1.07 to 1.34 s warm, wired Lite only; 4.4 s for ventunoq. CPU-only wheels, 8 GB swap, patched builds |
| E. Home Assistant style satellite | Pollen integration, voice satellite Spaces, reachy-echo | Home control, wake word on a small device | No authentication on any daemon route; satellite Spaces unverified |

What the evidence says for each MaiPai Local tier (all numbers from other people's hardware; none ours):

- **Home hub tier: architecture A.** The body speaks the OpenAI Realtime core subset (18 events) and the Home hub serves it, so the stock tools and gestures need no fork. Four efforts prove the seam. Keep wake word, conduct text, quiet start and cue sounds on the body. Set the turn settings ourselves: the server defaults (64 ms, 800 ms) differ from production (32 ms, 1000 ms).
- **Nearby computer tier: architecture A with `s2s serve`.** Same wire. Size memory with reachy-rose's rule (under 3% free is disqualified) and warm every model after boot (cold start was 17 s for an LLM and 12 to 14 s for the TTS graph in sts-pipeline).
- **On-robot tier: perception only, until measured.** Put VAD, turn end, wake word and face tracking on the CM4, because Pollen measured those parts. Do not plan STT, LLM or TTS on the CM4: amarrmb says STT took over 170 s for 2 s of audio (claimed), CPU Kokoro was 3 s per second of audio on a GPU host's CPU, and Pocket TTS on a Jetson CPU took about 19 s a sentence. No one measured a CM4 properly, so the plan's measurement items must pass first.
- **Reject D and B for MaiPai Local.** D works only warm, wired and patched; B loses stock conduct or tracks upstream badly.

The stock CM4 load matters for every tier: the stock stack with conversation and tracking uses 130 to 180% of 400% (measured by Pollen: Python daemon 183.8% of one core, Rust 131.9%). Anything we add runs on top.

## 4. What every project skipped that the stock robot does

Row ids point at [experience-map.md](experience-map.md).

| Stock behavior | Row ids | What the reviews found |
|---|---|---|
| Wake handling | W01 to W09, IL07 | Stock has no voice wake. Projects added a wake by name, always with a window that stays open after a reply. local-assistant counts the window from playback end, not generation end; the others do not say. Nobody reproduced the wake move (W01), the 1.5 s lock reset (W08), or the wake-to-talk delay of 10 to 17 s (W02) |
| Conduct rules | C14 to C27, C47 | Stock keeps rules in prompts and tool descriptions (C47). Forks that rewrote the handler lost them: dwain-barnes sends no tools at all. No review records refusal or child rules (C15, C17), which stock lacks too. reachy-rose found that concrete example replies moved a 4B model and rules did not |
| Quiet start | B03, B04 | Stock boots asleep and silent. The app then greets at every session start (C28). No review reports a build that kept the boot silence and also dropped the greeting; selfhosted-realtime patched `wake_up()` because the head snapped on every restart |
| Tones | T01 to T06 | Stock plays a wake tone and a sleep tone (T01, T02) from the daemon and has no tone for listening, thinking or errors (T06). Only reachy-echo and the troed fork chime on wake; nobody added error or lost-link cues, and a lost brain stays silent |
| Memory | C18, C43 to C45 | Stock has `remember` and `forget` tools and keeps history in the service. Rose kept a JSON facts file; rewrites mostly have none. Stock stores memory inside site-packages (app issue 544) |
| Face tracking | VI03 to VI05, C33 | Stock tracks only when the model switches it on. Only NVIDIA, AWS, Sparky and Pollen's Rust daemon run a tracker; the rewrites on a Mac use sound direction or nothing. One layer fight appears in three projects: tracking canceled "look left" (thc1006), and stock issue 629 reports the same override |
| Emotions | M05, M07, C21 | Stock picks one of 22 emotions from the spoken text with a classifier (PR 614, v1.3.0, 2026-12-02). Community builds choose emotions by keyword after the reply (ReachyChatOffline), by bracket tag (mlx-vlm) or by curated set (ReachyMiniChat), so the model is not asked. None have the classifier, which is new |
| Idle behavior | M03, M04, C29, C30 | Stock idles with breathing and a weighted random action: nothing 60%, dance 16%, emotion 16%, head 8%. No review records a rewrite that reproduces this. Studio's idle behaviors are off by default |
| Barge-in | C04, C05 | Stock ducks playback by 25% locally while the server cancels. local-assistant measured the audio chip hiding the user while the robot speaks (-39.9 dBFS against -35.1 quiet). ReachyChatOffline assumed the opposite and never shipped barge-in |

## 5. What some projects add that stock lacks

| Capability | Build that proved it | Method and cost | Limits |
|---|---|---|---|
| Sound events | baby-reachy-mini-companion | YAMNet on 1 s windows, top five labels, score above 0.4, throttled to once per 10 s; alert sent by code | No CPU cost reported on any small board. Runs on a Mac or Jetson |
| Object alerts | same | YOLO every 2 s; object must appear in 3 of the last 5 frames | YOLO is AGPL; qdrant measured YOLO26n at about 0.6 s a frame on two cores |
| Timers | reachy-echo | Regex parser and a state machine | One timer, in memory, lost on restart |
| Memory | thc1006, qdrant, hermes-sts, Rose | Mem0 plus embedded Qdrant (about 400 MB, estimate); embedded vector store on the CM4; SQLite; JSON facts file | ADR-0007 found the daemon grew to 1.8 to 2.0 GB until a stale token and `MALLOC_ARENA_MAX` were fixed |
| Proactive behavior | thc1006 (scene text every 10 s, fall detection off by default), baby companion (cry and danger alerts) | Code decides, the model speaks | Fall detection used MediaPipe Pose, which leaks like hand tracking |
| Face recognition | reachy-claw, qdrant | SCRFD plus ArcFace on TensorRT, cosine distance 0.4, 5 fps; people stored as embeddings only | Jetson only; on-CM4 recognition is a dead end in selfhosted-realtime |
| Per-wake agent | AWS Strands | Build an agent at wake, destroy it after; a 12-call budget | Fits "off costs nothing" |
| Device broker | AWS Strands | One process owns camera and mic, republishes over a Unix socket | Needed only if a second consumer appears |
| Tool router | hermes-sts, thc1006 | Embedding match of phrases decides whether to offer a tool; regex rules run known commands without the model | Chinese phrases only (hermes) |
| Speaker leads head | Pollen Rust tracker, ReachyChatOffline | Sound direction leads only after 400 ms steady and 0.6 rad from center, and a face wins | Stock Python ignores direction |
| Server wake word | troed fork | Wake handler in the server | Several rounds of echo fixes; the stock design keeps wake on the robot |

## Candidate libraries for capabilities beyond stock

CM4 facts: four Cortex-A72 cores, no usable GPU compute, 2 to 8 GB of RAM. Speeds are tagged measured (named board) or claimed. Pi 5 figures are about 2 to 3 times faster than a CM4 and are marked. Only Pollen's rows are measured on a CM4. Build rule: test every ONNX Runtime build on the CM4 itself (Debian's build raises an illegal-instruction signal there; an XNNPACK build cut tracking from 47.8% to 41.2% of a core).

| Job | Option | License | Size and input | Speed | Verdict |
|---|---|---|---|---|---|
| Face detection | YuNet 2026may via ONNX Runtime XNNPACK | per Pollen's repo (not read) | 244 KB, 320x180 | 19.1 ms mean; about 26% of one core at 10 fps; measured by Pollen on a Wireless | Use: same family as the stock tracker |
| Face detection | libfacedetection INT8 | none stated | 3 MB binary | 30 fps (claimed) | Maybe: control law only |
| Hands, pose | MediaPipe | Apache-2.0 | aarch64 build exists | HandLandmarker leaked about 30 MB a minute on aarch64 (author-measured, Pi 4); thc1006 deleted it | Avoid on the CM4 |
| Wake word | openWakeWord ONNX path (feature models plus a head) | code Apache-2.0; pretrained weights CC BY-NC-SA 4.0 | 16 kHz, 80 ms frames | embedding about 15 ms per frame on a CM4 (Pollen, author comment); 22% of a core in MaiPai Agent; Pi 5 11 to 15.7 ms (claimed); needs `onnxruntime>=1.28` | Use: train our own head; gate it with the sound card's speech flag |
| Wake word | sherpa-onnx keyword spotter | Apache-2.0 | one runtime for ASR, TTS, VAD, spotting, speaker ID | 18 of 21 clean clips, 17 of 21 at 10 dB noise, 0 false alarms in 4.6 min, about 1.4% of a core; synthetic clips, measured by local-assistant; "Hey Richie" also triggers | Use: candidate without a non-commercial model |
| Wake word | microWakeWord | not read | TFLite Micro | none | Maybe: check the license first |
| Wake word | Vosk small English | not read | about 50 MB | Pi 3B, 2 to 4 s a command (claimed); needs homophones for "reachy" | Maybe: weak accuracy |
| Wake word | Porcupine | Apache-2.0 repo, needs an AccessKey | Pi 0 to 5 | claimed 6.5x PocketSphinx | Avoid: key conflicts with local-first |
| VAD | Silero VAD ONNX | MIT (page has a conflicting badge) | about 2 MB | claimed under 1 ms per 30 ms chunk, x86; the stock app uses it locally; server torch load sets one thread | Use: ONNX only, no torch |
| Turn end | Smart Turn v3.2 ONNX | not read | one ONNX thread, only at a soft end | unmeasured on A72 | Maybe: replace the Whisper feature extractor with numpy |
| Speech to text | whisper.cpp tiny or base | MIT | tiny 75 MiB disk, about 273 MB RAM; base 142 MiB, about 388 MB | Pi listed, no table; amarrmb saw over 170 s for 2 s with distil-whisper (claimed, runtime unclear) | Maybe: measure before any plan |
| Speech to text | Moonshine tiny | code MIT; legacy non-English models non-commercial | about 1 MB micro variant | qdrant uses it on the robot, no number | Maybe: English only |
| Speech to text | Parakeet TDT 0.6B v3 | CC-BY-4.0 | 600M parameters, 740 MB | 0.28 s for 3 s of speech on 6 desktop threads (issue 704) | Hub only |
| Text to speech | Piper | MIT, archived 2025-10-06; successor OHF-Voice/piper1-gpl is GPL | many voices | Pi 3B: only the low voice usable (claimed) | Maybe: license check on the successor |
| Text to speech | Kokoro 82M | Apache-2.0 per Rose credits | about 200 MB | about 3 s per second of audio on a CPU (thc1006, claimed); 8x slower than real time on the robot board (amarrmb, ambiguous) | Hub only; dead end on the CM4 |
| Text to speech | Phonon 31M, Kitten mini 0.8 (80M) | Phonon 31M Apache-2.0 per the server docs; the README also lists a Phonon 40M as CC BY-NC | English, CPU only | none on a Pi | Maybe: resolve the Phonon license conflict first |
| Text to speech | Qwen3-TTS 1.7B | not read | GGML, CUDA or Metal | 130 ms first audio on a hosted GPU (claimed) | Hub only |
| Sound events | YAMNet | Apache-2.0 per TF Hub | MobileNet v1, 16 kHz, 521 classes | none on a small CPU | Use: tiny; measure it |
| Sound events | PANNs | MIT | Cnn14 | CUDA examples | Server side only |
| Gesture from text | MiniLM-L12 classifier, `HuggingFaceM4/reachy-gestures` | not read | 118 MB int8 ONNX | 62 ms (user turns), 97 ms (robot sentences); load 0.4 s ahead-of-time; measured on a CM4 by the author | Use: stock already ships it |
| Object detection | Ultralytics YOLO | AGPL-3.0 or paid | YOLO26n NCNN 9.4 MB | Pi 5: 67 ms NCNN, 126 ms ONNX | Avoid for the product |
| Face recognition | InsightFace | code MIT; models non-commercial | not read | none | Avoid: model license |
| Face recognition | SCRFD plus ArcFace | not read | TensorRT | Jetson only | Avoid on the CM4 |
| Speaker ID, emotion | SpeechBrain ECAPA | Apache-2.0 | recipes | none | Server side only |
| Noise, echo | XVF3800 on the robot (always-on echo cancellation, 180 degree direction of arrival, `/api/state/doa`) | n/a | n/a | n/a | Use: already stock. It also gates the user while the robot speaks (local-assistant) and learns motor noise (SDK issue 1334, open) |
| Noise | RNNoise (BSD-3-Clause); DeepFilterNet (MIT or Apache-2.0) | as listed | 48 kHz | none; DeepFilterNet runs on a GPU box in sts-pipeline | Maybe RNNoise; avoid DeepFilterNet on the CM4 |
| Accelerator | Hailo AI HAT | MIT examples | Pi 5 only per its page | none | Avoid: CM4 not listed |
| Runtime | ONNX Runtime (XNNPACK) | MIT | 27 MB in the Rust daemon | see above; version 1.27.0 exactly scores openWakeWord near zero | Use: pin and test on the robot |
| Runtime | llama.cpp for Gemma 4 E4B | MIT | 4.6 GB Q4_0 file | no Pi tokens per second published | Hub only; the file exceeds a 4 GB CM4 |
| Runtime | MiniCPM5-1B Q4_K_M | not read | small | not measured by anyone | Maybe: plan entry M-R6 |

Not read in full, so not cited: Coral, ncnn, LiteRT, OpenVINO, EfficientDet, MobileNet-SSD, RT-DETR, AST, BEATs, SpeexDSP, WebRTC audio processing, Porcupine terms.

## 7. Licenses and reuse limits

Ideas and measured numbers are free to cite. Code is reusable only under a license that allows it. Repos with no license file give us no copy right.

| Item | License or term | May we | May we not |
|---|---|---|---|
| openWakeWord pretrained models | CC BY-NC-SA 4.0 | Study; train our own head on the feature models if the feature models' license is cleared (issue 348, unsettled) | Ship the shipped heads, or the Hey Reachy head (also NC), in a product |
| Pollen's `nanowakeword-wake-up` head | not settled by Pollen | Read the design | Ship it before Pollen states a license |
| Parakeet TDT 0.6B v3 | CC-BY-4.0 | Use with attribution | Drop the credit |
| Gemma 4 | Gemma Terms of Use, not OSI; ReachyChatOffline says Apache-2.0 (claimed, unchecked) | Use after reading the terms | Treat it as open source in a license table |
| Qwen3-VL-4B, Kokoro-82M | Apache-2.0 (Rose credits) | Use | n/a |
| Nemotron, Cosmos | NVIDIA model terms, not read | Nothing until read | Ship |
| Moonshine legacy non-English models | non-commercial | English model, code MIT | Ship the legacy models |
| OmniVoice, Phonon 40M, Pocket TTS Farsi v2 | CC-BY-NC | Research | Ship |
| Piper | MIT, archived; successor is GPL | Use the archived MIT build | Pull the GPL successor into a non-GPL product without a check |
| praat-parselmouth | GPL-3.0 or later | Install separately for a test | Link it into our host |
| Ultralytics YOLO | AGPL-3.0 | Learn the idea | Use in the product |
| InsightFace models | non-commercial; `buffalo_l` needs a commercial license | Code under MIT | Ship the models |
| Porcupine | needs an AccessKey | n/a | Use: breaks local-first |
| Chinese Piper voice | data license "Unknown" | n/a | Ship |
| Voice clone clips (hermes-sts), a celebrity clone (n1ur0) | not stated, or no consent | n/a | Copy |
| No license file: hermes-sts-server, reachy-echo, reachy_vision, reachy_mini_gst | none | Ideas and numbers | Copy code |
| reachy_mini_daemon_rs | Apache-2.0 in `Cargo.toml`, no LICENSE file | Watch | Copy before a LICENSE file lands |
| CC-BY-4.0 docs (sts-pipeline) | CC-BY-4.0 | Copy text with attribution | Drop attribution |

## 8. Claims that failed verification

Stop repeating these.

- **"Offline" or "fully local" with leaks.** Pollen's local mode still sends telemetry, an IP time-zone lookup and downloads. local-assistant traced six outbound calls in software that says offline, and the daemon since 1.13.0 sends anonymous telemetry unless switched off. The Hugging Face post's "fully local" covers the voice loop only.
- **"1.13 s median" for Pollen's hosted path.** It is a timer: the server holds the final transcript until the reopen grace ends, so the model speed hardly matters. The map's "57 ms after the final transcript" is the same artifact.
- **dwain-barnes README.** It lists tools; the local code sends none (`openai_realtime.py:527`, `:823-825`). "Under 3 s" and "3 GB" have no log. Leftover docstrings name three other models.
- **reachy-claw "sub-200 ms".** It adds STT first token (about 50 ms) and TTS (about 60 ms) on a Jetson and leaves out the LLM.
- **phola "about 3 s".** It leaves out a 2.0 s silence wait in the code. README and PLAN disagree on the Whisper model.
- **ReachyChatOffline "under a second".** The measured full path is a 590 ms median over 15 turns on a 96 GB M3 Max with Kokoro. The later default TTS claim (0.7 to 0.8 s) was not measured. Its tools exist as schemas that nothing calls. Its "barge-in just works" assumption conflicts with local-assistant's measurement.
- **HP post "under 2.5 s".** Its own capture rule waits for three silent 1 s chunks, which adds 3 s on every utterance, so the number cannot be end of speech to first audio.
- **reachy-echo.** The index said "Vosk wake word"; the code uses openWakeWord. Direction of arrival is never wired, so every wake turns the head 90 degrees. "Fully offline on a Pi 3B" rests on Vosk taking 2 to 4 s a command.
- **ReachyMiniChat "offline".** Three of eight versions send text to Microsoft's Edge-TTS cloud.
- **thc1006 "sub-second turn" and "50 Hz tracking".** Both claimed. The "audio goes silent after long uptime" note has no root cause in the repo; its own ADR points to a daemon grown to 1.8 to 2.0 GB.
- **amarrmb "Pi5".** Pollen and our own docs say the Wireless body has a CM4, so its CPU speech numbers carry an unverified hardware label.
- **Hey Reachy and andyjmorgan wake word scores.** 82% clean and 98% accuracy come from synthetic or validation sets. The same Hey Reachy model catches 33% at 3 dB. saintpete's "0.00 false accepts per hour over 75 minutes" (issue 514) against Pollen's "2 in about 25 minutes" shows how far the numbers move.
- **Pi 5 numbers as CM4 numbers.** The 11 ms and 15.7 ms wake word claims were on a Pi 5. Pollen's 15 ms is for the embedding on a CM4.
- **Hugging Face 16 GB Mac budget.** On a 16 GB MacBook M4, the full speech-to-speech pipeline needed 4.8 GB (Qwen3-TTS) or 6.6 GB (Kokoro), froze the Mac and took 14 to 56 s a sentence.
- **JFrog.** Its `--localhost-only` finding is fixed on current source (a host and origin guard). Two CVEs it names (96455 and 53605) are not in GitHub's advisory list, and "0.2.7" is not an SDK version. Treat those two as unconfirmed. Live audit on our robot: daemon 1.16.0 still listens on every interface with no authentication (review 07).
- **Pollen's "$0.25 an hour against $45k a month".** A team statement with no method shown.
- **Our earlier draft.** It said NVIDIA gave no latency figures (it gave 1.07 s and 1.34 s warm), and that no STT had been tried on a CM4 (amarrmb claims one, with no log).

## 9. Where to read more

- [Prior-art index](prior-art-index.md): 196 rows with priorities, plus 423 compact rows.
- Review 01: [Pollen platform](prior-art/01-pollen-platform.md), the daemon, media, lifecycle and the SDK pin gap.
- Review 02: [Pollen apps and wake word](prior-art/02-pollen-apps-and-wake.md), PR 1626, the stock app, the mobile app.
- Review 03: [speech-to-speech server](prior-art/03-speech-to-speech-server.md), events, turn design, what can run on a CM4.
- Review 04: [desktop and PC local forks](prior-art/04-desktop-local-forks.md), twelve efforts with claimed against measured latency.
- Review 05: [Jetson and GPU builds](prior-art/05-jetson-and-gpu-builds.md), per-stage latency, memory, body-side faults.
- Review 06: [feature builds](prior-art/06-feature-builds.md), cry and object alerts, timers, wake words, memory.
- Review 07: [security and reverse engineering](prior-art/07-security-and-reverse-engineering.md), the live audit and hardening list.
- [Lessons learned](lessons-learned.md): the catalog of lessons from these reviews.
- [What Pollen's local post means for MaiPai Local](pollen-local-blog-guidance.md): protocol, boundary and tiers.
- [Experience map](experience-map.md) and [build and prove plan](build-and-prove-plan.md): the row and plan ids used above.
