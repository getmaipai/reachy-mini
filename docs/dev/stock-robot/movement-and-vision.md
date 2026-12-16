---
title: "Movement and vision"
type: reference
audience: developer
---
# Movement and vision

How the robot moves and how it finds your face. Paths: `APP` is `reachy_mini_conversation_app/` (1.3.1), `SDK` is `reachy_mini/` (1.16.0), `BE` is `SDK/daemon/backend/`.

## Three layers

Each layer adds to the one below it.

1. **The app's movement manager** (`APP/moves.py`, 60 Hz). Plays one move at a time and writes one target per tick. It is the only writer.
2. **The daemon's control loop** (`BE/abstract.py`, 50 Hz). Takes that target and, before solving the motor angles, blends in two extras: the face-tracking aim and the speech sway.
3. **The motor controller** (Rust, `reachy_mini_motor_controller`). Sends angles to the nine motors and reads them back. Its source is not in the installed package.

Speech sway and face tracking both live in the **daemon**. The app only turns them on and off. The docstrings in `moves.py` say 100 Hz, but the real constant is `CONTROL_LOOP_FREQUENCY_HZ = 60.0` (`moves.py:49`).

## The daemon control loop

A thread runs at 50 Hz (`BE/robot/backend.py:70`). Each tick (`backend.py:199-324`):

1. If torque is on, send the latest joint targets (the six Stewart motors, the body yaw, the antennas).
2. Read the joint positions, solve forward kinematics, and update the current head pose.
3. Step the face-tracking aim.
4. If a new target arrived, solve inverse kinematics.
5. Publish the positions and read the IMU.
6. If no motor has answered for a full second, set the error "No response from the robot's motor for the last second."

There is **no smoothing** at this layer. The target goes straight to the solver. All smoothness comes from the callers (min-jerk curves in the app, a filter in the tracker) and from the motors' own position control. The loop holds the last target when nothing new arrives.

**Kinematics.** Inverse kinematics is closed-form, in Rust, with arm 40 mm and rod 85 mm. Forward kinematics is numerical (Newton iterations, 3 per call, 20 at start). A second solver based on a robot model exists for collision checks and gravity compensation but is not the default (`SDK/kinematics/`).

**Blending order** inside the loop (`BE/abstract.py:431-477`):

1. Start from the app's target pose.
2. Blend toward the face-tracking aim by the tracking weight (1.0 means tracking owns head orientation).
3. Add the speech-sway offsets in world axes.
4. Solve inverse kinematics.

Antennas and body yaw are not touched by tracking or sway.

**Modes.** `enable_motors()` copies the present pose into every target first, so nothing snaps when torque turns on. Modes: enabled (position), disabled (torque off) and gravity compensation.

## The app's movement manager

One worker thread, one queue, one writer (`APP/moves.py:749-883`). Every tick:

1. Read commands from other threads.
2. Update the current move: finish it, start the next, or start breathing.
3. Build the head pose, antenna angles and body yaw.
4. Apply the listening rules to the antennas.
5. Send **one** `set_target` over the daemon's websocket.
6. Sleep for the rest of the 16.7 ms period.

**Moves play strictly one after another.** A move has a `duration` and an `evaluate(t)` that returns the head pose, the antennas and the body yaw. Types: breathing, settle, emotion, gesture, dance and goto.

**Smooth hand-over.** When a move starts, the manager blends from the last pose it sent into the new move over 0.6 seconds on a minimum-jerk curve (`MOVE_BLEND_SECONDS`, `moves.py:63, 137-151`). If nothing is playing, the last pose is held and never snapped to neutral.

**Listening mode** (the user is talking):

- Antennas freeze at their last values.
- Breathing stops.
- If the head is off rest, a "settle" move glides it back slowly (head 8 degrees a second, antennas 45, body 10, taking 1 to 4 seconds). The motors stay quiet near the microphones.
- When listening ends, the antennas blend back over 0.4 seconds.

Triggered by the local voice detector or the service's `speech_started` (`hf:360-372`).

**Speaking with tracking on.** When the reply starts and the daemon has locked a face, the manager saves the head pose as an anchor and pauses tracking (weight 0). Emotions then play as a wiggle composed onto that anchor. Dances play from neutral. When the reply ends, tracking resumes at weight 1 (`moves.py:474-490, 602-612`).

## Idle behavior

Two things:

