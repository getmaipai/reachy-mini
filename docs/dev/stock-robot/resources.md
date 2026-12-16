---
title: "Resources"
type: reference
audience: developer
---
# Resources

Measured on one Reachy Mini Wireless on 2026-12-09 with `top`, `ps`, `free` and `systemd-analyze`. One sample, so use it for the order of magnitude. The robot ran the stock daemon, the stock conversation app and the interim companion kit.

## The budget

| Resource | Total |
|---|---|
| CPU | 4 cores (400% in `top` terms), Cortex-A72 at 1.5 GHz |
| Memory | 3.8 GB, 2 GB swap (unused) |
| Disk | 14 GB root partition, 7.5 GB used |

## Asleep (daemon plus kit)

| Process | CPU (of one core) | Memory |
|---|---|---|
| Daemon (`reachy_mini.daemon.app.main`, 23 threads) | 17 to 27% | 216 MB |
| Wake word listener (interim kit, `onnxruntime`, `arecord`) | about 22% | 64 MB |
| GPIO shutdown service | about 3% | 25 MB |
| Interim kit service | under 2% | 26 MB |
| Bluetooth service | under 1% | 34 MB |

Whole machine: about 81% idle, 490 MB used, temperature 53 degrees C, no throttling (`vcgencmd get_throttled` was 0x0).

## Awake with the chat app

Sampled 25 seconds after the app started, so start-up work is included.

| Process | CPU (of one core) | Memory |
|---|---|---|
| Conversation app (28 threads) | about 108% | 297 MB |
| Daemon (26 threads) | about 27% | 216 MB |
| Wake word listener (should be stopped, see below) | about 22% | 64 MB |

Whole machine: about 58% idle, 672 MB used, 54.5 degrees C, no throttling. The load average rose from about 1.0 to 1.6.

The chat app uses more than a full core while idle-awake. Where it goes is not measured. The likely contributors, from the code, are the 60 Hz movement loop, base64 audio encoding at 50 frames a second, the local voice detector, the settings web server and the audio paced-playback loop.

**A note on the wake listener row.** During this measurement a listener from an earlier install was left running as an orphan. The kit now stops stale listeners at start and when the service ends. When the kit works as designed, the listener runs only while the robot is asleep.

## What the face tracker costs

Face tracking is not in the idle numbers above, because the tracker runs only while head tracking is on. It is built to stay small: one CPU thread, `nice 19`, 320-pixel frames, at most 10 frames a second.

## Memory behavior

The daemon sets `MALLOC_ARENA_MAX=2` to keep memory growth down. After a day of use the daemon held 216 MB, which suggests no large leak, but this was not tracked over time.

## Boot time

`systemd-analyze`: 3.95 s in the kernel, 14.8 s in user space, 18.7 s in total. The robot's daemon starts after the network is up. Add the time to join Wi-Fi. The daemon then waits for a wake-up before it starts the chat app.

## What this means for a local brain

- The robot has about 2.4 GB of free memory and, with the chat app awake, about 2.5 cores free. That is too little for a speech recognizer, a language model and a voice synthesizer together. The local brain belongs on the MaiPai hub (the home server), with the robot as the body.
- The things that must stay on the robot are small: the microphone card's echo cancellation (hardware), the voice detector (about 2 ms per 32 ms of audio), the face detector (one thread), and the wake word (about 22% of one core with the interim kit).
- A second heavy process on the robot while it speaks would compete with the 60 Hz movement loop and the audio loop. Both are timing-sensitive.
