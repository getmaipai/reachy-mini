---
title: "Place Reachy perception and inference"
type: explanation
audience: developer
---
Keep immediate perception on Reachy, inference services in the Stack, and social decisions in Home. The split preserves bounded local reactions while leaving identity and conversation judgment outside the robot.

## Evidence and rule changes

**Repo facts, not new measurements:** [stock conversation](../../dev/stock-robot/conversation.md) documents local Silero ducking to 25 percent, YuNet face detection, MiniLM gesture classification and settings. Conversation inference is remote. The [experience map](experience-map.md), K02 and VI03, describes 320-pixel tracking, largest-face acquisition and a 244 KB detector artifact, not runtime memory.

The robot runs voice detection, onset ducking, wake word and the tier 0 stop spotter locally. Home confirms stops, classifies backchannel and judges semantic turns. When Home is unreachable, local duck and stop still work. Addressee detection falls back to wake word and the follow-up window. This rule supersedes the older model-placement text in [daily-plan decision 5](daily-plan.md#decisions-taken). [Spoken commands](spoken-commands-design.md#5-barge-in-stopping-mid-sentence) permits a measured local spotter; [quiet mode](quiet-mode-design.md#7-how-it-is-heard) distinguishes silence from microphone privacy.

The pinned package already provides `presence/arbitration.py`, `presence/attention.py` and `expression/gaze.py`. Extend those modules rather than defining a second arbiter. Proposed new inputs are expiring Home intents, explicit target, sound reflex and speaker dwell; retain existing priority and gaze constants unless robot evidence supports a change. When host or Home is unreachable, return gaze to the daemon tracker (experience map K02). The local voice and stop process is the Reachy daemon audio process; its memory and CPU budget is unmeasured and is the first robot qualification slice. `host/maipai_body/presence/doa.py` is absent. The installed `host/.venv/lib/python3.13/site-packages/maipai_bot_host/presence/doa.py` contains `DoaResolver`: 20-degree face agreement, a 20-degree probe over 0.6 seconds, and an explicitly unverified SDK angle conversion. Its front/back geometry is an implementation assumption, not a proven property of this robot. Calibrate head/body/world transforms before enabling probes.

**Proposed revision:** replace “no model on robot” with an allowlist of Stack-owned edge inference artifacts for immediate reactions and offline operation. Do not set an incremental memory cap until the daemon audio process, local stop spotter and voice detection are measured together. Record RSS/PSS, CPU, thermal and battery results in the first qualification run. No local conversational model or biometric gallery. This proposes changes to the conflicting designs; it does not silently enact them.

## Approaches and placement

| Approach | Gain | Cost |
|---|---|---|
| All perception nearby | Small body process; centralized inference | Network jitter affects ducking and gaze; weak offline parity |
| Bounded edge perception, recommended | Stock-like reflexes survive outages; Home keeps judgment | Requires CM4 budgeting and explicit edge packaging |
| Broad on-robot perception | Richer offline sound and object awareness | More heat, power, imports and duplicated machinery; defer |

| Place | Responsibility |
|---|---|
| Robot | Capture, chip echo cancellation, local VAD/duck, face boxes and track continuity, motor guards, gesture playback, local settings enforcement; later stop/wake keywords and fixed offline commands |
| Nearby computer | Stack services for sound classification, person/pet/hand detection, speech, face pose and gesture embeddings; commons host/dashboard. It may share hardware with Home |
| Home | Speaker/source association, addressee decisions, pronouns, call context, habituation policy, speech permission and memory; sends expiring attention intents |
| Stack | Owns models, engines, serving, pins and edge runtime packaging regardless of physical location |

Generic arbiter machinery, contracts and offline command fixtures belong in commons; Reachy retains calibration and motor execution. Add capability names in commons first; hide features lacking their brain half. Disabled optional features unload workers and import nothing.

Candidates: reuse daemon YuNet before adding another detector. [YuNet/OpenCV](https://github.com/opencv/opencv_zoo/blob/main/models/face_detection_yunet/README.md), Silero with ONNX Runtime, sherpa-onnx keyword spotting, MiniLM gesture embeddings, MediaPipe hand landmarks and a MobileNet-SSD person/pet detector warrant trials. Exact artifact licenses and runtime footprints are **unverified** unless stated above. [Silero's upstream](https://github.com/snakers4/silero-vad) is the VAD reference. Compare [openWakeWord](https://github.com/dscripka/openWakeWord) against sherpa, checking code and weight licenses separately. [YAMNet](https://www.tensorflow.org/hub/tutorials/yamnet) offers 521 sound classes; selected weights' license, footprint and CM4 suitability remain **unverified**. No candidate is a shipping choice yet.

