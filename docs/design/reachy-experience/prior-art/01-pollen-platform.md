---
title: Prior art 01, the Pollen platform (daemon, media, lifecycle)
type: reference
audience: developer
---

# Prior art 01: the Pollen platform

Pollen's daemon is a 50 Hz motor loop, a GStreamer media server and a lifecycle contract that parks the robot after any crash. Our body host must copy its motion, wake and sleep rules and mic handling, and can skip its transport. The host pins SDK 1.11.0; the robot runs 1.16.0.

Evidence labels: read-in-code (shallow clone of `pollen-robotics/reachy_mini` at `c0fa275`, 2026-12-08), read-in-docs, claimed, measured (with who), unknown. Nothing was run or installed.

## Projects reviewed

| Name | Link | Verdict | One line |
|---|---|---|---|
| reachy_mini (SDK and daemon) | [reachy_mini on GitHub](https://github.com/pollen-robotics/reachy_mini) | ADOPT semantics, ADAPT transport | Apache-2.0. The 50 Hz loop, move guard, wake and sleep, idle reset and mic recovery are the spec for our body. |
| reachy_mini_daemon_rs | [daemon_rs on GitHub](https://github.com/pollen-robotics/reachy_mini_daemon_rs) | WATCH | Rust drop-in daemon. Measured on a Wireless: about half the CPU and a quarter of the memory of the Python daemon. |
| reachy_mini_gst | [gst on GitHub](https://github.com/pollen-robotics/reachy_mini_gst) | ADAPT (ideas) | GStreamer elements for the motion mixer, goto, IK, wobble, DoA. Useful as a precise port of the Python math. |
| reachy_mini_signalling | [signalling on GitHub](https://github.com/pollen-robotics/reachy_mini_signalling) | REJECT | Signalling on :8443 plus a Hugging Face central relay. The relay is a cloud dependency we may not have. |
| Pollen blogs (media stack, WebRTC, software stack, Python to JavaScript) | see each section | ADAPT, WATCH | Source of the audio, camera and "engine into the daemon" plans. Read through a summarizer; marked read-in-docs. |
| Reachy Mini docs v1.16.0 | [llms.txt](https://huggingface.co/docs/reachy_mini/v1.16.0/llms.txt) | ADOPT | Read from the repo's `docs/source/` (same pages): lifecycle contract, media architecture, motors diagnosis, REST. |

## SDK versions: what our pin misses

Our host pins `reachy-mini==1.11.0` (`host/pyproject.toml:62-63`, `:99`); the robot runs 1.16.0. Changes below come from the GitHub release notes of v1.12.0 to v1.16.0 (read-in-docs), not from a source diff, so confirm any row before relying on it. Releases: [v1.11.0 2026-09-11](https://github.com/pollen-robotics/reachy_mini/releases/tag/v1.11.0), v1.12.0 2026-10-02, v1.13.0 2026-10-26, v1.14.0 2026-11-03, v1.15.0 2026-11-19, v1.15.1 2026-11-24, [v1.16.0 2026-12-04](https://github.com/pollen-robotics/reachy_mini/releases/tag/v1.16.0).

| Release | Change that touches a body host | Effect on us |
|---|---|---|
| 1.12.0 | Daemon API blocks DNS rebinding and cross-site writes (#1423). Credential store `0600` (#1367). Data channel messages over 64 KiB split (#1438). | Our host calls the daemon from the robot itself; confirm the `Host` header check accepts `127.0.0.1` and `reachy-mini.local`. |
| 1.13.0 | Anonymous telemetry to PostHog EU, on by default (#1472). `REACHY_MINI_TELEMETRY=0`, `DO_NOT_TRACK=1` or `PUT /api/telemetry {"enabled": false}` turns it off. Read-in-code: `src/reachy_mini/daemon/telemetry.py:1-60`. | Breaks "nothing leaves the home" until switched off. Upgrading the pin means writing the opt-out first. |
| 1.14.0 | Concurrent moves raise `MoveBusyError` (#1513). NN kinematics removed. Stopping an app leaves the robot at zero pose with motors on, not asleep (#1488). `play_sound` answers 404 for a missing file (#1537). Barge-in on local audio cuts speech cleanly (#1463). IMU library 1.0.0 fixes temperatures read about 256 degrees C high (#1538). | Host `goto_target` calls must catch `MoveBusyError`. The `clear_player` workaround at `host/maipai_body/bodies/reachy_mini/client.py:307` may be obsolete (`audio_base.py:319` has `clear_player()`). |
| 1.15.0 | Motor controller release with a 6 V voltage cap required (#1566). `play_sound` playbin torn down at end (#1330): before this an idle playbin replayed its file every 12,198 s. Pipeline start failure reported (#1567). NFC board. Wi-Fi scan no longer blocks the API (#1572). | The voltage cap interacts with our `BUS_VOLTAGE_REFUSE_V = 7.0` (`motors.py`). The phantom replay is a real "wake chime at 3 a.m." bug on 1.11.0. |
| 1.15.1 | Hugging Face sign-in timed on the monotonic clock (#1577). | Same cause as our clock-jump lesson (CM4 has no battery-backed clock). |
| 1.16.0 | Python SDK reconnects on a dropped socket with 0.5 to 5 s backoff and raises `ConnectionError` (#1574). IMU read once per tick: daemon CPU 36% to 32% of a core on a Wireless (#1582, claimed by the author). `onnxruntime` pin widened to `>=1.27,<2` (#1498). | Our `[tool.uv]` note that 1.11.0 hard-pins `onnxruntime==1.27.0` and mis-scores the wake word (`host/pyproject.toml:107`) no longer applies to the SDK. Verify before dropping the override. |
| main after 1.16.0 | Open PRs: privacy mode (#1455), daemon wake word (#1626), mic buffer `sync=false` (#1638), JS apps on the robot (#1625), prosody wobbler (#1428), reflash over Wi-Fi (#1578). | See the project section. Unmerged; WATCH. |

## pollen-robotics/reachy_mini

What it is: the official SDK and the daemon that runs on the robot (REST and WebSocket on 8000, WebRTC signalling on 8443) plus JS and Python clients. Apache-2.0. About 45,000 lines of Python under `src/` (read-in-code, `wc -l`), 1,712 stars, last push 2026-12-09.

### Control loop, interpolation, limits

- The motor loop runs at 50 Hz with `allowed_retries=5` and a 1 s stats period (`daemon/backend/robot/backend.py:70-79`). Each tick writes position targets, reads joints, updates kinematics, runs IK only when a target changed (`:236-262`). Read-in-code.
- If one read raises, `nb_error` counts it; if the last good read is over 1 s old, the loop sets `error = "No response from the robot's motor for the last second."` and re-raises, which stops the daemon (`:282-296`). Systemd then restarts it (experience-map HM09).
- Loop health is published once a second as `mean_control_loop_frequency`, `max_control_loop_interval`, `nb_error` (`:297-314`). This is the number our P09 proof reads (at least 48 Hz).
- Client targets are absolute and uninterpolated. `goto_target` builds a `GotoMove` with min-jerk by default (`linear`, `ease_in_out`, `cartoon` also exist) and plays it at 100 Hz into `set_target_*` (`abstract.py:722-868`). Moves are timed with the monotonic clock because the robot has no real-time clock and its wall clock jumps at boot (`:770-772`).
- `set_target` over REST or `/ws/set_target` is ignored while a move runs and answers `{"status": "ignored", "reason": "move_running"}` (`daemon/app/routers/move.py:237-247`). A host that streams targets during a wake move loses them silently, which matches our 2.2 s quiet rule.
- Limits live in two places. Kinematics clamps body yaw to 160 degrees and head-to-body yaw to 65 degrees through `inverse_kinematics_safe` (`kinematics/analytical_kinematics.py:80-90`). Per-motor angle limits and PID gains are written into the servos from `assets/config/hardware_config.yaml` (stewart joints P=300, body yaw P=200, `shutdown_error: 52`, which is overheating, electrical shock and overload). IK failure raises `ValueError`, throttled in the log, and the previous target stays (`abstract.py:432-478`). Nothing clamps an oversized target: issue [#1430](https://github.com/pollen-robotics/reachy_mini/issues/1430) shows streaming `set_target` right after `enable_motors()` from the sleep pose can take the daemon down; workaround is one `goto_target` first.
- Layers added after the client target, in order: head tracking aim blended by `linear_pose_interpolation` with a weight, then speech wobble offsets composed in world frame, then IK (`abstract.py:432-478`). Tracking servo constants: `p = 0.15`, max step 1.8 degrees per tick (about 90 degrees per second at 50 Hz), face lost after 2 s (`:237-247`). Read-in-code.

### Motor errors, thermal, battery

- Once per second the loop reads each servo's hardware error byte and decodes four bits: input voltage, overheating, electrical shock, overload (`backend.py:640-700`). It only logs them. Voltage error is dropped if the present voltage is at or under 7.8 V. Nothing stops motion, publishes the error to the API or reads temperature or load. Issue [#1402](https://github.com/pollen-robotics/reachy_mini/issues/1402) states this: all nine servos latched `0x01` on battery while the daemon reported a healthy robot, and the `nb_error` counter cannot see it because goal writes are sync-write with no acknowledgment. The reporter retracted the claim that the latch causes stalled antennas (clean error registers during 80 s of stalls, measured by the reporter on a Wireless, daemon 1.10.0).
- IMU temperature is read once a second (`backend.py:583-587`). No battery or charge reading exists in the API: open request [#1398](https://github.com/pollen-robotics/reachy_mini/issues/1398). Our P24 conclusion stands: motor health, heat and battery are additions we build.
- Servo-side protection is real: `shutdown_error: 52` makes a servo cut its own torque on overload, overheating or electrical shock. Input-voltage faults (bit 0) are not in that mask, so a latched `0x01` is a silent torque loss.
- Spurious full-robot reboots from GPIO23 noise during sustained motor activity were seen with a 200 ms debounce at 10 to 12 Hz of `set_target` ([#1109](https://github.com/pollen-robotics/reachy_mini/issues/1109), closed, reporter-measured on daemon 1.7.1).
- Body yaw hunts plus or minus 0.4 degrees at about 3 Hz after face tracking ([#1479](https://github.com/pollen-robotics/reachy_mini/issues/1479), open, reporter says P gain 200 to 120 removes it). Torque cut at the sleep pose drops the head 1.7 to 1.9 mm ([#1478](https://github.com/pollen-robotics/reachy_mini/issues/1478), open).

### Boot, wake and sleep

- `Daemon.start` enables motors then calls `wake_up()` when `wake_up_on_start` is true; any exception sets state `ERROR` and returns (`daemon/daemon.py:578-598`). The Wireless boots asleep and wakes on an antenna touch or REST.
- `wake_up()`: sleep 0.1 s, go to init over `distance * 20 ms`, play `wake_up.wav`, roll 20 degrees over 0.2 s and back over 0.2 s, then call the wake callback. If already awake at init it stands down silently (`abstract.py:1186-1227`). This matches experience-map W01.
- `goto_sleep()`: quiesce tracking, wobble and offsets; if far from sleep, go to init over 1 s, play `go_sleep.wav`, 2 s move to the sleep pose, wait 2 s (5 s if already there), then `Disabled` (`:1229-1278`). Matches U05.
- `reset_to_sleep()` re-establishes position control from any inherited state (gravity compensation, global torque off, per-motor torque off via `_partial_torque_override`), lifts to init, then `goto_sleep()` (`:1318-1343`). The docs call this the crash backstop.
- The lifecycle contract ([docs/source/SDK/lifecycle-contract.md](https://github.com/pollen-robotics/reachy_mini/blob/main/docs/source/SDK/lifecycle-contract.md)) says apps never wake or sleep the robot; the platform does. Idle reset waits 1.5 s normally and 15 s when the slot was freed for a successor app. Exactly one sleeper per path, decided by `motor_mode == Disabled AND is_at_sleep_pose()`. Budgets: wake wait 5 s, graceful sleep hard cap 6.5 s, leave handshake 9.5 s. Read-in-docs.
- Behavior to avoid: stopping an app used to trigger the idle reset and disable motors ([#1400](https://github.com/pollen-robotics/reachy_mini/issues/1400)); 1.14.0 now leaves the robot at zero pose with motors on instead (#1488). Two behaviors in two releases: pin the semantics you rely on.
- Disabled-mode commands are accepted and ignored with no warning ([#1306](https://github.com/pollen-robotics/reachy_mini/issues/1306), open). A host must check `motor_control_mode` itself, as ours does (`motors.py` `CHECK_INTERVAL_S`).

### Audio path

- Hardware: XMOS XVF3800 on a 4-mic linear array, 16 kHz, stereo out, always-on echo cancellation (read-in-docs, `media_advanced_controls.md`; blog says the same). Direction of arrival covers 180 degrees: 0 is left, pi/2 is front or back, pi is right (`media/audio_doa.py:3-9`). Front and back are not told apart.
- On a Wireless the daemon writes `~/.asoundrc` with a `dmix` sink and a `dsnoop` source named `reachymini_audio_sink` and `reachymini_audio_src` (`media/audio_utils.py:190-245`). `dsnoop` is how a second program can read the mic the daemon already holds. Capture uses `alsasrc device=reachymini_audio_src`, and if the USB card is missing the audio branch is skipped so video survives (`media_server.py:1461-1480`, `:1550-1590`).
- The daemon reads DoA in one thread, every 0.1 s, only while someone asked in the last 60 s, under one USB lock shared with audio-config writes (`abstract.py:1408-1480`). The comment states a DoA read is a blocking USB transfer with a retry handshake of up to 100 attempts. Rule for us: never read DoA on the motion or event-loop thread.
- XVF3800 tuning: 100+ named parameters in `media/audio_control_utils.py:46-132`; REST `POST /api/audio/config/apply` with `verify: true` and `GET /api/audio/config/parameter/{name}` (`routers/audio_config.py`). Each call opens and closes its own USB handle. That is the verified-write pattern our P25 wants.
- Sample rate is fixed at 16 kHz mono-mix stereo for both capture and playback (`audio_base.py:116-117`); 48 kHz playback is an open request ([#1579](https://github.com/pollen-robotics/reachy_mini/issues/1579)).
- `POST /api/media/wobbling/enable` starts an audio-reactive head wobble inside the daemon from the playback signal (`routers/media.py:149-180`). It is a daemon feature the stock conversation app uses; our host must reproduce it or bypass it (see the gst section for the algorithm's inputs).
- Audio problems with evidence:
  - Motor motion corrupts the mic for STT: [#1334](https://github.com/pollen-robotics/reachy_mini/issues/1334), open. Reporter A/B: wobble on versus off, whisper-large-v3-turbo, same speech; 30 of 30 clean captures with playback and no motion; antennas-only motion with no playback still breaks transcription; recovery 1 to 2 minutes after motion stops; noise floor up about 3.7 times, speech down about 2.5 times (measured by the reporter on a Wireless, daemon 1.9.0, board listed as Pi 5 in the report, so hardware match to a CM4 is unconfirmed). Suspected cause: the chip's adaptive stages learn motor noise. No fix from Pollen.
  - Zero PCM after hours on firmware 2.1.4 on a Lite, cured by a firmware `REBOOT` ([#1628](https://github.com/pollen-robotics/reachy_mini/issues/1628), open). Our P25 firmware floor of 2.1.4 is therefore not a guarantee.
  - USB hub and audio card vanish about 12 s after boot on one CM4 unit ([#904](https://github.com/pollen-robotics/reachy_mini/issues/904), closed).
  - `play_sound` blocks the caller about 1.1 s intermittently on the WebRTC backend ([#1436](https://github.com/pollen-robotics/reachy_mini/issues/1436), open, 40 to 130 ms normal, reporter-measured on 1.10.0 and 1.11.0). Use the local backend on the robot.
  - Mic buffers reach an app about 170 to 200 ms after capture because the record appsink holds them for the playback latency of 174 ms; one-line `sync=false` fix cuts the age to 20 to 40 ms median ([PR #1638](https://github.com/pollen-robotics/reachy_mini/pull/1638), open, author-measured on a Wireless, 1.15.1). This is a free turn-latency win if we read the mic ourselves.
- Pipeline resilience constants: restart up to 3 times per 60 s with a 1 s delay, then give up and release the hardware (`media_server.py:112-119`); mic reopen backoff 1 s up to 30 s (`:105-107`); ICE negotiation deadline 12 s (`:89`). Read-in-code.

### Camera path

- Wireless camera: Pi Camera 3 Wide (IMX708) through `libcamerasrc` at 1280x720 (pipeline as printed in the media-stack blog), H.264 from `v4l2h264enc` into `webrtcsink`, and a second branch to a local IPC socket `unixfdsink` at `/tmp/reachymini_camera_socket` capped at 10 fps for local clients (`media_server.py:100`, `:1259-1368`; docs say the cap keeps CPU low). The pre-tee caps pin I420 so the IPC branch really copies into FD-backed memory (`:1020-1040`).
- Cost: capture at full 1280x720 at 30 fps with no consumer used about 40% of a CM4 core and spun the fan ([#1277](https://github.com/pollen-robotics/reachy_mini/issues/1277), closed, reporter-measured, hardware encode only about 1.7%). The IPC cap and later releases addressed part of it; unknown how much on 1.16.0.
- Open accuracy bug: the 1280x720 camera model puts an off-center face 20 to 35% too far out, so tracking overshoots ([#1627](https://github.com/pollen-robotics/reachy_mini/issues/1627), open, reporter-measured). Wireless intrinsics were wrongly inherited from the Lite until [#1560](https://github.com/pollen-robotics/reachy_mini/issues/1560) (closed, 720p focal length about 828 px).
- Privacy cut (open PR [#1455](https://github.com/pollen-robotics/reachy_mini/pull/1455), author text, unmerged): mute the mics inside the audio chip (pin X0D30 plus routing to silence, so the faint echo residue becomes exact zeros), put the IMX708 in its solid-color test pattern (no CPU), `videobalance` as fallback, and never persist privacy across restart. Strong match for a MaiPai privacy switch.

### Transport and the conversation engine plan

- The daemon keeps a WebRTC session with a data channel for commands and an unordered `pose` channel pushed at about 30 Hz with a sequence number so clients drop stale frames (`media_server.py:2350-2490`, `abstract.py` pose seq comment). The blog says WebRTC replaced REST-only control for remote use; handshake goes through a Hugging Face Space central unless a client uses the robot's own signalling on 8443 (read-in-docs). Our plan entry P18 is about the LAN, so the central path does not apply.
- "From Python to JavaScript" (2026-09-30, read-in-docs through a summarizer): "The conversation engine is moving into the robot's daemon", exposed through the JS SDK for personalities, speech, interruption and transcripts; no date; the robot as "microphone in, speaker out" audio hub where the app owns the voice logic; autonomous JS execution on the robot not yet available. Open PR [#1625](https://github.com/pollen-robotics/reachy_mini/pull/1625) (2026-12-06) runs a JS "robot module" in a sandboxed Deno process on the robot with no phone or internet, which is the first code toward that plan.
- Stock voice chat in the mobile app talks to a hosted realtime backend (read-in-docs, software-stack blog: "a hosted service"); our brain half replaces that, so the daemon plan is a direction to watch, not a dependency.
- Test culture: the repo has `tests/unit_tests/` for the lifecycle (`test_backend_reset_to_sleep.py`, `test_backend_idle_reset.py`) and hardware tests under review (#1432). `AGENTS.md` and `CLAUDE.md` exist for coding agents. Code quality is high on comments about why (clock jumps, race conditions); weak on hardware health reporting.

### What to take, what to avoid

- ADOPT: the wake, sleep and idle-reset sequences and their predicate `Disabled AND at sleep pose`; `reset_to_sleep` from any state; the monotonic clock for every duration; DoA read on a cached background thread under one USB lock; verified XVF3800 writes; `dsnoop` so a second reader never fights the daemon.
- ADAPT: motion layering order (client target, tracking aim, speech offset, IK) as one mixer in our host; the 1.8 degree per tick tracking step and 2 s lost-face recenter; hardware error decoding but acting on it (stop motion, say so), which Pollen does not do.
- REJECT: HF OAuth, the central relay and PostHog telemetry. Do not run the stock daemon's telemetry on a MaiPai robot.
- WATCH: privacy mode PR, daemon wake word PR (openWakeWord-format models, about 15 ms per 80 ms frame on a CM4, about 93% of one speaker's "wake up" caught, 2 false wakes in about 25 minutes; author-measured; model license unclear per its own text), the engine-into-daemon move.

## pollen-robotics/reachy_mini_daemon_rs

What it is: the whole daemon rewritten in Rust with GStreamer pipelines as the control loop, one GLib main loop, a Python sidecar for app installs, HF sign-in and Wi-Fi. Apache-2.0 in `Cargo.toml` (no LICENSE file; the GitHub license field is empty). About 8,900 lines of Rust, 30 commits, pushed 2026-12-03, 1 star, no issues or PRs. Status line says it "runs a Wireless end to end, robot-tested" and is started by hand (read-in-docs, `README.md`).

### Measured numbers (author, Wireless CM4, own scripts, 2026-10-22 to 2026-10-26, `ARCHITECTURE.md:866-1015`)

| Scenario | Python daemon | Rust daemon |
|---|---|---|
| idle, motors off | 34.8% of a core, 187 MB RSS | 19.0%, 82 MB |
| awake, holding | 35.9%, 188 MB | 21.1%, 85 MB |
| head tracking on | 83.0%, 204 MB | 61.0%, 94 MB |
| WebRTC video viewer | 136.4%, 219 MB | 94.7%, 110 MB |
| conversation app listening | 48.8% (app 57.4%) | 29.1% (app 65.0%) |
| start to state running | 6.5 s (9.9 s first) | 0.5 s (0.7 s first) |
| install | 447 MB venv, 189 packages | 5.4 MB binary plus 27 MB ONNX Runtime |

A later run (2026-12, with a sidecar loaded) shows Rust idle at 20.8% and 220 MB because of the sidecar's 130 MB; the daemon alone is 61 to 89 MB. Python idle there was 37.0% and 179 MB. Face tracking costs 53 to 59% of a core on Rust and 88% on Python at 10 fps on the CM4 (`:1006-1012`, `:751`).

### Findings

- Timing design: motors, kinematics, moves and tracking are GStreamer elements on one shared clock, `reachymix` emits one 19-value target every 20 ms with the same precedence as `Backend._update` (`ARCHITECTURE.md:131-160`). Moves are sub-bins; "targets ignored while a move runs, a second move is a logged no-op" is kept from Python.
- It fixed things Python leaves open: write errors are non-fatal with a 1 s dead-man timer; the voltage and error register check runs one motor per tick (`:178-196`). The doc says this check "Rust doesn't have yet" in one place and lists it as done in another, so treat it as partial.
- The idle reset is reimplemented (`src/control/idle.rs`) with Python's 1.5 s grace and a 10 s cap at shutdown, but triggered by "no client" rather than the app lock (`:854-873`).
- Face tracking on the CM4 needs an ONNX Runtime shim because Debian's onnxinference loads a build that raises SIGILL on the CM4 (`README.md`); an XNNPACK build cut tracking from 47.8% to 41.2% of a core (`:1003-1005`). Lesson for a local wake word or vision model: test the ONNX Runtime build on the CM4 itself.
- Sound direction: its own pipeline at 10 Hz (20 Hz later) over a raw `usbfs` control transfer; speech leads the head only when no face has been seen for a second and a face always wins (`:937-955`). Python has no such lead.
- Wobble plus tracking at once: the test in the doc shows sway was 52 degrees measured on Python and 43 to 72 on Rust, and some runs kept moving 3 s after the voice (`:839-851`). That is what the layering looks like when it goes wrong.
- Risks listed by the author: `clocksync sync-to-first` on GStreamer 1.26, `webrtcsink` rebuild on `acquire` reusing :8443, bus read and write phase at the same 20 ms tick (`:1025-1035`).

### Take and avoid

- WATCH. Not for adoption: the robot image ships the Python daemon, our host talks to it, and the Rust daemon is unreleased and hand-started.
- ADAPT the measurements as our budget: on a CM4 the stock stack leaves about 130 to 180% of 400% in use with the conversation app and tracking running (Python 183.8% of one core of four, Rust 131.9%; measured by the author). Anything MaiPai Local runs on the robot (wake word, VAD, tracking) is on top of that.

## pollen-robotics/reachy_mini_gst

What it is: GStreamer elements that port the daemon's motion math: `reachymoveparse`, `reachygoto`, `reachyinterp` (resamples to a fixed 50 Hz grid with the Python player's maths), `reachyik`, `reachyfk`, `reachymix`, `reachyminisink` and `reachyminisrc` (motor bus, `mode` enabled or disabled, enabled pins goals to the present pose), `reachyimusrc` plus `reachymadgwick` (gain 0.033), `reachyfacetrack`, `yunettensordec`, `reachywobble` (every 50 ms hop, VAD plus loudness drive six oscillators into x, y, z, roll, pitch, yaw offsets) and a DoA source (read-in-docs, `README.md`; `Cargo.toml` says Apache-2.0, no LICENSE file). 30 commits, pushed 2026-12-03, no issues or PRs.

- Caps are plain little-endian float64 arrays: target is 19 values (4x4 pose, body yaw, 2 antennas), joints 9, IMU 7. Useful as a neutral wire shape for our HAL seam.
- `tests/wake_up.json` is the wake move as a recorded move generated from `GotoMove` by script: proof that wake is data, not code.
- `reachymix` documents a subtle rule: nothing is emitted while there is no target, because IK(FK(present)) is not the present joints, so sending the measured pose would move the head on torque-on (read-in-docs, daemon_rs `ARCHITECTURE.md:131-160`). Our host's `enable` path must pin to joints, not to a pose recomputed from FK.
- Verdict ADAPT (ideas only): the mixer rule above, the wobble algorithm's inputs (mono audio, 50 ms hop, six outputs), the 1 s dead-man for write errors. Avoid taking code into a Python host; the language and the GStreamer dependency do not fit our install size.

## pollen-robotics/reachy_mini_signalling

What it is: a Rust signalling server for webrtcsink on `:8443` (default `0.0.0.0:8443`) that registers the robot with a Hugging Face central Space by name and makes central's remote clients virtual peers (read-in-docs, `README.md`). Env: `SIGNALLING_ADDR`, `REACHY_CENTRAL_URL` (default a `hf.space` URL; empty disables it), `REACHY_DAEMON_URL`, `HF_TOKEN`. Apache-2.0 in `Cargo.toml`. Spike dated 2026-10-27; 8 commits; no issues or PRs.

- It replaces `central_signaling_relay.py` (2,331 lines in the Python SDK) for the Rust daemon. Python SDK clients on the LAN use the same `:8443` with the stock `webrtcsink` protocol.
- Risk: it listens on all interfaces with no authentication for LAN peers, and it carries an HF token to the central service if one is set. Our body must never run it and must not expose 8443.
- Verdict REJECT. Local control needs REST and `/ws/sdk` on loopback and the IPC camera socket; WebRTC adds nothing for a body that is on the robot.

## Pollen blog posts

All four read through a summarizer on 2026-12-09; numbers are what the post states and are marked claimed unless a test is described.

- [Eyes, ears, and a voice](https://huggingface.co/blog/pollen-robotics/reachy-mini-media-stack) (2026-06-10): about 100 ms glass-to-glass, measured by Pollen with an LED and photoresistor device on a Wireless over 5 GHz Wi-Fi with a Windows laptop and hardware H.264 decode. The pipeline the post prints is `libcamerasrc`, 1280x720 at 60 fps YUY2, `tee`, `v4l2h264enc`, `webrtcsink`; audio is `alsasrc device=reachymini_audio_src provide-clock=false`. Says the XVF3800 does AEC always and DoA covers 180 degrees. Open items it names: congestion control needs an unreleased patch; QUIC showed no gain. No CPU numbers. Take: `provide-clock=false` on the mic source; the DoA range limit.
- [One Protocol to Move Them All](https://pollen-robotics.com/reachy-mini/blog/webrtc/) (2026-09-30): one WebRTC link for audio, video and motor data; HF OAuth gates discovery; BLE for first-boot Wi-Fi; wire changes are additive only. Take: additive-only contracts and "unsupported commands resolve as unsupported, not hang" as an API rule. Reject: HF OAuth and the central.
- [A galaxy in your palm](https://pollen-robotics.com/reachy-mini/blog/software-stack/) (2026-09-30): mobile app is the main client; guided first wake-up checks mic, head and antennas, camera and speaker, then asks you to name the robot; personalities generated from one sentence; conversation backend is hosted. No boot sequence, update flow or on-robot versus cloud split is described. Matches experience-map rows for first wake-up; use it for behavior only.
- [From Python to JavaScript](https://pollen-robotics.com/reachy-mini/blog/from-python-to-js/) (2026-09-30): see the plan quote above. Also says JS apps cannot reach LAN services directly (CORS, mixed content) and a daemon-side fetch primitive tunneled over the robot link is planned. For us this means Pollen's own future daemon will hold a network client and a conversation engine; our version must keep every call on the home network.

## Cross-cutting lessons

1. The daemon is the single owner of the sound card and the motor bus. Every working design (stock apps, the Rust rewrite, our host) goes through it; every reported fight (orphan listeners, concurrent moves, second USB readers) is someone bypassing it.
2. Time must be monotonic. The CM4 has no real-time clock; wall time jumps at boot. Pollen fixed this three times (moves, HF sign-in, idle timers).
3. Health is under-reported. The daemon logs servo errors but exposes none of them, reads no battery and no heat; a robot can be "running" and limp. We must build the reader and the response (P24).
4. Motion noise is an audio problem. #1334 says the chip learns motor noise and suppresses speech for minutes. Any local STT plan must measure with the head moving, not still.
5. One writer, with a guard. Pollen added `MoveBusyError` after silent overlap; the daemon ignores `set_target` during a move; our single-writer rule (P09) is the same idea.
6. Semantics change between releases (app stop: sleep in 1.11, hold at zero pose in 1.14). Pin, and write a proof test for each rule we rely on, then rerun it on upgrade.
7. CPU budget on a CM4: the stock stack alone is 130 to 180% of 400% with conversation and tracking (author-measured). A wake word at 15 ms per 80 ms frame (author-measured) is affordable only if gated.

## Lessons catalog

Hardware column: "CM4" means the Wireless robot's Compute Module 4. "Applies" is CM4 body / MaiPai Local.

| id | kind | what happened | numbers (label) | symptom | root cause | workaround or fix, where | applies | plan |
|---|---|---|---|---|---|---|---|---|
| L-01-01 | PERF | Daemon control loop runs at 50 Hz with 5 retries | 50 Hz target, 1 s stats (read-in-code, `backend.py:70-79`) | Smooth motion; loop drops show as lower `mean_control_loop_frequency` | Design | Read the stat in `/api/daemon/status`; pass at or above 48 Hz | Yes / Yes | P09 |
| L-01-02 | BUG | One motor read failure for over 1 s stops the daemon | 1 s (read-in-code, `backend.py:282-296`) | Daemon restarts, robot goes limp mid-sentence | Hard raise on stale `last_alive` | Host must survive a daemon restart and re-enable without a snap; systemd restart 3 s (map HM09) | Yes / Yes | P20 |
| L-01-03 | RISK | Servo hardware errors are only logged | `shutdown_error: 52` bits 2,4,5; voltage bit not included (read-in-code) | Healthy API, robot does not move ([#1402](https://github.com/pollen-robotics/reachy_mini/issues/1402)) | Daemon never publishes the error register; sync-write has no ack | Read servo errors through the daemon log or a new read; stop motion and say so | Yes / Yes | P24 |
| L-01-04 | BUG | All nine servos latched input-voltage error on battery | 6.4 to 6.5 V read, limit 7.0 V (reporter-measured, 1.10.0 Wireless) | Silent torque loss for seconds or until `reboot()` per motor | Suspected supply transients; reporter retracted link to antenna stalls | `reboot()` per servo clears; daemon 1.15.0 adds a 6 V cap (#1566) | Yes / Yes | P24 |
| L-01-05 | RISK | Oversized first target after `enable_motors` from sleep can kill the daemon | Serial I/O recovered after 4 retries (reporter log, 1.10.0) | Port 8000 refuses for seconds, no motion | No target clamp ([#1430](https://github.com/pollen-robotics/reachy_mini/issues/1430)) | One `goto_target` to neutral over 1 s before streaming | Yes / Yes | P09, P12 |
| L-01-06 | WORKAROUND | `set_target` is ignored while a move runs | Reply `ignored`, `move_running` (`move.py:237-247`) | Targets sent during wake do nothing | Move guard | Keep our 2.2 s quiet window; catch `MoveBusyError` after 1.14 | Yes / Yes | P09, P12 |
| L-01-07 | LESSON | Moves use the monotonic clock because wall time jumps | CM4 has no RTC (read-in-code, `abstract.py:770-772`) | Move stalls or jumps at first boot | Clock sync during first move | Use `time.monotonic()` for all durations | Yes / Yes | P17 |
| L-01-08 | FIX | Wake stands down if already awake at init | Atol check on commanded targets (`abstract.py:1145-1170`) | No repeated chime on handoff | Predicate on targets not measured pose | Same predicate in our host | Yes / Yes | P12 |
| L-01-09 | LESSON | Sleep ends limp at the sleep pose by predicate `Disabled AND at sleep pose` | Radius 10 magic units (docs) | No double sleep on crash plus clean leave | One sleeper per path | Copy the predicate and 1.5 s grace | Yes / Yes | P12 |
| L-01-10 | BUG | Sleep landing is two steps | 1.7 to 1.9 mm drop at torque cut (reporter-measured, 1.12.0 Wireless, [#1478](https://github.com/pollen-robotics/reachy_mini/issues/1478)) | Small head dip after sleep | Passive settle after torque off | Accept; test pitch and z thresholds with margin | Yes / Yes | P12 |
| L-01-11 | BUG | Body yaw hunts after tracking | plus or minus 0.4 degrees at 3 Hz (reporter-measured, [#1479](https://github.com/pollen-robotics/reachy_mini/issues/1479)) | Continuous small wobble | Servo limit cycle, P gain 200 | Reporter: P 120 removes it (unconfirmed by Pollen) | Yes / Yes | P09 |
| L-01-12 | BUG | App stop behavior flipped between releases | Sleep 1.5 s later in 1.11 ([#1400](https://github.com/pollen-robotics/reachy_mini/issues/1400)); zero pose, motors on in 1.14 (#1488) | Robot sleeps or stays up after an app | Policy change | Pin and test the behavior; our host owns wake and sleep | Yes / Yes | P12 |
| L-01-13 | RISK | Disabled-mode motion commands succeed silently | Loop 49.5 Hz, 0 errors while limp (reporter, 1.9.0) | Robot "ignores" commands | By design ([#1306](https://github.com/pollen-robotics/reachy_mini/issues/1306)) | Check `motor_control_mode` before moving | Yes / Yes | P09, P20 |
| L-01-14 | RISK | Spurious CM4 reboots from GPIO23 noise under motor activity | Every 5 to 15 min at 10 to 12 Hz targets (reporter-measured, 1.7.1, [#1109](https://github.com/pollen-robotics/reachy_mini/issues/1109)) | Robot reboots during a voice loop | `gpio-shutdown-daemon` reads noise as a button | 200 ms debounce (#505) not enough; reporter disabled the service; check our image | Yes / Yes | P17, P24 |
| L-01-15 | PERF | Python daemon uses far more CPU and RAM than Rust | 34.8% vs 19.0% idle; 187 vs 82 MB (author-measured, CM4) | Warm fan, little headroom | Python overhead | Budget for the Python daemon in plans | Yes / Yes | P24 |
| L-01-16 | PERF | Face tracking cost on CM4 | 53 to 59% (Rust), 88% (Python), 10 fps (author-measured) | Hot robot while tracking | YuNet on CPU, one ONNX session | XNNPACK ONNX build saves about 6 points | Yes / Yes | P14, P23 |
| L-01-17 | PERF | Idle camera capture burns CPU | 40% of a core at 1280x720 at 30 fps, encode 1.7% (reporter-measured, [#1277](https://github.com/pollen-robotics/reachy_mini/issues/1277)) | Fan spins when idle | libcamera capture path | IPC feed capped at 10 fps (`media_server.py:100`); release camera when unused | Yes / Yes | P14 |
| L-01-18 | BUG | Face tracking aims past off-center faces | 20 to 35% too large off-center (reporter-measured, [#1627](https://github.com/pollen-robotics/reachy_mini/issues/1627)) | Head overshoots and returns | 1280x720 camera model wrong | Open; open PR #1629 matches faces by direction | Yes / Yes | P23 |
| L-01-19 | FIX | Wireless camera intrinsics were the Lite's | f about 828 px at 720p (reporter, closed [#1560](https://github.com/pollen-robotics/reachy_mini/issues/1560)) | Wrong look-at angles | Wrong calibration set | Fixed upstream; check our pin | Yes / Yes | P14 |
| L-01-20 | RISK | Motor noise destroys mic capture for STT | Noise floor 3.7x, speech 0.4x, recovery 1 to 2 min (reporter-measured, [#1334](https://github.com/pollen-robotics/reachy_mini/issues/1334)) | STT hallucinates or hears only first words | Suspected XVF3800 adaptive stages | None. Test STT with head moving; consider quiet-motion mode during listening | Yes (hardware board; Pi 5 listed in report) / Yes | P03, P05, P25 |
| L-01-21 | BUG | Mic gives zero PCM, fixed by chip reboot | 6 incidents in 2 days on firmware 2.1.4 (reporter, Lite, [#1628](https://github.com/pollen-robotics/reachy_mini/issues/1628)) | Robot deaf | Unknown | XVF3800 `REBOOT`; keep the silent-capture watchdog | Yes / Yes | P03, P25 |
| L-01-22 | BUG | USB hub and audio card drop 12 s after boot | One CM4 unit, kernel 6.12.62 (reporter, closed [#904](https://github.com/pollen-robotics/reachy_mini/issues/904)) | Speaker test 500, only HDMI listed | Hub or board fault | Hardware service; log at boot | Yes / Yes | P17 |
| L-01-23 | PERF | Mic buffers arrive late | 170 to 200 ms before, 20 to 40 ms after (author-measured, [PR #1638](https://github.com/pollen-robotics/reachy_mini/pull/1638), 1.15.1 Wireless) | Slower turn start | Record appsink `sync=true` holds buffer for playback latency of 174 ms | `sync=false` on record appsink | Yes / Yes | P03, PC1 |
| L-01-24 | PERF | `play_sound` blocks caller 1.1 s sometimes | 40 to 130 ms normal (reporter-measured, WebRTC backend, [#1436](https://github.com/pollen-robotics/reachy_mini/issues/1436)) | Motion loop freezes | Fixed daemon-side cost, unknown cause | Use the local backend; call off the motion thread | Yes / Yes | P01 |
| L-01-25 | BUG | Idle playbin replays a sound every 12,198 s | 12,198 s (read-in-docs, release 1.15.0, #1330) | Wake chime replays hours later | Playbin left in PLAYING | Fixed in 1.15.0; our 1.11.0 pin has it | Yes / Yes | P01 |
| L-01-26 | FIX | Barge-in left queued speech playing | (release 1.14.0, #1463, [#1462](https://github.com/pollen-robotics/reachy_mini/issues/1462)) | Robot speaks after being cut off | `clear_player()` did not flush mixer | Fixed in 1.14.0; check host workaround `client.py:307` | Yes / Yes | PC1, P06 |
| L-01-27 | BUG | `play_sound` freezes whole daemon with no audio card | 4 of 4 repro (reporter, [#1555](https://github.com/pollen-robotics/reachy_mini/issues/1555)) | Daemon stops answering | GStreamer wait, mockup sim | Open; do not call in sim without a card | No / Partial | P01 |
| L-01-28 | LESSON | Read DoA only on a background thread under one USB lock | 0.1 s poll, 60 s idle stop (read-in-code, `abstract.py:1408-1480`) | A DoA call can block up to 100 retries | Blocking USB control transfer | Copy the cache and lock pattern | Yes / Yes | P25 |
| L-01-29 | LESSON | Verified audio-config writes through a short-lived USB handle | `verify: true` default (`routers/audio_config.py`) | Silent partial config | USB writes can fail | Same pattern in our `audio_config.py` | Yes / Yes | P25 |
| L-01-30 | PERF | Rust daemon removes the Python start delay | 6.5 s vs 0.5 s (author-measured, CM4) | Slow first boot to ready | Python imports | Keep our host warm; do not import heavy modules at boot | Yes / Yes | P17 |
| L-01-31 | WORKAROUND | ONNX Runtime SIGILL on the CM4 | Debian build crashes (read-in-docs, daemon_rs README) | Face model never starts | Wrong ONNX Runtime build for the CPU | Shim or Pollen's `onnxruntime-cm4-xnnpack` | Yes / Yes | P04, P23 |
| L-01-32 | WORKAROUND | SDK 1.11.0 hard-pins onnxruntime 1.27.0, which mis-scores our wake word | 0.94 vs near zero (our measurement, `host/pyproject.toml:107`) | Wake word never fires, no error | Version pin | `[tool.uv]` override; SDK 1.16.0 widened the range (#1498) | Yes / Yes | P04 |
| L-01-33 | RISK | Telemetry on by default since 1.13.0 | PostHog EU (read-in-code, `telemetry.py:1-60`) | Outbound traffic from a home robot | Product choice | `REACHY_MINI_TELEMETRY=0` or `PUT /api/telemetry` | Yes / Yes | P19, P20 |
| L-01-34 | RISK | First OTA update can corrupt the daemon venv | Crash loop (reporter, open [#1251](https://github.com/pollen-robotics/reachy_mini/issues/1251)) | Dashboard gone, SSH only | Root-owned site-packages | Do not run the stock updater against our install | Yes / Yes | P19 |
| L-01-35 | RISK | Power loss during app install crash-loops the daemon | Reporter, open [#599](https://github.com/pollen-robotics/reachy_mini/issues/599) | Infinite restart | Venv half-written | Atomic installs; recovery path in P19 | Yes / Yes | P19, P20 |
| L-01-36 | LESSON | Clock jump broke first HF sign-in | Fix 1.15.1 (#1577) | First login fails, second works | Wall clock vs monotonic | Same rule as L-01-07 | Yes / Yes | P17 |
| L-01-37 | RISK | Daemon HTTP API was open to DNS rebinding and cross-site writes | Fixed in 1.12.0 (#1423) | Any web page on the LAN could move the robot | Unauthenticated API trusts the LAN | Host and origin checks; upgrade past 1.11.0 | Yes / Yes | P18, P20 |
| L-01-38 | LESSON | WebRTC data channel silently drops messages over 64 KiB | 20 s timeout (release 1.12.0) | Calls hang | SCTP limit | Chunk or avoid large payloads | N/A (no WebRTC) / No | None |
| L-01-39 | LESSON | Speech wobble runs inside the daemon from playback audio | 50 ms hop, six outputs (read-in-docs, gst README) | Head sways during speech | Daemon feature | Reproduce or call `/api/media/wobbling/enable`; see PC7 | Yes / Yes | PC7 |
| L-01-40 | LESSON | Wobble plus tracking can leave the head moving after speech | 3 s overrun in early runs (author-measured, daemon_rs) | Head twitch after the voice stops | Layers not quiesced | Quiesce wobble, offsets, tracking before scripted moves (`abstract.py:1280-1290`) | Yes / Yes | PC7, P13 |
| L-01-41 | LESSON | Privacy cut belongs inside the audio chip and the camera sensor | Chip mute pin plus routing; sensor test pattern (PR #1455, author text) | Apps cannot defeat it | Only point upstream of every reader | Copy design; never persist across restart | Yes / Yes | New (privacy) |
| L-01-42 | WORKAROUND | Daemon wake word on a CM4 is gated by the chip's speech flag | 15 ms per 80 ms frame; 93% caught; 2 false wakes in 25 min (author-measured, PR #1626) | Rare false wakes on short clicks | Embedding cost | Gate inference by speech flag, keep pre-roll | Yes / Yes | P04 |
| L-01-43 | RISK | Rust daemon's own hand-start and sidecar split | Not a systemd unit yet (daemon_rs README) | Not shippable today | Early status | WATCH only | N/A / No | None |
| L-01-44 | LESSON | Dead end: Placo gravity compensation and NN kinematics | NN engine removed 1.14.0; Rust daemon excludes Placo | None | Not needed for stock behavior | Use analytical engine | Yes / Yes | P09 |
| L-01-45 | LESSON | Wireless has no battery reading in the API | No field (open [#1398](https://github.com/pollen-robotics/reachy_mini/issues/1398)) | Cannot answer "how much battery" | Not exposed | Probe I2C ourselves, per P24 | Yes / Yes | P24 |

## Changes to our plan

- P09 Head and body movement: add "catch `MoveBusyError` and the `ignored` reply; send one interpolated goto to neutral before any streaming after `enable_motors`" (L-01-05, L-01-06). Proof: `bash scripts/verify.sh robot-motion` plus a test that streams `set_target` for 3 s from the sleep pose right after `enable`; pass if `/api/daemon/status` stays `running`, the port answers throughout and `mean_control_loop_frequency` stays at least 48 Hz.
- P12 Sleep and wake poses: adopt the predicate `Disabled AND at sleep pose`, the 1.5 s grace and `reset_to_sleep` from any state; record the app-stop behavior of the pinned SDK (L-01-09, L-01-12). Proof: kill the host mid-move with the head up; pass if within 10 s the robot is at the sleep pose with `motor_control_mode` `disabled` and exactly one sleep sound.
- P24 Hardware monitoring: add a servo error read (voltage, overheating, overload bits) with an action, not just a log; add a battery probe task (L-01-03, L-01-04, L-01-45). Proof: inject a faked `0x01` and a faked `0x20`; pass if motion stops within 2 s and one spoken line plays.
- P03 and P25 Audio: add a "mic quality while moving" check and a zero-PCM watchdog that reboots the XVF3800 through the verified `REBOOT` parameter (L-01-20, L-01-21). Proof: record 10 s of speech from a speaker at 1 m with antennas moving; pass if a local STT scores a word error rate within 10 points of the still-head recording; if not, add a "quiet motion while listening" row. Threshold is a proposal; no Pollen number exists.
- P03 and PC1 Turn-taking: read the mic with `sync=false` or confirm our reader does not wait for playback latency (L-01-23). Proof: median age of a pulled mic buffer at most 60 ms during playback; Pollen's measured 20 to 40 ms after the fix.
- P19 and P20 Updates and errors: set telemetry off at install (`REACHY_MINI_TELEMETRY=0` and `PUT /api/telemetry`); never run the stock updater over our wheel (L-01-33, L-01-34, L-01-35). Proof: `curl http://127.0.0.1:8000/api/telemetry` returns `"enabled": false`, and a packet capture over 10 minutes shows no connection to `eu.i.posthog.com`.
- SDK pin (new entry, P27): move the host from 1.11.0 to 1.16.0 only with a regression run of P01, P03, P09, P12 on the robot; check `client.py:307` `clear_player`, the `onnxruntime` override, the 6 V cap against `BUS_VOLTAGE_REFUSE_V`, and the host header check on loopback. Proof: `bash scripts/verify.sh robot-wake-sleep` five cycles and `robot-mic` pass on a robot running 1.16.0 with the pin changed.
- P23 Vision: before using the daemon's face tracking, fix or avoid the camera-model error at the picture edge (L-01-18). Proof: a still person at 12, 22 and 33 degrees off-center; pass if placed angle error is at most 10% at each.
- New entry, privacy switch (L-01-41): mic mute through the audio chip and the sensor test pattern, off at every restart. Proof: with the switch on, 5 s of capture is all zeros and a camera frame is one solid color; after a daemon restart the switch reads off.
