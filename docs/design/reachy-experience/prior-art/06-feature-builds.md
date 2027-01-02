---
title: Prior art 06, feature builds
type: reference
audience: developer
---

Community builds that add features the stock Reachy Mini lacks: cry and object detection, timers, wake word, face tracking and recognition, memory. Pollen's Rust face tracker gives the only measured Compute Module 4 numbers. The best wake word recipe is non-commercial. Most other builds ran their models on a Mac, Jetson or GPU box, not the robot.

## Projects reviewed

| Project | Link | Verdict | One line |
|---|---|---|---|
| baby-reachy-mini-companion | [ravediamond/baby-reachy-mini-companion](https://github.com/ravediamond/baby-reachy-mini-companion) | ADAPT | YAMNet cry alert and YOLO danger alert wired in code, not through the model |
| reachy-echo | [gweakliem/reachy-echo](https://github.com/gweakliem/reachy-echo) | WATCH | Timer state machine and wake flow; no license; direction-of-arrival never wired |
| reachy-mini-agent | [thc1006/reachy-mini-agent](https://github.com/thc1006/reachy-mini-agent) | ADAPT | Brain on the CM4 with real memory and crash lessons; audio-silence cause is the daemon |
| reachy-claw | [suharvest/reachy-claw](https://github.com/suharvest/reachy-claw) | ADAPT | Text-match wake word, USB audio self-heal, face database; runs on Jetson |
| reachy_mini_gst | [pollen-robotics/reachy_mini_gst](https://github.com/pollen-robotics/reachy_mini_gst) | ADOPT (numbers) | Measured YuNet face tracking on the CM4 at half a core |
| Hey Reachy wake word | [hey-reachy-wakeword](https://huggingface.co/YannisTevissen/hey-reachy-wakeword) | ADAPT recipe, REJECT model | Honest scenario table; CC BY-NC-SA 4.0 |
| andyjmorgan/reachy-wake-word | [andyjmorgan/reachy-wake-word](https://github.com/andyjmorgan/reachy-wake-word) | ADAPT | 128 training experiments; FP rate on a clean validation set |
| qdrant-labs/reachy-edge-memory | [qdrant-labs/reachy-edge-memory](https://github.com/qdrant-labs/reachy-edge-memory) | ADAPT | Embedded memory on the CM4; models on a laptop; people stored as embeddings |
| reachy_vision (Odin) | [Gaurav-Gosain/reachy_vision](https://github.com/Gaurav-Gosain/reachy_vision) | WATCH | Static binary face tracker, 30 fps claimed on the CM4, no license |
| Pollen dances library, toolbox | [reachy_mini_dances_library](https://github.com/pollen-robotics/reachy_mini_dances_library), [reachy_mini_toolbox](https://github.com/pollen-robotics/reachy_mini_toolbox) | WATCH | Motion content and recorders; covered by P10 |
| SDK issues 1384 to 1390 (Reachy EVA) | [reachy_mini issue 1384](https://github.com/pollen-robotics/reachy_mini/issues/1384) | ADAPT | Design for a wake-gated 30 s session with restricted gestures |

Evidence labels: read-in-code, read-in-docs, claimed, measured (with who), unknown. Clones are under the scratchpad `clones/` folder; nothing was run.

## baby-reachy-mini-companion

**What it is.** A Hugging Face Space app by one author, Apache-2.0, 10 stars, issues disabled, three merged pull requests, last commit 2026-02-15. It forks the stock conversation app and adds cry detection, danger detection, a Signal alert and story time. Models run on a Mac or a Jetson Orin NX over HTTP; none run on the robot (read-in-docs, README lines 28 to 38).

**How it works.**
- Audio: `local/handler.py:250-278` appends each audio block to a buffer, takes 16000 samples (1 s) every second, runs YAMNet in a worker thread, and fires when any of the top five labels is "Baby cry, infant cry", "Crying, sobbing" or "Whimper" with score above 0.4. The check is throttled to once per 10 s. One window, no multi-window vote (read-in-code).
- The classifier block sits before the echo-suppression block, so the cry detector keeps running while the robot speaks (read-in-code, the echo check follows the classifier block in handler.py).
- Vision: `vision/danger_detector.py` runs YOLO (default `yolo26s.pt`, confidence 0.2) on camera frames every 2 s. An object (scissors, knife, fork) must appear in 3 of the last 5 frames. One alert per 30 s (handler.py:772-815). The author says the confirmation window removes single-frame "dog" and "umbrella" hallucinations in dim light (docstring, claimed, no rate given).
- Alert path: cry and danger send a Signal photo message directly from handler code, then inject a system event so the model speaks. The README explains why: a 3B to 4B model skips the third of three chained tool calls, so the parent alert is never left to the model (README "SLM tool-calling limits", read-in-docs).
- Echo: voice detection is skipped while a reply is generated or played, plus 1.5 s after playback ends (handler.py:569-576). The README says 3 s; the code says 1.5 s plus the estimated playback end. The code wins.

**Numbers.** The latency table (Mac M1 Ollama about 7 s total, Jetson Orin NX vLLM 3.6 s, llama.cpp 3.5 s, first audio about 2.8 s) is the author's own, one "Hello" turn per configuration (README 320 to 342, claimed). Speech to text about 1.4 s for 2.8 s of audio. No cost for YAMNet, YOLO or Silero on any small CPU is given anywhere (unknown). Silero needs PyTorch, about 2 GB installed (README line 168).

**Problems.**
- No false positive or recall figure for cry or danger. Thresholds 0.4 and 0.2 are unvalidated (unknown).
- YAMNet is downloaded from a third-party Hugging Face repo at first start (`audio/classifier.py:13-14`) and YOLO weights come from the Ultralytics hub. Both break "nothing leaves the home" at install time, and the ONNX conversion's license is unstated.
- Alerts use Signal, a cloud relay. Not allowed for us.
- Tests cover only the head wobbler and the vision processor (`tests/audio`, `tests/vision`); no test touches the classifier, detector or alert code (read-in-code).
- Qwen3 thinking mode added 40 s or more to first token on Ollama; the author switched models (README line 345, claimed).

**Take.** The pattern of safety alerts that bypass the model, the 3-of-5 frame confirmation, and the cool-down throttles. **Avoid.** Signal, runtime downloads, single-window cry decisions, and the 2 s polling YOLO on the CM4 without a measured cost.

## reachy-echo

**What it is.** A voice assistant for the Reachy Mini Lite on a Raspberry Pi 3B or newer, two commits on 2026-06-04 and 2026-06-06, no license file (read-in-code: not in `git ls-files`), no issues. The index says "Vosk wake word"; the code does not: Vosk is the speech-to-text option and the wake word is openWakeWord with a model from andyjmorgan (`audio/wake_word.py:1-30`).

**How it works.** A state machine `IDLE, LISTENING, PROCESSING, EXECUTING, ALARMING` in `main.py`. Wake word at threshold 0.5 on 80 ms frames; on a hit, look up, chime, stop the wake stream (`suspend`) so the speech listener can open the sound card, record until 1.2 s of silence using a fixed RMS energy gate of 300 (`audio/stt.py:45-53`), transcribe, match a skill by regex. The timer skill (`skills/timer.py`) parses "set a timer for five minutes", "remind me in", "reset", "stop" with regexes and a small word-number table, holds one timer, and rings with a head shake and antenna flutter until a dismiss word ("stop", "okay", "yes") is heard without a wake word (`main.py` ALARMING branch).

**Findings.**
- Direction of arrival is never wired. `WakeWordDetector.set_doa` is defined but nothing calls it (`grep set_doa` finds only the definition), so `wait_for_wake_word()` returns 0.0 and `look_toward_speaker` computes `degrees(0 - pi/2)`, a 90 degree turn on every wake (`robot/reachy_client.py:78-90`). Read-in-code, not tested on a robot by us.
- Single timer, kept in memory only; a restart loses it. No persistence, no multiple named timers.
- The wake stream releases the card each turn and reopens it, so the reopen gap is the window where a phrase is missed (read-in-code, `wake_word.py` `_run`).
- Fires `_detected.set()` on any single frame above threshold: no consecutive-hit rule, no cooldown. Pollen's own EVA design adds both (see below).
- Known constraints in `CLAUDE.md:165-170`: Vosk about 2 to 4 s for a short command on a Pi 3B, Piper low quality only, do not run STT and TTS at once (claimed by the author, nothing measured is in the repo).
- Optional cloud backends (Google TTS, ElevenLabs) exist in config; default is offline.

**Take.** The timer grammar and the "dismiss without a wake word while alarming" rule are good small design; the alarm expression (shake, frantic antennas) is a reference for an expressive alarm cue. **Avoid.** Copying code (no license), the energy gate of 300, and the unwired DoA.

## reachy-mini-agent

**What it is.** A working prototype by one author (Apache-2.0, 3 stars, created 2026-04-15, last 2026-06-21, three pull requests, no issues). The main loop is `src/robot_brain.py` (3,747 lines). The strongest part is the on-robot deployment record in `docs/architecture/`. Shallow clone has one commit, so history was not read.

**Architecture.** Daemon and brain on the robot over loopback WebRTC; speech to text, LLM and TTS over HTTP to a GPU host on a private network. Face tracking YuNet, scene description by a vision-language model every 10 s fenced as untrusted text, a rule layer that executes known short commands without the model, a Mem0 plus Qdrant memory, optional fall detection (`docs/architecture/brain-on-pi-2026-05-29.md`, read-in-docs).

**Findings with evidence.**
- Audio goes silent after long uptime: it is a README roadmap line only (`README.md:134`, workaround: restart the daemon). No issue, no root cause, no fix in the repo. The nearest evidence is ADR-0007 below: the daemon grew to about 1.8 to 2.0 GB resident, which is a plausible but unproven cause. The CHANGELOG also raised the end-of-speech pad from 0.3 s to 1.2 s so the audio path drains before stop (`CHANGELOG.md:55`), a separate symptom.
- ADR-0007 (measured on the author's Pi 4 4 GB, `ps` before and after): the daemon used 1791 to 2007 MB; the brain 689 MB. Two causes: the Hugging Face central relay reconnecting about once a second (17,000 or more cycles per boot) after a stale token, and glibc making up to 32 memory arenas on aarch64. Moving the token file away and setting `MALLOC_ARENA_MAX=2` brought the daemon to 178 MB and the watchdog cycle from 15 minutes to hours (24 to 48 h soak still running when written).
- The image shipped with `cgroup_disable=memory` baked into the device tree, so `MemoryMax` was silently ignored until patched (brain-on-pi doc, "cgroup memory enforcement"). Check `/proc/cgroups` column 4.
- MediaPipe HandLandmarker leaked about 30 MB per minute on aarch64, forcing a systemd restart about every 16 minutes; the author deleted hand tracking entirely (`src/robot_brain.py:498-512`, read-in-code; issues mediapipe#5217 and #4785 cited).
- Face tracking: YuNet through OpenCV, `score_threshold=0.6`, `nms_threshold=0.3`, detection at half resolution (640x360), loop 0.05 s (about 20 fps), head target limited to 1.5 degrees per frame and 30 degrees absolute, and the tracker pauses 2 s while an explicit gesture plays (`robot_brain.py:3103-3135, 3446, 454`). The cause of that last rule is a bug they hit: the tracker kept pulling the head back to center and canceled "look left".
- Lost face does not recenter by default; opt in with `FACE_LOST_RECENTER=1`, using a timed goto because a jump from plus or minus 25 degrees startled people (`robot_brain.py:3165-3167`).
- Intent shortcut (`src/robot_intents.py`): regex rules in priority order with stop first; a known short command (look, emotion, dance, wake, sleep, stop) runs without the model. Emotion names must match the daemon list; wrong names returned 404 silently, so eight were wrong until verified (file header).
- Memory (`robot_memory.py`): Mem0 fact extraction, bge-m3 embeddings, embedded Qdrant on disk; add is fire-and-forget on a bounded thread pool; search has a 4 s timeout; a rolling summary of old turns. Failure is a silent no-op by design. Embedded Qdrant is single-writer, which a test guards against (`tests/test_robot_brain_critical_fixes.py`).
- Elder care and fall detection: MediaPipe Pose at about 3 Hz, rapid descent then prone for 3 s, 10 s recovery grace, alert by webhook (`src/elder_fallguard.py` header). Off by default.
- Stop latency: a mock-adapter test asserts critical stop under 500 ms, also under CPU load (`reachy-mini-intent-runtime/tests/test_interrupt_latency_under_load.py:51-62`). Mock only; no hardware number.
- Kokoro on CPU was about 3 s per 1 s of audio, on the GPU host's CPU, not the robot (brain-on-pi doc, known gaps; claimed).

**Take.** ADR-0007 knobs, the cgroup check, per-frame head step clamp, gesture hold on tracking, rule-based shortcut layer. **Avoid.** MediaPipe on aarch64, Mem0 (needs an LLM and embeddings on the CM4 or a hub), webhooks and Tailscale paths.

## reachy-claw

**What it is.** MIT, 40 stars, created 2026-03-10, last push 2026-07-28, 17 pull requests, one closed issue. Description says "Sub-200ms"; the README table shows speech to text first token about 50 ms plus speech synthesis about 60 ms (about 110 ms) on a Jetson Orin NX with CUDA, and full voice to voice "typically under 1 second" with a 2B model (README 105 to 116, claimed; no logs in the repo). The sub-200 ms figure excludes the language model. Hardware is Jetson, not a CM4.

**Findings.**
- Wake word by transcript text: the streaming recognizer runs all the time and `_strip_wake_word` matches the phrase in the transcript, with spacing and case tolerance; an utterance before the wake is dropped and its pending response canceled; awake window 18 s (`src/reachy_voice/conversation.py:68-100, 268-275`; `config.py:52-53`). Cheap to write, but it keeps the recognizer on at all times, which our CM4 cannot afford (P04).
- USB audio self-heal (PR [reachy-claw 12](https://github.com/suharvest/reachy-claw/pull/12)): the camera exposes a second input named "Reachy Mini Camera: USB Audio"; a fuzzy device name matched both and crashed the microphone loop. Fix: match `"Reachy Mini Audio:"` with the trailing colon. A watchdog reopens the stream on stall or when it comes back mono (the non-echo-canceled channel made recognition return empty); after 4 failed reopens or 8 failed opens it exits for a container restart (`src/reachy_voice/audio.py:33-54, 233-290`).
- Face database (vision-trt container, TensorRT): detection threshold 0.5, recognition cosine distance 0.4, 5 fps target, enroll by name, embeddings only (`deploy/jetson/vision-trt/src/config.py:67-84`, `face_database.py:89-119`). SCRFD, ArcFace and an emotion network; none are CM4-sized.
- Session idle reset after 90 s so the next visitor starts fresh, and a bounded context of 3500 input tokens (PR 12 body).
- Visual questions are answered by a regex gate, then a direct camera analysis spoken without the main model (`conversation.py` `_handle_visual_request`).
- Repo hygiene: committed `.playwright-cli` logs and a vendored wheel in `deploy/`; 73 MB repository.

**Take.** The audio self-heal rules, the trailing-colon device name, idle reset, the embeddings-only face store. **Avoid.** Transcript-based wake on the CM4 and TensorRT-only vision.

## reachy_mini_gst (Pollen, Rust)

**What it is.** Pollen's GStreamer element set that replaces the Python daemon control loop, updated 2026-12-03. The repository has no license file; the API reports none, so copy no code. Measured numbers are Pollen's own, taken on a Wireless (CM4).

**Measured, 2026-10-24 on a Wireless** (`robot/ort-xnnpack/README.md`, `README.md:119-145`):
- YuNet 2026may at 320x180, inference mean: ONNX Runtime 1.27 pip build on CPU 35.7 ms (28 fps unthrottled); fixed-input copy 35.2 ms; XNNPACK one thread 26.3 ms; XNNPACK two threads 19.1 ms. In-process on 99 recorded frames with a real face: 28.8 ms CPU, 14.5 ms XNNPACK two threads. The face is found in all 99 frames by every build.
- At the daemon's 10 fps detection: CPU provider 29.8 percent of one core, XNNPACK one thread 22.8, two threads 26.4. Whole tracking pipeline: targets at 50.8 Hz, about half a core, 56 ms from capture to observation.
- XNNPACK only takes convolutions with fixed input shape; the original model with run-time padding left all 113 nodes on the CPU provider. Debian's stock ONNX Runtime crashes on the CM4, hence a shim.
- Speaker choice from sound: a face seen in the last 1 s keeps the head. Speech leads only after 400 ms of steady direction within 0.35 rad, and only if it is more than 0.6 rad from straight ahead (the robot hears its own speaker there). Measured on a Wireless per the source comment (`src/reachyfacetrack/imp.rs:70-85`). Lost timeout 2 s. Pitch trim 15 degrees (SDK issue 1399).

**Take.** Adopt the numbers as the CM4 budget for face detection and the speaker-versus-face rule as the behavior spec. Use the same model family (YuNet) for P14 and P23 instead of MediaPipe.

## Hey Reachy and andyjmorgan wake words

- Hey Reachy (model card in the table): 200 KB head on openWakeWord 0.5.1 feature models, 80 ms frames, threshold 0.7. License CC BY-NC-SA 4.0, because some training data is non-commercial. Measured by the author on 72 TTS clips from voices unseen in training: caught 82 percent clean, 60 percent at 10 dB noise, 33 percent at 3 dB, 74 percent with room echo, 49 percent far with echo and noise. Near-miss phrases 4 of 96 false; 10 minutes of conversation 0; the 11-hour validation set 0.18 false wakes per hour; real Reachy microphone recordings of the author 8 of 10 caught, 0 of 4 near misses. An energy gate cut CPU on a Pi 5 from 15.7 ms to 0.03 ms per frame in a quiet room (claimed, same author). "hey reechy" spelling matters because the speech synthesizer mispronounces "reachy".
- andyjmorgan (Apache-2.0): "reechy", 98.15 percent accuracy, 97.5 percent recall, 0.53 false wakes per hour on openWakeWord's validation features; a single word beat multi-word phrases (88.95 percent for four words); noise augmentation lowered the score. Both are measured on synthetic or clean sets, not a living room with a television.
- MaiPai Agent already uses 80 ms frames at 0.7 and about 22 percent of one core on the CM4 (plan P04). The energy gate is the cheap win.

## qdrant-labs/reachy-edge-memory

Apache-2.0, 4 stars, updated 2026-10-14. Memory and people lookups run inside the robot process in an embedded vector store; the models run on a laptop. Three shards: `memory` (older conversation, text vectors), `people` (one point per person, several face shots, MaxSim), `knowledge` (restored from a snapshot). Camera frames are kept with image vectors and are searched by words or by picture. Cost on the robot: the object detector takes about 0.6 s a frame on two of four cores, and speech recognition moves to moonshine-tiny, "less accurate" (README "Moving models onto the robot", claimed). The language model (2.5 GB) does not fit in the roughly 3 GB free. Lesson for P29: it stores frames, which we may not (P23: embeddings only).

## reachy_vision, dances library, toolbox, EVA issues

- reachy_vision (Odin, in the table): 3 MB static binary, libfacedetection INT8 with NEON, 30 fps on the robot's Pi (claimed), no license. Control law pairs each face position with the head pose at capture time; without that pairing fast head motion oscillated. Idle sweep after 5 s with no face. Worth reading as a control reference only.
- Dances library (Apache-2.0, 20 moves, BPM scaling, `evaluate(t)` returns head pose, antennas, body yaw) and toolbox (MediaPipe head and hand trackers with `min_detection_confidence=0.05`, move recorder). Motion content is P10's concern; no new cost data.
- SDK issues 1384 to 1390 (closed, design specs, no code in the issues): wake word via openWakeWord with consecutive-hit and cooldown rules, mic opened once and shared, 30 s rolling session that each turn resets, "sleep" and "goodbye" phrases, one cancellable lifecycle motion, a schema-limited gesture command with one gesture per turn, and an explicit confirmation before a dance. Matches our PC4 and P04 and adds the one-gesture-per-turn cap.

## Capability, model and measured cost

| Capability | Model or method | Cost on a CM4 or similar CPU | Label |
|---|---|---|---|
| Face detection | YuNet 2026may, 320x180, ORT 1.27 XNNPACK 2 threads | 19.1 ms mean; about 26 percent of one core at 10 fps | measured, Pollen, Wireless |
| Face detection, whole head-tracking pipeline | YuNet plus tracker plus IK | about 0.5 core, 56 ms capture to target, 50.8 Hz | measured, Pollen, Wireless |
| Face detection, alternative | libfacedetection INT8 NEON | 30 fps | claimed, reachy_vision |
| Object detection | YOLO26n | about 0.6 s a frame on two of four cores | claimed, qdrant demo |
| Object detection, other CPU | YOLOv8n, 30 fps on an RDK X5 BPU (not a CM4) | 63 ms AI delay | claimed, vishal7439 |
| Wake word | openWakeWord 200 KB head | 15.7 ms per 80 ms frame on a Pi 5; 0.03 ms with energy gate | claimed, Hey Reachy author |
| Wake word, MaiPai Agent today | openWakeWord | about 22 percent of one core, CM4 | read-in-docs, our plan P04 |
| Cry and sound events | YAMNet ONNX, 1 s window | unknown on any small CPU | unknown |
| Speech to text, Pi 3B | Vosk small English, 50 MB | 2 to 4 s per short command | claimed, reachy-echo |
| Speech to text on robot | moonshine-tiny | no number; less accurate | claimed, qdrant demo |
| Voice activity | Silero, ONNX | about 10 ms | claimed, reachy-claw (Jetson host) |
| Speech synthesis, Pi 3B | Piper low voice | only the low voice is usable | claimed, reachy-echo |
| Memory, on robot | embedded vector store | Mem0 stack plus embedder about 400 MB (estimate in ADR-0007) | claimed, thc1006 |
| Hand tracking | MediaPipe HandLandmarker | leaked about 30 MB per minute | measured by author, Pi 4 |
| Fall detection | MediaPipe Pose, 3 Hz | author says it leaks like hands; recreate every 300 s | read-in-code |
| Face recognition | SCRFD plus ArcFace, TensorRT | Jetson only; 5 fps; match at cosine distance 0.4 | claimed, reachy-claw |
| Timers | regex parser, one in-memory timer | negligible | read-in-code |
| Echo cancel and noise | XVF3800 on-board; DeepFilterNet on a GPU box in a sibling build | none measured on a CM4 | unknown |

## Cross-cutting lessons

1. Nobody except Pollen measured a feature on the CM4. Every other number is from a Mac, Jetson or Pi 5. Budget from the Pollen YuNet table, and measure every other model ourselves on the robot.
2. Safety and alert paths go in code, not through the model (baby companion). A small model skips the third tool call.
3. Confirm before acting: 3 of 5 frames for vision, consecutive hits plus cooldown for wake words, 400 ms sustained direction for speech.
4. Memory pressure comes from the stock daemon and the allocator, not only from our code. `MALLOC_ARENA_MAX=2`, a stale Hugging Face token, and a memory cgroup that is off are three checks to run on our own image.
5. Every always-on perception library that leaked (MediaPipe) was removed or restarted on a timer. Prefer ONNX Runtime models we control.
6. A rule layer for short commands (stop, look, dance, sleep) gives instant and testable behavior; the model handles the rest.
7. USB re-enumeration changes device names and channel counts; match names exactly and watch for mono fallback.
8. Wake word numbers from synthetic or clean sets overstate room performance by a wide margin (82 percent clean versus 33 percent at 3 dB for the same model).

## Lessons catalog

| id | kind | what happened | numbers | symptom | root cause | workaround or fix, where | CM4 / Local | plan entry |
|---|---|---|---|---|---|---|---|---|
| L-06-01 | PERF | YuNet face detection on CM4 measured with and without XNNPACK | CPU 35.7 ms; XNNPACK 2 threads 19.1 ms (measured, Pollen, Wireless) | head tracking lags if slow | model with run-time padding keeps all 113 nodes on CPU | fixed-input model copy plus XNNPACK build, `robot/ort-xnnpack/README.md` | yes / yes | P14, P23 |
| L-06-02 | PERF | Full tracking pipeline cost | 50.8 Hz targets, about 0.5 core, 56 ms (measured, Pollen) | none when sized | n/a | `reachy_mini_gst/README.md:144` | yes / yes | P09, P14 |
| L-06-03 | BUG | Debian ONNX Runtime crashes on the CM4 | n/a | face detection will not start | prebuilt library built for a newer instruction set (suspected) | shim and cross-built ORT, `robot/ort-shim` | yes / yes | P27 |
| L-06-04 | LESSON | Speech leads head target only after 400 ms steady direction and beyond 0.6 rad | 0.35 rad agreement (measured on a Wireless per source comment) | robot turns at claps or its own voice | array flags taps as speech; speaker is straight ahead | rules in `src/reachyfacetrack/imp.rs:70-85` | yes / yes | P09, P25 |
| L-06-05 | PERF | Wake word frame cost | 15.7 ms per 80 ms frame on Pi 5; 0.03 ms gated (claimed) | high idle CPU | model runs on silence | energy gate with 0.64 s pre-roll, Hey Reachy model card | yes / yes | P04 |
| L-06-06 | RISK | Best Reachy wake word is CC BY-NC-SA | n/a | cannot ship | non-commercial training data | train our own, copy the recipe (20k clips, max_negative_weight 400) | yes / yes | P04 |
| L-06-07 | LESSON | Wake accuracy collapses in noise and distance | 82 / 60 / 33 / 74 / 49 percent by scenario (measured, author, 72 TTS clips) | wake missed from across the room | training mostly isolated clean phrase | test in scenarios, not one clean set | yes / yes | P04 |
| L-06-08 | LESSON | Single-word phrase beat multi-word | 98.15 vs 88.95 percent (measured, author) | none | small head capacity | choose a single-word name | yes / yes | P04 |
| L-06-09 | DEAD END | Noise augmentation lowered validation score | minus 5 to 15 percent (measured, author) | n/a | validation set was clean audio, so scores mislead | validate on noisy and real mic clips | n/a / yes | P04 |
| L-06-10 | BUG | reachy-echo never passes direction of arrival, so it turns about 90 degrees on every wake | 0.0 rad default (read-in-code) | robot spins left when addressed | `set_doa` never called | wire the XVF3800 value; `reachy_client.py:78-90` | yes / yes | P25 |
| L-06-11 | RISK | reachy-echo wake fires on one frame above threshold | threshold 0.5 | false wakes | no consecutive-hit rule | EVA issue 1385 adds hits plus cooldown | yes / yes | P04 |
| L-06-12 | LESSON | Timer parsing with regexes and a word-number table works for one timer | negligible CPU | cannot hold two timers, loses one on restart | in-memory single object | add storage and ids, new entry | yes / yes | NEW-A timers |
| L-06-13 | LESSON | Dismiss alarm without a wake word while ringing | n/a | natural "stop" works | alarm state listens for 5 s | `main.py` ALARMING branch | yes / yes | NEW-A |
| L-06-14 | LESSON | Safety alert bypasses the model | n/a | alert never skipped | small model drops the third chained call | direct handler call, baby companion README | yes / yes | NEW-B sound events |
| L-06-15 | RISK | Cry detection decides on one 1 s window above 0.4, no validation | no FP or recall (unknown) | false alerts or misses | unvalidated threshold | require 2 of 3 windows, measure on recordings | yes / yes | NEW-B |
| L-06-16 | RISK | Alerts via Signal and runtime model downloads | n/a | data leaves home | design choice | local alert only, ship models in the wheelhouse | n/a / yes | NEW-B, P27 |
| L-06-17 | LESSON | 3 of 5 frame confirmation for YOLO danger | confidence 0.2, poll 2 s | single-frame ghost objects in dim light | small detector hallucinates | `danger_detector.py:detect_confirmed` | yes / yes | P14 |
| L-06-18 | PERF | Object detection on CM4 is slow | about 0.6 s a frame on 2 of 4 cores (claimed, qdrant) | watch lags | CPU only | poll every 2 s or run on hub | yes / yes | P14, P23 |
| L-06-19 | BUG | Daemon grew to about 2 GB on a 4 GB Pi | 1791 to 2007 MB then 178 MB (measured, thc1006 ADR-0007) | brain killed every 15 min; audio may fail | relay reconnect storm plus 32 glibc arenas | move token, `MALLOC_ARENA_MAX=2`; ADR-0007 | yes / yes | P17, P24 |
| L-06-20 | BUG | `MemoryMax` ignored: memory cgroup disabled in the device tree | n/a | limits do nothing | `cgroup_disable=memory` in boot args | patch boot args, check `/proc/cgroups`; brain-on-pi doc | yes / yes | P24 |
| L-06-21 | BUG | Audio silent after long uptime | unknown cause (README roadmap `README.md:134`) | speaker goes quiet | not diagnosed; memory growth suspected | restart the daemon | yes / yes | P03, P20 |
| L-06-22 | WORKAROUND | End-of-speech pad raised from 0.3 s to 1.2 s so audio drains | 1.2 s | clipped last word | WebRTC plus USB buffer | `CHANGELOG.md:55` | yes / yes | P01, P06 |
| L-06-23 | BUG | MediaPipe HandLandmarker leak on aarch64 | about 30 MB per min (measured, thc1006) | restart about every 16 min | upstream C++ graph, mediapipe#5217 | delete hands; recreate pose every 300 s | yes / yes | P23, P27 |
| L-06-24 | DEAD END | Periodic close and recreate of the hand model only slowed the leak | n/a | n/a | same | removed in the end, `robot_brain.py:498` | yes / yes | P23 |
| L-06-25 | BUG | Face tracker fought explicit gestures | hold 2 s | "look left" snaps back | tracker keeps sending absolute targets | pause tracking during gestures, `robot_brain.py:454` | yes / yes | P09, PC7 |
| L-06-26 | LESSON | Lost face should not recenter by default; jump from 25 degrees startled | 1.5 degree per frame clamp, 30 degree max | head swings back | immediate set_target | timed goto, opt in | yes / yes | P09, P13 |
| L-06-27 | BUG | Wrong emotion clip names returned 404 silently | 8 wrong names (read-in-code) | no motion, no error | names guessed | validate against daemon list at start | yes / yes | P10 |
| L-06-28 | BUG | Camera microphone node matched the device name too, crashing the mic loop | n/a | video fine, speaker silent | fuzzy device match | exact name with colon, PR 12 | yes / yes | P03 |
| L-06-29 | BUG | Mono fallback after USB re-enumeration: recognizer returns empty | n/a | robot deaf | non-echo-canceled channel | watchdog reopens, then exits for restart, `audio.py:233` | yes / yes | P03, P25 |
| L-06-30 | LESSON | Pair each face position with the pose at capture time | n/a | oscillation on fast motion | stale pixel offset plus fresh pose | reachy_vision control law; gst `POSE_HISTORY` 1 s | yes / yes | P09 |
| L-06-31 | LESSON | Echo muting needs playback end plus a tail | 1.5 s tail (code); README says 3 s | robot answers itself | microphone hears the speaker | `handler.py:569`; our drain is 450 ms | yes / yes | P03, PC1 |
| L-06-32 | PERF | LLM first token on small boxes | 218 ms Jetson llama.cpp; 3254 ms Mac M1 Ollama (measured, author, one run) | long pause | thinking mode, cold cache | disable thinking, warm cache | no / yes | P07 |
| L-06-33 | PERF | Sub-200 ms claim covers speech in and out only | about 110 ms of 1 s total (claimed, Jetson) | n/a | excludes the language model | read claims against the stage list | no / yes | P05, P06 |
| L-06-34 | LESSON | Transcript-text wake word keeps ASR always on | n/a | high idle CPU | design | use a keyword model | yes / yes | P04 |
| L-06-35 | LESSON | Idle reset of 90 s and bounded context per visitor | 3500 input tokens | stale context | n/a | PR 12 | n/a / yes | PC6, P29 |
| L-06-36 | LESSON | Memory without an LLM extractor is unproven; Mem0 needs one | about 400 MB (estimate) | slow turns | n/a | embedded store with embeddings only | yes / yes | P29 |
| L-06-37 | RISK | Storing camera frames for recall | n/a | privacy | qdrant demo design | store embeddings only | n/a / yes | P23, P29 |
| L-06-38 | RISK | Prompt injection through camera descriptions | n/a | robot obeys text in view | scene text goes to prompt | fence as untrusted | n/a / yes | P14 |
| L-06-39 | LESSON | Stop latency asserted only on a mock | under 500 ms (mock) | n/a | no hardware run | add a robot test | yes / yes | PC1 |
| L-06-40 | LESSON | Embedded vector store is single-writer | n/a | silent loss of facts | second writer collapses to no-op | one writer process | yes / yes | P29 |
| L-06-41 | LESSON | Energy-gate speech end with fixed RMS 300 | n/a | breaks with volume or noise | fixed number | use a VAD | yes / yes | P05 |
| L-06-42 | LESSON | Qwen3 thinking mode added 40 s on Ollama | 40 s (claimed) | long silence | default thinking on | turn it off | n/a / yes | P07 |

## Changes to our plan

- **P04 Wake word.** Add: keep 80 ms frames and threshold 0.7; add an energy gate with a 0.64 s pre-roll; require 2 consecutive hits and a cooldown; train our own model (single word, 20,000 synthetic clips, `max_negative_weight` 400); ship no CC BY-NC-SA model. Proof: extend `robot-wake` with five conditions (clean, 10 dB, 3 dB, echo, far) and report the percent caught per condition; pass at 80 percent clean, 60 percent at 10 dB; listener at most 15 percent of one core with the gate on a quiet room.
- **P14 and P23 Camera, detection, recognition.** Use YuNet with a fixed-input model and XNNPACK two threads. Proof: `bash scripts/verify.sh robot-vision-cost` records mean inference at 320x180; pass at 25 ms or less and under 30 percent of one core at 10 fps (Pollen measured 19.1 ms and about 26 percent).
- **P09 Head and body.** Add the speech-versus-face rule (face seen in last 1 s keeps the head; speech leads after 400 ms steady within 0.35 rad and beyond 0.6 rad) and a 1.5 degree per-frame clamp with a 2 s tracking hold during gestures. Proof: play a clap and the robot's own voice; the head must not turn in 10 of 10 trials.
- **P17, P24 Boot and monitoring.** Add checks for `MALLOC_ARENA_MAX`, `cgroup_disable=memory` in `/proc/cmdline`, and a stale Hugging Face token. Proof: after 4 hours idle, the daemon resident size stays under 400 MB (`ps`).
- **P03, P20 Microphone and recovery.** Add the self-heal watchdog (stall, mono fallback, exact device name). Proof: unplug and replug the sound card; a 2-channel stream returns within 10 s with no restart of the app.
- **NEW-A Timers.** Several named timers, saved to disk, spoken confirmation, alarm cue, dismiss by voice without a wake word. Proof: set two timers, restart the host, both fire within 2 s of due time.
- **NEW-B Sound events.** Optional YAMNet class watcher, off by default and imported only when on. Measure on the CM4 before choosing. Proof: 20 cry clips and 30 minutes of television; at least 90 percent of clips alerted, at most 1 false alert in 30 minutes, at most 25 percent of one core; the alert path never calls the model.
- **P29 Memory.** Store text and face embeddings, never frames; one writer; fire-and-forget adds with a timeout on search. Proof: kill the host mid-write; on restart the store opens and no fact is duplicated.
- **P27 Libraries.** Ship every model in the wheelhouse; no runtime download; reject MediaPipe on aarch64 unless a 60-minute soak shows under 5 MB growth.