- **Breathing.** Starts 0.3 s after the last activity. The head moves up and down 5 mm at 0.1 Hz (six breaths a minute). The antennas swing 15 degrees at 0.5 Hz in opposite directions. The first second eases from the current pose to neutral (`moves.py:66-134`). Known small flaw: when breathing begins the antennas jump from their 10-degree rest to zero in one tick.
- **Occasional actions.** After 180 s of no activity, and then every 180 s, the app picks a local action: nothing 60%, dance 16%, emotion 16%, move head 8% (`APP/idle_policy.py`).

## Speech sway

The head sways in time with the voice. This is in the daemon and works from the **audio being played**, not from text.

1. At start, the app calls `enable_wobbling()`. The daemon creates a `HeadWobbler`.
2. The daemon's player splits the reply audio into the speaker and a second branch (16 kHz mono, `sync=True`) so each buffer reaches the sway code at the moment it is played (`SDK/media/media_server.py:801-864, 1799-1834`).
3. Every 50 ms the code takes the last 20 ms of audio and measures its loudness in dBFS (`SDK/motion/speech_tapper.py`).
4. A voice detector with hysteresis turns it on at -35 dBFS and off at -45 dBFS (attack 40 ms, release 250 ms). A loudness gain maps -46 to -18 dBFS onto 0 to 1.
5. Six sine waves, each scaled by loudness and the on/off envelope, give six offsets:

| Axis | Frequency | Amplitude |
|---|---|---|
| pitch | 2.2 Hz | 4.5 degrees |
| yaw | 0.6 Hz | 7.5 degrees |
| roll | 1.3 Hz | 2.25 degrees |
| x | 0.35 Hz | 4.5 mm |
| y | 0.45 Hz | 3.75 mm |
| z | 0.25 Hz | 2.25 mm |

6. One timer per 50 ms step fires at the audio's play time and hands the offsets to the control loop. The phases come from a fixed random seed, so the sway repeats the same way each time. Silence lets the envelope fall and the offsets fade to near zero.

The 50 ms steps are not smoothed again. The motors' position control softens them.

## Face tracking

All of it is in the daemon (`SDK/vision/face_tracking.py`, `face_detector.py`, `look_at.py`, `BE/abstract.py:566-702`).

**Why it works.** The camera is in the head, so a face's position in the picture says exactly how far to turn the head to center it.

1. **Frames.** The tracker reads the shared-memory camera stream (at most 10 fps), scales it to **320 pixels wide** (1280x720 becomes 320x180) with the Pi's hardware scaler, and drops older frames (`queue leaky`, one buffer).
2. **Detector.** A YuNet face detector (ONNX Runtime, **one CPU thread**, process priority `nice 19`). The model is `pollen-robotics/face_detection_yunet_2026may`, downloaded without a token. Per face it returns a box, two eyes, the nose and a score. Score threshold 0.6, overlap threshold 0.3.
3. **Choosing a face.** With no target, the largest face (at least 0.3% of the frame). Once locked, the face nearest the last one, rejecting a jump of more than half the frame. Lost after 20 missed frames.
4. **Aim point.** The **nose**, not the middle of the eyes (which made the robot look slightly high).
5. **Smoothing the point.** An adaptive filter: a dead zone of 0.02, smoothing 0.3 normally and 0.6 when the point jumps more than 0.15.
6. **Pixel to angle.** Undo the lens distortion with the camera's calibration, make a ray, rotate it into world coordinates using the head pose and the camera mount, and build the rotation that points the head's forward axis along it. Add a fixed **+15 degrees of pitch** ("feels better and improves microphone orientation").
7. **Moving.** Every 20 ms tick the aim moves 15% of the way toward the target (spherical interpolation). That reaches about 90% of a step in 0.28 s.
8. **Losing you.** A brief miss keeps the last target. After 2 seconds without a face, the target becomes neutral, the aim eases there, and the tracking weight decays by 15% a tick until the app's pose takes over again.

Only head orientation is driven. **Body yaw is not**, though the solver may turn the body to reach a large head angle, within the 160 and 65 degree limits. The robot finds you by sight only. The microphone array can report your direction (updated 10 times a second), but the stock app never uses it, so a person talking behind the robot is not turned toward.

The default personality tells the model to turn tracking on when looking at a person. The manager starts with it off. Without a camera, tracking cannot be enabled.

## Emotions

Recorded moves from the public Hugging Face dataset `pollen-robotics/reachy-mini-emotions-library` (`SDK/motion/recorded_move.py`).

