---
title: Reachy Mini prior-art index
type: reference
audience: developer
---

# Reachy Mini prior-art index

Index of every effort found to run Reachy Mini locally or rebuild its stock experience: Pollen and Hugging Face material, community builds, posts, issues, forks and adjacent projects. Each row has a priority (A deep review, B skim, C reference) and whether it carries implementation specifics. Built 2026-12-09.

## How to read this

- Priority A: describes how something is built, with code, config or numbers worth a reviewer. B: partial or narrow. C: reference only, or low signal.
- Dates are created and last push from the GitHub API; Hugging Face dates are last modified. Blog dates are the dates printed on the page. `n/r` means not read or not shown.
- Specifics: Y means the source has code, config or numbers; not read means the row comes from a listing only.
- Facts in the Claim column come from READMEs or pages read in this pass, except rows marked not read. Claimed numbers are the authors' own.
- The GitHub search is name, description and README based, so some real efforts with different wording may be missing. Hugging Face coverage came from the public API (search by name; about 260 Spaces, 50 models, 40 datasets matched).

## Coverage and counts

- Rows below: 196 detailed rows plus 423 compact reference rows (section 8) and 105 low-signal hobby repos counted but not listed.
- Priority counts of the detailed rows: A 51, B 92, C 53.
- Kinds of the detailed rows: repo 97, fork 45, blog 19, Space 6, docs 4, forum 4, issues 4, vendor 3, dataset 2, model 2, tutorial 2, news 2, issue 2, package 1, advisories 1, talk 1, video 1.
- GitHub repository searches run: 138 queries, plus 30 Hugging Face API searches, 9 code searches by API, 16 web searches and 40 page fetches. Details in section 9.
- Stop rule: the owner asked to stop after three rounds with no new A or B. Name, topic and README keyword rounds each added A or B rows. The next round (20 queries) added one A (n1ur0/reachy-mini-chat-app) and a few B. The two rounds after it (12 keyword queries, then 10 code searches, the latter partly cut off by the API rate limit) added no A and one B each. So the rule is met for A and not for B; one more round of code search after the rate limit resets would settle B.

