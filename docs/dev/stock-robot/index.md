---
title: "How the Reachy Mini Wireless works"
type: reference
audience: developer
---
# How the Reachy Mini Wireless works

This guide describes the stock Reachy Mini Wireless in enough detail to build the same robot from scratch. It is the reference for the MaiPai body and brain work: what the robot does today, how, and what each piece costs.

**What was read.** The code on a real robot (ReachyMiniOS 0.2.7): the daemon and SDK `reachy_mini` 1.16.0, the conversation app `reachy_mini_conversation_app` 1.3.1, the dance library 0.2.1 and the prompt data package `reachy_talk_data`. Every claim in these pages comes from that code or from a measurement on the robot, and carries a `file:line` reference to the installed package when it is a code fact. Anything we could not determine is listed at the end of each page. Pollen Robotics wrote this software; we describe it and do not copy it.

**Measured, not guessed.** Resource numbers (CPU, memory, boot time) were measured on one robot on 2026-12-09. Treat them as one sample.

## The pages

| Page | What it covers |
|---|---|
| [Hardware](hardware.md) | The parts, the motors, the sound card, the camera, the eyes board, the Pi, what is wired to what |
| [System software](system-software.md) | Processes, the daemon, the app system, media sharing, networking, every outbound connection |
| [Conversation](conversation.md) | The cloud speech pipeline, why replies are fast, turn-taking, barge-in, language, memory, session lifecycle |
| [The default personality, in full](default-personality.md) | Pollen's complete default prompt, tool list, how the final instructions and the greeting are built |
| [Personality and tools](personality-and-tools.md) | The default personality, the 16 profiles, every tool the model can call, how to add one, NFC tags |
| [Tool schemas](tool-schemas.md) | The exact name, description and schema of all 21 tools the app sends, token cost of each, and the Local Mini keep or drop list |
| [Movement and vision](movement-and-vision.md) | The control loops, speech sway, face tracking, emotions, dances, gestures, poses, idle behavior |
| [Resources](resources.md) | Measured CPU, memory, temperature and boot time, and where the budget goes |
| [Where it is published](sources.md) | Links to the public code and data (daemon, app, personalities, dances, emotions, OS image) and what this guide leaves out |
| [Robot snapshot](robot-snapshot.md) | What is on the robot and in no repo: image, boot settings, services, device map, audio setup |
| [Rebuild guide](rebuild-guide.md) | Build order from bare hardware to a talking robot, and where MaiPai's local brain plugs in |

## The robot in one page

The robot is a thin client with a fast body.

1. **A small computer in the body.** A Raspberry Pi Compute Module 4 (4 cores, 3.8 GB of RAM) runs Debian. It talks to nine motors, a camera, a four-microphone sound card and a speaker.
2. **One always-on program, the daemon.** It owns the hardware: the motors (50 times a second), the camera and the sound card. Apps do not touch hardware. They ask the daemon.
3. **One app at a time.** The conversation app is the stock app. It runs as its own process, talks to the daemon over a local socket, and sends sound to a speech service in the cloud.
4. **No speech models on the robot.** The robot does no speech-to-text, no language model and no text-to-speech. It streams the microphone to a Hugging Face hosted service and plays back the audio it receives. The only models on the robot are a small voice detector, a face detector and a gesture classifier.
5. **Looking and moving are local.** Face tracking, speech sway, emotions and dances all run on the robot. They are what make it feel alive.

## Quick answers

**How can it talk so fast?** One websocket stays open. Microphone audio goes up as it is recorded. Reply audio comes down in small pieces and plays the moment each piece arrives. There is no recording step, no separate transcribing, and no waiting for the full sentence. See [Conversation](conversation.md#why-replies-feel-fast).

**How does it know everything happening in the room?** It does not watch continuously. It hears the microphone all the time, but it sees only when the model decides to call the `camera` tool. It knows facts about you from a small memory file pasted into its prompt. See [Camera and vision](conversation.md#camera-and-vision).

**How does it switch languages?** The speech service is told a language (or `auto`) and the prompt says "speak only X". Changing it restarts the session. Ten languages are offered. See [Language](conversation.md#language).

**How does it know where you are and turn its head to you?** A face detector in the daemon looks at the camera (at most 10 frames a second), picks the largest face, and aims the head at the nose. It does not use the microphone array to find you. See [Face tracking](movement-and-vision.md#face-tracking).

**How does it wait patiently to talk?** The speech service decides when you are done. The robot sends no timing settings. See [Turn-taking](conversation.md#turn-taking).

**What happens when you interrupt it?** It drops the audio it was about to say, flushes its speaker queue and lets the service cancel the reply. See [Barge-in](conversation.md#barge-in).

**What is its personality?** A text prompt. The default is a calm, lightly funny robot that answers in one or two sentences. Fifteen alternate personalities ship with it. See [Personality and tools](personality-and-tools.md).

**What is the fastest path to 100% local AI?** The app has a `local` mode that connects to `ws://<host>:8765/v1/realtime`. A local server that speaks the OpenAI Realtime protocol could replace the cloud service with no change on the robot. This is read from the code and has not been tested. See [Rebuild guide](rebuild-guide.md#where-the-local-brain-plugs-in).

## One conversation turn, start to finish

1. The robot is idle. The head breathes (5 mm up and down, six times a minute).
2. You speak. The microphone array cleans the sound (echo, noise) in hardware. The app sends 16 kHz audio to the cloud service as it arrives.
3. The service sees speech start. The antennas freeze and the head settles back to rest so the motors stay quiet near the microphones.
4. You stop. The service decides the turn is over, transcribes it, and starts a reply.
5. The first piece of reply audio arrives and plays at once. The app logs the gap from the final transcript to that first audio (`Turn latency: first audio delta`). On our robot, 13 logged turns ranged from 8 ms to 945 ms, with a median of 57 ms. The clock starts at the final transcript, so the service is evidently already writing the reply before the transcript is final.
6. While audio plays, the daemon sways the head in time with the voice. Face tracking pauses so the head does not fight the sway.
7. If you speak over it, the player queue is flushed and the reply is canceled.
8. After 3 quiet minutes the robot may do a small idle action (a dance, an emotion, a look). After 24 hours of silence the app puts the robot to sleep.

The interim kit in `agent/` adds boot-to-chat, sleep after 10 quiet minutes and a wake word on top of this. See its [README](https://github.com/getmaipai/reachy-mini/blob/main/agent/README.md).