- **Format:** JSON per move: `description`, a list of `time` stamps in seconds, and `set_target_data` with one frame per stamp: `head` (a 4x4 pose), `antennas` (two angles) and an optional `body_yaw`. The frames are what `set_target` sent while a person moved the robot by hand.
- **Playback:** at recorded speed. Between frames: straight-line blend for antennas and yaw, spherical blend for the head. A matching sound file with the same name (wav, mp3, ogg, flac and others) plays if present.
- **Names the app knows:** about 52 distinct moves, such as `laughing1`, `sad1`, `surprised1`, `yes1`, `no1`, `welcoming2`, `dying1`, `electric1`, `go_away1`, `switch-personality`, `write-tag`.
- **Intents:** the `play_emotion` tool exposes 41 plain words (happy, sad, bored, yes, no, greeting, goodbye and so on). Each maps to one to three real moves, and the app picks among them (`APP/tools/play_emotion.py:121-163`). An unknown or "random" request picks a random curated move.
- The dataset is not on the robot's disk, so the true count and durations were not read here. The eyes service's table of 87 moves with durations (in the kit) came from the live dataset.

## Dances

The dance library `reachy_mini_dances_library` 0.2.1 has **20 procedural dances**, not recordings:

`simple_nod`, `head_tilt_roll`, `side_to_side_sway`, `dizzy_spin`, `stumble_and_recover`, `headbanger_combo`, `interwoven_spirals`, `sharp_side_tilt`, `side_peekaboo`, `yeah_nod`, `uh_huh_tilt`, `neck_recoil`, `chin_lead`, `groovy_sway_and_roll`, `chicken_peck`, `side_glance_flick`, `polyrhythm_combo`, `grid_snap`, `pendulum_swing`, `jackson_square`.

- Each is a function of time **in beats** returning position, orientation and antenna offsets. They are built from two parts: oscillations (sine, square, triangle, sawtooth) and one-shot smooth steps. Offsets add.
- Default tempo **114 BPM**. Four beats take 2.1 s. The longest, `side_peekaboo` and `jackson_square`, take 5.3 s.
- Body yaw is always 0 in dances.

## Gestures

A small model chooses a recorded emotion to play while the robot talks or after you speak, without the language model asking (`APP/gestures.py`).

- **Model:** a quantized int8 MiniLM from `HuggingFaceM4/reachy-gestures`, one CPU thread, loaded only after the first reply has played.
- **Two heads:** "say" (what the robot says) and "react" (what you said).
- **Levels** by probability threshold: `when_necessary` 0.8, `when_sure` 0.4 (default), `when_unsure` 0.05, `every_sentence` 0.05. At `every_sentence` a sentence with no match gets a calm nod or look-up.
- **Length:** at most 3 seconds, with the last half second slowing to a stop.
- **Timing:** the "react" gesture plays when your final transcript arrives. The "say" gesture is matched on each reply sentence and delayed until the audio ahead of it has played.
- **Limits:** only one at a time. It is dropped if another move is playing. A reply that moves the robot through a tool gets none. Barge-in cancels it.

## Poses, wake-up and sleep

Numbers from `BE/abstract.py:1102-1334`.

| Pose | Head | Antennas |
|---|---|---|
| Neutral | identity (level, centered) | -0.1745, +0.1745 rad |
| Sleep | tipped forward about 24 degrees, 21 mm back, 44 mm down | -3.05, +3.05 rad |

**Wake up:** wait 0.1 s. If already awake, only fire the callback. Otherwise go to neutral over `distance * 0.02` seconds, wait 0.1 s, play `wake_up.wav`, roll 20 degrees over 0.2 s, return over 0.2 s.

**Go to sleep:** silence sway and tracking. If far from the sleep pose and more than 30 units from neutral, go to neutral over 1 s first. Play `go_sleep.wav`. Move to the sleep pose and folded antennas over 2 seconds. Wait 2 seconds. **Switch the motors off.** The head rests limp.

"Distance" here is a unit the code calls the magic distance: millimeters plus degrees away from the target pose.

After an app stops, the daemon leaves the robot limp if it is near the sleep pose and otherwise returns it to neutral. A freed robot lock triggers a reset to sleep after 1.5 s.

## Not determined

- The Rust motor controller and kinematics internals (write rate, protocol version, any velocity profile).
- The real face-detection frame rate on the robot (capped at 10 fps).
- The picture size sent to the model.
- The motion duration used by `move_head`, the gesture gap, and the dance antenna parameters.
- The recorded-emotion dataset's contents.