Open the three links first: the [Hugging Face local post](https://huggingface.co/blog/local-reachy-mini-conversation), the [speech-to-speech repo](https://github.com/huggingface/speech-to-speech) and the [official conversation app](https://github.com/pollen-robotics/reachy_mini_conversation_app).

## 1. Pollen Robotics and Hugging Face

| Name | Kind | Owner | License | Created / last | Stars | Size | Claim | Covers | Prio | Specifics |
|---|---|---|---|---|---|---|---|---|---|---|
| [pollen-robotics/reachy_mini](https://github.com/pollen-robotics/reachy_mini) | repo | pollen-robotics | apache-2.0 | 2025-05-13 / 2026-12-09 | 1712 | 745 MB | Official SDK, daemon (REST on 8000, WebRTC signaling 8443), JS and Python SDKs, AGENTS.md for coding agents | motion, audio, camera, daemon | A | Y |
| [pollen-robotics/reachy_mini_conversation_app](https://github.com/pollen-robotics/reachy_mini_conversation_app) | repo | pollen-robotics | apache-2.0 | 2025-09-01 / 2026-12-08 | 375 | 10 MB | Stock conversation app: realtime voice, tools, profiles, layered motion, local mode via HF_REALTIME_WS_URL | voice loop, motion, tools, vision | A | Y |
| [huggingface/speech-to-speech](https://github.com/huggingface/speech-to-speech) | repo | huggingface | apache-2.0 | 2024-08-07 / 2026-12-09 | 13982 | 9 MB | Open realtime cascade (Silero, Parakeet, Qwen, Qwen3-TTS) speaking an OpenAI Realtime subset | STT, LLM, TTS, VAD | A | Y |
| [pollen-robotics/reachy_mini_homeassistant](https://github.com/pollen-robotics/reachy_mini_homeassistant) | repo | pollen-robotics | other | 2026-05-13 / 2026-10-29 | 20 | 368 KB | Official Home Assistant integration: mDNS discovery, five polled REST routes, camera over WebRTC | home integration | A | Y |
| [Reachy Mini goes fully local](https://huggingface.co/blog/local-reachy-mini-conversation) | blog | Hugging Face (A. Mahla, A. Marafioti) | not stated | 2026-05-27 | n/a | n/a | Recipe: llama.cpp Gemma 4 E4B or MLX Qwen3-4B plus speech-to-speech; no numbers | STT, LLM, TTS, VAD | A | Y (flags, ports, versions) |
| [Reachy Mini talks with an open realtime voice](https://pollen-robotics.com/reachy-mini/blog/open-realtime-voice/) | blog | Pollen (Marafioti, Mahla, Frere) | Apache-2.0 (engine) | 2026-07-15 | n/a | n/a | Open backend is the only supported voice backend; cost claim $0.25 per hour | voice backend | A | N (links a deep dive) |
| [Hugging Voice (open realtime voice you can run yourself)](https://huggingface.co/spaces/HuggingFaceM4/hugging-voice) | Space | HuggingFaceM4 | n/r | n/r | 70 likes | n/r | Demo of the open realtime voice; deep dive linked from the Pollen post (page body not readable) | voice backend | A | unknown, review |
| [Eyes, ears, and a voice: building the media stack](https://huggingface.co/blog/pollen-robotics/reachy-mini-media-stack) | blog | Pollen (Danieau, Lozovskaya, Pascal, Pirrone) | n/r | 2026-06-10 | n/a | n/a | GStreamer plus WebRTC; XVF3800 echo cancellation and 180 degree DoA; 100 ms glass-to-glass | audio, camera | A | Y |
| [One Protocol to Move Them All (WebRTC)](https://pollen-robotics.com/reachy-mini/blog/webrtc/) | blog | Pollen (Dussieux, Danieau, Frere) | n/r | 2026-09-30 | n/a | n/a | One WebRTC link for audio, video and motor data channel; HF OAuth; BLE first boot | transport, auth | A | Y (partial) |
| [A galaxy in your palm (software stack)](https://pollen-robotics.com/reachy-mini/blog/software-stack/) | blog | Pollen (Dussieux, Frere) | n/r | 2026-09-30 | n/a | n/a | Stock voice chat in the mobile app, generated personalities, guided wake-up, Space-based store | stock experience | A | Y (behavior) |
| [From Python to JavaScript](https://pollen-robotics.com/reachy-mini/blog/from-python-to-js/) | blog | Pollen (Frere, Dussieux) | n/r | 2026-09-30 | n/a | n/a | JS apps default; conversation engine planned to move into the daemon; robot as audio hub | app model | A | Y |
| [Adding MCP Tools to Reachy Mini](https://pollen-robotics.com/reachy-mini/blog/adding-mcp-tools/) | blog | Pollen (A. Lozovskaya) | n/r | 2026-06-03 | n/a | n/a | Remote tools from public Gradio Spaces over /gradio_api/mcp/; tools.txt gating | tools | A | Y |
| [NVIDIA brings agents to life with DGX Spark and Reachy Mini](https://huggingface.co/blog/nvidia-reachy-mini) | blog | HF and NVIDIA (Boudier, Khalil, Fong) | n/r | 2026-01-05 | n/a | n/a | Pipecat plus NeMo Agent Toolkit plus router; local or cloud; no latency | LLM routing, vision | A | Y |
| [Building a Fully Local Voice AI Agent on a Reachy Mini](https://huggingface.co/blog/curtburk/reachy-voice-agent) | blog | HP, NVIDIA, HF, Pollen (Burkhalter et al.) | not stated | 2026-04-06 | n/a | n/a | CM4 posts audio to a GB10 box; under 2.5 s; eight lessons that broke | whole loop | A | Y |
| [Reachy Mini docs (66 pages, v1.16.0)](https://huggingface.co/docs/reachy_mini/v1.16.0/llms.txt) | docs | Pollen / HF | Apache-2.0 | 2026 (v1.16.0) | n/a | n/a | Priority pages: media-architecture, cloud-backend-consumer, lifecycle-contract, REST API, integration, hardware, troubleshooting, roadmap, home_assistant, sound_doa, sound_tts | everything | A | Y |
| [pollen-robotics/reachy-mini-os](https://github.com/pollen-robotics/reachy-mini-os) | repo | pollen-robotics | bsd-3-clause | 2025-10-16 / 2026-11-24 | 30 | 1 MB | pi-gen build of the robot OS image for the CM4 (reflash guide) | OS image | B | Y |
| [pollen-robotics/reachy-mini-desktop-app](https://github.com/pollen-robotics/reachy-mini-desktop-app) | repo | pollen-robotics | apache-2.0 | 2025-11-13 / 2026-12-04 | 138 | 94 MB | Reachy Mini Control desktop app (Lite host) | setup, daemon host | B | Y |
| [pollen-robotics/reachy-mini-motor-controller](https://github.com/pollen-robotics/reachy-mini-motor-controller) | repo | pollen-robotics | apache-2.0 | 2025-05-23 / 2026-12-01 | 70 | 172 KB | Low-level Rust motor communication layer | motors | B | Y |
| [pollen-robotics/reachy_mini_dances_library](https://github.com/pollen-robotics/reachy_mini_dances_library) | repo | pollen-robotics | apache-2.0 | 2025-09-04 / 2026-11-16 | 19 | 47 MB | Dance moves library used by the stock app | motion content | B | Y |
| [pollen-robotics/reachy_mini_toolbox](https://github.com/pollen-robotics/reachy_mini_toolbox) | repo | pollen-robotics | apache-2.0 | 2025-09-01 / 2025-12-07 | 11 | 34 KB | Tools for building behaviors | motion | B | Y |
| [brainwavecollective/reachy-eyes](https://github.com/brainwavecollective/reachy-eyes) | repo | brainwavecollective | none stated | 2026-01-17 / 2026-10-23 | 16 | 10 MB | LED eyes board; owner of the open freeze problem reachy-eyes#3 | eyes hardware | B | Y |
| [brainwavecollective/anima-engine](https://github.com/brainwavecollective/anima-engine) | repo | brainwavecollective | none stated | 2026-02-19 / 2026-03-14 | 5 | 309 KB | Emotion motion from spoken words (used by the anima conversation app Space) | emotion mapping | B | Y |
| [pollen-robotics/winnie_nfc](https://github.com/pollen-robotics/winnie_nfc) | repo | pollen-robotics | apache-2.0 | 2026-10-27 / 2026-12-01 | 0 | 196 KB | Driver for the NFC hat board | accessories | B | Y |
| [Animate Reachy Mini in Blender](https://pollen-robotics.com/reachy-mini/blog/animate-in-blender/) | blog | Pollen | n/r | 2026-10-29 | n/a | n/a | Blender add-on drives the robot live and shares moves | motion authoring | B | Y (not read) |
| [Reachy Mini announcement](https://pollen-robotics.com/reachy-mini/blog/reachy-mini-announcement/) | blog | Pollen | n/r | 2025-07-09 | n/a | n/a | Launch post, price from $399 | product | B | N |
| [curtburk/Robotic-medical-AI-assistant](https://github.com/curtburk/Robotic-medical-AI-assistant) | repo | curtburk | none stated | 2026-03-11 / 2026-04-13 | 0 | 1 MB | Source for the post above | whole loop | B | Y |
| [brevdev/reachy-personal-assistant](https://github.com/brevdev/reachy-personal-assistant) | repo | brevdev | apache-2.0 | 2025-12-29 / 2026-03-10 | 45 | 5 MB | NVIDIA Brev reference (Pipecat, NeMo Agent Toolkit); upstream of Sparky and others | LLM, vision, TTS | B | Y |
| [Docs index of the other 58 pages](https://huggingface.co/docs/reachy_mini/v1.16.0/llms.txt) | docs | Pollen / HF | Apache-2.0 | 2026 | n/a | n/a | Platform guides (Wireless, Lite, simulation, mobile app, NFC hats), SDK, examples, API | reference | B | Y |
| [Pollen org Spaces (about 40)](https://huggingface.co/pollen-robotics/spaces) | Space list | pollen-robotics | mixed | 2025-2026 | n/a | n/a | reachy_mini_conversation_app (194 likes), Reachy_Mini store page (170), reachy-mini-chatbox, reachy-mini-3d-voice, text-to-motion, tool Spaces (search, weather, time, knowledge), reachy_mini_central, reachy_mini_testbench, radio, clock, remote control | apps, tools | B | Y (per Space) |
| [Pollen datasets: emotions, dances, official-app-store, wall-data, store_data](https://huggingface.co/datasets/pollen-robotics/reachy-mini-emotions-library) | dataset | pollen-robotics | n/r | 2026-12-01 | 23 likes | n/r | Recorded emotion moves (19.7k downloads) and dances (3.6k) | motion content | B | Y |
| [Hey Reachy wake word model and Spaces](https://huggingface.co/models/YannisTevissen/hey-reachy-wakeword) | model + Spaces | YannisTevissen, luisomoreau, fcollonval | n/r | 2025-12 | 5 likes | n/r | Wake word: Edge Impulse (about 2.5 h synthetic data) and openWakeWord Spaces | wake word | B | Y (README) |
| [Community datasets and models (about 50): detection, motion planners, stickers](https://huggingface.co/api/datasets?search=reachy_mini) | dataset/model | many | mixed | 2025-2026 | low | n/r | Examples: FabienDanieau/reachy-mini-detection (v2), diwank motion-planner LoRAs, binhpham motion library, nemanul hand-gesture control | vision, motion | C | N |

## 2. Community builds

| Name | Kind | Owner | License | Created / last | Stars | Size | Claim | Covers | Prio | Specifics |
|---|---|---|---|---|---|---|---|---|---|---|
| [dwain-barnes/reachy_mini_conversation_app_local](https://github.com/dwain-barnes/reachy_mini_conversation_app_local) | repo | dwain-barnes | n/r | n/r | n/r | n/r | Fork of muellerzr app: Ollama or LM Studio, Distil-Whisper, Kokoro, SmolVLM2; claims under 3 s and 3 GB | STT, LLM, TTS, vision | A | Y |
| [thc1006/reachy-mini-agent](https://github.com/thc1006/reachy-mini-agent) | repo | thc1006 | apache-2.0 | 2026-04-15 / 2026-06-21 | 3 | 2 MB | Qwen3-8B, Qwen2.5-VL, faster-whisper, Kokoro, YuNet, MediaPipe; WebRTC to daemon; audio goes silent after long uptime | whole loop, vision | A | Y |
| [jnnorthway/reachy_assistant](https://github.com/jnnorthway/reachy_assistant) | repo | jnnorthway | n/r | n/r | n/r | n/r | Fork with local Silero VAD, local barge-in, memory, systemd; tuned Kevin profile | VAD, barge-in, memory | A | Y |
| [tysonthomas9/local-assistant](https://github.com/tysonthomas9/local-assistant) | repo | tysonthomas9 | apache-2.0 | 2026-09-26 / 2026-10-05 | 0 | 2 MB | Upstream app unmodified via wrappers; hey jarvis wake word; Parakeet, gemma4:26b, Qwen3-TTS; 2 x 3090 | wake word, whole loop | A | Y |
| [reijinarudo/reachy-rose](https://github.com/reijinarudo/reachy-rose) | repo | reijinarudo | mit | 2026-10-09 / 2026-10-09 | 0 | 144 KB | Mac mini M4 24 GB: Qwen3-VL-4B Q6_K, Parakeet, Kokoro; about 4 s; 8 to 9 GB | whole loop on a Mac | A | Y |
| [kamjin3086/reachy-mini-sts-pipeline](https://github.com/kamjin3086/reachy-mini-sts-pipeline) | repo | kamjin3086 | other | 2026-06-04 / 2026-06-07 | 2 | 400 KB | AMD Strix Halo ROCm: Paraformer, Gemma-4-E4B, Qwen3-TTS, DeepFilterNet; 1.0 s first audio; debug record | whole loop, denoise | A | Y |
| [ravediamond/baby-reachy-mini-companion](https://github.com/ravediamond/baby-reachy-mini-companion) | repo | ravediamond | apache-2.0 | 2026-01-28 / 2026-02-15 | 10 | 6 MB | Seven local models incl. YAMNet cry detection and YOLO; measured latency table; echo muting | sound events, vision, tools | A | Y |
| [NVIDIA-AI-IOT/reachy-mini-jetson-assistant](https://github.com/NVIDIA-AI-IOT/reachy-mini-jetson-assistant) | repo | NVIDIA-AI-IOT | apache-2.0 | 2026-02-27 / 2026-11-14 | 46 | 4 MB | Orin Nano 8 GB: Cosmos-Reason2-2B Q4_K_M, faster-whisper, Kokoro, YuNet; 100 Hz motion controller | whole loop on a Jetson | A | Y |
| [dwain-barnes/reachy-mini-gguf-assistant](https://github.com/dwain-barnes/reachy-mini-gguf-assistant) | repo | dwain-barnes | apache-2.0 | 2026-08-31 / 2026-09-01 | 0 | 3 MB | Jetson with two GGUF models (Gemma 4 E2B hears and sees); no STT model | audio-native LLM | A | Y |
| [suharvest/reachy-claw](https://github.com/suharvest/reachy-claw) | repo | suharvest | mit | 2026-03-10 / 2026-07-28 | 40 | 73 MB | Sub-200 ms claim; sherpa-onnx; Ollama or OpenClaw; Seeed Realtime V2 gateway | whole loop | A | Y |
| [alex-audible/ReachyChatOffline](https://github.com/alex-audible/ReachyChatOffline) | repo | alex-audible |  | 2026-06-17 / 2026-09-23 | 0 | 2 MB | Apple Silicon MLX voice-to-voice, claimed under one second, voice cloning | whole loop on a Mac | A | Y |
| [gweakliem/reachy-echo](https://github.com/gweakliem/reachy-echo) | repo | gweakliem |  | 2026-06-04 / 2026-06-06 | 0 | 205 KB | smart speaker replacement: Vosk wake word, timers, offline on Raspberry Pi 3B or newer | wake word, small hardware | A | Y |
| [alexhegit/ReachyMiniChat](https://github.com/alexhegit/ReachyMiniChat) | repo | alexhegit | apache-2.0 | 2026-01-17 / 2026-05-13 | 17 | 120 MB | Ollama chat with emotion and dance demo; faster-whisper; eSpeak offline option; 17 stars | whole loop, emotion | A | Y |
| [FyrbyAdditive/Sparky](https://github.com/FyrbyAdditive/Sparky) | repo | FyrbyAdditive | apache-2.0 | 2026-07-03 / 2026-07-10 | 1 | 19 MB | Fully offline fork of the NVIDIA reference on two DGX Sparks; table of cloud-to-local swaps | whole loop | A | Y |
| [MisterRat/Reachy_Mini_Local_Studio](https://github.com/MisterRat/Reachy_Mini_Local_Studio) | repo | MisterRat | apache-2.0 | 2026-12-01 / 2026-12-09 | 0 | 288 KB | Desktop app, no cloud: any OpenAI-compatible LLM; swaps the robot software away from Pollen daemon | app, daemon swap | A | Y |
| [amarrmb/reachy-mini](https://github.com/amarrmb/reachy-mini) | repo | amarrmb | apache-2.0 | 2026-02-10 / 2026-05-01 | 4 | 200 KB | Jetson offline voice and vision on jetson-assistant, 9 motion tools, character profiles | whole loop, tools | A | Y |
| [jimenezcarrero/reachy-ventunoq](https://github.com/jimenezcarrero/reachy-ventunoq) | repo | jimenezcarrero | apache-2.0 | 2026-11-01 / 2026-11-01 | 1 | 13 MB | Whole mind on one Arduino VENTUNO Q board; fixes a mic that heard nothing | small hardware | A | Y |
| [abonillabeeche/reachy-mini-selfhosted-realtime](https://github.com/abonillabeeche/reachy-mini-selfhosted-realtime) | repo | abonillabeeche | other | 2026-07-14 / 2026-12-09 | 0 | 1 MB | Kubernetes plus Ollama backend for the conversation app; text LLM plus VLM hybrid; DGX Spark | backend, vision | A | Y |
| [mrjonathanm/hermes-sts-server](https://github.com/mrjonathanm/hermes-sts-server) | repo | mrjonathanm |  | 2026-07-17 / 2026-07-08 | 0 | 6 MB | Local STS server for the app with Hermes Agent, Chinese first, memory, search | backend | A | Y |
| [n1ur0/reachy-mini-chat-app](https://github.com/n1ur0/reachy-mini-chat-app) | repo | n1ur0 | apache-2.0 | 2026-07-18 / 2026-07-18 | 0 | 727 KB | Qwen3-ASR subprocess, llama.cpp, Qwen3-TTS voice clone (pt-PT) | whole loop | A | Y |
| [phola/reachy-brain](https://github.com/phola/reachy-brain) | repo | phola |  | 2026-04-06 / 2026-04-06 | 6 | 20 KB | Whisper STT, Gemma 4, Kokoro, fully on-device | whole loop | A | Y |
| [reachy-mlx-vlm (Pocket-science)](https://git.ddq.nl/Pocket-science/reachy-mlx-vlm) | repo (Gitea) | Norbert Schmidt | MIT | 2026-05-12 (last) | 0 | n/r | Qwen3-ASR, Gemma 4 26B-A4B, Spark-TTS on a Mac; bracket-tag tools; 3 to 6 s | whole loop on a Mac | A | Y |
| [muellerzr/reachy_mini_conversation_app](https://github.com/muellerzr/reachy_mini_conversation_app) | repo | muellerzr | apache-2.0 | 2025-12-20 / 2025-12-22 | 8 | 3 MB | Upstream of the dwain-barnes fork ("fully local version") | STT, LLM, TTS | B | Y |
| [bwv988/reachy_mini_conversation_app_local](https://github.com/bwv988/reachy_mini_conversation_app_local) | repo | bwv988 | apache-2.0 | 2026-09-28 / 2026-10-11 | 0 | 5 MB | Fork of the dwain-barnes fork | STT, LLM, TTS | B | Y |
| [vishal7439/reachy-mini-rdkx5](https://github.com/vishal7439/reachy-mini-rdkx5) | repo | vishal7439 | apache-2.0 | 2026-12-02 / 2026-12-03 | 0 | 3 MB | Reachy Mini replica on D-Robotics RDK X5, YOLOv8n on BPU at 30 FPS, offline voice | hardware clone | B | Y |
| [ashish139/reachy-hindi](https://github.com/ashish139/reachy-hindi) | repo | ashish139 |  | 2026-09-21 / 2026-09-21 | 0 | 13 KB | Hindi speech-to-speech loop, phase 1 text only | language | B | Y |
| [aabyzov/reachy_local_voice (Space)](https://huggingface.co/spaces/aabyzov/reachy_local_voice) | Space | aabyzov | n/r | 2026-04-13 | 1 like | n/r | faster-whisper, Ollama, macOS say; no cloud | whole loop | B | Y (README) |
| [Jacid23/reachy_mini_conversation_app_local (Space)](https://huggingface.co/spaces/Jacid23/reachy_mini_conversation_app_local) | Space | Jacid23 | n/r | 2026-06-02 | 0 | n/r | OpenWebUI-compatible chat, Faster-Whisper, Chatterbox TTS, vision, profiles | whole loop | B | Y (README) |
| [Domotick/ReachyPi (Space/model)](https://huggingface.co/Domotick/ReachyPi) | model repo | Domotick | not stated | 2026 | n/r | n/r | Pi 5 SD image so a Lite runs wireless (daemon 1.8.4); CM5 swap untested | hardware, OS | B | Y |
| [Home Assistant voice-satellite Spaces and repos](https://huggingface.co/spaces/djhui5710/reachy_mini_home_assistant) | Space | djhui5710 (32 likes), domotick, artfix0, lichao622; repos cuichaobaobao/reachy_mini_ha_voice, ha-china/Reachy_Mini_For_Home_Assistant | n/r | 2026-02 to 2026-12 | 32 likes | n/r | ESPHome protocol satellite with micro and openWakeWord; HA does STT and TTS | wake word, HA voice | B | Y (README) |
| [ha-china/ha-reachy-mini-card](https://github.com/ha-china/ha-reachy-mini-card) | repo | ha-china |  | 2026-01-04 / 2026-03-12 | 5 | 57 MB | Lovelace card with live 3D robot | HA UI | B | Y |
| [chiwaichan/chiwaichan-reachy-mini-strands-agent-jetson-thor](https://github.com/chiwaichan/chiwaichan-reachy-mini-strands-agent-jetson-thor) | repo | chiwaichan |  | 2026-09-02 / 2026-09-02 | 0 | 3 MB | Strands agent loop on Jetson Thor (see AWS posts) | wake word, agent | B | Y |
| [marckarp/reachy-openshell-thor](https://github.com/marckarp/reachy-openshell-thor) | repo | marckarp | apache-2.0 | 2026-10-13 / 2026-10-13 | 0 | 190 KB | OpenShell policy-governed natural language control on Jetson Thor | safety | B | Y |
| [metahubaifeel/reachy-mini-harness](https://github.com/metahubaifeel/reachy-mini-harness) | repo | metahubaifeel | mit | 2026-11-06 / 2026-11-06 | 1 | 29 KB | Intent fast path before waking a model | latency | B | Y |
| [ankitaggarwal/everything-agent](https://github.com/ankitaggarwal/everything-agent) | repo | ankitaggarwal | mit | 2026-06-02 / 2026-06-21 | 0 | 64 MB | Always-on voice agent: wake word, fast router | wake word, routing | B | Y |
| [abhi/reachy-muse](https://github.com/abhi/reachy-muse) | repo | abhi | apache-2.0 | 2026-10-05 / 2026-11-25 | 0 | 9 MB | Muse voice gadget: on-robot, Muse-voice and companion modes | on-robot | B | Y |
| [khgouldy/reachy-orchestrator](https://github.com/khgouldy/reachy-orchestrator) | repo | khgouldy |  | 2026-02-08 / 2026-02-09 | 0 | 119 KB | Mac-side LLM orchestrator for conversation, vision, STT, TTS | orchestration | B | Y |
| [belambert/reachy-doa-tracker](https://github.com/belambert/reachy-doa-tracker) | repo | belambert |  | 2026-09-26 / 2026-09-26 | 0 | 230 KB | Direction of arrival tracker | DoA | B | Y |
| [GarraIA/garra-reachy-mini](https://github.com/GarraIA/garra-reachy-mini) | repo | GarraIA | apache-2.0 | 2026-07-31 / 2026-11-27 | 0 | 4 MB | Control panel with native face tracking | face tracking | B | Y |
| [Gaurav-Gosain/reachy_vision](https://github.com/Gaurav-Gosain/reachy_vision) | repo | Gaurav-Gosain |  | 2026-05-18 / 2026-05-18 | 8 | 102 KB | On-device face tracker for the Wireless, written in Odin | face tracking on CM4 | B | Y |
| [metahubaifeel/reachy-mini-face-tracking](https://github.com/metahubaifeel/reachy-mini-face-tracking) | repo | metahubaifeel | mit | 2026-11-05 / 2026-11-06 | 0 | 3 MB | Smooth face tracking for any pan-tilt head | face tracking | B | Y |
| [Timverhoogt/homebody](https://github.com/Timverhoogt/homebody) | repo | Timverhoogt | apache-2.0 | 2026-07-17 / 2026-10-28 | 4 | 6 MB | Home companion with local privacy controls and HA topics | companion | B | Y |
| [AndyDM9/andy-companion](https://github.com/AndyDM9/andy-companion) | repo | AndyDM9 | apache-2.0 | 2026-10-13 / 2026-10-30 | 0 | 33 MB | Companion for older adults living at home | care use case | B | Y |
| [eiffelai-labs/reachy-care](https://github.com/eiffelai-labs/reachy-care) | repo | eiffelai-labs | apache-2.0 | 2026-04-24 / 2026-04-24 | 0 | 438 KB | Companion for isolated elderly people | care use case | B | Y |
| [arkalia-luna-system/bbia-sim](https://github.com/arkalia-luna-system/bbia-sim) | repo | arkalia-luna-system | mit | 2025-07-15 / 2026-11-30 | 0 | 74 MB | Cognitive simulation engine (MuJoCo), hardware optional | emotion, simulation | B | Y |
| [vjg28/diy-reachy-mini](https://github.com/vjg28/diy-reachy-mini) | repo | vjg28 | other | 2026-11-29 / 2026-11-29 | 36 | 139 MB | Low-cost DIY build from generic parts (about $93) | hardware clone | B | Y |
| [autonomous-ai/lampOS](https://github.com/autonomous-ai/lampOS) | repo | autonomous-ai | apache-2.0 | 2026-06-04 / 2026-12-10 | 606 | 1047 MB | Voice-driven desk-lamp OS on Raspberry Pi (606 stars), tagged reachy-mini; ROS 2 and Python SDK | companion OS | B | Y |
| [nolte/reachy-mini-mcp](https://github.com/nolte/reachy-mini-mcp) | repo | nolte | mit | 2026-05-13 / 2026-09-14 | 0 | 645 KB | MCP server wrapping the daemon REST API | tools | B | Y |
| [RobinBeraud/reachy-mini-body-mcp](https://github.com/RobinBeraud/reachy-mini-body-mcp) | repo | RobinBeraud | apache-2.0 | 2026-11-30 / 2026-11-30 | 0 | 38 KB | MCP server with a bounded body | tools, safety | B | Y |
| [openrois/openrois-adapter-reachy-mini](https://github.com/openrois/openrois-adapter-reachy-mini) | repo | openrois | apache-2.0 | 2026-09-18 / 2026-12-07 | 0 | 210 KB | OpenRoIS (RoIS) adapter | interop | B | Y |
| [PokaMind/EMORI_Adapter](https://github.com/PokaMind/EMORI_Adapter) | repo | PokaMind | apache-2.0 | 2026-11-02 / 2026-11-14 | 0 | 4 MB | ROS 2 native Reachy Mini, ROS4HRI graph | ROS 2 | B | Y |
| [Blakemagne/reachy_mini_lite_hailo](https://github.com/Blakemagne/reachy_mini_lite_hailo) | repo | Blakemagne | n/r | n/r | n/r | n/r | Fork of the SDK targeting Hailo (no commits ahead listed) | accelerator | B | Y |
| [thomasgmeinder/embedded-x86-ai-old](https://github.com/thomasgmeinder/embedded-x86-ai-old) | repo | thomasgmeinder | bsd-3-clause | 2026-10-05 / 2026-12-07 | 0 | n/r | Lab folder 'reachymini-lab': robot that sees, listens and answers, fully local on AMD (found by code search; README line only) | whole loop on AMD | B | not read |
| [zhenyap8/reachy-consent](https://github.com/zhenyap8/reachy-consent) | repo | zhenyap8 | none stated | 2026-06-15 / 2026-06-15 | 0 | n/r | Surgical informed-consent assistant (found by code search) | use case | C | not read |
| [clenoble/sovereign](https://github.com/clenoble/sovereign) | repo | clenoble | none stated | 2026-02-23 / 2026-12-10 | 1 | n/r | Local-first computing environment with on-device AI; mentions Reachy only in code search hits | adjacent | C | not read |

## 3. Posts, vendor guides, forum and issue threads

| Name | Kind | Owner | License | Created / last | Stars | Size | Claim | Covers | Prio | Specifics |
|---|---|---|---|---|---|---|---|---|---|---|
| [Reachy Mini with local voice and image (Ana Paula Gomes)](https://www.anapaulagomes.me/post/2026/11/reachy-mini-local-voice-and-images/) | blog (personal) | Ana Paula Gomes | not stated | 2026-11-27 | n/a | n/a | Hybrid build: official app unchanged in local mode; own server speaks 18 of about 45 Realtime events; Silero, Parakeet Ultra, Kokoro, local qwen2.5vl:3b look tool; LLM is cloud text only; server code not published; next post promised on PT-BR and Parakeet language detection | server protocol, wake filter, vision | A | Y (numbers and problems) |
| [Reachy Mini x Strands Agent on Jetson Thor, part 5 (AWS Builder Center)](https://builder.aws.com/content/3KSJnrk4fvddSZLTAZIC4HBjT8R/reachy-mini-x-strands-agent-on-jetson-thor-part-the-voice-assistant-loop-wake-look-speak) | blog (series of 14) | Chiwai Chan (Datacom) | not stated | 2026-10-09 | n/a | n/a | Offline Vosk wake word, Piper then espeak-ng, Nemotron via Ollama, daemon with --no-media --no-wake-up-on-start, single worker owns the head | wake word, agent loop | A | Y |
| [Seeed wiki: local voice LLM on reComputer Jetson](https://wiki.seeedstudio.com/local_voice_llm_on_recomputer_jetson_for_reachy_mini/) | vendor guide | Seeed Studio | not stated | 2026-01-06 | n/a | n/a | Ollama llama3.2-vision:11b and qwen2.5:7b, Coqui TTS, FunASR; Lite on J501; no numbers | whole loop | A | Y (steps) |
| [Jetson AI Lab: Reachy Mini Jetson Assistant tutorial](https://www.jetson-ai-lab.com/tutorials/reachy-mini-jetson-assistant) | tutorial | Aditya Sahu (NVIDIA) | n/r | 2026 (no date) | n/a | n/a | Memory budgets on an 8 GB Orin Nano, udev rule, swap, CTranslate2 build | memory budgets | A | Y |
| [SDK issues #1384 to #1390 Reachy EVA: local wake word, shared audio bridge, wake-gated 30 s session, lifecycle motion, acceptance tuning (all closed)](https://github.com/pollen-robotics/reachy_mini/issues/1384) | issues | pollen-robotics | Apache-2.0 | 2026-08-30 | n/a | n/a | Five linked issues describing a local wake-gated conversation design and its acceptance tests | wake word, session, motion | A | Y |
| [Reachy Mini with local voice and image, Portuguese version](https://www.anapaulagomes.me/pt-br/post/2026/11/reachy-mini-voz-e-imagens-local/) | blog | Ana Paula Gomes | not stated | 2026-11-27 | n/a | n/a | Same post in Brazilian Portuguese | same | B | N |
| [anapaulagomes/reachy-mini-panelinha-tool](https://github.com/anapaulagomes/reachy-mini-panelinha-tool) | repo | anapaulagomes |  | 2026-11-27 / 2026-11-28 | 0 | 117 KB | Gradio MCP Space tool for recipes (author of the post); needs Serper key, so not offline | tools | B | Y |
| [Reachy Mini x Strands Agent, part 4 local vision (Cosmos Reason 2)](https://builder.aws.com/content/3KS7tHP7dbNGg49lbQxSgo1rzzg/reachy-mini-x-strands-agent-on-jetson-thor-part-local-vision-with-nvidia-cosmos-reason) | blog | Chiwai Chan | not stated | 2026-10 | n/a | n/a | Local vision tool on Jetson Thor | vision | B | Y (not read) |
| [Seeed wiki: Home Assistant integration](https://wiki.seeedstudio.com/reachymini_development_cases_home_assistant/) | vendor guide | Seeed Studio | not stated | 2026 | n/a | n/a | Explains mDNS, five polled routes, no auth on port 8000 | home integration | B | Y |
| [Seeed wiki: reflash the RPi ISO, install daemon from branch, troubleshooting, fleet dance, agents guide](https://wiki.seeedstudio.com/reachymini_platforms_reachy_mini_reflash_the_rpi_iso/) | vendor guide | Seeed Studio | not stated | 2026 | n/a | n/a | Recovery and developer workflow pages | OS image | B | Y (not read) |
| [Jeff Geerling: Testing Reachy Mini](https://www.jeffgeerling.com/blog/2026/testing-reachy-mini-hugging-face-robot/) | blog | Jeff Geerling | n/r | 2026-02-13 | n/a | n/a | Stock app calls OpenAI without consent, open ports without auth, IPv6 DNS first-boot failure | stock experience flaws | B | Y |
| [Hackaday: Reachy Mini gets all-local conversational AI](https://hackaday.com/2026/06/28/reachy-mini-desktop-robot-gets-all-local-conversational-ai/) | news | Donald Papp | n/a | 2026-06-28 | n/a | n/a | Restates the HF post; comments question hardware openness (CC BY-SA-NC) | overview | B | N |
| [Reddit r/LocalLLaMA thread "Reachy Mini Goes Fully Local"](https://www.reddit.com/r/LocalLLaMA/) | forum | Reddit | n/a | 2026 | n/r | n/r | Cited by kamjin3086 as the inspiration; page not reachable from this tool | discussion | B | unknown |
| [DEV: Echo grows up and becomes Hey Reachy (BioInfo)](https://dev.to/bioinfo/echo-grows-up-and-becomes-hey-reachy-4gf3) | blog | BioInfo | n/r | 2026 | n/a | n/a | Voice assistant journey; companion repo BioInfo/reachy | wake word, assistant | B | not read |
| [Arm learning path: Reachy Gladiator app on a Pi](https://learn.arm.com/learning-paths/cross-platform/build-a-reachy-robot-app-on-pi/reachy-app/) | tutorial | Arm | n/r | 2026 | n/a | n/a | Simulated Reachy Mini on a Raspberry Pi | Pi, simulation | B | not read |
| [SDK issue #1253 Wake up word (open)](https://github.com/pollen-robotics/reachy_mini/issues/1253) | issue | pollen-robotics | Apache-2.0 | 2026-07-03 | n/a | n/a | Request for a wake word in the platform | wake word | B | Y |
| [SDK issue #1334 Robot motor animation makes mic capture unintelligible for STT (open)](https://github.com/pollen-robotics/reachy_mini/issues/1334) | issue | pollen-robotics | Apache-2.0 | 2026-08-10 | n/a | n/a | Motor noise defeats STT on the Wireless | audio | B | Y |
| [SDK issue #1398 Expose battery and charging state through REST (open); #1402 voltage errors on battery (open)](https://github.com/pollen-robotics/reachy_mini/issues/1398) | issues | pollen-robotics | Apache-2.0 | 2026-09 | n/a | n/a | No battery API yet; motors latch input voltage error on battery | battery | B | Y |
| [SDK issues on audio and volume: #364, #569, #738, #807, #820, #845, #1319, #1436, #1579](https://github.com/pollen-robotics/reachy_mini/issues/1579) | issues | pollen-robotics | Apache-2.0 | 2025-11 to 2026-11 | n/a | n/a | All-zero mic audio on macOS and Jetson, volume set silences playback until restart, play_sound blocks 1.1 s, 48 kHz playback request | audio, volume | B | Y |
| [Conversation app issues: #617 wake word, #572 and #568 local barge-in and Silero, #574 session stops hearing, #608 turn gate, #267 self-hosted LLMs, #539 Qwen Omni backend, #544 memory in site-packages](https://github.com/pollen-robotics/reachy_mini_conversation_app/issues/617) | issues | pollen-robotics | Apache-2.0 | 2026-03 to 2026-11 | n/a | n/a | Open design questions for local voice | voice loop | B | Y |
| [Spaces search of ids containing reachy and local, wake, home](https://huggingface.co/api/spaces?search=reachy) | Space list | many | n/r | 2025-2026 | n/a | n/a | About 260 community Spaces; most are copies of the conversation app (zero likes); see section 4 | survey | B | N |
| [Coverage mirrors: nontrivial.ai, plushcap, letsdatascience, devbytes, book.st-hakky, tokenfeed, HN mirror (1 point)](https://nontrivial.ai/post/reachy-mini-goes-fully-local) | news | various | n/a | 2026-05 to 2026-06 | n/a | n/a | Restate the HF post | overview | C | N |
| Pollen Discord, Pollen forum, ROS Discourse, NVIDIA forums, r/homeassistant, YouTube, Medium | forum/video | n/a | n/a | n/a | n/a | n/a | Searched: no Reachy Mini specific threads found or reachable (Discord is login only; ROS threads are about Reachy 2; HN mirror has 1 comment) | none found | C | N |

## 4. Forks with commits ahead of upstream

45 forks of the SDK and the conversation app have commits ahead of upstream (GitHub compare). Of 80 SDK forks and 94 conversation-app forks that pushed more than two days after creation, these are the ones ahead. Only the largest were marked B; none was read.

| Name | Kind | Owner | License | Created / last | Stars | Size | Claim | Covers | Prio | Specifics |
|---|---|---|---|---|---|---|---|---|---|---|
| [ai-hustle-bro/robot_comic](https://github.com/ai-hustle-bro/robot_comic) | fork of reachy_mini_conversation_app | ai-hustle-bro | apache-2.0 | 2026-06-02 / 2026-06-05 | 0 | n/r | 424 commits ahead, 143 behind upstream main (compare API); purpose not read | conversation app or SDK variant | B | not read |
| [eduardoyi/reachy_mini_conversation_app](https://github.com/eduardoyi/reachy_mini_conversation_app) | fork of reachy_mini_conversation_app | eduardoyi | apache-2.0 | 2026-08-29 / 2026-12-09 | 0 | n/r | 365 commits ahead, 58 behind upstream main (compare API); purpose not read | conversation app or SDK variant | B | not read |
| [not-skynet-i-promise/reachy_mini_conversation_app](https://github.com/not-skynet-i-promise/reachy_mini_conversation_app) | fork of reachy_mini_conversation_app | not-skynet-i-promise | apache-2.0 | 2026-07-29 / 2026-09-11 | 0 | n/r | 189 commits ahead, 64 behind upstream main (compare API); purpose not read | conversation app or SDK variant | B | not read |
| [dreamrobot75/reachy_mini_conversation_app](https://github.com/dreamrobot75/reachy_mini_conversation_app) | fork of reachy_mini_conversation_app | dreamrobot75 | apache-2.0 | 2026-08-01 / 2026-08-26 | 0 | n/r | 85 commits ahead, 63 behind upstream main (compare API); purpose not read | conversation app or SDK variant | B | not read |
| [SaveTheRbtz/reachy_mini_conversation_app](https://github.com/SaveTheRbtz/reachy_mini_conversation_app) | fork of reachy_mini_conversation_app | SaveTheRbtz | apache-2.0 | 2026-08-05 / 2026-10-24 | 0 | n/r | 73 commits ahead, 61 behind upstream main (compare API); purpose not read | conversation app or SDK variant | B | not read |
| [gotaku3737-sketch/reachy_mini_conversation_app](https://github.com/gotaku3737-sketch/reachy_mini_conversation_app) | fork of reachy_mini_conversation_app | gotaku3737-sketch | apache-2.0 | 2026-04-19 / 2026-10-31 | 0 | n/r | 73 commits ahead, 58 behind upstream main (compare API); purpose not read | conversation app or SDK variant | B | not read |
| [HKamkar/reachy_mini_deeplit](https://github.com/HKamkar/reachy_mini_deeplit) | fork of reachy_mini_conversation_app | HKamkar | apache-2.0 | 2026-12-06 / 2026-12-09 | 0 | n/r | 72 commits ahead, 0 behind upstream main (compare API); purpose not read | conversation app or SDK variant | B | not read |
| [vladgets/reachy_mini_conversation_app](https://github.com/vladgets/reachy_mini_conversation_app) | fork of reachy_mini_conversation_app | vladgets | apache-2.0 | 2026-05-13 / 2026-05-18 | 0 | n/r | 71 commits ahead, 137 behind upstream main (compare API); purpose not read | conversation app or SDK variant | B | not read |
| [Xwwan/reachy_mini](https://github.com/Xwwan/reachy_mini) | fork of reachy_mini | Xwwan | apache-2.0 | 2026-05-15 / 2026-06-07 | 0 | n/r | 64 commits ahead, 409 behind upstream main (compare API); purpose not read | conversation app or SDK variant | B | not read |
| [mwvaughn/reachy_mini_language_tutor](https://github.com/mwvaughn/reachy_mini_language_tutor) | fork of reachy_mini_conversation_app | mwvaughn | apache-2.0 | 2025-12-23 / 2026-01-06 | 10 | n/r | 59 commits ahead, 357 behind upstream main (compare API); purpose not read | conversation app or SDK variant | B | not read |
| [mzukowski-reef/reachy_mini](https://github.com/mzukowski-reef/reachy_mini) | fork of reachy_mini | mzukowski-reef | apache-2.0 | 2026-07-13 / 2026-12-09 | 0 | n/r | 45 commits ahead, 283 behind upstream main (compare API); purpose not read | conversation app or SDK variant | B | not read |
| [stinis87/kids_learner](https://github.com/stinis87/kids_learner) | fork of reachy_mini_conversation_app | stinis87 | apache-2.0 | 2026-07-22 / 2026-08-05 | 0 | n/r | 36 commits ahead, 70 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [rbright/reachy_mini_conversation_app](https://github.com/rbright/reachy_mini_conversation_app) | fork of reachy_mini_conversation_app | rbright | apache-2.0 | 2026-09-22 / 2026-11-28 | 0 | n/r | 30 commits ahead, 21 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [alfred-bot-001/reachy_mini_conversation_app](https://github.com/alfred-bot-001/reachy_mini_conversation_app) | fork of reachy_mini_conversation_app | alfred-bot-001 | apache-2.0 | 2026-10-11 / 2026-11-07 | 0 | n/r | 21 commits ahead, 25 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [theroadrunnershow/reachy_mini_conversation_app](https://github.com/theroadrunnershow/reachy_mini_conversation_app) | fork of reachy_mini_conversation_app | theroadrunnershow | apache-2.0 | 2026-03-27 / 2026-04-11 | 0 | n/r | 18 commits ahead, 289 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [jiaqing-dev/reachy_mini_conversation_app](https://github.com/jiaqing-dev/reachy_mini_conversation_app) | fork of reachy_mini_conversation_app | jiaqing-dev | apache-2.0 | 2026-11-20 / 2026-12-04 | 0 | n/r | 18 commits ahead, 11 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [jbencina/reachy-convo](https://github.com/jbencina/reachy-convo) | fork of reachy_mini_conversation_app | jbencina | apache-2.0 | 2026-07-15 / 2026-07-25 | 0 | n/r | 17 commits ahead, 64 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [polkat17/reachy_mini_conversation_app](https://github.com/polkat17/reachy_mini_conversation_app) | fork of reachy_mini_conversation_app | polkat17 | apache-2.0 | 2026-09-27 / 2026-11-29 | 0 | n/r | 17 commits ahead, 52 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [jonfleming/reachy_mini_conversation_app](https://github.com/jonfleming/reachy_mini_conversation_app) | fork of reachy_mini_conversation_app | jonfleming | apache-2.0 | 2026-07-18 / 2026-09-19 | 0 | n/r | 15 commits ahead, 54 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [XiaoTongYuCode/reachy_mini_ai](https://github.com/XiaoTongYuCode/reachy_mini_ai) | fork of reachy_mini_conversation_app | XiaoTongYuCode | apache-2.0 | 2026-05-09 / 2026-07-03 | 0 | n/r | 13 commits ahead, 139 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [liwlin/reachy_mini_qwen_realtime_app](https://github.com/liwlin/reachy_mini_qwen_realtime_app) | fork of reachy_mini_conversation_app | liwlin | apache-2.0 | 2026-08-20 / 2026-10-16 | 0 | n/r | 12 commits ahead, 58 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [SProst/reachy_mini_conversation_app](https://github.com/SProst/reachy_mini_conversation_app) | fork of reachy_mini_conversation_app | SProst | apache-2.0 | 2026-08-22 / 2026-10-04 | 0 | n/r | 12 commits ahead, 30 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [usize/reachy_mini_conversation_app](https://github.com/usize/reachy_mini_conversation_app) | fork of reachy_mini_conversation_app | usize | apache-2.0 | 2026-06-19 / 2026-07-12 | 0 | n/r | 11 commits ahead, 107 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [charvishukla/reachy_mini_conversation_app](https://github.com/charvishukla/reachy_mini_conversation_app) | fork of reachy_mini_conversation_app | charvishukla | apache-2.0 | 2026-05-11 / 2026-05-26 | 0 | n/r | 10 commits ahead, 137 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [MisterRat/reachy_mini](https://github.com/MisterRat/reachy_mini) | fork of reachy_mini | MisterRat | apache-2.0 | 2026-12-01 / 2026-12-07 | 0 | n/r | 9 commits ahead, 27 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [DavidZhaw/reachy_mini_conversation_app_rec](https://github.com/DavidZhaw/reachy_mini_conversation_app_rec) | fork of reachy_mini_conversation_app | DavidZhaw | apache-2.0 | 2026-06-18 / 2026-07-20 | 0 | n/r | 8 commits ahead, 109 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [cetingokhan/reachy_mini_conversation_app_orj](https://github.com/cetingokhan/reachy_mini_conversation_app_orj) | fork of reachy_mini_conversation_app | cetingokhan | apache-2.0 | 2026-07-01 / 2026-07-07 | 0 | n/r | 8 commits ahead, 82 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [amadad/reachy_mini](https://github.com/amadad/reachy_mini) | fork of reachy_mini | amadad | apache-2.0 | 2026-01-03 / 2026-04-28 | 0 | n/r | 7 commits ahead, 565 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [wlee-star/reachy_mini_conversation_app](https://github.com/wlee-star/reachy_mini_conversation_app) | fork of reachy_mini_conversation_app | wlee-star | apache-2.0 | 2026-08-21 / 2026-10-11 | 0 | n/r | 6 commits ahead, 58 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [Desmond-Dong/reachy_mini_conversation_app](https://github.com/Desmond-Dong/reachy_mini_conversation_app) | fork of reachy_mini_conversation_app | Desmond-Dong | apache-2.0 | 2026-04-13 / 2026-04-16 | 0 | n/r | 6 commits ahead, 283 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [iammhk/super_reachy](https://github.com/iammhk/super_reachy) | fork of reachy_mini_conversation_app | iammhk | apache-2.0 | 2026-07-12 / 2026-07-16 | 0 | n/r | 4 commits ahead, 75 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [kryogenica/reachy_mini_conversation_app](https://github.com/kryogenica/reachy_mini_conversation_app) | fork of reachy_mini_conversation_app | kryogenica | apache-2.0 | 2026-07-01 / 2026-07-26 | 0 | n/r | 3 commits ahead, 83 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [Oliviergg/reachy_mini_conversation_app](https://github.com/Oliviergg/reachy_mini_conversation_app) | fork of reachy_mini_conversation_app | Oliviergg | apache-2.0 | 2026-04-28 / 2026-05-01 | 0 | n/r | 3 commits ahead, 271 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [LucasCooperBey/reachy_mini_conversation_app](https://github.com/LucasCooperBey/reachy_mini_conversation_app) | fork of reachy_mini_conversation_app | LucasCooperBey | apache-2.0 | 2026-09-17 / 2026-09-20 | 0 | n/r | 3 commits ahead, 54 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [FabienDanieau/reachy_mini](https://github.com/FabienDanieau/reachy_mini) | fork of reachy_mini | FabienDanieau | apache-2.0 | 2026-08-07 / 2026-08-11 | 0 | n/r | 3 commits ahead, 227 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [jdvmi00/reachy_mini](https://github.com/jdvmi00/reachy_mini) | fork of reachy_mini | jdvmi00 | apache-2.0 | 2026-10-12 / 2026-10-17 | 0 | n/r | 3 commits ahead, 162 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [carmgn/reachy_mini_conversation_app_f](https://github.com/carmgn/reachy_mini_conversation_app_f) | fork of reachy_mini_conversation_app | carmgn | apache-2.0 | 2026-06-22 / 2026-11-05 | 0 | n/r | 2 commits ahead, 102 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [sousatofactory/reachy_mini](https://github.com/sousatofactory/reachy_mini) | fork of reachy_mini | sousatofactory | apache-2.0 | 2026-03-10 / 2026-03-15 | 1 | n/r | 2 commits ahead, 609 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [iammhk/reachy_verse](https://github.com/iammhk/reachy_verse) | fork of reachy_mini | iammhk | apache-2.0 | 2026-04-11 / 2026-07-12 | 0 | n/r | 2 commits ahead, 287 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [jeromemassot/reachy_mini](https://github.com/jeromemassot/reachy_mini) | fork of reachy_mini | jeromemassot | apache-2.0 | 2026-08-01 / 2026-11-21 | 0 | n/r | 2 commits ahead, 34 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [jane-alesi/reachy_mini](https://github.com/jane-alesi/reachy_mini) | fork of reachy_mini | jane-alesi | apache-2.0 | 2026-10-21 / 2026-12-07 | 0 | n/r | 2 commits ahead, 98 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [nore1770/reachy-mini-physiotherapy](https://github.com/nore1770/reachy-mini-physiotherapy) | fork of reachy_mini_conversation_app | nore1770 | apache-2.0 | 2026-04-22 / 2026-05-06 | 1 | n/r | 1 commits ahead, 278 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [fearoffish/reachy_mini_conversation_app](https://github.com/fearoffish/reachy_mini_conversation_app) | fork of reachy_mini_conversation_app | fearoffish | apache-2.0 | 2026-05-05 / 2026-06-29 | 0 | n/r | 1 commits ahead, 87 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [WAHNfred/daemon_personal](https://github.com/WAHNfred/daemon_personal) | fork of reachy_mini | WAHNfred | apache-2.0 | 2026-05-14 / 2026-09-08 | 0 | n/r | 1 commits ahead, 409 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |
| [tfrere/reachy_mini](https://github.com/tfrere/reachy_mini) | fork of reachy_mini | tfrere | apache-2.0 | 2026-05-28 / 2026-08-18 | 0 | n/r | 1 commits ahead, 239 behind upstream main (compare API); purpose not read | conversation app or SDK variant | C | not read |

## 5. Adjacent open projects (priority at most B)

| Name | Kind | Owner | License | Created / last | Stars | Size | Claim | Covers | Prio | Specifics |
|---|---|---|---|---|---|---|---|---|---|---|
| [OHF-Voice/piper1-gpl](https://github.com/OHF-Voice/piper1-gpl) | repo | Open Home Foundation | GPL-3.0 | 2025-03-28 / 2026-12-08 | 6585 | 25 MB | Successor of rhasspy/piper (archived 2025-10-06) | TTS | B | Y |
| [Home Assistant fully local voice assistant guide](https://www.home-assistant.io/voice_control/voice_remote_local_assistant/) | docs | Home Assistant | n/r | 2026 | n/a | n/a | Speech-to-Phrase or Whisper plus Piper; wake word on satellites | voice stack | B | Y |
| [Home Assistant community: knee-high robot voice satellite (ESP32-S3 plus Pi 5)](https://community.home-assistant.io/t/a-knee-high-robot-that-doubles-as-a-voice-satellite-and-comes-to-you-3d-printed-esp32-s3-pi-5-open-source/1030097) | forum | HA community | open source | 2026 | n/a | n/a | Mobile voice satellite robot | companion robot | B | not read |
| [tetele/onju-voice-satellite and Idskov/onju-voice-esphome](https://github.com/tetele/onju-voice-satellite) | repo | tetele | n/r | n/r | n/r | n/r | Home Assistant voice satellites on Onju hardware | satellite | B | not read |
| [desktop duck robot Mini and Microduck projects (Pollen Microduck: kryakva, microduck-companion)](https://github.com/GC-RENCAO/microduck-companion) | repo | various | n/r | 2026 | n/r | n/r | Other Pollen desktop robot with LLM companion code | companion robot | B | not read |
| [speaches (OpenAI Realtime compatible server)](https://speaches.ai/usage/realtime-api) | docs | speaches-ai | not read | 2026 | n/r | n/r | No response.cancel or item.truncate; needs CUDA; separate mic advised (feedback loop) | backend alt | B | Y |
| [Voice assistant stacks: chuchote (PyPI), dev.to local voice stack 2026](https://pypi.org/project/chuchote/) | package | various | n/r | 2026 | n/r | n/r | Wake word then Silero VAD then faster-whisper then Ollama then Piper; openWakeWord local | wake pipeline | B | not read |
| [xiaozhi-esphome, formatBCE Respeaker-XVF3800 ESPHome integration, ESP32 desktop robot with Parakeet and Kokoro (digg)](https://github.com/formatBCE/Respeaker-XVF3800-ESPHome-integration) | repo | various | n/r | n/r | n/r | n/r | XVF3800 is the same mic chip as the Reachy Mini; this integration exposes its controls | mic array | C | not read |
| [Reachy 2 (large humanoid) ROS 2 stack: reachy2_sdk_server, forum threads](https://discourse.openrobotics.org/t/reachy-2-humanoid-full-ros-2-dev-stack-now-open-source-one-line-docker-sim-python-sdk/43362) | forum | Pollen | Apache-2.0 | 2026 | n/a | n/a | Marked: different robot. Useful only for the gRPC to ROS 2 bridge pattern; no Reachy Mini ROS 2 bridge found except PokaMind/EMORI_Adapter | ROS 2 | C | N |

## 6. Security and reverse-engineering leads

| Name | Kind | Owner | License | Created / last | Stars | Size | Claim | Covers | Prio | Specifics |
|---|---|---|---|---|---|---|---|---|---|---|
| [nlm/reachy-mini-sdk-go](https://github.com/nlm/reachy-mini-sdk-go) | repo | nlm | mit | 2026-07-04 / 2026-10-05 | 0 | 131 KB | Go client derived from the daemon OpenAPI; REST plus WebSocket JSON on 8000, signalling on 8443 (webrtcsink protocol), H.264 on Wireless, VP8 in simulator, Opus audio via ffmpeg; lists daemon quirks (no-op moves when motors disabled, mode not persisted) | daemon protocol | A | Y |
| [JFrog: bREACHYing the Perimeter](https://jfrog.com/blog/reachy-http-request-hijacks-ai-robot/) | blog (security) | JFrog Security Research | n/a | 2026-11-03 | n/a | n/a | Daemon binds 0.0.0.0:8000 even with --localhost-only; unauthenticated app install RCE; wildcard CORS; sudo to root; BLE chain; five CVEs | security | A | Y (see Security findings in prior-art.md) |
| [GitHub security advisories of pollen-robotics/reachy_mini (6)](https://github.com/pollen-robotics/reachy_mini/security/advisories) | advisories | pollen-robotics | n/a | 2026-06-15 to 2026-11-04 | n/a | n/a | GHSA list with CVSS and fixed versions (fixed in 1.12.0 for three); read through the GitHub API | security | A | Y |
| [AI Engineer Europe 2026: Reachy Mini, the $300 open source robot you can hack (A. Marafioti)](https://www.ai.engineer/talks/0jeZfjJMfmo-reachy-mini-300-open-source-robot-you) | talk page + video (21:16) | Hugging Face | n/a | 2026 (no date on page) | n/a | n/a | Three layers (robot app, speech-to-speech, hosted inference); transcription every 150 ms; Qwen3-TTS streaming, static KV cache, CUDA graphs; 7,500 robots shipped (his figure) | architecture | A | Y |
| [Same talk on YouTube](https://www.youtube.com/watch?v=0jeZfjJMfmo) | video | AI Engineer | n/a | 2026 | n/a | n/a | Video of the talk above (transcript not read) | architecture | A | not read |
| [PromptGenius: Reachy Mini MCP tools](https://promptgenius.net/blog/reachy-mini-mcp-tools) | blog | The Scout (PromptGenius) | n/r | 2026-07-08 | n/a | n/a | Explains MCP Spaces in the conversation app; names two community MCP servers; router idea is speculation | tools | B | Y (partial) |
| [jackccrawford/reachy-mini-mcp](https://github.com/jackccrawford/reachy-mini-mcp) | repo | jackccrawford | mit | 2025-12-19 / 2026-07-29 | 30 | 33 MB | MCP server that gives an AI a Reachy Mini body (30 stars) | tools | B | Y |
| [agentculture/reachy-mini-mcp](https://github.com/agentculture/reachy-mini-mcp) | repo | agentculture | mit | 2025-10-30 / 2026-07-15 | 35 | 348 KB | MCP to control the robot or simulator (35 stars) | tools | B | Y |

## 7. Pollen org repos (URDF, firmware, kinematics, daemon, CAD)

| Name | Kind | Owner | License | Created / last | Stars | Size | Claim | Covers | Prio | Specifics |
|---|---|---|---|---|---|---|---|---|---|---|
| [pollen-robotics/reachy_mini_daemon_rs](https://github.com/pollen-robotics/reachy_mini_daemon_rs) | repo | pollen-robotics |  | 2026-10-13 / 2026-12-03 | 1 | 1 MB | Rust daemon with GStreamer pipelines as the control loop; drop-in for the Python daemon (same ports, routes, messages); robot-tested on a Wireless | daemon rewrite | A | Y |
| [pollen-robotics/reachy_mini_gst](https://github.com/pollen-robotics/reachy_mini_gst) | repo | pollen-robotics | n/r | n/r | n/r | n/r | GStreamer elements for motors, kinematics, recorded moves (reachymoveparse, reachyik, reachyminisink) and face tracking | daemon rewrite | A | Y |
| [pollen-robotics/reachy_mini_signalling](https://github.com/pollen-robotics/reachy_mini_signalling) | repo | pollen-robotics | n/r | n/r | n/r | n/r | Signalling server on :8443 using gst-plugin-webrtc-signalling, LAN peers plus HF central as virtual peers | transport | A | Y |
| [pollen-robotics/reachy_mini_mobile_app](https://github.com/pollen-robotics/reachy_mini_mobile_app) | repo | pollen-robotics | apache-2.0 | 2026-04-26 / 2026-12-09 | 9 | 27 MB | Tauri 2 mobile app: HF sign-in, realtime voice, app store, joystick, first-time setup | stock app | A | Y |
| [pollen-robotics/reachy_mini_central_signalling](https://github.com/pollen-robotics/reachy_mini_central_signalling) | repo | pollen-robotics | n/r | n/r | n/r | n/r | Central signalling service (named in a GHSA about session expiry) | transport | B | Y |
| [pollen-robotics/reachy_mini_rust_kinematics](https://github.com/pollen-robotics/reachy_mini_rust_kinematics) | repo | pollen-robotics | apache-2.0 | 2025-09-15 / 2026-12-01 | 3 | 98 KB | Analytical IK, numerical FK in Rust (port of the C++ POC) | kinematics | B | Y |
| [pollen-robotics/reachy-mini-os](https://github.com/pollen-robotics/reachy-mini-os) | repo | pollen-robotics | bsd-3-clause | 2025-10-16 / 2026-11-24 | 30 | 1 MB | pi-gen image for the CM4 (reflash source) | OS image | B | Y |
| [pollen-robotics/reachy_mini_flasher](https://github.com/pollen-robotics/reachy_mini_flasher) | repo | pollen-robotics |  | 2026-07-20 / 2026-11-10 | 3 | 22 MB | USB-only reflash of the CM4 eMMC (rpiboot mass-storage gadget); OTA A/B recommendation doc | recovery | B | Y |
| [pollen-robotics/reachy_mini_api](https://github.com/pollen-robotics/reachy_mini_api) | repo | pollen-robotics | n/r | n/r | n/r | n/r | Backend for the app store (JS apps, MCP tools catalog) | store | B | Y |
| [pollen-robotics/reachy_mini_blender](https://github.com/pollen-robotics/reachy_mini_blender) | repo | pollen-robotics | n/r | n/r | n/r | n/r | Rigged Blender model and glTF export | visual model | B | Y |
| [pollen-robotics/elec_RPI_Robot_HAT](https://github.com/pollen-robotics/elec_RPI_Robot_HAT) | repo | pollen-robotics | n/r | n/r | n/r | n/r | Raspberry Pi HAT (IMU, Dynamixel) for small robots (123 stars) | electronics | B | Y |
| [URDF and MuJoCo model of the Mini inside the SDK](https://github.com/pollen-robotics/reachy_mini/tree/main/src/reachy_mini/descriptions) | repo path | pollen-robotics | Apache-2.0 | 2026 | n/a | n/a | The Mini URDF ships in src/reachy_mini/descriptions of the SDK repo; no separate Mini URDF or CAD repo exists in the org (hardware files are CC BY-SA-NC per the docs; a Hackaday commenter says STEP files are not published, unverified) | URDF, simulation | B | Y |
| [pollen-robotics/reachy_mini_cpp_kinematics](https://github.com/pollen-robotics/reachy_mini_cpp_kinematics) | repo | pollen-robotics | n/r | n/r | n/r | n/r | Kinematics with C++ bindings (proof of concept) | kinematics | C | Y |
| [pollen-robotics/reachyminios-gen](https://github.com/pollen-robotics/reachyminios-gen) | repo | pollen-robotics | n/r | n/r | n/r | n/r | Tool that creates the official Raspberry Pi OS images | OS image | C | Y |
| [pollen-robotics/reachy_mini_stl_convexify](https://github.com/pollen-robotics/reachy_mini_stl_convexify) | repo | pollen-robotics | mit | 2025-10-28 / 2025-10-28 | 17 | 2 MB | Convexify STLs for collision detection (mesh preparation) | CAD-derived meshes | C | Y |
| [pollen-robotics/reachy_mini_tray](https://github.com/pollen-robotics/reachy_mini_tray) | repo | pollen-robotics |  | 2026-04-27 / 2026-08-02 | 0 | 9 MB | Tauri menu-bar app running the daemon as a service | host app | C | Y |
| [pollen-robotics/lib_KiCAD](https://github.com/pollen-robotics/lib_KiCAD) | repo | pollen-robotics | n/r | n/r | n/r | n/r | KiCad symbols, footprints and 3D models | electronics | C | Y |
| [pollen-robotics/reachy_mini_experiments](https://github.com/pollen-robotics/reachy_mini_experiments) | repo | pollen-robotics | apache-2.0 | 2025-08-08 / 2025-12-09 | 8 | 168 KB | POCs and iterations | experiments | C | Y |
| [pollen-robotics/reachy_mini_conv_CI_POC](https://github.com/pollen-robotics/reachy_mini_conv_CI_POC) | repo | pollen-robotics | n/r | n/r | n/r | n/r | Conversation app CI proof of concept | CI | C | Y |
| [pollen-robotics/docker_reachymini_documentation](https://github.com/pollen-robotics/docker_reachymini_documentation) | repo | pollen-robotics | n/r | n/r | n/r | n/r | Docker docs build | docs | C | Y |
| [pollen-robotics/reachy2_mujoco_assets](https://github.com/pollen-robotics/reachy2_mujoco_assets) | repo | pollen-robotics | n/r | n/r | n/r | n/r | Reachy 2 MuJoCo assets (different robot) | simulation | C | Y |
| [pollen-robotics/reachy_kinematics](https://github.com/pollen-robotics/reachy_kinematics) | repo | pollen-robotics | n/r | n/r | n/r | n/r | Reachy 2021 ROS 2 kinematics and URDF (older robot, archived fork) | URDF, ROS 2 | C | Y |
| [pollen-robotics/reachy_description](https://github.com/pollen-robotics/reachy_description) | repo | pollen-robotics | n/r | n/r | n/r | n/r | Reachy 2021 URDF for ROS 2 (older robot) | URDF, ROS 2 | C | Y |
| [pollen-robotics/firmware_Poulpe](https://github.com/pollen-robotics/firmware_Poulpe) | repo | pollen-robotics | n/r | n/r | n/r | n/r | Firmware for Poulpe boards (Reachy 2 motor boards, not the Mini) | firmware | C | Y |

## 8. Compact reference rows (priority C unless noted)

Repositories whose name or description mentions Reachy and whose README mentions at least two of: language model runtime, speech to text, text to speech, wake word, local or offline wording; or that have stars or a description. Sorted by that keyword score, then stars. Not read beyond the README keyword scan.

| Repository | License | Created / last | Stars | Size | Description | Keyword score |
|---|---|---|---|---|---|---|
| [Weschera/reachy-companion](https://github.com/Weschera/reachy-companion) |  | 2026-08-18 / 2026-08-18 | 6 | 384 KB |  | 5 of 5 |
| [dbirks/robot](https://github.com/dbirks/robot) |  | 2025-10-22 / 2026-10-14 | 1 | 2 MB | My personal stack running on a Reachy Mini | 5 of 5 |
| [GrantMeStrength/ReachyMiniLiteLLM](https://github.com/GrantMeStrength/ReachyMiniLiteLLM) |  | 2026-06-14 / 2026-12-07 | 1 | 1 MB | Some skills to make using Reachy Mini Lite simpler | 5 of 5 |
| [AbdelStark/reachy-conscience](https://github.com/AbdelStark/reachy-conscience) | mit | 2026-09-21 / 2026-09-22 | 0 | 1 MB | An inspectable action guard for LLM-driven Reachy Mini apps. | 5 of 5 |
| [AbdollahRida/reachy-assistant](https://github.com/AbdollahRida/reachy-assistant) |  | 2026-03-31 / 2026-03-31 | 0 | 17 KB | Voice-powered AI desktop assistant built on Reachy Mini, powered by Claude | 5 of 5 |
| [AIWintermuteAI/reachy-halloween](https://github.com/AIWintermuteAI/reachy-halloween) | other | 2026-11-01 / 2026-11-01 | 0 | 7 MB |  | 5 of 5 |
| [EduardKakosyan/hugo](https://github.com/EduardKakosyan/hugo) |  | 2025-07-17 / 2026-08-17 | 0 | 27 MB | HUGO ( Helpful Universal Guide & Organizer ) is an open-source library to build your own friend on r | 5 of 5 |
| [retsak/Reachy-Tracking](https://github.com/retsak/Reachy-Tracking) | agpl-3.0 | 2025-12-26 / 2026-01-01 | 0 | 93 MB |  | 5 of 5 |
| [wellborns/reachy-mini-spark](https://github.com/wellborns/reachy-mini-spark) |  | 2026-05-04 / 2026-05-05 | 0 | 79 KB |  | 5 of 5 |
| [jawhnycooke/claude-in-the-shell](https://github.com/jawhnycooke/claude-in-the-shell) | apache-2.0 | 2025-12-23 / 2025-12-31 | 5 | 45 MB | Embodied AI with the Claude Agent SDK and Reachy Mini  | 4 of 5 |
| [erikb-lab/reachy_gemini_dj](https://github.com/erikb-lab/reachy_gemini_dj) |  | 2026-11-05 / 2026-11-09 | 1 | 940 KB |  | 4 of 5 |
| [LostBeard/SpawnDev.Reachy](https://github.com/LostBeard/SpawnDev.Reachy) | mit | 2026-07-20 / 2026-11-15 | 1 | 477 KB | A C# SDK for the Reachy Mini robot, and Rose - a local-only voice companion app built on it. | 4 of 5 |
| [tattsy-maker/lang_reachy_mini](https://github.com/tattsy-maker/lang_reachy_mini) | mit | 2026-08-28 / 2026-09-29 | 1 | 12 MB |  | 4 of 5 |
| [alexhegit/ReachyBuddy](https://github.com/alexhegit/ReachyBuddy) | apache-2.0 | 2026-04-10 / 2026-06-13 | 0 | 10 MB | Make the Reachy Mini work like my buddy bot. | 4 of 5 |
| [AmirrezaAsadi/ReachyNoteTaker](https://github.com/AmirrezaAsadi/ReachyNoteTaker) |  | 2026-06-02 / 2026-06-03 | 0 | 1 MB |  | 4 of 5 |
| [Athayna/professor-reachy](https://github.com/Athayna/professor-reachy) |  | 2026-07-20 / 2026-07-20 | 0 | 12 MB | Professor Reachy is a small learning companion app for the Reachy Mini by Pollen Robotics and Huggin | 4 of 5 |
| [bcchung81/reachy-mini](https://github.com/bcchung81/reachy-mini) |  | 2026-10-16 / 2026-11-17 | 0 | 33 MB |  | 4 of 5 |
| [beratclxn/dona-assistant](https://github.com/beratclxn/dona-assistant) |  | 2026-12-02 / 2026-12-09 | 0 | 461 KB | Dona  -  Smart Motherlike Home Assistant for Reachy Mini + Arduino Nano (BME680 + HLK-LD2410C) + Local | 4 of 5 |
| [co1yzha/reachy-vec](https://github.com/co1yzha/reachy-vec) | mit | 2026-06-15 / 2026-10-29 | 0 | 1 MB | explore the possibility with reachy | 4 of 5 |
| [contextablemark/reachy-agui](https://github.com/contextablemark/reachy-agui) | apache-2.0 | 2026-05-03 / 2026-05-06 | 0 | 258 KB | AGUI Client for Reachy Mini | 4 of 5 |
| [EddieKarlsen/simulationCandytronReachy](https://github.com/EddieKarlsen/simulationCandytronReachy) | other | 2026-03-30 / 2026-05-26 | 0 | 119 KB |  | 4 of 5 |
| [Epwo/reachy](https://github.com/Epwo/reachy) |  | 2026-05-10 / 2026-09-29 | 0 | 1 MB |  | 4 of 5 |
| [kaiozwald/reachy_mini_makerspace-v1](https://github.com/kaiozwald/reachy_mini_makerspace-v1) | apache-2.0 | 2026-04-02 / 2026-04-17 | 0 | 3 MB |  | 4 of 5 |
| [KaminaDuck/reachy_mini_local_companion](https://github.com/KaminaDuck/reachy_mini_local_companion) |  | 2025-12-27 / 2025-12-28 | 0 | 1 MB |  | 4 of 5 |
| [laroccathebrux/reachy_bg](https://github.com/laroccathebrux/reachy_bg) |  | 2026-09-14 / 2026-09-17 | 0 | 3 MB |  | 4 of 5 |
| [lijunzh/reachy-mini-playground](https://github.com/lijunzh/reachy-mini-playground) |  | 2026-08-16 / 2026-08-30 | 0 | 194 KB | Reachy Mini MuJoCo simulator dev environment (macOS)  -  setup notes, fixes, and experiments | 4 of 5 |
| [miraclebg/reachy-mini-claude-cli-connector](https://github.com/miraclebg/reachy-mini-claude-cli-connector) | bsd-3-clause | 2026-07-18 / 2026-07-20 | 0 | 382 KB | Claude CLI Client/Server communication app | 4 of 5 |
| [nathansegers/reachy-mini-conversation](https://github.com/nathansegers/reachy-mini-conversation) | apache-2.0 | 2026-04-30 / 2026-04-30 | 0 | 498 KB | Reachy Mini conversation app | 4 of 5 |
| [nsdere/reachy-assistant](https://github.com/nsdere/reachy-assistant) |  | 2026-09-14 / 2026-10-27 | 0 | 68 KB |  | 4 of 5 |
| [olivierdurandgit/reachy_gemma](https://github.com/olivierdurandgit/reachy_gemma) |  | 2026-04-27 / 2026-05-15 | 0 | 86 KB |  | 4 of 5 |
| [PinkyyyC/reachy-mini-final-project](https://github.com/PinkyyyC/reachy-mini-final-project) |  | 2026-11-12 / 2026-11-27 | 0 | 3 MB |  | 4 of 5 |
| [praneethpillarisetty/baymax-reachy-mini](https://github.com/praneethpillarisetty/baymax-reachy-mini) |  | 2026-08-06 / 2026-08-11 | 0 | 261 KB |  | 4 of 5 |
| [raminmohammadi/reachy-mini-teacher-app](https://github.com/raminmohammadi/reachy-mini-teacher-app) | apache-2.0 | 2026-04-05 / 2026-08-02 | 0 | 300 KB |  | 4 of 5 |
| [rockywuest/graf-reachula](https://github.com/rockywuest/graf-reachula) | mit | 2026-10-30 / 2026-10-31 | 0 | 31 MB | Count Reachula  -  Spooky Reachy: a child-friendly Halloween vampire ghost app for the Reachy Mini rob | 4 of 5 |
| [thc1006/reachy-mini-spark-deployment](https://github.com/thc1006/reachy-mini-agent-deployment) |  | 2026-04-25 / 2026-04-25 | 0 | 21 KB | Private deployment journal: running Reachy Mini agent stack on DGX Spark (GB10, aarch64, Blackwell S | 4 of 5 |
| [thejoecrabtree/reachy-companion](https://github.com/thejoecrabtree/reachy-companion) | other | 2026-10-18 / 2026-10-18 | 0 | 56 KB | A voice companion for the Reachy Mini that runs on your own models. The LLM can only pick from a fix | 4 of 5 |
| [TirtheshJani/rocky_mini](https://github.com/TirtheshJani/rocky_mini) | mit | 2026-07-12 / 2026-10-13 | 0 | 3 MB | A robot character on a Reachy Mini, built and tested in simulation first, running on a fully local s | 4 of 5 |
| [tobrun/reachy-mini-hermes-agent](https://github.com/tobrun/reachy-mini-hermes-agent) |  | 2026-04-01 / 2026-04-06 | 8 | 32 KB |  | 3 of 5 |
| [jhammant/bad-reachy](https://github.com/jhammant/bad-reachy) | other | 2026-01-08 / 2026-01-27 | 6 | 128 KB |  | 3 of 5 |
| [jishminor/reachy_home_assistant](https://github.com/jishminor/reachy_home_assistant) |  | 2026-01-25 / 2026-01-25 | 3 | 188 KB | Home AI assistant for Reachy Mini | 3 of 5 |
| [H0ozsed/reachy-mini](https://github.com/H0ozsed/reachy-mini) |  | 2026-11-10 / 2026-11-10 | 2 | 56 MB |  | 3 of 5 |
| [Yu-amd/reachy-aim-enterprise-demo](https://github.com/Yu-amd/reachy-aim-enterprise-demo) | other | 2025-12-13 / 2025-12-23 | 2 | 199 MB |  | 3 of 5 |
| [agentculture/reachy-lobes](https://github.com/agentculture/reachy-lobes) | mit | 2026-07-17 / 2026-07-17 | 1 | 1 MB | The Reachy Mini expressive robot given a fully local brain: fuses reachy-mini-cli's device, app, and | 3 of 5 |
| [AmirrezaAsadi/extended-mind](https://github.com/AmirrezaAsadi/extended-mind) |  | 2026-06-06 / 2026-06-06 | 1 | 207 KB | Reachy Mini as your extended mind  -  always-on local STT, persona knowledge spaces, mindmap, cloned v | 3 of 5 |
| [chelouche9/reachy-search](https://github.com/chelouche9/reachy-search) | mit | 2026-09-02 / 2026-09-06 | 1 | 7 MB | Show Reachy Mini something and ask  -  it searches the web with visible, audible thought and answers o | 3 of 5 |
| [haasonsaas/jarvis](https://github.com/haasonsaas/jarvis) |  | 2026-02-25 / 2026-07-22 | 1 | 3 MB | Embodied AI assistant for the Reachy Mini robot  -  real-time voice interaction, 30Hz presence loop, s | 3 of 5 |
| [lucarp/reachy-mini](https://github.com/lucarp/reachy-mini) |  | 2025-10-21 / 2025-10-23 | 1 | 256 KB |  | 3 of 5 |
| [09Catho/reachy-mini-talkie](https://github.com/09Catho/reachy-mini-talkie) | other | 2026-05-11 / 2026-05-11 | 0 | 655 KB | Reachy Mini speaks like a 1930 BBC wireless broadcaster  -  Talkie-1930 LM + Kokoro British TTS + head | 3 of 5 |
| [09Catho/reachy-mini-talkie-old](https://github.com/09Catho/reachy-mini-talkie-old) | other | 2026-05-11 / 2026-05-11 | 0 | 19 KB | Reachy Mini speaks like a 1930 BBC wireless broadcaster  -  Talkie-1930 LM + Kokoro British TTS + head | 3 of 5 |
| [AbdelStark/reachy-poker-face](https://github.com/AbdelStark/reachy-poker-face) | mit | 2026-09-21 / 2026-09-29 | 0 | 1 MB | A two-truths-and-a-lie game with probability-driven robot body language. | 3 of 5 |
| [aethexai/reachy-mini-snoopy](https://github.com/aethexai/reachy-mini-snoopy) | mit | 2026-08-10 / 2026-08-10 | 0 | 10 KB |  Snoopy  -  a living-pet personality app for Reachy Mini: watches people, answers to its name, reacts | 3 of 5 |
| [AkihiroUeda35/reachy-mini-spark-voice-chat](https://github.com/AkihiroUeda35/reachy-mini-spark-voice-chat) | mit | 2026-05-05 / 2026-11-15 | 0 | 8 MB |  | 3 of 5 |
| [Ancient23/Reacher](https://github.com/Ancient23/Reacher) |  | 2026-06-28 / 2026-07-07 | 0 | 6 MB | Reachy Mini Lite Claude Code Fleet Supervisor that can be used to interop with many Claude Code sess | 3 of 5 |
| [andyjmorgan/reachy-glados-example](https://github.com/andyjmorgan/reachy-glados-example) |  | 2026-01-08 / 2026-01-08 | 0 | 54 KB | an example glados reachy assistant | 3 of 5 |
| [ansarulSohan/reachy-mini-buddy](https://github.com/ansarulSohan/reachy-mini-buddy) |  | 2026-11-15 / 2026-11-15 | 0 | 72 KB | Reachy Mini storyteller and live companion (web dashboards) | 3 of 5 |
| [anshulyadav1976/reachy-AI](https://github.com/anshulyadav1976/reachy-AI) |  | 2026-02-11 / 2026-02-11 | 0 | 164 KB |  | 3 of 5 |
| [athatheo/reachy-mini-bobe](https://github.com/athatheo/reachy-mini-bobe) | apache-2.0 | 2026-05-23 / 2026-09-07 | 0 | 42 MB |  | 3 of 5 |
| [balakrishnankk/gpu-spark-reachy](https://github.com/balakrishnankk/gpu-spark-reachy) |  | 2025-12-25 / 2025-12-25 | 0 | 96 KB |  | 3 of 5 |
| [bbuxton0823/home-ai-lab](https://github.com/bbuxton0823/home-ai-lab) |  | 2026-07-21 / 2026-07-21 | 0 | 3 KB | Production-grade AI infrastructure running 24/7 in my house. DGX Spark, RTX 5090, Mac fleet, Reachy  | 3 of 5 |
| [ChaoCherng-Lee/reachy-actions-with-emotions](https://github.com/ChaoCherng-Lee/reachy-actions-with-emotions) |  | 2026-10-02 / 2026-10-02 | 0 | 15 KB |  | 3 of 5 |
| [drcoronel/myreachy-mini](https://github.com/drcoronel/myreachy-mini) |  | 2026-06-05 / 2026-10-31 | 0 | 356 KB | Experiments and applications for a Reachy Mini wireless desktop robot | 3 of 5 |
| [edasu/reachy-sim](https://github.com/edasu/reachy-sim) |  | 2026-11-19 / 2026-12-06 | 0 | 574 KB |  | 3 of 5 |
| [ElwinEhlers/reachymini-chat](https://github.com/ElwinEhlers/reachymini-chat) |  | 2026-06-04 / 2026-06-11 | 0 | 501 KB |  | 3 of 5 |
| [Furina231013/zeroclaw-reachy-companion](https://github.com/Furina231013/zeroclaw-reachy-companion) |  | 2026-04-23 / 2026-04-29 | 0 | 209 KB |  | 3 of 5 |
| [GurAtro/reachy_mini](https://github.com/GurAtro/reachy_mini) |  | 2026-07-23 / 2026-08-07 | 0 | 547 KB |  | 3 of 5 |
| [hldawe/reachy_chess](https://github.com/hldawe/reachy_chess) | mit | 2026-06-29 / 2026-06-29 | 0 | 59 KB | Play chess locally on your Reachy Mini | 3 of 5 |
| [ihrpr/reachy-hob](https://github.com/ihrpr/reachy-hob) | mit | 2026-11-22 / 2026-11-26 | 0 | 50 KB | A private household helper for Reachy Mini: tracks what's in your kitchen, plans meals, and answers  | 3 of 5 |
| [j0126/reachy-termproject](https://github.com/j0126/reachy-termproject) |  | 2026-11-27 / 2026-12-09 | 0 | 10 MB |  | 3 of 5 |
| [KhushBakhtRehman/reachy-mini-snoopy](https://github.com/KhushBakhtRehman/reachy-mini-snoopy) | mit | 2026-08-09 / 2026-08-09 | 0 | 10 KB |  Snoopy  -  a living-pet personality app for Reachy Mini: watches people, answers to its name, reacts | 3 of 5 |
| [knowlin-ai/knowlin](https://github.com/knowlin-ai/knowlin) | apache-2.0 | 2026-11-08 / 2026-12-06 | 0 | 87 MB | Knowlin - one mind, many bodies. Simulate Microduck, desktop duck robot Mini and Reachy Mini on your PC, cont | 3 of 5 |
| [kyra-kiwi/reachy-project](https://github.com/kyra-kiwi/reachy-project) |  | 2025-12-31 / 2026-05-21 | 0 | 55 MB |  | 3 of 5 |
| [mandatedisrael/sam](https://github.com/mandatedisrael/sam) |  | 2026-05-27 / 2026-05-28 | 0 | 242 KB | Reachy Mini can be your Medical Buddy | 3 of 5 |
| [MarcusMa-dotcom/ReachyControl](https://github.com/MarcusMa-dotcom/ReachyControl) |  | 2026-07-18 / 2026-07-18 | 0 | 169 KB |  | 3 of 5 |
| [Mitheshjn/Reachy_mini_custom](https://github.com/Mitheshjn/Reachy_mini_custom) |  | 2026-06-03 / 2026-07-28 | 0 | 149 MB |  | 3 of 5 |
| [nestor-home/nestor-reachy](https://github.com/nestor-home/nestor-reachy) | mit | 2026-10-30 / 2026-12-10 | 0 | 3 MB |  | 3 of 5 |
| [nileshai/reachy-voice-agent](https://github.com/nileshai/reachy-voice-agent) | mit | 2026-08-11 / 2026-08-19 | 0 | 222 KB | Live voice + vision conversational agent for the Reachy Mini robot, powered by build.nvidia.com (NIM | 3 of 5 |
| [nitchau/reachy-care](https://github.com/nitchau/reachy-care) |  | 2026-07-23 / 2026-07-23 | 0 | 69 KB | hackathon project on Reachy Mini | 3 of 5 |
| [pb3975/reachy-learner](https://github.com/pb3975/reachy-learner) | mit | 2026-09-21 / 2026-09-21 | 0 | 2 MB | Privacy-first learning companion for Reachy Mini | 3 of 5 |
| [perezjln/minireachy-mcp](https://github.com/perezjln/minireachy-mcp) | mit | 2026-10-11 / 2026-10-16 | 0 | 283 KB |  | 3 of 5 |
| [producer456hub/reachy-twin](https://github.com/producer456hub/reachy-twin) |  | 2026-06-09 / 2026-06-26 | 0 | 73 KB | Dual-brain (Claude + Marcus) voice companion for the Reachy Mini robot: local Whisper+Kokoro, wake-w | 3 of 5 |
| [pvmichaud/reachy_at_home](https://github.com/pvmichaud/reachy_at_home) |  | 2025-12-22 / 2026-01-01 | 0 | 78 KB |  | 3 of 5 |
| [renkaima/talk_with_reachy_math](https://github.com/renkaima/talk_with_reachy_math) | apache-2.0 | 2026-10-01 / 2026-10-05 | 0 | 8 MB | Talk with Reachy plus spoken math practice for children aged 10-13 on Reachy Mini, with speaker-labe | 3 of 5 |
| [Sj0605-DataSci/reachy-mini-local-agent](https://github.com/Sj0605-DataSci/reachy-mini-local-agent) | mit | 2026-11-08 / 2026-11-09 | 0 | 18 MB | Fully local voice + vision companion for Reachy Mini (MuJoCo sim) on an NVIDIA DGX Spark: LFM2.5, Qw | 3 of 5 |
| [Swetha1299/reachy-mini-chat](https://github.com/Swetha1299/reachy-mini-chat) |  | 2026-12-08 / 2026-12-08 | 0 | 293 KB |  | 3 of 5 |
| [Timverhoogt/reachy-mini-i-spy](https://github.com/Timverhoogt/reachy-mini-i-spy) | apache-2.0 | 2026-07-22 / 2026-10-16 | 0 | 3 MB | Privacy-preserving, camera-opt-in bilingual I Spy game for Reachy Mini | 3 of 5 |
| [tuftsmaker/reachy](https://github.com/tuftsmaker/reachy) |  | 2026-09-28 / 2026-09-28 | 0 | 33 KB | A Reachy Demo Robot | 3 of 5 |
| [ArturSkowronski/clawd-reachy-mini](https://github.com/ArturSkowronski/clawd-reachy-mini) |  | 2026-01-31 / 2026-02-19 | 30 | 3 MB | Voice interface that connects a Reachy Mini robot to OpenClaw over WebSocket. | 2 of 5 |
| [yaseminozkut/judgy_reachy_no_phone](https://github.com/yaseminozkut/judgy_reachy_no_phone) | apache-2.0 | 2026-01-19 / 2026-11-15 | 11 | 2 MB | Reachy Mini robot app for phone addiction. YOLO26 phone detection, warning response with LLM (9 pers | 2 of 5 |
| [Gaurav-Gosain/small-talk](https://github.com/Gaurav-Gosain/small-talk) |  | 2026-06-13 / 2026-06-15 | 10 | 123 MB | An AI-to-AI robot podcast hosted by Reachy Mini robots  -  live LLM+TTS generated shows, 3D twins, a r | 2 of 5 |
| [agentculture/reachy-mini-cli](https://github.com/agentculture/reachy-mini-cli) | mit | 2026-05-29 / 2026-09-06 | 8 | 5 MB | Agent and CLI for operating the Reachy Mini expressive robot  -  device setup, app management, and run | 2 of 5 |
| [ElGrorg/R3-MNE-Reachy-Astromech](https://github.com/ElGrorg/R3-MNE-Reachy-Astromech) | apache-2.0 | 2025-11-29 / 2025-12-23 | 7 | 41 MB |  | 2 of 5 |
| [mfrederico/reachy-liquid](https://github.com/mfrederico/reachy-liquid) |  | 2025-12-23 / 2025-12-24 | 5 | 115 KB | Reachy mini with custom LLM and TTS | 2 of 5 |
| [qdrant-labs/reachy-edge-memory](https://github.com/qdrant-labs/reachy-edge-memory) | apache-2.0 | 2026-10-02 / 2026-10-14 | 4 | 1 MB |  | 2 of 5 |
| [Seeed-Projects/reachy-mini-loacl-conversation](https://github.com/Seeed-Projects/reachy-mini-loacl-conversation) |  | 2026-01-04 / 2026-01-05 | 4 | 801 KB |  | 2 of 5 |
| [cuichaobaobao/reachy_mini_ha_voice](https://github.com/cuichaobaobao/reachy_mini_ha_voice) | apache-2.0 | 2026-10-23 / 2026-12-07 | 3 | 4 MB | Home Assistant Assist voice satellite with Reachy Mini Wireless gestures | 2 of 5 |
| [RuellePaul/reachy-mini-companion](https://github.com/RuellePaul/reachy-mini-companion) | mit | 2026-11-22 / 2026-11-24 | 3 | 9 MB | A Reachy Mini you talk to: real-time conversation on Gemini Live, a dashboard to shape its character | 2 of 5 |
| [AlexWortega/reachy-mini-ai](https://github.com/AlexWortega/reachy-mini-ai) | apache-2.0 | 2026-02-13 / 2026-02-17 | 1 | 97 KB | Клавдия  -  AI assistant for Reachy Mini robot (voice, face/voice recognition, memory, emotions) | 2 of 5 |
| [dAAAb/Reachy-Motion](https://github.com/dAAAb/Reachy-Motion) | apache-2.0 | 2026-10-07 / 2026-10-14 | 1 | 537 KB | Talk with Reachy Mini  -  it moves with what it says. GPT-Live-1 / ElevenLabs v4 / 台語 local voice mode | 2 of 5 |
| [dreamrobot75/oss_reachymini](https://github.com/dreamrobot75/oss_reachymini) |  | 2026-07-06 / 2026-08-01 | 1 | 39 KB |  | 2 of 5 |
| [eli-manning/Lancer-Robot](https://github.com/eli-manning/Lancer-Robot) | mit | 2026-05-13 / 2026-11-20 | 1 | 3 MB | Lancer, CBU's campus guide robot on a Reachy Mini: voice Q&A grounded in a local RAG, plus person tr | 2 of 5 |
| [mchardysam/reachy-claude-mcp](https://github.com/mchardysam/reachy-claude-mcp) | mit | 2026-01-22 / 2026-01-22 | 1 | 37 KB | MCP server integrating Reachy Mini robot with Claude Code | 2 of 5 |
| [mck23/reachy-meets-planck](https://github.com/mck23/reachy-meets-planck) | mit | 2026-10-07 / 2026-10-07 | 1 | 108 KB | Reachy Mini reads aloud Max Planck's first Columbia lecture (1909), with gentle gestures and voice c | 2 of 5 |
| [pham-tuan-binh/reachy-explain](https://github.com/pham-tuan-binh/reachy-explain) |  | 2026-10-03 / 2026-10-03 | 1 | 7 MB | Reachy Mini gives the talk itself: expressive voice, generated motions and animated slides on one cl | 2 of 5 |
| [shyboyga/reachymini](https://github.com/shyboyga/reachymini) | apache-2.0 | 2026-08-02 / 2026-08-02 | 1 | 1 MB | Reachy Mini Companion Robot Code Based on SDK | 2 of 5 |
| [aarshsharma2803-stack/empathetic-reachy-mini](https://github.com/aarshsharma2803-stack/empathetic-reachy-mini) |  | 2026-02-02 / 2026-02-06 | 0 | 385 KB | AI-powered Reachy Mini in simulation mode with voice, emotion & gestures | 2 of 5 |
| [adspiceprospice/reachy-assistant](https://github.com/adspiceprospice/reachy-assistant) | apache-2.0 | 2026-05-06 / 2026-05-12 | 0 | 352 KB | Always listening for key-phrase with local model and then relay to Gpt-realtime-2 | 2 of 5 |
| [Alcides777venezuela/reachy-mini-toolkit](https://github.com/Alcides777venezuela/reachy-mini-toolkit) |  | 2026-11-15 / 2026-11-16 | 0 | 314 KB | Reachy Mini: consola web con voz/vision + MCP de 22 tools (Hugging Face Space) + pruebas | 2 of 5 |
| [AlexWUrobot/reachy-demo](https://github.com/AlexWUrobot/reachy-demo) | apache-2.0 | 2026-03-22 / 2026-03-23 | 0 | 23 MB |  | 2 of 5 |
| [anarojoecheburua/reachy-three-truths](https://github.com/anarojoecheburua/reachy-three-truths) |  | 2026-10-17 / 2026-10-17 | 0 | 5 MB | Scripted Reachy Mini game for Science Night Glasgow: Three Truths and a Lie | 2 of 5 |
| [andyjmorgan/reachy-mini-realtime-helper](https://github.com/andyjmorgan/reachy-mini-realtime-helper) |  | 2026-01-24 / 2026-08-11 | 0 | 9 MB | A helper bot in reachy | 2 of 5 |
| [ashish139/speech-to-speech-reachy-mini](https://github.com/ashish139/speech-to-speech-reachy-mini) |  | 2026-09-07 / 2026-09-07 | 0 | 1 MB | Hindi/Hinglish voice conversation loop on HF speech-to-speech + Kokoro TTS, CPU-only, as a laptop st | 2 of 5 |
| [bethqzak/reachy_mini_openai_chat_open](https://github.com/bethqzak/reachy_mini_openai_chat_open) |  | 2026-07-22 / 2026-10-27 | 0 | 320 KB | Voice chat with Reachy Mini via the OpenAI Realtime API  -  open edition, no logging | 2 of 5 |
| [chelleboyer/reachy_mini_retail_assistant](https://github.com/chelleboyer/reachy_mini_retail_assistant) |  | 2026-01-11 / 2026-02-22 | 0 | 1 MB | Fast, observable Reachy Mini retail assistant with a centralized “Second Brain” (π) for classificati | 2 of 5 |
| [codyrutscher/reachy-mini-app](https://github.com/codyrutscher/reachy-mini-app) |  | 2026-03-14 / 2026-04-03 | 0 | 7 MB |  | 2 of 5 |
| [cukecs/reachy-mini-family-agent](https://github.com/cukecs/reachy-mini-family-agent) |  | 2026-09-25 / 2026-11-17 | 0 | 300 KB | Windows Reachy Mini family robot agent with voice, vision, memory, model routing, and a desktop cons | 2 of 5 |
| [David0806SG/reachy-sous-chef](https://github.com/David0806SG/reachy-sous-chef) |  | 2026-09-13 / 2026-09-13 | 0 | 225 KB | Hands-free kitchen sous-chef for Reachy Mini Wireless  -  Claude brain, local speech, sentence-granula | 2 of 5 |
| [DenisovAV/reachy-edge-memory](https://github.com/DenisovAV/reachy-edge-memory) | apache-2.0 | 2026-09-30 / 2026-10-02 | 0 | 1 MB | A Reachy Mini robot that remembers what it sees and hears, with the memory on the robot itself in Qd | 2 of 5 |
| [dormoyi/focus_buddy](https://github.com/dormoyi/focus_buddy) | apache-2.0 | 2026-08-25 / 2026-09-11 | 0 | 2 MB | Local work buddy: webcam/Reachy Mini habit nudges with edge VLM | 2 of 5 |
| [EdwinB12/reachy](https://github.com/EdwinB12/reachy) |  | 2026-09-01 / 2026-09-01 | 0 | 14 KB |  | 2 of 5 |
| [hannesrauhe/reachy-mini-meenow](https://github.com/hannesrauhe/reachy-mini-meenow) |  | 2026-07-10 / 2026-09-27 | 0 | 136 KB | Posts a daily meenow picture from reachy-mini | 2 of 5 |
| [iztaneo/reachy_industrial_architecture](https://github.com/iztaneo/reachy_industrial_architecture) |  | 2026-08-05 / 2026-08-07 | 0 | 17 KB |  | 2 of 5 |
| [jeanettepao-star/https-github.com-jeanettepao-star-Supervaise-Reachy-Mini-Project](https://github.com/jeanettepao-star/https-github.com-jeanettepao-star-Supervaise-Reachy-Mini-Project) |  | 2026-06-14 / 2026-06-14 | 0 | 4 MB |  | 2 of 5 |
| [jeanettepao-star/Supervaise-Reachy-Mini-Project](https://github.com/jeanettepao-star/Supervaise-Reachy-Mini-Project) |  | 2026-05-22 / 2026-08-03 | 0 | 42 MB | third branch for reachy mini project | 2 of 5 |
| [JeanFrancoisBrunet/Reachy_mini](https://github.com/JeanFrancoisBrunet/Reachy_mini) |  | 2026-10-04 / 2026-12-01 | 0 | 35 MB | Robot Hugging Face | 2 of 5 |
| [josephausterweil/reachy-meme-mirror](https://github.com/josephausterweil/reachy-meme-mirror) | apache-2.0 | 2026-10-11 / 2026-10-12 | 0 | 6 MB | Turn memes into Reachy Mini robot expressions: an AI proposes motions, you pick, rate and refine. Wo | 2 of 5 |
| [jyvet/reachy-mini-skills](https://github.com/jyvet/reachy-mini-skills) | apache-2.0 | 2026-02-04 / 2026-06-15 | 0 | 1 MB | Modular components for building Reachy Mini applications | 2 of 5 |
| [kevinrvaz/reachy_mini_expressive_speech_pipeline](https://github.com/kevinrvaz/reachy_mini_expressive_speech_pipeline) | apache-2.0 | 2026-11-20 / 2026-11-21 | 0 | 19 MB | An e2e pipeline of Vision + Speech + Language + Motor Control over the Reachy Mini. | 2 of 5 |
| [MarcoMosconi/HRI_Reachy_Mini](https://github.com/MarcoMosconi/HRI_Reachy_Mini) |  | 2026-04-26 / 2026-10-27 | 0 | 412 KB | A conversational human-robot interaction (HRI) system that combines Reachy Mini, speech recognition, | 2 of 5 |
| [maxfu-UW/Reachy-Mini--Jetson](https://github.com/maxfu-UW/Reachy-Mini--Jetson) |  | 2026-08-08 / 2026-08-24 | 0 | 15 KB |  | 2 of 5 |
| [micdanger115-beep/reachy-claude](https://github.com/micdanger115-beep/reachy-claude) |  | 2026-10-08 / 2026-10-09 | 0 | 954 KB |  | 2 of 5 |
| [micposso/scout-reachy](https://github.com/micposso/scout-reachy) |  | 2026-09-02 / 2026-09-02 | 0 | 59 KB |  | 2 of 5 |
| [noelotpyrc/reachy-mini-receptionist](https://github.com/noelotpyrc/reachy-mini-receptionist) |  | 2026-06-23 / 2026-09-14 | 0 | 3 MB | Agentic backend reachy mini receptionist | 2 of 5 |
| [PM2d5/reachy_mini_my_conversation_app](https://github.com/PM2d5/reachy_mini_my_conversation_app) | apache-2.0 | 2026-09-03 / 2026-11-03 | 0 | 39 MB |  | 2 of 5 |
| [qeisti/Reachy-Mini-Robotlearning](https://github.com/qeisti/Reachy-Mini-Robotlearning) |  | 2026-09-09 / 2026-11-04 | 0 | 10 MB |  | 2 of 5 |
| [renkaima/talk_with_reachy](https://github.com/renkaima/talk_with_reachy) | apache-2.0 | 2026-10-01 / 2026-11-24 | 0 | 18 MB | Research app for the Reachy Mini robot: timed, speaker-labeled conversation records, with an accessi | 2 of 5 |
| [SamsonAjadalu/reachy-agentic-assistant](https://github.com/SamsonAjadalu/reachy-agentic-assistant) |  | 2026-09-23 / 2026-10-03 | 0 | 1 MB |  | 2 of 5 |
| [shubhg1996/Reachy-Assistant](https://github.com/shubhg1996/Reachy-Assistant) |  | 2026-06-08 / 2026-07-10 | 0 | 626 KB | Minimal code to experiment with Reachy Mini as a VLA-assistant | 2 of 5 |
| [siaaggarwal02/Reachy-Productivity-Assistant](https://github.com/siaaggarwal02/Reachy-Productivity-Assistant) |  | 2026-08-21 / 2026-08-21 | 0 | 72 KB | Reachy Mini is a desktop productivity robot built for students who want to optimize every hour amid  | 2 of 5 |
| [simyanyi/judgy_reachy_no_phone](https://github.com/simyanyi/judgy_reachy_no_phone) | apache-2.0 | 2026-07-19 / 2026-07-24 | 0 | 2 MB | Reachy Mini robot app for phone addiction. YOLO26 phone detection, warning response with LLM (9 pers | 2 of 5 |
| [TwinPeaksTownie/reachy_rover](https://github.com/TwinPeaksTownie/reachy_rover) |  | 2026-07-06 / 2026-07-06 | 0 | 21 MB |  | 2 of 5 |
| [victorzzt/Reachy-Client-V1](https://github.com/victorzzt/Reachy-Client-V1) |  | 2026-11-16 / 2026-12-09 | 0 | 3 MB | Reachy client for speech analysis | 2 of 5 |
| [wangyuhang333/emotion_robot](https://github.com/wangyuhang333/emotion_robot) |  | 2026-06-10 / 2026-06-10 | 0 | 54 KB | 多模态情感识别桌面陪伴机器人 / Reachy Mini + FERPlus + SpeechBrain + Qwen API | 2 of 5 |
| [white-wizard-2/Reachy-ops](https://github.com/white-wizard-2/Reachy-ops) |  | 2026-05-03 / 2026-05-05 | 0 | 416 KB | A fun Reachy Mini project | 2 of 5 |
| [zibochen6/ppx_reachy](https://github.com/zibochen6/ppx_reachy) |  | 2026-08-01 / 2026-08-19 | 0 | 22 MB | 皮皮虾机器人 | 2 of 5 |
| [zilogo/reachy-mlx-vlm](https://github.com/zilogo/reachy-mlx-vlm) | mit | 2026-05-12 / 2026-05-12 | 0 | 196 KB | Fully local Reachy mini  | 2 of 5 |
| [pollen-robotics/reachy2-sdk](https://github.com/pollen-robotics/reachy2-sdk) | apache-2.0 | 2023-08-10 / 2025-11-26 | 81 | 4 MB | Reachy 2 Python SDK | 1 of 5 |
| [tomrikert/clawbody](https://github.com/tomrikert/clawbody) | other | 2026-02-02 / 2026-03-21 | 38 | 90 KB | Give your OpenClaw AI agent a physical robot body with Reachy Mini | 1 of 5 |
| [V4C38/spectacles-reachy-mini](https://github.com/V4C38/spectacles-reachy-mini) | mit | 2026-01-11 / 2026-10-17 | 31 | 23 MB | Snap Spectacles AR controller for the Reachy Mini robot. | 1 of 5 |
| [PixelML/reachy-mini-mcp](https://github.com/PixelML/reachy-mini-mcp) |  | 2026-01-17 / 2026-01-17 | 21 | 270 KB | Reachy mini MCP server for The On-Device Architect | 1 of 5 |
| [NVIDIA/spark-reachy-photo-booth](https://github.com/NVIDIA/spark-reachy-photo-booth) | apache-2.0 | 2026-01-05 / 2026-04-02 | 18 | 44 MB | DGX Spark Reachy Photo Booth playbook | 1 of 5 |
| [gaoyang07/mossy](https://github.com/gaoyang07/mossy) |  | 2026-06-30 / 2026-12-03 | 13 | 1 MB | Official MOSS app for Reachy Mini Robot | 1 of 5 |
| [alexey1312/reachy-mini-swift](https://github.com/alexey1312/reachy-mini-swift) | apache-2.0 | 2026-08-03 / 2026-12-09 | 6 | 169 MB | Native Swift client for the Reachy Mini robot (macOS/iPadOS/iOS). Unofficial, not affiliated with Po | 1 of 5 |
| [chelleboyer/reachy-recognizer](https://github.com/chelleboyer/reachy-recognizer) |  | 2025-10-22 / 2025-11-17 | 4 | 80 MB |  | 1 of 5 |
| [felixfabricius/robot-chess-commentator](https://github.com/felixfabricius/robot-chess-commentator) | gpl-3.0 | 2026-06-01 / 2026-10-02 | 4 | 22 MB | Enabling the Reachy Mini Lite robot to commentate chess games  | 1 of 5 |
| [spacemit-robotics/reachy_mini](https://github.com/spacemit-robotics/reachy_mini) | apache-2.0 | 2026-04-28 / 2026-07-31 | 4 | 19 MB |  | 1 of 5 |
| [BioInfo/reachy](https://github.com/BioInfo/reachy) | mit | 2025-12-18 / 2026-09-23 | 3 | 87 MB | My Reachy Mini Lite development journey - SDK docs, helper scripts, and examples | 1 of 5 |
| [coopergwrenn/clawd-reachy](https://github.com/coopergwrenn/clawd-reachy) |  | 2026-01-27 / 2026-02-03 | 3 | 94 MB | Embody your Clawdbot AI in a Reachy Mini robot - give it eyes to see you, ears to hear you, and a vo | 1 of 5 |
| [GhostInShells/moss-in-reachy-mini](https://github.com/GhostInShells/moss-in-reachy-mini) | mit | 2026-02-20 / 2026-12-04 | 3 | 36 MB |  | 1 of 5 |
| [olaservo/fast-body](https://github.com/olaservo/fast-body) | apache-2.0 | 2026-09-28 / 2026-12-10 | 3 | 2 MB | An embodied fast-agent: a Reachy Mini robot driven by the fast-agent framework | 1 of 5 |
| [pham-tuan-binh/reachy-motion-generator](https://github.com/pham-tuan-binh/reachy-motion-generator) | apache-2.0 | 2026-10-01 / 2026-10-28 | 3 | 6 MB | Text to motion for Reachy Mini: fine-tuned LLM planners + a flow-matching motion generator | 1 of 5 |
| [TwinPeaksTownie/reachy_mini_dancer](https://github.com/TwinPeaksTownie/reachy_mini_dancer) |  | 2025-10-28 / 2025-10-28 | 3 | 487 KB | A desktop viewer with daemon UI and choreography system | 1 of 5 |
| [chritof/Reachy-Mini-Lab-Assistant](https://github.com/chritof/Reachy-Mini-Lab-Assistant) |  | 2026-01-21 / 2026-05-18 | 2 | 99 MB |  | 1 of 5 |
| [LittleDonkey1203/reachy-mini-demo](https://github.com/LittleDonkey1203/reachy-mini-demo) |  | 2026-06-03 / 2026-07-09 | 2 | 14 MB |  | 1 of 5 |
| [0gfoundation/reachy-mini-hackathon](https://github.com/0gfoundation/reachy-mini-hackathon) |  | 2026-05-24 / 2026-05-27 | 1 | 97 KB | Resources for 0G Reachy Mini hackathons | 1 of 5 |
| [AdonaiVera/reachy_mini_pomodoro](https://github.com/AdonaiVera/reachy_mini_pomodoro) |  | 2025-12-25 / 2026-01-11 | 1 | 176 KB |  | 1 of 5 |
| [ahmedloug/Make_reachy_move](https://github.com/ahmedloug/Make_reachy_move) |  | 2025-11-14 / 2025-11-14 | 1 | 6 KB | Trying out if reachy can listen to me | 1 of 5 |
| [funwithagents/reachy-mini-bridge](https://github.com/funwithagents/reachy-mini-bridge) | apache-2.0 | 2026-09-17 / 2026-12-03 | 1 | 6 MB | One async, intent-level Python API for Reachy Mini: emotions, speech, face tracking, camera and mic. | 1 of 5 |
| [fx/reachy](https://github.com/fx/reachy) |  | 2026-08-20 / 2026-09-07 | 1 | 2 MB |  | 1 of 5 |
| [gunachowdary/Reachy-robot-](https://github.com/gunachowdary/Reachy-robot-) |  | 2025-07-11 / 2025-07-11 | 1 | 19 KB | Voice-to-motion AI assistant using Reachy Mini, Django, Groq LLM, and Whisper. | 1 of 5 |
| [haixuanTao/reachy_mini_js](https://github.com/haixuanTao/reachy_mini_js) |  | 2025-11-26 / 2026-01-27 | 1 | 315 KB | Reachy Mini webserial connection based on Rust + Wasm + Webserial.  | 1 of 5 |
| [kayacancode/reachy-brain](https://github.com/kayacancode/reachy-brain) |  | 2026-02-02 / 2026-02-18 | 1 | 6 MB | give your openclaw bot a physical body with reachy mini | 1 of 5 |
| [Pearlyjam21/Pill_Ingestion_System](https://github.com/Pearlyjam21/Pill_Ingestion_System) |  | 2026-05-18 / 2026-12-10 | 1 | 371 MB | Computer-vision research on pill-taking gestures: live webcam and Reachy Mini visualization, batch v | 1 of 5 |
| [PennyroyalTea/reachy-v4](https://github.com/PennyroyalTea/reachy-v4) | apache-2.0 | 2026-09-29 / 2026-09-29 | 1 | 991 KB | Reachy Mini acts out Eleven v4 speech: emotion tags drive the voice and the robot's body together. A | 1 of 5 |
| [pgeedh/Reachy-Mini-Gemini-PersonaPlex-Edition](https://github.com/pgeedh/Reachy-Mini-Gemini-PersonaPlex-Edition) | mit | 2026-01-23 / 2026-01-29 | 1 | 4 MB |  | 1 of 5 |
| [suhaasteja/reachy-rx](https://github.com/suhaasteja/reachy-rx) |  | 2026-03-21 / 2026-03-22 | 1 | 1 MB | [SeeedStudio Embodied AI hack winner] An embodied AI pharmacist robot that watches, reminds, and car | 1 of 5 |
| [TheMoonAstronaut/Reachy_Mini_conversation](https://github.com/TheMoonAstronaut/Reachy_Mini_conversation) | other | 2026-05-28 / 2026-09-30 | 1 | 7 MB |  | 1 of 5 |
| [abkimc/hanoi-reachy-study](https://github.com/abkimc/hanoi-reachy-study) |  | 2026-11-25 / 2026-11-26 | 0 | 8 MB | Self-guided Tower of Hanoi study with Reachy Mini | 1 of 5 |
| [ac424242/gemma-reachy-sim-win](https://github.com/ac424242/gemma-reachy-sim-win) | mit | 2026-06-06 / 2026-06-06 | 0 | 120 KB | Drive a simulated Reachy Mini robot with a local vision LLM. Gemma 3 (via Ollama) looks at a camera  | 1 of 5 |
| [amirmabhout/reachy_mini_conversation_app](https://github.com/amirmabhout/reachy_mini_conversation_app) | apache-2.0 | 2025-11-04 / 2025-12-28 | 0 | 1 MB | a robot to rule them all | 1 of 5 |
| [awakia/reachy-video-chat](https://github.com/awakia/reachy-video-chat) | mit | 2026-02-12 / 2026-03-02 | 0 | 256 KB | Reachy Mini video chat app using Gemini | 1 of 5 |
| [BBBoen71/xiaobai_qwen_reachy_mini](https://github.com/BBBoen71/xiaobai_qwen_reachy_mini) | apache-2.0 | 2026-08-23 / 2026-08-23 | 0 | 45 KB | Chinese-first realtime voice conversation for Reachy Mini, using Qwen Omni Realtime. - Qwen Omni Rea | 1 of 5 |
| [belambert/reachy-gaze](https://github.com/belambert/reachy-gaze) | mit | 2026-09-20 / 2026-12-06 | 0 | 461 KB | Make Reachy Mini look at people and pets | 1 of 5 |
| [BelCorentin/reachy-memoire](https://github.com/BelCorentin/reachy-memoire) | apache-2.0 | 2026-08-15 / 2026-09-30 | 0 | 126 KB | A gentle memory companion for people living with Alzheimer's, on Reachy Mini: French conversation, t | 1 of 5 |
| [Bravo-Robots/astro-reachy](https://github.com/Bravo-Robots/astro-reachy) |  | 2026-10-07 / 2026-10-09 | 0 | 45 MB | Astro Reachy: experiencia educativa del Sistema Solar para Reachy Mini | 1 of 5 |
| [bubenkoff/reachy_cat](https://github.com/bubenkoff/reachy_cat) | mit | 2026-12-05 / 2026-12-10 | 0 | 10 MB | Reachy Mini plays laser-dot games with your cat, by itself: detects the cat, moves the dot like prey | 1 of 5 |
| [CarolineHana/berkie_reachy](https://github.com/CarolineHana/berkie_reachy) | apache-2.0 | 2026-06-29 / 2026-09-14 | 0 | 6 MB | Berky: embodied AI agent on a Reachy Mini robot at the Berkman Klein Center for Internet & Society | 1 of 5 |
| [chaotic-curiosity-io/reachy-dimos-blueprint](https://github.com/chaotic-curiosity-io/reachy-dimos-blueprint) | mit | 2026-10-07 / 2026-10-08 | 0 | 43 MB | Reachy Mini + DIY mecanum base + L515 depth → dimOS 3D mapping & object memory, person-following + v | 1 of 5 |
| [cheezy/reachy-language-tutor](https://github.com/cheezy/reachy-language-tutor) |  | 2026-09-12 / 2026-09-25 | 0 | 4 MB | A Reachy Mini robot that helps people practice a language: recognizes the learner, tracks their progress | 1 of 5 |
| [chelleboyer/reachy_mini_ranger](https://github.com/chelleboyer/reachy_mini_ranger) | apache-2.0 | 2025-11-23 / 2025-11-24 | 0 | 7 MB | Reachy Mini Road Ranger Assistant | 1 of 5 |
| [cpoisson/reachy-mini-potion-lab](https://github.com/cpoisson/reachy-mini-potion-lab) | mit | 2026-12-05 / 2026-12-09 | 0 | 2 MB | Doctor Zinzibus's Potion Lab: a potion game for children, played with Reachy Mini (screen + voice +  | 1 of 5 |
| [CychoGit/reachy-mini-tools](https://github.com/CychoGit/reachy-mini-tools) |  | 2026-12-01 / 2026-12-01 | 0 | 4 KB | Eigene Tools für die Reachy Mini Conversation-App | 1 of 5 |
| [danbiagini/buggsy](https://github.com/danbiagini/buggsy) | apache-2.0 | 2026-05-15 / 2026-05-20 | 0 | 163 KB | Reachy Mini as a helper named Buggsy | 1 of 5 |
| [david2526IA/astro-reachy](https://github.com/david2526IA/astro-reachy) |  | 2026-10-07 / 2026-11-02 | 0 | 45 MB | Astro Reachy: experiencia educativa del Sistema Solar para Reachy Mini | 1 of 5 |
| [david2526IA/school-menu-assistant](https://github.com/david2526IA/school-menu-assistant) | other | 2026-09-02 / 2026-09-07 | 0 | 1 MB | Asistente de voz para gestionar menús escolares con Reachy Mini, reglas verificables y modelos local | 1 of 5 |
| [delicoindev/reachy](https://github.com/delicoindev/reachy) | mit | 2026-02-22 / 2025-12-24 | 0 | 87 MB | My Reachy Mini Lite development journey - SDK docs, helper scripts, and examples | 1 of 5 |
| [dennys246/Maxim-pulse](https://github.com/dennys246/Maxim-pulse) | apache-2.0 | 2026-07-23 / 2026-12-04 | 0 | 730 KB | Configure, run, and watch Maxim  -  a localhost console and an on-device Reachy Mini app, from one sha | 1 of 5 |
| [devteapot/reachy_mini_roleplay_performer](https://github.com/devteapot/reachy_mini_roleplay_performer) | apache-2.0 | 2026-07-23 / 2026-07-23 | 0 | 440 KB | Provider-neutral speech and expressive motion playback for Reachy Mini | 1 of 5 |
| [ekkus93/weachy-mini](https://github.com/ekkus93/weachy-mini) | apache-2.0 | 2026-07-29 / 2026-11-27 | 0 | 7 MB | A virtual Reachy Mini in Unity | 1 of 5 |
| [getmaipai/bot](https://github.com/getmaipai/bot) | agpl-3.0 | 2026-08-25 / 2026-11-17 | 0 | 7 MB | Archived. Split into getmaipai/stackchan and getmaipai/reachy-mini. History only. | 1 of 5 |
| [getmaipai/reachy-mini](https://github.com/getmaipai/reachy-mini) | other | 2026-12-08 / 2026-12-10 | 0 | 22 MB | Private, local AI companion software for the Reachy Mini robot. Your own AI, a small local model, or | 1 of 5 |
| [hafewa/weachy-mini](https://github.com/hafewa/weachy-mini) | apache-2.0 | 2026-07-31 / 2026-07-31 | 0 | 1 MB | A virtual Reachy Mini in Unity | 1 of 5 |
| [harystyleseze/oga-mi](https://github.com/harystyleseze/oga-mi) |  | 2026-05-27 / 2026-06-05 | 0 | 52 KB | A Reachy Mini robot that serves as an AI-powered shopping assistant for Good Online  -  Nigeria's cura | 1 of 5 |
| [HEA-World/hea-reachymini-app](https://github.com/HEA-World/hea-reachymini-app) | mit | 2026-05-19 / 2026-11-12 | 0 | 236 KB | Give your HEA a physical presence with Reachy Mini. Open-source Reachy Mini app connecting Hugging F | 1 of 5 |
| [januxprobe/reachy_mini_projects](https://github.com/januxprobe/reachy_mini_projects) |  | 2025-12-26 / 2026-01-07 | 0 | 106 KB | Reachy Mini robot try outs to see how it works | 1 of 5 |
| [Jennifer-xxx/one-of-them](https://github.com/Jennifer-xxx/one-of-them) |  | 2026-12-01 / 2026-12-04 | 0 | 151 KB | CS334 final: Reachy as the Sovereign of Earth, an inverted Turing test | 1 of 5 |
| [jethac/kuroko](https://github.com/jethac/kuroko) | mit | 2026-08-01 / 2026-08-03 | 0 | 155 KB | Server-side puppeteer for Reachy Mini × PersonaPlex  -  the robot installs nothing; the brain lives ne | 1 of 5 |
| [jhlee8568/reachy-korean-intake](https://github.com/jhlee8568/reachy-korean-intake) | apache-2.0 | 2026-09-27 / 2026-09-27 | 0 | 583 KB | Reachy Mini Wireless 한국어 3문항 문진 및 스몰토크 앱 · 팀 공동 개발 소스 | 1 of 5 |
| [jmoral4/ReachTether](https://github.com/jmoral4/ReachTether) |  | 2026-02-27 / 2026-07-19 | 0 | 647 KB | .NET voice runtime and SDK toolkit for Reachy Mini with OpenAI conversation, ALSA audio, WebRTC, and | 1 of 5 |
| [jonfleming/reachy_desktop_buddy](https://github.com/jonfleming/reachy_desktop_buddy) | apache-2.0 | 2026-09-21 / 2026-09-29 | 0 | 675 KB | Reachy Desktop Buddy | 1 of 5 |
| [Josh-Wolff/reachy-mini-conversation-app-stable](https://github.com/Josh-Wolff/reachy-mini-conversation-app-stable) | apache-2.0 | 2026-05-29 / 2026-05-29 | 0 | 562 KB | Stable conversation app for dependent project | 1 of 5 |
| [Light-code11/reachy-mini](https://github.com/Light-code11/reachy-mini) |  | 2026-11-10 / 2026-12-07 | 0 | 785 KB | Reachy Mini front-desk greeter: Luma check-in via the robot's camera + OpenAI realtime voice | 1 of 5 |
| [lizhun781021/reachy-mini-s2s-setup](https://github.com/lizhun781021/reachy-mini-s2s-setup) |  | 2026-08-29 / 2026-09-22 | 0 | 6 MB | Reachy Mini 中文语音对话系统  -  接入 Mac 本地 AI 全链路（Paraformer ASR + TeleAgent LLM + Qwen3-TTS），局域网闭环中文语音对话 | 1 of 5 |
| [LoanT7/LocalMind-Robotics-Reachy-Mini-Capstone](https://github.com/LoanT7/LocalMind-Robotics-Reachy-Mini-Capstone) |  | 2026-10-08 / 2026-10-21 | 0 | 9 KB | Local AI conversational robotics project using Reachy Mini, Qwen, llama.cpp, speech processing, and  | 1 of 5 |
| [mabouazza46/reachy-mini-receptionist](https://github.com/mabouazza46/reachy-mini-receptionist) |  | 2026-07-22 / 2026-07-22 | 0 | 109 KB | An on-device multimodal AI agent receptionist for Reachy Mini combining speech recognition, intent r | 1 of 5 |
| [margauxxhu/reachy-speech-coach](https://github.com/margauxxhu/reachy-speech-coach) |  | 2026-05-03 / 2026-05-09 | 0 | 145 KB | Reachy Mini records your speech via its mic array, runs it through Whisper and Claude, and delivers  | 1 of 5 |
| [mathbecsan/Emotional-Reachy](https://github.com/mathbecsan/Emotional-Reachy) |  | 2026-11-17 / 2026-11-18 | 0 | 1 MB | Beating in Sync Heart Beat Project | 1 of 5 |
| [matze19999/reachy-mini-voice](https://github.com/matze19999/reachy-mini-voice) |  | 2026-12-01 / 2026-12-01 | 0 | 35 KB | Sprachgespräche, Bewegung und Home Assistant für den Reachy Mini Wireless | 1 of 5 |
| [maujy/reachy-demo](https://github.com/maujy/reachy-demo) | apache-2.0 | 2026-01-13 / 2026-01-20 | 0 | 5 MB | DGX Spark Assistant  | 1 of 5 |
| [MesmerPrism/reachy-mini-browser-control](https://github.com/MesmerPrism/reachy-mini-browser-control) | mit | 2026-09-30 / 2026-11-02 | 0 | 4 MB | Independent MIT browser controls, guided setup, simulation and an optional guarded local bridge for  | 1 of 5 |
| [MichaelH1703/SocialRoboticProject](https://github.com/MichaelH1703/SocialRoboticProject) | apache-2.0 | 2026-02-12 / 2026-10-25 | 0 | 1 MB | AI-Assisted social robotics focusing on using the Reachy-mini to help children on the autism spectru | 1 of 5 |
| [mihai-chiorean/reachy-gemma4-edge](https://github.com/mihai-chiorean/reachy-gemma4-edge) | mit | 2026-10-25 / 2026-10-25 | 0 | 9 KB | Reachy Mini x Gemma 4: a fully on-device robot companion (project page) | 1 of 5 |
| [mkemka/reachymate](https://github.com/mkemka/reachymate) | apache-2.0 | 2026-02-12 / 2026-02-17 | 0 | 138 KB | ReachyConvoMate - Conversational app for Reachy Mini with live camera view, chat log, and personalit | 1 of 5 |
| [mszarski/reachy-emotions](https://github.com/mszarski/reachy-emotions) | apache-2.0 | 2026-11-02 / 2026-12-02 | 0 | 8 MB | Talk to a Reachy Mini: it hears your words and tone and answers with expressive, reachable motion. O | 1 of 5 |
| [nezu-gh/r3-mn1](https://github.com/nezu-gh/r3-mn1) | apache-2.0 | 2026-04-18 / 2026-04-18 | 0 | 3 MB | Local-first fork of pollen-robotics/reachy_mini_conversation_app  -  self-hosted STT/LLM/TTS via pipec | 1 of 5 |
| [nkapila6/reachy-mini-conversation](https://github.com/nkapila6/reachy-mini-conversation) |  | 2026-08-07 / 2026-10-08 | 0 | 421 KB | Reachy Mini conversation app in Go | 1 of 5 |
| [nolte/reachy-mini-app](https://github.com/nolte/reachy-mini-app) | apache-2.0 | 2026-05-05 / 2026-07-24 | 0 | 62 KB | Reachy Mini behavior package built on the Pollen Robotics / Hugging Face reachy_mini SDK. | 1 of 5 |
| [nosobasic/reachy-mini-minion](https://github.com/nosobasic/reachy-mini-minion) |  | 2026-01-24 / 2026-01-24 | 0 | 175 KB | An interactive app based off the open source pollen robotics app for the reachy robot | 1 of 5 |
| [Novalien0424/Reachy-companion](https://github.com/Novalien0424/Reachy-companion) |  | 2026-08-18 / 2026-11-22 | 0 | 10 MB | Conversation APP for reachy-mini | 1 of 5 |
| [oankit/reachy-mini-elevenlabs](https://github.com/oankit/reachy-mini-elevenlabs) | other | 2026-03-25 / 2026-10-09 | 0 | 941 KB | LLM-powered Reachy Mini accountability coach with sarcastic, motivational, and neutral personalities | 1 of 5 |
| [Obsidian-Owl/reachy-ducky](https://github.com/Obsidian-Owl/reachy-ducky) | apache-2.0 | 2026-04-21 / 2026-07-20 | 0 | 5 MB | Personal embodied rubber-ducky dev companion for Reachy Mini. | 1 of 5 |
| [ravediamond/baby-reachy-mini-local-companion](https://github.com/ravediamond/baby-reachy-mini-local-companion) | apache-2.0 | 2026-01-13 / 2026-01-28 | 0 | 1 MB | Talk with Reachy Mini | 1 of 5 |
| [Reasno/volc-stt-adapter](https://github.com/Reasno/volc-stt-adapter) |  | 2026-09-21 / 2026-09-25 | 0 | 3 MB | Volcengine realtime STT adapter for Reachy Mini | 1 of 5 |
| [rnortman/brenn-reachy](https://github.com/rnortman/brenn-reachy) | apache-2.0 | 2026-08-04 / 2026-09-28 | 0 | 12 MB | Reachy Mini Robot Control Software | 1 of 5 |
| [room101-dev/signLang-rm2ah](https://github.com/room101-dev/signLang-rm2ah) | mit | 2026-11-26 / 2026-11-28 | 0 | 717 KB | Sign Language Training engine, Amazing hand (pollen) Teaches the Reachy Mini how to read Sign Lang | 1 of 5 |
| [sartoshi-foot-dao/reachy-hermes](https://github.com/sartoshi-foot-dao/reachy-hermes) | mit | 2026-11-19 / 2026-11-19 | 0 | 24 KB | Bounded semantic action-space and realtime voice bridge for a desk Reachy Mini robot | 1 of 5 |
| [Shohan29531/reachy-mini](https://github.com/Shohan29531/reachy-mini) |  | 2026-07-22 / 2026-07-22 | 0 | 4 KB | Reachy Mini Exploration | 1 of 5 |
| [sidbha-del/reachy-mini-gestures](https://github.com/sidbha-del/reachy-mini-gestures) | apache-2.0 | 2026-09-13 / 2026-09-13 | 0 | 18 MB | Hand-gesture control for Reachy Mini (point, wave, ta-da...) with robot, laptop or phone camera | 1 of 5 |
| [signalnine/reachy-dj](https://github.com/signalnine/reachy-dj) | mit | 2026-05-10 / 2026-05-22 | 0 | 191 KB | Voice-controlled YouTube DJ and dance app for the Reachy Mini robot that beat-aligns moves and track | 1 of 5 |
| [spowers42/local_reachy_mini_converstation](https://github.com/spowers42/local_reachy_mini_converstation) |  | 2026-05-30 / 2026-07-28 | 0 | 3 KB | Configuration for Reachy Mini local speech to speech cascasde | 1 of 5 |
| [stefanleyb/reachy_mini_body_movement_diagnostic](https://github.com/stefanleyb/reachy_mini_body_movement_diagnostic) | apache-2.0 | 2026-09-15 / 2026-12-08 | 0 | 177 KB | Bounded body-motion convergence diagnostic for Reachy Mini: isolates body movement from face detecti | 1 of 5 |
| [stefanleyb/reachy_mini_face_following_diagnostic](https://github.com/stefanleyb/reachy_mini_face_following_diagnostic) | apache-2.0 | 2026-09-15 / 2026-12-08 | 0 | 80 KB | Fixed-body face-following baseline diagnostic for Reachy Mini: records daemon head-tracking behaviou | 1 of 5 |
| [steven3002/ritchie-0g-mini](https://github.com/steven3002/ritchie-0g-mini) |  | 2026-07-26 / 2026-07-26 | 0 | 24 KB | Meet Ritchie: A manic, sassy, and fully autonomous AI personality living inside a Reachy Mini robot. | 1 of 5 |
| [t100ta/utsuro-oto](https://github.com/t100ta/utsuro-oto) |  | 2026-06-19 / 2026-11-03 | 0 | 379 KB | UtsuroOto（空虚音） -  play Reachy Mini like a theremin using hand tracking | 1 of 5 |
| [theklutzysamurai/Reachy-homey](https://github.com/theklutzysamurai/Reachy-homey) | mit | 2026-05-09 / 2026-05-10 | 0 | 29 KB | Voice-controlled smart-home agent  -  Reachy Mini × Homey Pro | 1 of 5 |
| [tinjyuu/reachy-openai-realtime](https://github.com/tinjyuu/reachy-openai-realtime) | mit | 2026-08-14 / 2026-08-14 | 0 | 313 KB | Multilingual OpenAI Realtime voice, vision, and motion app for Reachy Mini Wireless | 1 of 5 |
| [tychop/reachy-homekit-camera](https://github.com/tychop/reachy-homekit-camera) |  | 2026-12-01 / 2026-12-04 | 0 | 754 KB | HomeKit security camera app for the Reachy Mini Wireless robot (HAP-python, HKSV, patrol, motion det | 1 of 5 |
| [viktoria-kl/magic8ball-robot](https://github.com/viktoria-kl/magic8ball-robot) |  | 2026-05-08 / 2026-05-12 | 0 | 3 KB | Magic 8 Ball app for Reachy Mini robot | 1 of 5 |
| [wuzhenhuo/clawbody-minimax](https://github.com/wuzhenhuo/clawbody-minimax) | other | 2026-04-06 / 2026-04-06 | 0 | 69 KB | Reachy Mini robot body for MiniMax M2.7 + ElevenLabs TTS voice assistant | 1 of 5 |
| [wuzhenhuo/reachy-mini-conversation-app-minimax](https://github.com/wuzhenhuo/reachy-mini-conversation-app-minimax) | apache-2.0 | 2026-04-05 / 2026-07-11 | 0 | 6 MB | Reachy Mini conversation app with MiniMax LLM | 1 of 5 |
| [yzhu319/reachy-apps](https://github.com/yzhu319/reachy-apps) |  | 2025-12-22 / 2025-12-31 | 0 | 865 KB | apps for reachy mini robot | 1 of 5 |
| [algoryn-nl/reachy-mini-esp32-eyes](https://github.com/algoryn-nl/reachy-mini-esp32-eyes) | apache-2.0 | 2025-12-23 / 2026-02-18 | 38 | 1 MB | Reachy Mini Controllable Eyes mod. Or basis for any other hardware mod. | 0 of 5 |
| [pollen-robotics/reachy2-blender](https://github.com/pollen-robotics/reachy2-blender) | apache-2.0 | 2025-04-15 / 2025-04-22 | 26 | 33 MB | Animate Reachy 2 in Blender and sync its movements to the real robot. | 0 of 5 |
| [pollen-robotics/ReachyTeleoperation](https://github.com/pollen-robotics/ReachyTeleoperation) | apache-2.0 | 2023-05-05 / 2024-09-12 | 19 | 5 MB | Unity app for teleoperating Reachy | 0 of 5 |
| [HRI-EU/reachy-vr-quest](https://github.com/HRI-EU/reachy-vr-quest) | other | 2026-05-12 / 2026-05-26 | 18 | 4 MB |  | 0 of 5 |
| [OriNachum/reachy-nova](https://github.com/OriNachum/reachy-nova) | mit | 2026-02-12 / 2026-09-06 | 17 | 7 MB |  | 0 of 5 |
| [gamepop/reachy-mini-gemini](https://github.com/gamepop/reachy-mini-gemini) |  | 2025-12-23 / 2026-10-07 | 16 | 84 KB | Reachy Mini conversation app using Google Gemini Live API - real-time voice/video with robot movemen | 0 of 5 |
| [jjmartres/reachy-mini-sdk-skill](https://github.com/jjmartres/reachy-mini-sdk-skill) | mit | 2026-01-04 / 2026-06-11 | 11 | 3 MB | Comprehensive Claude Skill for programming Reachy Mini robots with Python SDK and REST API. Expert g | 0 of 5 |
| [pollen-robotics/reachy-mini-skins](https://github.com/pollen-robotics/reachy-mini-skins) | other | 2026-03-24 / 2026-05-26 | 10 | 72 MB | Browse the community collection of skins for your Reachy Mini robot. Each skin includes its own cust | 0 of 5 |
| [harfang3d/reachy-digital-twin](https://github.com/harfang3d/reachy-digital-twin) | mit | 2022-02-11 / 2022-05-02 | 9 | 51 MB | Digital twin of the Pollen Robotics Reachy robot. | 0 of 5 |
| [pollen-robotics/reachy2_qpik](https://github.com/pollen-robotics/reachy2_qpik) | apache-2.0 | 2025-04-04 / 2026-01-28 | 9 | 195 MB | Quadratic Programming Inverse Kinematics control algorithm for the arms of Reachy2. | 0 of 5 |
| [iizukak/awesome-reachy-mini](https://github.com/iizukak/awesome-reachy-mini) | unlicense | 2025-09-08 / 2025-12-19 | 8 | 6 KB | Curated list of resources for Reachy Mini | 0 of 5 |
| [iizukak/reachy_mini_turbowarp](https://github.com/iizukak/reachy_mini_turbowarp) | apache-2.0 | 2025-11-10 / 2025-12-19 | 8 | 2 MB | Custom TurboWarp/Scratch 3.0 extension for controlling the Reachy Mini robot. | 0 of 5 |
| [lidejieZQ/ReachyMini](https://github.com/lidejieZQ/ReachyMini) |  | 2025-08-09 / 2025-11-16 | 7 | 564 KB | Reachy Mini Robot Control System - A modern robot control platform with Python backend, Rust core, a | 0 of 5 |
| [ha-china/Reachy_Mini_For_Home_Assistant](https://github.com/ha-china/Reachy_Mini_For_Home_Assistant) |  | 2026-02-26 / 2026-09-29 | 6 | 2 MB |  | 0 of 5 |
| [HTurlet15/reachy_alive](https://github.com/HTurlet15/reachy_alive) | apache-2.0 | 2026-07-25 / 2026-12-10 | 6 | 12 MB | Giving life to the Reachy Mini robot from Pollen Robotics using a biologically-inspired software arc | 0 of 5 |
| [opper-ai/reachy-voice-realtime](https://github.com/opper-ai/reachy-voice-realtime) |  | 2026-05-28 / 2026-05-28 | 6 | 40 KB | Take a Reachy mini robot and give it a brain | 0 of 5 |
| [Seeed-Projects/reachy-mini-starter](https://github.com/Seeed-Projects/reachy-mini-starter) | mit | 2025-12-31 / 2026-02-06 | 6 | 560 KB |  | 0 of 5 |
| [brucechou1983/reachy_mini_conversation_app_zh-TW](https://github.com/brucechou1983/reachy_mini_conversation_app_zh-TW) | apache-2.0 | 2026-02-15 / 2026-06-26 | 5 | 14 MB | 為台灣小朋友做的 Reachy Mini 開源機器人應用  | 0 of 5 |
| [cagataycali/tiny-the-reachy](https://github.com/cagataycali/tiny-the-reachy) | mit | 2026-07-03 / 2026-10-12 | 5 | 9 MB |  | 0 of 5 |
| [jimenezcarrero/reachy-mini-apps-skill](https://github.com/jimenezcarrero/reachy-mini-apps-skill) | apache-2.0 | 2026-02-22 / 2026-02-23 | 5 | 1 MB | Codex skill for Reachy Mini app development workflows | 0 of 5 |
| [pollen-robotics/reachy_mini_app_example](https://github.com/pollen-robotics/reachy_mini_app_example) | apache-2.0 | 2025-07-10 / 2025-07-10 | 5 | 25 KB |  | 0 of 5 |
| [Toon-nooT/reachy-mini-lite-to-wireless-pi-setup](https://github.com/Toon-nooT/reachy-mini-lite-to-wireless-pi-setup) | mit | 2026-06-01 / 2026-06-02 | 5 | 301 KB | One-shot SD card setup to run the Reachy Mini Lite daemon wirelessly on a Raspberry Pi  -  flash, boot | 0 of 5 |
| [EdLuxAI/reachyclaw](https://github.com/EdLuxAI/reachyclaw) | other | 2026-03-05 / 2026-03-13 | 4 | 72 KB | ReachyClaw - Your OpenClaw AI agent embodied in a Reachy Mini robot. OpenClaw is the brain; OpenAI R | 0 of 5 |
| [iuliaferoli/Reachy-mini-object-detection](https://github.com/iuliaferoli/Reachy-mini-object-detection) |  | 2026-04-20 / 2026-05-11 | 4 | 6 MB |  | 0 of 5 |
| [nkapila6/reachy-control](https://github.com/nkapila6/reachy-control) | mit | 2026-09-12 / 2026-10-09 | 4 | 420 KB |  | 0 of 5 |
| [pollen-robotics/reachy2-sdk-api](https://github.com/pollen-robotics/reachy2-sdk-api) | apache-2.0 | 2023-09-22 / 2025-11-05 | 4 | 9 MB | Reachy 2 SDK gRPC APIs. | 0 of 5 |
| [The-Focus-AI/hermes-body](https://github.com/The-Focus-AI/hermes-body) |  | 2026-05-03 / 2026-05-04 | 4 | 125 KB | Reachy Mini front end for Nous Research's hermes-agent  -  OpenAI Realtime voice loop + robot motion t | 0 of 5 |
| [TwinPeaksTownie/reachy-mini-plugin](https://github.com/TwinPeaksTownie/reachy-mini-plugin) | mit | 2025-10-24 / 2025-11-05 | 4 | 24 KB |  | 0 of 5 |
| [ai-ag2026/reachy-hermes-stack](https://github.com/ai-ag2026/reachy-hermes-stack) | mit | 2026-07-06 / 2026-07-06 | 3 | 7 KB | Umbrella quickstart: give a Hermes agent a Reachy Mini body (speech in/out, movement, memory, tools) | 0 of 5 |
| [algoryn-nl/reachy_healthy_heartrate_breathing_app](https://github.com/algoryn-nl/reachy_healthy_heartrate_breathing_app) | apache-2.0 | 2026-02-18 / 2026-03-20 | 3 | 1 MB |  | 0 of 5 |
| [ArturSkowronski/reachy-mini-mcp](https://github.com/ArturSkowronski/reachy-mini-mcp) |  | 2025-12-25 / 2026-02-15 | 3 | 6 MB | MCP server that lets AI assistants control the Reachy Mini robot. Connect Claude, ChatGPT, or any MC | 0 of 5 |
| [luks-m/PFA-Reachy-mini](https://github.com/luks-m/PFA-Reachy-mini) |  | 2021-12-07 / 2022-05-09 | 3 | 111 MB | Project of 2nd year engineering students | 0 of 5 |
| [nkapila6/reachy-mini-11labs-agents](https://github.com/nkapila6/reachy-mini-11labs-agents) |  | 2026-08-08 / 2026-08-08 | 3 | 132 KB | Reachy Mini + ElevenLabs Agent + PinchTab form-filling assistant | 0 of 5 |
| [Absurd28/Project_Reachy_mini](https://github.com/Absurd28/Project_Reachy_mini) |  | 2026-05-09 / 2026-06-10 | 2 | 134 KB |  | 0 of 5 |
| [ai-libre/beachy](https://github.com/ai-libre/beachy) |  | 2025-12-24 / 2026-01-03 | 2 | 0 KB | BEAM + Reachy = Beachy  Fault-tolerant Elixir robotics for Reachy Mini. | 0 of 5 |
| [akshaykokane/reachy_mini-csharp-sdk](https://github.com/akshaykokane/reachy_mini-csharp-sdk) |  | 2025-12-29 / 2025-12-29 | 2 | 43 KB | Unofficial, open source .NET SDK for the Reachy Mini Robot API. This library provides a strongly-typ | 0 of 5 |
| repository author/reachy_mini_discord_bot |  | 2025-12-08 / 2025-12-13 | 2 | 142 KB |  | 0 of 5 |
| [ElGrorg/dance-dance-reachy](https://github.com/ElGrorg/dance-dance-reachy) |  | 2025-10-29 / 2025-10-29 | 2 | 11 KB |  | 0 of 5 |
| [InTheSnow31/reachy-mini-I3R](https://github.com/InTheSnow31/reachy-mini-I3R) | gpl-3.0 | 2026-01-05 / 2026-01-31 | 2 | 207 MB |  | 0 of 5 |
| [liveaverage/launch-brev-reachymini](https://github.com/liveaverage/launch-brev-reachymini) |  | 2025-12-30 / 2026-01-05 | 2 | 235 KB | Reachy Mini Simulation on Brev | 0 of 5 |
| [mattt/pollen-codex-pets](https://github.com/mattt/pollen-codex-pets) | apache-2.0 | 2026-11-13 / 2026-11-25 | 2 | 703 KB | Pixel-art Codex pets of Pollen Robotics' Microduck and Reachy Mini robots, with a customizer | 0 of 5 |
| [MitulShah1/go-reachy](https://github.com/MitulShah1/go-reachy) |  | 2026-01-06 / 2026-01-08 | 2 | 49 MB | High-performance Go controller for Reachy Mini robot | 0 of 5 |
| [orocapangyo/reachy-mini](https://github.com/orocapangyo/reachy-mini) | other | 2025-07-21 / 2026-07-25 | 2 | 135 MB |  | 0 of 5 |
| [plastic-labs/reachy-mini-honcho](https://github.com/plastic-labs/reachy-mini-honcho) |  | 2026-02-03 / 2026-02-05 | 2 | 216 KB | Realtime chat with Reachy Mini + gpt-realtime + memory via Honcho | 0 of 5 |
| [V4C38/esp32-reachy-mini-controller](https://github.com/V4C38/esp32-reachy-mini-controller) | mit | 2026-08-10 / 2026-08-17 | 2 | 11 MB |  | 0 of 5 |
| [Vaibhavs10/reachy-cli](https://github.com/Vaibhavs10/reachy-cli) |  | 2025-11-08 / 2025-11-09 | 2 | 226 KB | the goal is to give LLMs access to reachy mini | 0 of 5 |
| [zhaoyixing/reachy-mini-apps](https://github.com/zhaoyixing/reachy-mini-apps) |  | 2026-05-05 / 2026-05-05 | 2 | 27 KB | reachy-mini的apps源码 | 0 of 5 |
| [adityade8k/aaram-v1](https://github.com/adityade8k/aaram-v1) | apache-2.0 | 2026-10-13 / 2026-11-19 | 1 | 8 MB | Aaram version 1  -  Reachy Mini conversation app baseline | 0 of 5 |
| [agentculture/neurosymbolic-system](https://github.com/agentculture/neurosymbolic-system) | apache-2.0 | 2026-08-29 / 2026-09-05 | 1 | 663 KB | The runtime that lets agents control robots. Extracted from reachy-mini-cli: senses, rules, arbitrat | 0 of 5 |
| [ai-ag2026/reachy-hermes-agent](https://github.com/ai-ag2026/reachy-hermes-agent) | apache-2.0 | 2026-07-06 / 2026-07-10 | 1 | 1 MB | Embody a Hermes agent (or any OpenAI-compatible backend) in the Reachy Mini robot: voice, vision, mo | 0 of 5 |
| [amitlals/sap-warehouse-copilot](https://github.com/amitlals/sap-warehouse-copilot) |  | 2026-03-06 / 2026-03-07 | 1 | 44 KB | SAP Warehouse Copilot for Reachy Mini  -  NVIDIA NIM + Riva Speech AI + SAP OData | 0 of 5 |
| [chaotic-curiosity-io/QuestTeleop](https://github.com/chaotic-curiosity-io/QuestTeleop) | other | 2026-07-18 / 2026-10-08 | 1 | 245 MB | Meta Quest 3 hand/head teleop for robots: VLA humanoid joint retargeting + Reachy Mini bridge. Built | 0 of 5 |
| [chrispainter/reachy-mini-stack](https://github.com/chrispainter/reachy-mini-stack) | mit | 2026-05-03 / 2026-11-22 | 1 | 364 KB | Stack to test out the reachy mini setup with it connecting to openclaw for the brain on a VPS | 0 of 5 |
| [cjami/pokerbot-3000](https://github.com/cjami/pokerbot-3000) | mit | 2026-06-29 / 2026-07-06 | 1 | 532 KB | PokerBot 3000 is a live multimodal poker experience powered by Gemma 4 31B via Cerebras, starring Re | 0 of 5 |
| [DrDavidDa/reachy-mini-cn-survival-guide](https://github.com/DrDavidDa/reachy-mini-cn-survival-guide) | mit | 2026-09-09 / 2026-09-15 | 1 | 531 KB |  Reachy Mini 国内自救手册：HF 登录修复 + SSH 救砖 + 小白向导 | 0 of 5 |
| [DroitXenon/reachy-detection](https://github.com/DroitXenon/reachy-detection) | mit | 2026-10-30 / 2026-11-03 | 1 | 272 KB |  | 0 of 5 |
| [DroitXenon/reachy-interaction](https://github.com/DroitXenon/reachy-interaction) |  | 2026-11-03 / 2026-11-03 | 1 | 16 KB |  | 0 of 5 |
| [ericvh/reachy-mini-driver](https://github.com/ericvh/reachy-mini-driver) |  | 2026-05-17 / 2026-05-18 | 1 | 201 KB | A device connect driver for the Reachy-mini | 0 of 5 |
| [FyrbyAdditive/reachy-mini-sdk-swift](https://github.com/FyrbyAdditive/reachy-mini-sdk-swift) |  | 2026-06-13 / 2026-06-13 | 1 | 19 MB |  | 0 of 5 |
| [margauxxhu/reachy-desk-gatekeeper](https://github.com/margauxxhu/reachy-desk-gatekeeper) |  | 2026-05-30 / 2026-05-30 | 1 | 29 KB | Reachy Mini makes the implicit explicit. It finds your face and reads your physical action to tell o | 0 of 5 |
| [markbruno21/ReachyMini](https://github.com/markbruno21/ReachyMini) |  | 2026-06-04 / 2026-06-18 | 1 | 130 MB | Evoluzione script del robot | 0 of 5 |
| [MisterL63/reachy-miage-projet](https://github.com/MisterL63/reachy-miage-projet) |  | 2026-07-20 / 2026-08-29 | 1 | 81 KB | Notre projet consiste à donner vie à un robot d'accueil interactif, le Reachy Mini, pour orienter et | 0 of 5 |
| [mysteryholic/reachy-mini](https://github.com/mysteryholic/reachy-mini) | apache-2.0 | 2026-06-23 / 2026-06-29 | 1 | 5 MB |  | 0 of 5 |
| [mysticrenji/hello-reachy-mini](https://github.com/mysticrenji/hello-reachy-mini) | mit | 2025-12-23 / 2025-12-23 | 1 | 9 KB | Exploring reachy mini from engineering angle | 0 of 5 |
| [mysticrenji/reachy-mini-ha-integration](https://github.com/mysticrenji/reachy-mini-ha-integration) | mit | 2025-12-22 / 2026-01-02 | 1 | 36 KB | Reach mini Home Assistant Integration | 0 of 5 |
| [n0012/reachy_mini_conversation_app](https://github.com/n0012/reachy_mini_conversation_app) |  | 2026-05-03 / 2026-10-30 | 1 | 2 MB | Gemini-only fork of pollen-robotics/reachy_mini_conversation_app | 0 of 5 |
| [nampacx/Reachy-Foundry](https://github.com/nampacx/Reachy-Foundry) |  | 2026-10-28 / 2026-10-30 | 1 | 97 MB | Reachy Mini robot voice agent: Microsoft Foundry for reasoning, Agent Framework as glue | 0 of 5 |
| [pollen-robotics/reachy_mini_website](https://github.com/pollen-robotics/reachy_mini_website) |  | 2026-05-29 / 2026-07-03 | 1 | 1 MB |  | 0 of 5 |
| [rbright/nix-reachy-mini-desktop-app](https://github.com/rbright/nix-reachy-mini-desktop-app) |  | 2026-03-04 / 2026-12-04 | 1 | 29 KB | Nix package for Reachy Mini Desktop App | 0 of 5 |
| [tienou/reachy-mini-diy](https://github.com/tienou/reachy-mini-diy) | apache-2.0 | 2026-12-05 / 2026-12-09 | 1 | 86 MB | Simulateur 3D et atelier d’impression pour Reachy Mini DIY. Robot familial à neuf MG90S, voix, visio | 0 of 5 |
| [AbdelStark/reachy-reflex](https://github.com/AbdelStark/reachy-reflex) | mit | 2026-09-21 / 2026-09-22 | 0 | 1 MB | Realtime social attention and turn-taking for Reachy Mini. | 0 of 5 |
| [abhipraja2019-droid/chotu-v2](https://github.com/abhipraja2019-droid/chotu-v2) |  | 2026-11-13 / 2026-11-13 | 0 | 1 MB | Chotu v2: a 3D-printable Reachy-Mini-style desktop robot body (OpenSCAD + STL) | 0 of 5 |
| [ai-ag2026/hermes-reachy](https://github.com/ai-ag2026/hermes-reachy) | mit | 2026-07-06 / 2026-07-06 | 0 | 24 KB | Reachy Mini platform adapter + body tool for Hermes Agent (speech in/out + emote/dance/look/stop/hea | 0 of 5 |
| [alavesa/morning_briefing](https://github.com/alavesa/morning_briefing) | apache-2.0 | 2026-10-31 / 2026-11-01 | 0 | 4 MB | Reachy Mini app: say good morning and the robot tells you whether to bring an umbrella (MET Norway), | 0 of 5 |
| [alavesa/reachy-mini-ideas](https://github.com/alavesa/reachy-mini-ideas) | mit | 2026-11-04 / 2026-11-04 | 0 | 813 KB | 60 ideas for Jonathan, our Reachy Mini home robot | 0 of 5 |
| [amirmabhout/reachy_mini](https://github.com/amirmabhout/reachy_mini) | apache-2.0 | 2025-11-02 / 2025-11-04 | 0 | 5 MB | An open source software/hardware desktop robot | 0 of 5 |
| [Ancient23/reachy_supervisor](https://github.com/Ancient23/reachy_supervisor) | mit | 2026-12-01 / 2026-12-01 | 0 | 339 KB | Reachy Mini Lite Claude Code orchestrator supervisor | 0 of 5 |
| [AndiSF/reachy-mini-mcp](https://github.com/AndiSF/reachy-mini-mcp) | mit | 2026-08-02 / 2026-10-15 | 0 | 109 KB | MCP server exposing the Reachy Mini robot daemon REST API as tools | 0 of 5 |
| [AndiSF/reachy-mini-sim](https://github.com/AndiSF/reachy-mini-sim) |  | 2026-08-18 / 2026-08-18 | 0 | 53 KB | Pinned environment running the Reachy Mini daemon in MuJoCo simulation | 0 of 5 |
| [andresmorales07/reachy-mini-conversation-app](https://github.com/andresmorales07/reachy-mini-conversation-app) | apache-2.0 | 2026-07-15 / 2026-07-15 | 0 | 6 MB | Reachy Mini conversation app fork with the Gemini Live backend restored (native-audio voice + camera | 0 of 5 |
| [Arunls7/Athena-Paris-Builds-hackathon](https://github.com/Arunls7/Athena-Paris-Builds-hackathon) |  | 2026-06-30 / 2026-06-28 | 0 | 17 MB | Athena Paris Builds hackathon Reachy-Mini | 0 of 5 |
| [b-dx2/Reachy-mini](https://github.com/b-dx2/Reachy-mini) | mit | 2026-08-02 / 2026-08-02 | 0 | 1 KB | Open-source pipeline for Reachy mini | 0 of 5 |
| [Bai-tina/Reachy-Mini-Web-Demo](https://github.com/Bai-tina/Reachy-Mini-Web-Demo) |  | 2026-04-05 / 2026-04-05 | 0 | 100 KB | Simulation of Reachy-Mini with a website control. | 0 of 5 |
| [brucechou1983/chord-guessing-game](https://github.com/brucechou1983/chord-guessing-game) |  | 2026-02-14 / 2026-02-14 | 0 | 52 KB | A music ear-training game built for Reachy Mini robot | 0 of 5 |
| [BuilderCed/reachy-mini-bible](https://github.com/BuilderCed/reachy-mini-bible) | other | 2026-01-29 / 2026-04-04 | 0 | 4 KB | Bible des instructions Reachy Mini - Documentation centralisée pour Claude, Cursor et projets roboti | 0 of 5 |
| [BuilderCed/reachy-mini-docs](https://github.com/BuilderCed/reachy-mini-docs) | other | 2026-01-29 / 2026-06-22 | 0 | 65 KB | Bible des instructions Reachy Mini - Documentation complète, prompts, checklists et templates pour C | 0 of 5 |
| [CandiedCode/reachy-assistant](https://github.com/CandiedCode/reachy-assistant) |  | 2026-01-10 / 2026-06-17 | 0 | 4 MB | Reachy Mini | 0 of 5 |
| [CharlesCNorton/reachy-dance](https://github.com/CharlesCNorton/reachy-dance) | mit | 2025-12-26 / 2026-01-14 | 0 | 141 KB | Beat-synced dancing for Reachy Mini robots | 0 of 5 |
| [coba8002-code/reachy-secretary-ko](https://github.com/coba8002-code/reachy-secretary-ko) | apache-2.0 | 2026-09-20 / 2026-09-20 | 0 | 205 KB | Reachy Mini를 한국어 비서로 만드는 프로필과 툴 묶음 (공식 conversation app 확장) | 0 of 5 |
| [comblox/reachy-personal-assistant](https://github.com/comblox/reachy-personal-assistant) | apache-2.0 | 2026-04-30 / 2026-04-30 | 0 | 5 MB | Real-time multimodal voice/vision agent driving a Reachy Mini robot via NVIDIA NeMo Agent Toolkit, N | 0 of 5 |
| [conda-forge/reachy-mini-feedstock](https://github.com/conda-forge/reachy-mini-feedstock) | bsd-3-clause | 2026-06-12 / 2026-10-16 | 0 | 68 KB | A conda-smithy repository for reachy-mini. | 0 of 5 |
| [conda-forge/reachy-mini-motor-controller-feedstock](https://github.com/conda-forge/reachy-mini-motor-controller-feedstock) | bsd-3-clause | 2026-06-12 / 2026-11-23 | 0 | 48 KB | A conda-smithy repository for reachy-mini-motor-controller. | 0 of 5 |
| [conda-forge/reachy-mini-rust-kinematics-feedstock](https://github.com/conda-forge/reachy-mini-rust-kinematics-feedstock) | bsd-3-clause | 2026-06-12 / 2026-08-07 | 0 | 43 KB | A conda-smithy repository for reachy-mini-rust-kinematics. | 0 of 5 |
| [Crossbell-Ego/reachy_mini](https://github.com/Crossbell-Ego/reachy_mini) | apache-2.0 | 2026-08-25 / 2026-09-01 | 0 | 11 MB | Reachy Mini's SDK | 0 of 5 |
| [dAAAb/Reachy-Follow-Me](https://github.com/dAAAb/Reachy-Follow-Me) | apache-2.0 | 2026-11-03 / 2026-11-03 | 0 | 57 KB | NTU Telepresence classroom lab: local camera head/hand tracking to official Reachy Mini MuJoCo simul | 0 of 5 |
| [davidon-git/whatsapp-alert-reachy](https://github.com/davidon-git/whatsapp-alert-reachy) | other | 2026-08-05 / 2026-08-05 | 0 | 42 KB | Real-time WhatsApp alerts on Reachy Mini  -  physical reactions (antenna waves, poses) and spoken anno | 0 of 5 |
| [denniszielke/voicelive-agents-to-reachy](https://github.com/denniszielke/voicelive-agents-to-reachy) | apache-2.0 | 2026-07-09 / 2026-09-22 | 0 | 761 KB | Reachy mini talking via voicelive to foundry hosted agents | 0 of 5 |
| [doneyli/reachy-mini-apps](https://github.com/doneyli/reachy-mini-apps) | apache-2.0 | 2025-12-23 / 2026-10-04 | 0 | 183 KB | Monorepo for Reachy Mini robot applications | 0 of 5 |
| [doneyli/robo-kids](https://github.com/doneyli/robo-kids) |  | 2026-03-18 / 2026-11-08 | 0 | 529 KB | Teaching robotics to kids (ages 4-8) with Reachy Mini | 0 of 5 |
| [Educatian/cybersentinel](https://github.com/Educatian/cybersentinel) |  | 2026-05-05 / 2026-09-26 | 0 | 8 MB | Reachy Mini WiFi as a cybersecurity teaching surface  -  module builder's guide for grad-student instr | 0 of 5 |
| [elliottmrch/Minem-Reachy-Mini](https://github.com/elliottmrch/Minem-Reachy-Mini) |  | 2026-10-11 / 2026-10-14 | 0 | 4 MB | App de vision par ordinateur pour le robot Reachy Mini. Démo live sur Hugging Face Spaces. | 0 of 5 |
| [etiennejacquot/reachy_follow](https://github.com/etiennejacquot/reachy_follow) |  | 2026-03-13 / 2026-03-13 | 0 | 15 KB | Assistive software for the Reachy Mini robot mounted on a Gitamini platform as part of the SOAR proj | 0 of 5 |
| [fatrayltd/reachy-mini](https://github.com/fatrayltd/reachy-mini) |  | 2026-02-19 / 2026-02-19 | 0 | 2 KB | Reachy Mini robot project | 0 of 5 |
| [federicamazzella-collab/reachy-mini-social-robotics](https://github.com/federicamazzella-collab/reachy-mini-social-robotics) |  | 2026-10-29 / 2026-10-29 | 0 | 7 KB | Interactive Python script for the Reachy Mini social robot. Designed for cognitive stimulation in el | 0 of 5 |
| [fraf1/reachy-mini-playground](https://github.com/fraf1/reachy-mini-playground) | apache-2.0 | 2025-10-26 / 2026-05-24 | 0 | 7 KB | Experiment how to use reachy-mini SDK | 0 of 5 |
| [franciscocordobaotalora/le_professeur_bizarre](https://github.com/franciscocordobaotalora/le_professeur_bizarre) |  | 2026-02-01 / 2026-02-02 | 0 | 81 KB | A quirky Franco-American cultural teacher for Reachy Mini - Contest entry for Pollen Robotics + Hugg | 0 of 5 |
| [franciscocordobaotalora/Reachy-fitness-trainer-nvidia](https://github.com/franciscocordobaotalora/Reachy-fitness-trainer-nvidia) |  | 2026-02-02 / 2026-02-02 | 0 | 39 KB | AI Fitness Trainer with Reachy Mini - Counts reps and encourages you using MediaPipe pose detection | 0 of 5 |
| [franciscocordobaotalora/reachy-mini-fitness-trainer](https://github.com/franciscocordobaotalora/reachy-mini-fitness-trainer) |  | 2026-02-02 / 2026-02-03 | 0 | 60 KB | AI-powered workout companion with voice coaching for Reachy Mini robot - Built for Reachy Mini App C | 0 of 5 |
| [goodshawn12/reachy-mini](https://github.com/goodshawn12/reachy-mini) |  | 2026-07-17 / 2026-07-17 | 0 | 3 KB | Reachy Mini Lite Project | 0 of 5 |
| [guantianhaoaiyuyang-hub/reachy-mini-rcc](https://github.com/guantianhaoaiyuyang-hub/reachy-mini-rcc) | apache-2.0 | 2026-08-29 / 2026-09-05 | 0 | 2 MB | Multimodal voice, motion, vision and dance control center for Reachy Mini | 0 of 5 |
| [hackdefendr/reachy-mini-homey](https://github.com/hackdefendr/reachy-mini-homey) | gpl-3.0 | 2026-07-24 / 2026-08-07 | 0 | 2 MB | Homey app + robot tools: give Homey Eyes, Ears, and a Voice via a Reachy Mini robot (voice control,  | 0 of 5 |
| [hakuturu583/muse_gadget_reachy_mini](https://github.com/hakuturu583/muse_gadget_reachy_mini) |  | 2026-11-01 / 2026-11-01 | 0 | 238 KB | Run Reachy Mini as a Muse gadget (muse-gadget-sdk + reachy_mini), ansible-runner setup | 0 of 5 |
| [halton/coco](https://github.com/halton/coco) | apache-2.0 | 2026-05-08 / 2026-06-05 | 0 | 18 MB | Coco / 可可  -  基于 Reachy Mini 的开源学习伴侣机器人 | 0 of 5 |
| [humaidk2/mini](https://github.com/humaidk2/mini) |  | 2026-06-06 / 2026-06-06 | 0 | 14 KB | This is my reachy mini project to run locally, basically, I want it in 2 modes | 0 of 5 |
| [iliketomuditmudit/reachy_mini_conversation_app](https://github.com/iliketomuditmudit/reachy_mini_conversation_app) | apache-2.0 | 2026-02-22 / 2026-04-23 | 0 | 1 MB | Reachy Mini conversational AI app with gumball reflection personality, DALL-E image generation, and  | 0 of 5 |
| [januxprobe/ReachyMiniCompanion](https://github.com/januxprobe/ReachyMiniCompanion) |  | 2026-01-07 / 2026-01-09 | 0 | 138 KB | A fully integrated AI desk companion designed to support every facet of modern life, bridging the ga | 0 of 5 |
| [jasval/reachy-mini-swift-sdk](https://github.com/jasval/reachy-mini-swift-sdk) |  | 2026-07-16 / 2026-07-16 | 0 | 36 KB | Swift Native Reachy Mini SDK | 0 of 5 |
| [kamjin3086/reachymini-debug-skill](https://github.com/kamjin3086/reachymini-debug-skill) |  | 2026-06-02 / 2026-06-04 | 0 | 5 KB | Reusable agent skill for end-to-end troubleshooting of Reachy Mini Control, sub-apps, daemons, and c | 0 of 5 |
| [kayacancode/reachy-mini-mcp](https://github.com/kayacancode/reachy-mini-mcp) |  | 2026-01-30 / 2026-01-30 | 0 | 51 KB | MCP server for controlling Reachy Mini robot from Claude Code | 0 of 5 |
| [Kipung/BAY-min_personal_tutor](https://github.com/Kipung/BAY-min_personal_tutor) |  | 2026-02-17 / 2026-11-06 | 0 | 11 MB | BAY-min: a robot math tutor on Reachy Mini, with Gemini Live voice, camera checks of student work an | 0 of 5 |
| [kmaida/reachy-mini-personalities](https://github.com/kmaida/reachy-mini-personalities) |  | 2026-12-06 / 2026-12-10 | 0 | 6 MB | My custom personality conversation apps for Reachy Mini. | 0 of 5 |
| [kongfurabbitZ/reachy-mini-qwen-live](https://github.com/kongfurabbitZ/reachy-mini-qwen-live) | apache-2.0 | 2026-09-24 / 2026-09-24 | 0 | 30 KB | 让 Reachy Mini 接入千问 Live 实时语音模型的中文应用 | 0 of 5 |
| [LachPawel/so101-piano-teacher](https://github.com/LachPawel/so101-piano-teacher) |  | 2026-11-18 / 2026-11-19 | 0 | 9 MB | An SO-101 robot arm that plays a MIDI keyboard, hears its own notes, and gives singing lessons with  | 0 of 5 |
| [linkbilalali/privacy-preserving-anxiety-reachy-Robot-interface](https://github.com/linkbilalali/privacy-preserving-anxiety-reachy-Robot-interface) |  | 2026-08-28 / 2026-09-09 | 0 | 54 MB | The robot component is a Python-based visual simulation/interface. It is not an official physical Re | 0 of 5 |
| [liveaverage/launch-reachymini-sim](https://github.com/liveaverage/launch-reachymini-sim) |  | 2025-12-23 / 2026-01-05 | 0 | 186 KB | Reachy Mini Simulation on Brev | 0 of 5 |
| [lucy322/sap-warehouse-copilot](https://github.com/lucy322/sap-warehouse-copilot) |  | 2026-03-19 / 2026-10-12 | 0 | 608 KB | Enable voice-controlled SAP inventory management using Reachy Mini, powered by NVIDIA AI for real-ti | 0 of 5 |
| [marjanbeheshti/reachy-thinking-detectorr](https://github.com/marjanbeheshti/reachy-thinking-detectorr) |  | 2026-11-05 / 2026-11-05 | 0 | 228 KB | A Reachy Mini robot answers spoken questions with a local LLM, while a detector checks whether the m | 0 of 5 |
| [mathbecsan/beating-in-sync](https://github.com/mathbecsan/beating-in-sync) |  | 2026-11-10 / 2026-11-10 | 0 | 65 KB | Reachy Heartsong: your heartbeat wakes Reachy Mini, which talks with you in your language and moves  | 0 of 5 |
| [mathbecsan/vrdancegamereachoreo](https://github.com/mathbecsan/vrdancegamereachoreo) |  | 2026-11-11 / 2026-12-09 | 0 | 141 MB | VR dance game for Meta Quest 3 (Unity 6): dance with a coach and Reachy Mini robots in real places a | 0 of 5 |
| [matmag01/Focus_Buddy_ReachyMini](https://github.com/matmag01/Focus_Buddy_ReachyMini) | mit | 2026-07-06 / 2026-07-06 | 0 | 24 MB | Design Focus Buddy: a system in which Reachy Mini acts as a physical productivity companion sitting  | 0 of 5 |
| [minapirati05-cmd/Gesture-Guided-Gaze-using-Reachy](https://github.com/minapirati05-cmd/Gesture-Guided-Gaze-using-Reachy) |  | 2026-11-02 / 2026-11-05 | 0 | 23 KB | The user points at an object in front of a webcam; Reachy Mini (full MuJoCo simulation) turns its he | 0 of 5 |
| [NawelleStats/mastermind_playing](https://github.com/NawelleStats/mastermind_playing) |  | 2026-09-05 / 2026-09-29 | 0 | 303 KB | Projet pour jouer à mastermind avec Reachy Mini. Phase 1: jouer avec des règles déterministes. Phase | 0 of 5 |
| [nolte/ansible-reachy-mini-bootstrap](https://github.com/nolte/ansible-reachy-mini-bootstrap) | mit | 2026-05-05 / 2026-09-13 | 0 | 37 KB | Ansible bootstrap for the Reachy Mini WiFi (Raspberry Pi OS) | 0 of 5 |
| [nolte/claude-reachy-mini](https://github.com/nolte/claude-reachy-mini) | mit | 2026-04-29 / 2026-09-13 | 0 | 1 MB | Claude Code skills and agents for efficient development with the Reachy Mini robot  -  dance-to-music  | 0 of 5 |
| [nopharshalom/Brick-Beats-MIMI](https://github.com/nopharshalom/Brick-Beats-MIMI) |  | 2026-11-17 / 2026-12-04 | 0 | 10 MB | A Tangible Lego Music Game Led by a Reachy Mini Conductor for Middle School Groups | 0 of 5 |
| [nv-asotelo/reachy-mini-gemini](https://github.com/nv-asotelo/reachy-mini-gemini) |  | 2026-09-17 / 2026-09-17 | 0 | 259 KB | Personal project: Gemini Live interactive voice assistant for Reachy Mini. Not affiliated with NVIDI | 0 of 5 |
| [Nyvek4/scout-releases](https://github.com/Nyvek4/scout-releases) |  | 2026-11-03 / 2026-11-24 | 0 | 548 KB | Scout : app de pilotage du robot Reachy Mini pour thecamp (versions macOS et Windows) | 0 of 5 |
| [OpenJustSayAI/robotic-ReachyMini-Kids](https://github.com/OpenJustSayAI/robotic-ReachyMini-Kids) | mit | 2026-11-09 / 2026-11-09 | 0 | 71 KB | ReachyMini-Kids robotic project for 3-4 years old kid  | 0 of 5 |
| [Pearlyjam21/medcare-reachy-bridge](https://github.com/Pearlyjam21/medcare-reachy-bridge) |  | 2026-09-30 / 2026-12-04 | 0 | 977 KB | Robot-side SDK connecting a Reachy Mini to a medication-intake app (code only, prototype) | 0 of 5 |
| [polats/reachy](https://github.com/polats/reachy) |  | 2026-06-17 / 2026-06-19 | 0 | 5 MB | Text-to-motion + sound toolkit for the Reachy Mini robot: dataset viewer, interactive 3D, live robot | 0 of 5 |
| [qiuyanli1990/reachy-mini-agora-python-sdk](https://github.com/qiuyanli1990/reachy-mini-agora-python-sdk) | apache-2.0 | 2026-03-11 / 2026-03-11 | 0 | 72 KB | reachy-mini-agora-python-sdk | 0 of 5 |
| [qiuyanli1990/reachy-mini-agora-web-sdk](https://github.com/qiuyanli1990/reachy-mini-agora-web-sdk) | apache-2.0 | 2026-03-11 / 2026-06-03 | 0 | 69 KB | reachy-mini-agora-web-sdk | 0 of 5 |
| [RaglandDev/HGD-SO101](https://github.com/RaglandDev/HGD-SO101) | mit | 2026-05-21 / 2026-09-02 | 0 | 19 MB | Gaze and Gesture Directed SO-101 arm via Reachy Mini | 0 of 5 |
| [ravediamond/reachy-mini-sdk-mcp](https://github.com/ravediamond/reachy-mini-sdk-mcp) | mit | 2026-03-05 / 2026-03-05 | 0 | 2 KB | Equivalent of the Reachy Mini SDK daemon but as MCP | 0 of 5 |
| [ravirs/reachy_readalong](https://github.com/ravirs/reachy_readalong) |  | 2026-01-08 / 2026-01-22 | 0 | 19 KB | Reachy Mini reads text aloud with expressive head motion; Flask control panel | 0 of 5 |
| [ReachyMini/Reachy-mini-privacy](https://github.com/ReachyMini/Reachy-mini-privacy) |  | 2026-11-26 / 2026-11-26 | 0 | 4 KB | Privacy policy for Reachy mini and WHOOP wearable integration | 0 of 5 |
| [reijinarudo/reachy-aiden](https://github.com/reijinarudo/reachy-aiden) | mit | 2026-10-09 / 2026-10-09 | 0 | 79 KB | Turn a Reachy Mini Wireless into a voice companion with persona, long-term memory, and switchable Hu | 0 of 5 |
| [rootlake/pomfret_reachy](https://github.com/rootlake/pomfret_reachy) | mit | 2026-05-28 / 2026-05-28 | 0 | 1 MB | Code for Pomfret's Reachy Mini Bot | 0 of 5 |
| [S-Gemmin/teleop](https://github.com/S-Gemmin/teleop) |  | 2026-03-30 / 2026-06-10 | 0 | 235 KB | Reachy Mini Teleop | 0 of 5 |
| [sanjana098/reachy-mini](https://github.com/sanjana098/reachy-mini) |  | 2026-05-06 / 2026-05-06 | 0 | 2 KB | Experimenting on reachy-mini wireless | 0 of 5 |
| [shaoxt/reachy_mini_pi](https://github.com/shaoxt/reachy_mini_pi) |  | 2026-11-19 / 2026-11-19 | 0 | 23 KB | Customized Hardware Reachy Mini https://github.com/pollen-robotics/reachy_mini | 0 of 5 |
| [shyamvalsan/soulmount](https://github.com/shyamvalsan/soulmount) | apache-2.0 | 2026-07-28 / 2026-07-30 | 0 | 265 KB | A soul-first framework for a home robot: an identity/memory/budget-guarded brain (OpenAI-compatible) | 0 of 5 |
| [siacus/mimic_me](https://github.com/siacus/mimic_me) |  | 2026-01-03 / 2026-01-06 | 0 | 1 MB | Test app for training Reachy mini to autotrain | 0 of 5 |
| [sparksun/reachy-copilot](https://github.com/sparksun/reachy-copilot) |  | 2026-06-10 / 2026-06-10 | 0 | 99 KB | Conversational AI copilot for Reachy Mini robot  -  powered by Hermes Agent | 0 of 5 |
| [spencerbull/reachy-kids](https://github.com/spencerbull/reachy-kids) |  | 2026-09-27 / 2026-09-28 | 0 | 291 KB | Kid-friendly voice conversations for Reachy Mini, powered by OpenAI Realtime or xAI Grok Voice | 0 of 5 |
| [stefanleyb/reachy_mini_daemon_layers](https://github.com/stefanleyb/reachy_mini_daemon_layers) | apache-2.0 | 2026-09-15 / 2026-12-09 | 0 | 301 KB | Catalog and source of independently controlled Reachy Mini daemon layers: body-motor I-gain, body-ya | 0 of 5 |
| [stefanleyb/reachy_mini_layer_manager](https://github.com/stefanleyb/reachy_mini_layer_manager) | apache-2.0 | 2026-09-15 / 2026-12-08 | 0 | 62 KB | Atomic composition, fail-closed verification and rollback for independently developed Reachy Mini da | 0 of 5 |
| [sw13tch-dio/reachy-mini](https://github.com/sw13tch-dio/reachy-mini) |  | 2026-09-03 / 2026-09-10 | 0 | 49 KB | A repo to contain the codebase for both the Reachy Mini as well as the dashboard that will allow fut | 0 of 5 |
| [TheKentuckian/reachy_mini](https://github.com/TheKentuckian/reachy_mini) | apache-2.0 | 2026-05-10 / 2026-09-01 | 0 | 18 MB | Reachy Mini's SDK | 0 of 5 |
| [Thothyy/reachy-mini-point-look-name](https://github.com/Thothyy/reachy-mini-point-look-name) |  | 2026-11-04 / 2026-11-04 | 0 | 12 MB | Point, Look and Name: a Reachy Mini joint-attention demo. Point at an object in a webcam; MediaPipe  | 0 of 5 |
| [timotizianomeier/MSc-Project-Codebase](https://github.com/timotizianomeier/MSc-Project-Codebase) |  | 2026-05-21 / 2026-11-30 | 0 | 7 MB | Code for a within-subjects study comparing a Reachy Mini study-assistant robot against a no-robot co | 0 of 5 |
| [tjmills/reachy-mini-apps](https://github.com/tjmills/reachy-mini-apps) |  | 2025-12-21 / 2026-06-19 | 0 | 5 MB | Repo for sandboxing reachy mini apps | 0 of 5 |
| [tjmills/yolo_tracker](https://github.com/tjmills/yolo_tracker) |  | 2025-12-26 / 2025-12-26 | 0 | 267 KB | Reachy mini app playing with on and off device object tracking | 0 of 5 |
| [tonifuc3m/reachy-duck](https://github.com/tonifuc3m/reachy-duck) | apache-2.0 | 2026-08-31 / 2026-09-02 | 0 | 452 KB | Reachy mini wireless app for duck programming | 0 of 5 |
| [TwinPeaksTownie/reachy_personaplex](https://github.com/TwinPeaksTownie/reachy_personaplex) |  | 2026-02-12 / 2026-02-12 | 0 | 761 KB | test build | 0 of 5 |
| [tychop/reachy-mini-http-mcp](https://github.com/tychop/reachy-mini-http-mcp) |  | 2026-02-15 / 2026-03-14 | 0 | 53 KB | MCP server for controlling Reachy Mini robot via HTTP API | 0 of 5 |
| [Utsav92/reachy-mini-3d-assembly](https://github.com/Utsav92/reachy-mini-3d-assembly) |  | 2026-09-26 / 2026-09-26 | 0 | 2 MB | Interactive 3D exploded view and assembly animation of Reachy Mini | 0 of 5 |
| [vAirpower/reachy-mini-skills](https://github.com/vAirpower/reachy-mini-skills) | mit | 2026-12-05 / 2026-12-05 | 0 | 58 KB | AI assistant skill for building, connecting and troubleshooting the Reachy Mini robot (Wireless and  | 0 of 5 |
| [valentinacirio/Reachy-mini](https://github.com/valentinacirio/Reachy-mini) |  | 2026-07-22 / 2026-09-15 | 0 | 19 MB | Interazione con robot Reachy mini | 0 of 5 |
| [vejhawar0/reachy-mini](https://github.com/vejhawar0/reachy-mini) |  | 2026-03-22 / 2026-03-23 | 0 | 4 KB | Reachy Mini Hackathon Code | 0 of 5 |
| [venkytv/reachy-mini-mcp](https://github.com/venkytv/reachy-mini-mcp) | mit | 2026-05-17 / 2026-05-17 | 0 | 40 KB | Reachy Mini MCP | 0 of 5 |
| [vikytech/Reachy-Q20](https://github.com/vikytech/Reachy-Q20) |  | 2026-09-12 / 2026-09-12 | 0 | 100 KB | Reachy mini - 20 Questions Game | 0 of 5 |
| [zyy45666/smart-reachty-mini](https://github.com/zyy45666/smart-reachty-mini) |  | 2026-03-16 / 2026-03-21 | 0 | 12 KB | Smart reachy mini robot with reachy-mini python sdk | 0 of 5 |

105 further repositories matched by name only, had no description, no stars and fewer than two keywords (games, teleop toys, empty forks). They are not listed. Reproduce with the section 9 queries.

## 9. Queries run

GitHub repository search (`gh search repos`, limit 100). New means rows not seen in earlier queries; many rows are noise because the search ORs words, so see the priority counts above for signal.

| Query | Hits | New |
|---|---|---|
| `topic:reachy-mini` | 92 | 92 |
| `topic:reachy_mini` | 0 | 0 |
| `topic:reachy` | 17 | 10 |
| `topic:pollen-robotics` | 47 | 23 |
| `reachy_mini in:readme` | 100 | 85 |
| `reachy mini in:name,description` | 100 | 32 |
| `reachy-mini in:name,description` | 100 | 21 |
| `reachy mini local offline ollama` | 0 | 0 |
| `reachy mini whisper` | 0 | 0 |
| `reachy mini llama.cpp` | 0 | 0 |
| `reachy mini kokoro` | 0 | 0 |
| `reachy mini piper tts` | 0 | 0 |
| `reachy mini wake word` | 0 | 0 |
| `reachy mini openwakeword` | 0 | 0 |
| `reachy mini home assistant` | 0 | 0 |
| `reachy mini ros2` | 2 | 2 |
| `reachy mini mlx` | 0 | 0 |
| `reachy mini jetson` | 3 | 2 |
| `reachy mini gemma` | 1 | 1 |
| `reachy mini qwen` | 2 | 2 |
| `reachy mini realtime voice` | 0 | 0 |
| `reachy mini conversation app fork` | 1 | 1 |
| `reachy_mini_conversation_app` | 33 | 26 |
| `reachy mini battery` | 0 | 0 |
| `reachy mini daemon` | 6 | 5 |
| `reachy mini face recognition` | 0 | 0 |
| `reachy mini emotion` | 2 | 1 |
| `reachy mini personality` | 0 | 0 |
| `reachy mini vosk` | 0 | 0 |
| `reachy mini silero` | 0 | 0 |
| `reachy mini lmstudio` | 0 | 0 |
| `reachy mini vllm` | 0 | 0 |
| `reachy mini speech-to-speech` | 0 | 0 |
| `reachy mini mcp` | 10 | 5 |
| `reachy mini sdk` | 9 | 7 |
| `reachy mini simulator mujoco` | 0 | 0 |
| `reachy mini companion robot` | 1 | 1 |
| `reachy mini child` | 0 | 0 |
| `reachy mini elderly` | 0 | 0 |
| `reachy mini raspberry pi` | 0 | 0 |
| `"reachy mini" ollama in:readme` | 100 | 76 |
| `reachy_mini ollama in:readme` | 100 | 2 |
| `"reachy mini" whisper in:readme` | 100 | 48 |
| `reachy_mini whisper in:readme` | 100 | 6 |
| `"reachy mini" llama.cpp in:readme` | 100 | 65 |
| `reachy_mini llama.cpp in:readme` | 100 | 0 |
| `"reachy mini" kokoro in:readme` | 100 | 25 |
| `reachy_mini kokoro in:readme` | 100 | 0 |
| `"reachy mini" piper in:readme` | 100 | 31 |
| `reachy_mini piper in:readme` | 100 | 1 |
| `"reachy mini" wake word in:readme` | 100 | 37 |
| `reachy_mini wake word in:readme` | 100 | 2 |
| `"reachy mini" openwakeword in:readme` | 41 | 8 |
| `reachy_mini openwakeword in:readme` | 41 | 0 |
| `"reachy mini" home assistant in:readme` | 100 | 27 |
| `reachy_mini home assistant in:readme` | 100 | 2 |
| `"reachy mini" ros2 in:readme` | 44 | 30 |
| `reachy_mini ros2 in:readme` | 44 | 0 |
| `"reachy mini" mlx in:readme` | 90 | 21 |
| `reachy_mini mlx in:readme` | 90 | 0 |
| `"reachy mini" jetson in:readme` | 78 | 27 |
| `reachy_mini jetson in:readme` | 78 | 0 |
| `"reachy mini" gemma in:readme` | 86 | 12 |
| `reachy_mini gemma in:readme` | 86 | 0 |
| `"reachy mini" qwen in:readme` | 100 | 17 |
| `reachy_mini qwen in:readme` | 100 | 0 |
| `"reachy mini" vosk in:readme` | 28 | 4 |
| `reachy_mini vosk in:readme` | 28 | 0 |
| `"reachy mini" silero in:readme` | 99 | 9 |
| `reachy_mini silero in:readme` | 99 | 0 |
| `"reachy mini" lmstudio in:readme` | 21 | 0 |
| `reachy_mini lmstudio in:readme` | 21 | 0 |
| `"reachy mini" vllm in:readme` | 93 | 5 |
| `reachy_mini vllm in:readme` | 93 | 0 |
| `"reachy mini" speech-to-speech in:readme` | 100 | 13 |
| `reachy_mini speech-to-speech in:readme` | 100 | 0 |
| `"reachy mini" battery in:readme` | 81 | 24 |
| `reachy_mini battery in:readme` | 81 | 0 |
| `"reachy mini" face recognition in:readme` | 100 | 13 |
| `reachy_mini face recognition in:readme` | 100 | 0 |
| `"reachy mini" emotion in:readme` | 100 | 3 |
| `reachy_mini emotion in:readme` | 100 | 3 |
| `"reachy mini" offline in:readme` | 100 | 16 |
| `reachy_mini offline in:readme` | 100 | 2 |
| `"reachy mini" local in:readme` | 100 | 4 |
| `reachy_mini local in:readme` | 100 | 0 |
| `"reachy mini" raspberry pi in:readme` | 100 | 18 |
| `reachy_mini raspberry pi in:readme` | 100 | 1 |
| `"reachy mini" elderly in:readme` | 11 | 6 |
| `reachy_mini elderly in:readme` | 11 | 0 |
| `"reachy mini" child in:readme` | 76 | 16 |
| `reachy_mini child in:readme` | 76 | 0 |
| `"reachy mini" parakeet in:readme` | 83 | 1 |
| `reachy_mini parakeet in:readme` | 83 | 0 |
| `"reachy mini" faster-whisper in:readme` | 100 | 4 |
| `reachy_mini faster-whisper in:readme` | 100 | 1 |
| `"reachy mini" sherpa in:readme` | 40 | 1 |
| `reachy_mini sherpa in:readme` | 40 | 0 |
| `"reachy mini" moonshine in:readme` | 5 | 0 |
| `reachy_mini moonshine in:readme` | 5 | 0 |
| `"reachy mini" yolo in:readme` | 82 | 17 |
| `reachy_mini yolo in:readme` | 82 | 0 |
| `"reachy mini" mediapipe in:readme` | 100 | 17 |
| `reachy_mini mediapipe in:readme` | 100 | 0 |
| `"reachy mini" esphome in:readme` | 13 | 3 |
| `reachy_mini esphome in:readme` | 13 | 0 |
| `reachy-mini hailo OR npu OR rk3588 in:name,description,readme` | 100 | 0 |
| `"reachy mini" on-robot cm4 inference in:readme` | 6 | 1 |
| `"reachy mini" sherpa-onnx in:readme` | 38 | 0 |
| `"reachy mini" esp32 voice in:readme` | 45 | 5 |
| `reachy_mini_python_app in:readme` | 100 | 4 |
| `"reachy mini" orange pi OR "radxa" in:readme` | 28 | 12 |
| `"reachy mini" sound event yamnet in:readme` | 2 | 0 |
| `"reachy mini" doa direction of arrival in:readme` | 23 | 3 |
| `"reachy mini" gemma-4 e2b in:readme` | 9 | 0 |
| `"reachy mini" chatterbox OR f5-tts OR piper-tts in:readme` | 100 | 0 |
| `"reachy mini" openclaw in:name,description` | 7 | 0 |
| `"reachy mini" hermes agent in:name,description` | 6 | 1 |
| `reachy mini fork conversation app local in:description` | 1 | 0 |
| `"reachy mini" self-hosted in:description` | 4 | 1 |
| `"reachy mini" offline in:name,description` | 8 | 0 |
| `"reachy mini" privacy in:name,description` | 5 | 2 |
| `"reachy mini" voice assistant in:name,description` | 17 | 1 |
| `"reachy mini" kids OR children in:name,description` | 100 | 5 |
| `"reachy mini" tts in:name,description` | 17 | 2 |
| `"reachy mini" wake in:name,description` | 6 | 0 |
| `"reachy mini" qwen3-asr in:readme` | 11 | 0 |
| `"reachy mini" llama-server in:name,description,readme` | 48 | 0 |
| `"reachy mini" whisper.cpp in:readme` | 19 | 0 |
| `"reachy mini" openai realtime compatible server in:readme` | 90 | 0 |
| `"reachy mini" doa in:name,description` | 0 | 0 |
| `"reachy mini" orchestrator in:name,description` | 5 | 1 |
| `"reachy mini" local llm in:name,description` | 8 | 1 |
| `"reachy mini" ollama in:name,description` | 5 | 0 |
| `"reachy mini" whisper in:name,description` | 9 | 0 |
| `"reachy mini" kokoro in:name,description` | 6 | 0 |
| `"reachy mini" wakeword in:name,description` | 0 | 0 |
| `"reachy mini" home assistant in:name,description` | 8 | 0 |

Other searches:

- GitHub forks of pollen-robotics/reachy_mini (367) and reachy_mini_conversation_app (273), compare API for commits ahead on 80 and 94 forks with later pushes.
- GitHub issues of both Pollen repos by keyword: local, offline, ollama, whisper, llama, wake, battery, volume, language, kokoro.
- GitHub security advisories of pollen-robotics/reachy_mini.
- GitHub org listing of pollen-robotics (238 repos) filtered for Mini, URDF, firmware and CAD.
- Hugging Face API: Spaces, models and datasets for reachy_mini, reachy-mini, reachy mini; Spaces and models for reachy plus local, ollama, whisper, wake, offline, kokoro, piper, llama, conversation, voice, home, vision, emotion, face, jetson, ros; org pollen-robotics Spaces and models; author HuggingFaceM4 Spaces; collections for reachy.
- GitHub code search through the API: `from reachy_mini import` with whisper, ollama, kokoro, openwakeword, vosk, piper, yamnet; `reachy_mini` with llama.cpp and parakeet; `ReachyMini(` with sherpa.
- Web searches: r/LocalLLaMA, Hugging Face Spaces offline, Hacker News, Home Assistant community and ESPHome, NVIDIA Jetson forums, ROS Discourse, Medium and dev.to, YouTube demos, Pollen forum, Discord and firmware reverse engineering, r/homeassistant, companion robot voice satellites, wake word and faster-whisper, Home Assistant and ROS 2.
- Not reachable or empty: Pollen Discord (login), Reddit pages (not fetched by this tool), Pollen forum (only Reachy 2 threads), ROS Discourse (Reachy 2 only), Hacker News (one mirror thread, one comment). The Hugging Face Space page for Hugging Voice returned only its title.
