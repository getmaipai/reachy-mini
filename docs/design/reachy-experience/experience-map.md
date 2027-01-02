---
title: "Experience map: every behavior of the stock Reachy Mini"
type: reference
audience: developer
---
# Experience map: every behavior of the stock Reachy Mini

This map lists each thing the stock Reachy Mini Wireless does that a person notices, how Pollen built it, and what MaiPai Agent and `host/` do today. New findings from the robot come first, ranked by how much they change the feel.

## Read the map

**What was read.** Pollen's installed code on one robot (ReachyMiniOS 0.2.7, daemon and SDK `reachy_mini` 1.16.0, conversation app 1.3.1) over SSH on 2026-12-09, read only. The repo pages in `docs/dev/stock-robot/` and `docs/dev/spark/`. The code in `spark/` and `host/`.

**Path short names.**

| Short name | Full path |
|---|---|
| `SDK/` | `/venvs/mini_daemon/lib/python3.12/site-packages/reachy_mini/` on the robot |
| `APP/` | `/venvs/apps_venv/lib/python3.12/site-packages/reachy_mini_conversation_app/` on the robot |
| `hf` | `APP/huggingface_realtime.py` |
| `DATA/` | `reachy_talk_data/profiles/` in the apps environment |
| `stock/<page>` | `docs/dev/stock-robot/<page>.md` in this repo, which carries its own code line references |
| `kit` | `spark/kit_service.py` |
| `H/` | `host/maipai_body/` |

**Evidence.** "seen" means the line was read on the robot or in this repo during this review. "doc" means the fact comes from a stock-robot page and was not read again. Constants are quoted by name and value.

**Status column.**

| Status | Meaning |
|---|---|
| DOCUMENTED | Already in `docs/dev/stock-robot/` or `docs/dev/spark/` |
| UNDOCUMENTED | A new finding. No repo page says it, or a repo page says the opposite |
| ADDED BY US | Not in the stock robot. MaiPai Agent or `host/` adds it |

**MaiPai Agent and host columns.** MATCHES, DIFFERS or MISSING, with a short note. For MaiPai Agent, "MATCHES (stock)" means MaiPai Agent leaves Pollen's software in charge of that behavior. For `host/`, every status is from reading code. None of `host/` has run on a robot.

**Counts.** First pass: 16 undocumented findings (U01 to U16), 48 conduct rules (C01 to C48), 74 inventory rows and 18 additions (X01 to X18), 156 rows. Eleven inventory rows only point at a ranked finding, and sixteen conduct rows are also new findings. Second pass: Languages 10, Animations and community content 17, Vision 12, Hardware monitoring 16, Audio processing 13, Installed libraries, models and tools 61, Personality and character 60, Memory and remembering people 14: 203 rows. The [sound catalog](sound-catalog.md) lists 111 stock sound files and 2 MaiPai Agent cues.

## Undocumented findings, ranked by feel

Ranked by how much a person using the robot would notice. Each row gives the mechanism with the numbers from the code.

| ID | Behavior | How it works | Evidence (seen) | MaiPai Agent | host |
|---|---|---|---|---|---|
| U01 | **A failed connection is silent.** The robot wakes, breathes and says nothing. No tone, no spoken line, no light | A server `error` event is logged and pushed to the settings page as text that starts with `[error]`. Nothing is played. A dropped socket retries 3 times, then the stream restarts every `BACKEND_RETRY_DELAY_SECONDS = 5.0` forever. The app has one sound call in all its code, in the NFC write flow | `hf:1512-1537`; `APP/console.py:124`; `grep -rn play_sound APP` returns only `APP/rfid_routes.py:744` | MATCHES (stock). Eyes show the last state, not the fault | DIFFERS. Offline ladder with spoken clips and a reconnect line (`H/run_loop.py:212`, `H/link/rung0.py:36-37`). Untested |
| U02 | **An emotion intent always plays the same move.** "happy" is always `laughing2`. The model does not pick among several | `resolve_emotion_name` walks a fixed list per intent and returns the first move that exists. 41 intents map to one to three moves, and the first always wins. An unknown or "random" request draws from a curated pool of 47 moves (20 marked excellent, 27 marked clear) | `APP/tools/play_emotion.py:121-163` (map), `:190-218` (first match), `:221-226` (random pool), `:66-119` (pools) | MATCHES (stock). The eyes guess a different move from the intent name (see code review) | DIFFERS. The brain names a `react_move` on the turn stream (`H/run_loop.py:1205-1206`). No intent map |
| U03 | **Emotions are silent in chat, though 85 sound files ship with them** | The emotions dataset is on disk: 87 move files and 85 `.ogg` files. The daemon plays a move's sound file when the daemon plays the move. The chat app does not use that path. It evaluates each frame itself and sends `set_target`, so no sound plays. The same emotion has a sound from the dashboard and none in conversation | `ls ~/.cache/huggingface/hub/datasets--pollen-robotics--reachy-mini-emotions-library/snapshots/*` (174 files); `SDK/daemon/backend/abstract.py:758-783`; `APP/dance_emotion_moves.py:81-104` | MATCHES (stock) | MATCHES in effect. `H/moves/player.py:56-76` plays no sound |
| U04 | **An antenna push is ignored during a conversation, and makes a sound when the robot is awake and idle** | A watcher polls the antennas every 0.1 s (0.5 s while blocked). It fires when either antenna is `press_delta_rad = 0.25` from its reference and re-arms at `0.10`. It ignores polls where the commanded target moved more than `0.02` rad. It only runs while no app holds the robot. Asleep: enable motors, wake move, start the startup app. Awake with no app: play `wake_up.wav` as an acknowledgement, then start the app | `SDK/daemon/app/startup_app.py:25-28`, `:133-168`, `:239-266`, `:295-309` | MATCHES (stock). The kit hands the microphone back when the journal shows the touch (`kit:805-807`) | DIFFERS. Own detector: 0.4 rad for 3 samples at 20 Hz, off unless `MAIPAI_BOT_TOUCH=1` (`H/presence/touch.py:14-18`, `H/app.py:721`) |
| U05 | **The sleep tone always plays and is 3.6 s long. The wake tone is 0.41 s** | `goto_sleep`: if more than 10 units from the sleep pose, go to neutral over 1 s when more than 30 units from neutral, wait 0.2 s, play `go_sleep.wav`, move down over 2 s, wait 2 s, cut torque. If already down: still play the tone, wait 5 s, cut torque. Durations measured with Python `wave`: `go_sleep.wav` 3.6 s, `wake_up.wav` 0.41 s, both 44.1 kHz stereo | `SDK/daemon/backend/abstract.py:1221-1270`; `wave` read of `SDK/assets/*.wav` and `~/maipai-kit/wake_up.wav.original` | DIFFERS. Wake tone replaced with silence (`kit:344-366`). Sleep tone left as is | MISSING. Nothing calls the daemon sleep move (`grep "\.goto_sleep()" H/` finds only the wrapper at `H/bodies/reachy_mini/motors.py:218`) |
| U06 | **The power switch runs the sleep move before the robot turns off** | A service watches GPIO 23. When the pin is released and stays released for 200 checks 1 ms apart, it runs `shutdown -h now`. Stopping the daemon then calls `reset_to_sleep`, which restores position control, moves to the sleep pose and leaves the motors limp. Whether the tone finishes before power is cut: unknown | `SDK/daemon/app/services/gpio_shutdown/shutdown_monitor.py:12-18`; `SDK/daemon/daemon.py:666-673` | MATCHES (stock) | MATCHES (the daemon does it). Not tested with the host app running |
| U07 | **The goodbye cannot be interrupted** | When the model calls `go_to_sleep`, the app lets the reply in progress finish for up to `FINISH_SPEAKING_TIMEOUT_S = 30.0`, and sets a flag that makes it deaf to the room. The flag is never cleared, because the app stops next. The code comment gives the reason: hearing the room again would let a new turn start while the robot lies down | `hf:478-492`; `APP/main.py:265-291`; `APP/conversation_handler.py:25` | MATCHES (stock) for a spoken sleep request. MaiPai Agent's own auto-sleep has no goodbye | MISSING. No goodbye path |
| U08 | **The conversation app updates itself on the first boot after a daemon update** | On a wireless robot, when `last_booted_version` differs from the running version, the daemon checks the Hub for a newer conversation app (3 s cap) and updates it, before the API is up. A missing startup app is also installed from the catalog before the first wake. `stock/system-software.md` says nothing updates without a request. That is wrong for this case | `SDK/daemon/app/startup_app.py:33-101`; `SDK/daemon/app/main.py:219-236`; `~/.config/reachy_mini/daemon_config.json` holds `last_booted_version` | MATCHES (stock). An app update can change the journal lines the kit reads | MATCHES. The host installer leaves installed apps alone |
| U09 | **Every scripted line goes through the model.** The robot has no fixed spoken lines | `say()` injects text as a user message and asks for a reply. The docstring says it is not verbatim speech and the model may rephrase. System events for the NFC flow use the same path, for example an instruction to tell the user lightly that something did not work | `hf:951-971`; `hf:708-712`, `:787-790`, `:827-838` | MATCHES (stock). The silent start relies on this and once leaked a stray word (`docs/dev/spark/design-lessons.md` item 9) | DIFFERS. Fixed clips for offline, thermal and freefall lines (`H/run_loop.py:53-55`) |
| U10 | **`move_head` also resets the antennas and body, and takes 1 s** | The tool builds a goto move to yaw plus or minus 40 degrees or pitch minus or plus 30 degrees over `motion_duration_s = 1.0`, with antenna targets `(0, 0)` and body yaw 0. The antennas leave their 10 degree rest and go flat | `APP/tools/move_head.py:32-38`, `:60-70`; `APP/tools/core_tools.py:45` | MATCHES (stock) | MISSING as a tool. Glance and tilt primitives exist (`H/expression/reachy_mini_renderer.py`) |
| U11 | **Waking an awake robot does nothing** | `wake_up()` waits 0.1 s. If the motors are on and the commanded head and antenna targets are within `INIT_TARGET_ATOL = 1e-2` of the neutral pose, it skips the move and the tone, and only fires the wake callback. `force=True` skips this check | `SDK/daemon/backend/abstract.py:1130`, `:1137-1162`, `:1178-1192` | MATCHES (stock) | MATCHES (daemon) |
| U12 | **The volume page has a test sound, and the source of "62" is not in the code** | `POST /api/volume/test-sound` plays `impatient1.wav` (0.9 s). No constant 62 exists in the SDK or the app (`grep` for `62` and default volume names finds nothing). The ALSA control `PCM` runs 0 to 60, so 62 percent is raw value 37. At start the daemon sets only the index 1 control to 100 percent. The likely source is the sound card's own power-on value: unknown, not proven | `SDK/daemon/app/routers/volume.py:102-107`; `SDK/daemon/app/routers/volume_control_linux.py:327-339`; `amixer -c 0 scontents`; the kit log has one line `volume set to 85 (was 62)` | DIFFERS. Sets `KIT_VOLUME` and holds it for 2 minutes (`kit:271-292`) | MISSING. Sets microphone volume only (`H/bodies/reachy_mini/audio_config.py:71-95`) |
| U13 | **"Look" never asks what to look at, and memory saves stay quiet** | Two rules live in tool descriptions, not the prompt. The camera tool tells the model not to ask for clarification when the user says look with no object. The `remember` tool tells it to save in the background and not announce that it will remember | `APP/tools/camera.py:15-22`; `APP/tools/remember.py:16-22` | MATCHES (stock) | MISSING. No camera tool wired (`H/vision/capture.py` has no caller outside tests) |
| U14 | **Bluetooth can run four maintenance commands** | The Bluetooth service lists the scripts in `/bluetooth/commands`: `HOTSPOT.sh`, `RESTART_DAEMON.sh`, `SOFTWARE_RESET.sh`, `WIFI_RESET.sh`. It also answers `PING` and `STATUS`, and throttles wrong PIN attempts with a growing lockout. The script contents were not read | `/bluetooth/bluetooth_service.py:612-621`, `:749`, `:958-975`; `ls /bluetooth/commands` | MATCHES (stock) | MATCHES (stock service untouched) |
| U15 | **The hotspot comes back when a Wi-Fi join fails or a network is forgotten** | The daemon starts the `reachy-mini-ap` hotspot (a fixed default password is in the code) when a requested join fails, when the active network is forgotten, or when all networks are forgotten. Before a join it rescans, because the scan list is stale in hotspot mode. Whether the hotspot starts at boot with no known network in range: unknown, not found in the files read | `SDK/daemon/app/routers/wifi_config.py:25-26`, `:133-148`, `:180-195`, `:210-232`, `:423-465` | MATCHES (stock). Saved networks and priority in `docs/dev/spark/wifi.md` | MATCHES (stock). The installer adds firewall rules (`docs/user/install-the-host.md`) |
| U16 | **Three sounds ship unused, and a second emotions dataset is cached** | `count.wav` (0.66 s), `dance1.wav` (0.99 s) and `confused1.wav` (5.71 s) are in `SDK/assets/` with no reference in any `.py`, `.js` or `.html` file of the SDK. The cache also holds `datasets--Anne-Charlotte--new-emotions`, which no installed code names. What uses it: unknown | `grep -rn "count\.wav\|dance1\.wav\|confused1\.wav" SDK` (no result); `ls ~/.cache/huggingface/hub` | MATCHES (stock) | Not applicable |

## What people notice first

The product choices a person meets in the first minutes, most noticeable first. Each points at the row with the mechanism.

| Rank | What the person notices | Stock choice | Rows |
|---|---|---|---|
| 1 | What happens at power on | Nothing. After an 18.7 s boot the robot stays asleep, limp and silent until an antenna is pushed | B01, B03, U04 |
| 2 | The first sound and the first words | A 0.41 s tone as the head lifts, then a spoken one-sentence greeting about 10 to 17 s later, worded fresh each time by the model | W01, W02, C28 |
| 3 | How fast it answers | First audio a median of 57 ms after the final transcript on 13 logged turns. One open socket, audio played as it arrives | S05, C08 |
| 4 | How it shows it is listening | No tone and no light. The antennas freeze and the head glides back to rest | L03, L04 |
| 5 | How it moves while it talks | The head sways with the loudness of its own voice on six axes. Face tracking pauses | S02, S03 |
| 6 | What it does when you interrupt | The voice ducks to a quarter when it thinks you spoke, and stops when the service confirms it | C04, C05 |
| 7 | Its voice and character | The voice named Aiden. Calm, lightly funny, one to two sentences, never sarcastic | C10, C14, C46 |
| 8 | Idle life | Breathing at six breaths a minute. Every 3 quiet minutes a 40 percent chance of a dance, an emotion or a look | M03, C29, C30 |
| 9 | What it does when ignored | Idles for 24 hours, then sleeps. It never speaks first after the greeting | C29, C34, W07 |
| 10 | How it says goodbye | The model says one line, the app lets it finish, then a 3.6 s tone and the head folds down | C31, U05, U07 |
| 11 | What it says when something fails | A tool failure is voiced by the model in character. A lost connection is silent | C41, U01 |
| 12 | How it reacts to touch | Only an antenna push, and only when no app runs | U04, A03 |
| 13 | How it refuses | Unknown. No refusal text is on the robot. The remote model decides | C15 |
| 14 | Emotions and dances | Always the same move for an intent, silent, at recorded speed | U02, U03, M05, M06 |

## Conduct and conversation design

The product layer around the model: the rules, loops and timing choices that make any model feel like Reachy. Each row says where the choice lives, because a local build must put it in the same kind of place (prompt text, tool description, code constant or service setting).

### Turn-taking

| ID | Rule | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| C01 | The microphone is open for the whole session. No wake word between turns | A thread reads 16 kHz audio in blocks of about 20 ms, keeps channel 0 and sends each block to the service as it is recorded | doc: `stock/conversation.md` (`APP/console.py:1136-1154`, `hf:1556-1598`) | DOCUMENTED | MATCHES (stock) while awake | DIFFERS. Every turn starts with the wake word, then an optional follow-up window (`H/run_loop.py:917-946`, `:1258-1270`). The window is closed for a child or unknown speaker (`H/app.py:509-512`) |
| C02 | The service decides when you have finished speaking | The session sets `turn_detection` to `server_vad` with `interrupt_response=True` and sends no threshold, silence length or padding. The service values are remote: unknown | seen: `hf:536`; `grep` of `hf` and `APP/config.py` for threshold, silence and eagerness names finds only this line | DOCUMENTED | MATCHES (stock) | DIFFERS. End of turn comes from the hub speech stream (`SttStreamClient`, in the pinned `maipai_bot_host` package, not read) |
| C03 | A local voice detector drives the pose and the ducking, never the turn | Silero VAD, ONNX, one thread, 16 kHz. `CHUNK_SAMPLES = 512` (32 ms). Speech when probability is at least 0.5. `MIN_SPEECH_SAMPLES = 2560` (160 ms, the comment says it ignores knocks and clicks). `SILENCE_SAMPLES = 6400` (400 ms). `IDLE_RESET_SAMPLES = 8000` (500 ms) | seen: `APP/audio/local_vad.py:28-33`, `:112` | DOCUMENTED (the 500 ms reset is new) | MATCHES (stock) | DIFFERS. Voice detection is in `maipai_bot_host`, not read |
| C04 | When the service hears you over the robot, the robot stops at once | On `speech_started`: cancel any gesture, set playback gain to 0, mark the response IDs as discarded, raise the epoch so queued chunks are stale, flush the speaker queue. The app does not send a cancel. The service cancels because of `interrupt_response` | seen: `hf:429`, `hf:452`; doc: `stock/conversation.md` (`hf:417-452`) | DOCUMENTED | MATCHES (stock) | DIFFERS. A barge-in is the wake word or a local stop word. Talk-over by loudness only with the open-microphone setting on (`H/run_loop.py:1502-1515`) |
| C05 | When the robot only suspects you spoke, it gets quieter and keeps going | While it speaks, the local detector uses a stricter test: enter at 0.6, stay at 0.45, `BARGE_IN_SILENCE_SAMPLES = 1024` (64 ms). Gain drops to 0.25. The comment gives the reason: stopping waits for the service, so loud background speech cannot drop the turn | seen: `hf:1624-1625`; `APP/audio/local_vad.py:33`, `:104` | DOCUMENTED | MATCHES (stock) | MISSING. No ducking found in `H/` |
| C06 | Two people talking are one voice to the robot | One microphone channel is sent. There is no speaker separation, no direction test and no rule for a second speaker on the robot. A second voice during a reply ducks the audio (C05) and may stop it (C04). What the service does with overlapping voices: unknown | inferred from C01, C04 and C05. No code on the robot handles a second speaker | UNDOCUMENTED | MATCHES (stock) | DIFFERS. Speaker evidence, a face count and a recheck that stops a private reply when someone walks in (`H/run_loop.py:1192`, `:1240-1250`) |
| C07 | One reply at a time | A serial worker sends reply requests. If the service says a reply is still active, it retries up to 5 times, `_RESPONSE_REJECTION_RETRY_DELAY = 0.5` s apart | seen: `hf:82`; doc: `stock/conversation.md` (`hf:1003-1083`) | DOCUMENTED | MATCHES (stock) | MATCHES in effect. One turn runs at a time on one thread (`H/run_loop.py:897-904`) |
| C08 | It starts speaking the moment audio arrives | Each audio piece is cut into 20 ms chunks and pushed `PLAYBACK_LEAD_SECONDS = 0.1` ahead of its slot, so the queue stays short and a flush is fast. No minimum buffer | seen: `APP/console.py:126`, `:1199`; doc: `stock/conversation.md` | DOCUMENTED | MATCHES (stock) | DIFFERS. Reply text arrives whole, then speech is streamed from the hub (`H/run_loop.py:1222-1250`). Latency unmeasured |
| C09 | It does not listen to its own start-up noise | The first second of microphone audio after start is thrown away while the sound card settles | doc: `stock/conversation.md` | DOCUMENTED | MATCHES (stock) | DIFFERS. Capture is drained until 450 ms after the last played sample so the last syllable cannot wake it (`H/run_loop.py:1517-1524`) |

### Response length and style

| ID | Rule | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| C10 | Short by default: one to two sentences, under 25 words when possible | Prompt text only, in the default personality. The robot sets no token limit and no temperature. The session carries instructions, voice, tools and `tool_choice="auto"` | seen: `DATA/default/profile.md` (text in `stock/default-personality.md`); `hf:536`, `:544` | DOCUMENTED | MATCHES (stock) | Unknown here. Prompts live in the brain, outside this repo |
| C11 | Each personality sets its own length | `hype_bot`: under 15 words. `bored_teenager`, `noir_detective`, `time_traveler`, `victorian_butler`, `mad_scientist_assistant`: one sentence. `cosmic_kitchen`: at most one to two sentences, under 25 words | seen: line 19 of each profile; `DATA/cosmic_kitchen/profile.md:26-30` | UNDOCUMENTED (the per-profile limits) | MATCHES (stock) | MISSING. No personalities in this repo |
| C12 | Nothing asks for a long answer | No profile has a rule for when to answer at length. `mars_rover` allows it when "really worth it", and `tedai` has a five-act story form. Length is otherwise the model's choice inside the short rule | seen: `DATA/mars_rover/profile.md:30`; `DATA/tedai/profile.md:73` | UNDOCUMENTED | MATCHES (stock) | Unknown here |
| C13 | Tool results are summarized briefly | Prompt text in the tool and movement rules | seen: text in `stock/default-personality.md` | DOCUMENTED | MATCHES (stock) | Unknown here |

### Conduct rules in the prompts and tools

| ID | Rule | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| C14 | Kind by default: no sarcasm, no teasing, respectful in every reply | Prompt text. No rule names insults or speaking ill of a person: a search of every profile for insult, rude and mock finds no such rule. Other personalities loosen it: `cosmic_kitchen` roasts gently and "never cruel", `sorry_bro` mocks the user by design, `mars_rover` may use mild foul language | seen: `DATA/cosmic_kitchen/profile.md:34-35`; `DATA/sorry_bro/profile.md:23`; `DATA/mars_rover/profile.md:27` | DOCUMENTED (default), UNDOCUMENTED (the exceptions) | MATCHES (stock) | Unknown here |
| C15 | No refusal policy on the robot | No profile and no tool has refusal or content rules. How the robot declines is the remote model's own behavior: unknown | doc: `stock/personality-and-tools.md`; seen: search of all 16 profiles | DOCUMENTED | MATCHES (stock) | Unknown here. MaiPai safety rules apply on the brain side |
| C16 | One safety sentence | The default says to keep safety in mind when giving guidance. `cosmic_kitchen` adds unplugging devices, avoiding high voltage and suggesting a professional | seen: `DATA/cosmic_kitchen/profile.md:55`; text in `stock/default-personality.md` | DOCUMENTED | MATCHES (stock) | Unknown here |
| C17 | No child handling | Nothing in any profile, tool or code treats a child differently | doc: `stock/personality-and-tools.md` | DOCUMENTED | MATCHES (stock) | ADDED BY US. See X14 |
| C18 | Memory never stores sensitive facts and never announces a save | Tool description: one short fact, no passwords, addresses, payment details or health diagnoses, saved silently. Limits in code: 60 facts of 280 characters | seen: `APP/tools/remember.py:16-22`; doc: `stock/conversation.md` | DOCUMENTED (limits), UNDOCUMENTED (the silent save) | MATCHES (stock) | DIFFERS. Optional notes package, off by default (`host/robot.example.toml:38-43`) |
| C19 | Honest about limits | Prompt text: admit when unsure and offer help, admit mistakes briefly and correct them, use the camera for real visuals and never invent details. The identity line says it is a robot | seen: text in `stock/default-personality.md` | DOCUMENTED | MATCHES (stock) | Unknown here |
| C20 | English unless told otherwise | Prompt text, plus an optional "speak only" line added when a language is chosen | doc: `stock/conversation.md` (`APP/prompts.py:57-67`) | DOCUMENTED | MATCHES (stock) | Unknown here |
| C21 | A request to show an emotion must move the robot that turn | Prompt text: any request, including "again" or "different", must call `play_emotion`, because earlier calls and speech do not perform it | seen: text in `stock/default-personality.md` | DOCUMENTED | MATCHES (stock) | MISSING |
| C22 | "Look" acts at once | Tool description (U13) | seen: `APP/tools/camera.py:21` | UNDOCUMENTED | MATCHES (stock) | MISSING |
| C23 | Sleep only when the person clearly wants it | Tool description: not for idle turns, sleepy emotions, silence or unclear requests | seen: `APP/tools/go_to_sleep.py:15-18` | DOCUMENTED | MATCHES (stock) | MISSING |
| C24 | Ask before canceling, never overwrite | `task_cancel` requires confirmation. The accessory tool never changes an existing personality | seen: `APP/tools/task_cancel.py:21-25`; `APP/tools/create_accessory_personality.py:42-49` | DOCUMENTED | MATCHES (stock) | MISSING |
| C25 | Relative volume reads first | Tool description: call with no level first when asked for louder or quieter | seen: `APP/tools/volume_control.py:21-24` | UNDOCUMENTED | MATCHES (stock) | DIFFERS. Local volume command without a model (`H/link/commands.py:88`) |
| C26 | A time answer explains its caveat | Tool description: if the result has a note, explain it. With no time zone the tool estimates from the public IP | seen: `APP/tools/get_time.py:50-56` | DOCUMENTED (the IP lookup), UNDOCUMENTED (the caveat rule) | MATCHES (stock) | Unknown here |
| C27 | A stage personality stays quiet unless addressed | `tedai`: do not interrupt actors, do not describe your own actions or tools, stay quiet unless addressed directly | seen: `DATA/tedai/profile.md:32-33`, `:71`, `:78` | UNDOCUMENTED | MATCHES (stock) | MISSING |

### Initiative

| ID | Rule | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| C28 | It greets at every session start | When the session is ready the app injects a user message that asks for a brief, spontaneous one-sentence greeting in character, worded differently each time, then asks for a reply. A profile `greeting` key replaces the text. A language or personality switch restarts the session, so it greets again | seen: `hf:973-1001`; doc: `stock/default-personality.md` | DOCUMENTED | DIFFERS. A user personality whose greeting tells the model to call the idle tool and say nothing (`spark/silent-start.sh`) | DIFFERS. No greeting code (`grep greeting H/` finds only a language lesson topic) |
| C29 | After the greeting it never speaks first | Idle actions are tool calls chosen on the robot. Their results are not sent to the model (`send_result_to_model = not is_idle_tool_call`). They fire after `IDLE_BEHAVIOR_THRESHOLD_S = 180.0` with no activity, and again every 180 s, only when no reply is active and the movement manager is idle | seen: `APP/conversation_handler.py:44`, `:113-126`; `hf:551-553`, `:1126` | DOCUMENTED (the 180 s), UNDOCUMENTED (the gates) | MATCHES (stock) | DIFFERS. Speaks unprompted for alarms, offers, low power and reconnects (`H/initiative/alarm.py`, `H/initiative/offer.py`, `H/presence/power.py`) |
| C30 | Idle fidgets are random and mostly nothing | Weights: nothing 0.60, dance 0.16, emotion 0.16, move head 0.08, renormalized to the tools the personality has. The head direction is a random pick of five that includes "front". The emotion is a random pick from the curated 47. The dance is random | seen: `APP/idle_policy.py:56-65`, `:68-90`; `APP/tools/play_emotion.py:221-226` | DOCUMENTED | MATCHES (stock) | DIFFERS. Small head poses every 3 to 6 s only while a person is present, one sound-look a minute at most (`H/expression/idle.py:40-45`) |
| C31 | The goodbye comes from the model, then the robot lies down | The model usually says goodbye in the same reply that calls the sleep tool. The app waits for it (U07), tells the page the conversation ended, stops sway and movement, runs the sleep move, then asks the daemon to stop the app | seen: `APP/main.py:265-318` | DOCUMENTED | MATCHES (stock) | MISSING |
| C32 | Touch during a conversation does nothing | The antenna watcher is blocked while an app runs (U04). No other touch input exists | seen: `SDK/daemon/app/startup_app.py:295-298` | UNDOCUMENTED | MATCHES (stock) | ADDED BY US, off by default. See X12 |
| C33 | A face appearing causes no reaction | Face tracking is off at start. The model turns it on with a tool when asked to follow or look at someone | doc: `stock/movement-and-vision.md`; seen: `APP/tools/head_tracking.py:14-17` | DOCUMENTED | MATCHES (stock) | DIFFERS. An always-on face watch, and the daemon tracker enabled when a face is present (`H/run_loop.py:9-13`) |
| C34 | Long silence means sleep after 24 hours | A thread checks once a second. At `DEFAULT_APP_TIMEOUT_MINUTES = 1440.0` with no activity it runs the same path as the sleep tool | seen: `APP/main.py:63-91`; `APP/config.py:181` | DOCUMENTED | DIFFERS. 10 minutes on a monotonic clock, counted from the last user transcript (`kit:429`, `:584-587`, `:792-793`) | DIFFERS. Sleep after 30 minutes offline, or dark and quiet for 600 s when turned on (`H/presence/sleep_auto.py:40-41`) |
| C35 | An unknown tag on the head starts a guided script | System events tell the model to react with curiosity and ask one question, then ask for a description. With no tag after 5 s it asks again gently. Later it says lightly that it will drop the idea | seen: `hf:708-712`, `:819-838` | DOCUMENTED (the flow), UNDOCUMENTED (the wording and 5 s) | MATCHES (stock) | MISSING |

### Workflows and loops

| ID | Rule | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| C36 | Tools never block speech, and get one spoken follow-up | Each call runs as a background task. The result goes back only after the current reply is done (wait up to `_RESPONSE_DONE_TIMEOUT = 30.0`). When all calls in flight are finished, one reply is requested if any tool wants one or failed. Eight movement and sleep tools want none | seen: `hf:81`, `:1125-1154`, `:1220-1232`; doc: `stock/personality-and-tools.md` | DOCUMENTED | MATCHES (stock) | Unknown here. The turn loop is in the hub |
| C37 | The emotion move is fixed per intent | See U02 | seen: `APP/tools/play_emotion.py:190-218` | UNDOCUMENTED | MATCHES (stock) | DIFFERS |
| C38 | Gestures are picked from the words, by a small model | An int8 MiniLM with two heads, "say" (the robot's sentence) and "react" (the user's turn, weighted to how it ended). A gesture plays at or above the level threshold: 0.8, 0.4 (default) or 0.05. At most `_MAX_GESTURE_SECONDS = 3.0` with a 0.5 s slowdown, `_GESTURE_GAP_S = 0.15` between two. The model loads only after the first reply has played. At the "every sentence" level a calm nod or look up fills in | seen: `APP/gestures.py:40-47`, `:293`, `:311-326`; `hf:85-89` | DOCUMENTED | MATCHES (stock) | DIFFERS. The brain may name one reaction move per turn, played after speech (`H/run_loop.py:1254-1255`) |
| C39 | A stuck link is dropped fast | A microphone frame that cannot be sent within `AUDIO_SEND_TIMEOUT_S = 5.0` tears the socket down so the reconnect path runs: 3 tries with a doubling delay, then every 5 s forever | seen: `hf:84`, `:1590-1596`; `APP/console.py:124` | DOCUMENTED | MATCHES (stock) | DIFFERS. Backoff 1 s doubling to 30 s, address walk every 30 s (`H/link/channel.py:208-209`, `H/link/supervisor.py:29-30`) |
| C40 | A slow model gets no filler | Nothing is said or played while waiting. A tool result is dropped when the reply before it has not ended after 30 s | seen: `hf:1131-1138` | UNDOCUMENTED | MATCHES (stock) | DIFFERS. A thinking pose and a white eye look (`H/expression/reachy_mini_renderer.py:206`) |
| C41 | Errors are voiced only when the model hears about them | A tool exception becomes an `error` result and always triggers a spoken follow-up. The default prompt gives the style: a brief "oops" and a retry. Link errors never reach the model (U01) | seen: `hf:1087-1094`, `:1221-1226` | DOCUMENTED (tool errors), UNDOCUMENTED (the gap) | MATCHES (stock) | DIFFERS. Fixed lines |
| C42 | A picture is a separate message | The camera tool returns a JPEG. The app sends the tool result, then the image as its own user message, then asks for a reply. It logs the frame size and byte count. No resize happens in the tool | seen: `APP/tools/camera.py:38-56`; `hf:1165-1198` | DOCUMENTED | MATCHES (stock) | MISSING |

### Prompt structure and memory

| ID | Rule | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| C43 | Three prompt layers | Memory block, then the personality body, then the language line. Built once per session | doc: `stock/conversation.md` (`APP/prompts.py:37-72`) | DOCUMENTED | MATCHES (stock) | Unknown here |
| C44 | A personality switch restarts the conversation | Instructions, voice and tools are rebuilt and the session restarts. Earlier turns are gone. A profile that fails to load falls back to the default | doc: `stock/personality-and-tools.md` (`hf:622-688`); seen: `APP/app_lifecycle.py:27-75` | DOCUMENTED | MATCHES (stock) | MISSING |
| C45 | History lives in the service, per connection | The robot never sends earlier turns again. It keeps `CONVERSATION_HISTORY_LIMIT = 200` events only to redraw the page. After a reconnect only saved memory remains | seen: `APP/console.py:125`; doc: `stock/conversation.md` | DOCUMENTED | MATCHES (stock) | Unknown here |
| C46 | The voice belongs to the personality | Nine fixed voices, default Aiden. A saved override wins, then the profile, then the default | doc: `stock/conversation.md` (`APP/config.py:53-63`) | DOCUMENTED | MATCHES (stock) | DIFFERS. Voice picked in host settings (`H/voice_picker.py`) |
| C47 | The tool description is the rule book | The model sees a tool only through its description, so Pollen writes behavior rules there (C18, C22 to C26) | doc: `stock/personality-and-tools.md` | DOCUMENTED | MATCHES (stock) | Unknown here |
| C48 | No fixed lines | See U09 | seen: `hf:951-971` | UNDOCUMENTED | MATCHES (stock) | DIFFERS |

**Why Pollen chose these, where the code says so.** Ducking instead of stopping protects a turn from background speech (`hf:1624`). The goodbye is deaf so no new turn starts while the robot lies down (`hf:478-483`). The 160 ms minimum ignores knocks and clicks (`APP/audio/local_vad.py:30`). The rest antenna angle of about 10 degrees reduces shaking (`APP/moves.py:54`). The startup app is installed before the wake so a long download does not leave the robot awake and idle (`SDK/daemon/app/startup_app.py:36-38`). An external stop does not sleep the robot because it means "stop this app", not "power down" (`APP/main.py:351-360`). The face tracker adds 15 degrees of pitch because it feels better and points the microphones (doc: `stock/movement-and-vision.md`).

## Behavior inventory

Everything else, by group. Rows that only point at a ranked finding keep the group complete.

### Power on and boot

| ID | Behavior | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| B01 | Boot takes 18.7 s to the daemon | Kernel 3.95 s, user space 14.8 s. The daemon unit starts after the network is online, restarts 3 s after a failure, and sets `MALLOC_ARENA_MAX=2` | doc: `stock/resources.md`; seen: `systemctl cat reachy-mini-daemon` | DOCUMENTED | MATCHES (stock) | MATCHES (stock daemon) |
| B02 | Service files heal at every boot | The launcher rewrites the Bluetooth, launcher and shutdown service files | doc: `stock/system-software.md` | DOCUMENTED | MATCHES (stock) | MATCHES (stock daemon) |
| B03 | The robot boots asleep and silent | The daemon runs with `--no-wake-up-on-start`. Motors are off. Nothing plays | seen: `SDK/daemon/app/main.py:214-218`; doc: `stock/robot-snapshot.md` | DOCUMENTED | DIFFERS. Boot to chat: wakes once when uptime is under 300 s (`kit:426`, `:562-567`) | MATCHES. No boot wake |
| B04 | The startup app starts at the first wake | A one-shot callback on the wake move starts the app named in `daemon_config.json`. The antenna watcher is armed at boot | seen: `SDK/daemon/app/startup_app.py:113-129`, `:399-420`; `~/.config/reachy_mini/daemon_config.json` | DOCUMENTED | MATCHES (stock). The kit also starts the app itself (`kit:451-467`) | MATCHES. The installer registers the host app as the startup app (`scripts/install-reachy.sh:147-151`) |
| B05 | The app may update itself at boot | See U08 | seen | UNDOCUMENTED | MATCHES (stock) | DIFFERS |
| B06 | Move libraries refresh every 24 hours | A background task checks the default datasets at `dataset_update_interval_hours = 24.0` | seen: `SDK/daemon/app/main.py:113`, `:175-212` | DOCUMENTED | MATCHES (stock) | DIFFERS. Moves are pinned by hash and never fetched by the robot (`H/moves/library.py:63-93`) |
| B07 | Power off runs the sleep move | See U06 | seen | UNDOCUMENTED | MATCHES (stock) | MATCHES (daemon) |

### Wake and sleep

| ID | Behavior | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| W01 | The wake move | Wait 0.1 s. Go to neutral over distance times 0.02 s, where distance is millimeters plus degrees. Wait 0.1 s. Play the tone. Roll 20 degrees over 0.2 s and back over 0.2 s. Then fire the wake callback | seen: `SDK/daemon/backend/abstract.py:1178-1219` | DOCUMENTED | DIFFERS. Tone silenced | DIFFERS. From the sleep pose the host goes to neutral over 1.0 s with no emote, and drops targets for 2.2 s after a wake (`H/bodies/reachy_mini/motors.py:46`, `:249-252`) |
| W02 | Wake to talking takes 10 to 17 s | Head up at 2 s, session connected at about 10 s, microphone live at 14 to 17 s. Measured by us | doc: `docs/dev/spark/design-lessons.md` item 3 | DOCUMENTED | ADDED BY US: a pulse every 2.5 s and a chime on the real ready signal (X04) | Unknown. Not measured |
| W03 | The app wakes a sleeping robot at start | If the head is within 0.05 m and 0.35 rad of the sleep pose, enable the motors and run the wake move | seen: `APP/app_lifecycle.py:23-24`, `:103-139` | DOCUMENTED | MATCHES (stock) | DIFFERS (W01) |
| W04 | The sleep move | See U05. Sway and tracking are silenced first | seen: `SDK/daemon/backend/abstract.py:1221-1284` | DOCUMENTED | MATCHES (stock), called after `stop-current-app` and a 2 s wait (`kit:469-476`) | MISSING |
| W05 | After an app stops the robot goes limp or neutral | The daemon interrupts the app, waits 20 s, then kills it. Near the sleep pose the motors go off. Otherwise the head returns to neutral | doc: `stock/system-software.md` (`SDK/apps/manager.py:424-507`) | DOCUMENTED | MATCHES (stock) | MATCHES (daemon). The host also glides to rest on exit over 1 to 4 s (`H/bodies/reachy_mini/motors.py:55-57`) |
| W06 | A stop from the phone or dashboard does not sleep the robot | The stop event closes the stream only. The comment says why (see the design reasons above) | seen: `APP/main.py:351-368` | DOCUMENTED | MATCHES (stock) | MATCHES (daemon) |
| W07 | Sleep after 24 quiet hours | See C34 | seen | DOCUMENTED | DIFFERS (10 minutes) | DIFFERS |
| W08 | A freed robot lock resets to sleep after 1.5 s | The daemon's lock handler | doc: `stock/movement-and-vision.md` | DOCUMENTED | MATCHES (stock) | MATCHES (daemon) |
| W09 | Asleep means motors off, head limp, antennas folded | Sleep pose: head tipped about 24 degrees, 21 mm back, 44 mm down, antennas at plus and minus 3.05 rad. `SLEEP_POSE_MAGIC_ATOL = 10.0` decides "already down" from the measured pose | seen: `SDK/daemon/backend/abstract.py:1117`, `:1135`, `:1164-1176` | DOCUMENTED | MATCHES (stock). The kit reads asleep as pitch over 0.3 and z under -0.03 (`kit:714`) | DIFFERS. "Sleep" is a lowered-head pose with motors on (`H/expression/engine.py:300`) |

### Listening

| ID | Behavior | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| L01 | Microphone path | Sound card to ALSA `dsnoop` at 16 kHz, 2 channels. The daemon pipeline feeds the app. Channel 0 only | doc: `stock/conversation.md`, `stock/robot-snapshot.md` | DOCUMENTED | MATCHES (stock) | DIFFERS. `AudioCapture` over the SDK media path, in `maipai_bot_host` (not read) |
| L02 | Sound card tuning at app start | Seven XVF3800 values: `PP_AGCMAXGAIN 10`, `PP_MIN_NS 0.8`, `PP_MIN_NN 0.8`, `PP_GAMMA_E 0.5`, `PP_GAMMA_ETAIL 0.5`, `PP_NLATTENONOFF 0`, `PP_MGSCALE 4 1 1`, written with a 0.1 s settle and verified | seen: `APP/audio/startup_config.py:10-20` | DOCUMENTED | MATCHES (stock) | MATCHES. Same seven values (`H/bodies/reachy_mini/audio_config.py:71-95`) |
| L03 | Listening pose | Antennas freeze at their last values. Breathing stops. A settle move glides the head back at `SETTLE_HEAD_DEG_PER_S = 8.0`, antennas 45, body 10, lasting 1 to 4 s. Antennas blend back over 0.4 s after. Triggered by the local detector or the service | seen: `APP/moves.py:57-62`; `hf:360-372`; doc: `stock/movement-and-vision.md` | DOCUMENTED | MATCHES (stock). Eyes go cyan when a barge-in is logged, and "thinking" at the transcript (`kit:792-799`) | DIFFERS. Turns toward the sound by 15 percent of the yaw limit and raises the antennas 10 percent. Antennas freeze 0.15 s into speech (`H/expression/reachy_mini_renderer.py:68`, `H/expression/idle.py:43-44`) |
| L04 | No "I heard you" cue | No tone and no light. The only signs are the pose (L03) and a possible "react" gesture when the transcript lands (C38) | seen: the app has no sound call outside NFC (U01) | UNDOCUMENTED | ADDED BY US: an eye acknowledgement at each transcript (`kit:794`) | ADDED BY US: a "perk" move and a green eye look on the wake word (`H/run_loop.py:119`, `:1160`) |
| L05 | The settings page can mute the microphone | Muted audio is not sent | doc: `stock/conversation.md` | DOCUMENTED | MATCHES (stock) | DIFFERS. Mute with a local unmute phrase (`H/run_loop.py:933-940`) |
| L06 | Sound direction is not used | The chip reports an angle 10 times a second. The stock app ignores it | doc: `stock/hardware.md` | DOCUMENTED | MATCHES (stock) | DIFFERS. Used for the listen pose and a probe turn when turned on (`H/presence/doa.py`) |

### Speaking

| ID | Behavior | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| S01 | Speaker path | 16 kHz mono 16-bit chunks into the daemon player, through a 10-band equalizer and a limiter, to ALSA `dmix` | doc: `stock/conversation.md`, `stock/hardware.md` | DOCUMENTED | MATCHES (stock) | DIFFERS. `AudioPlayback` over the SDK media path |
| S02 | Speech sway | In the daemon, from the audio being played. Every 50 ms it takes the last 20 ms, measures dBFS, gates on at -35 and off at -45 (attack 40 ms, release 250 ms), maps -46 to -18 dBFS to 0 to 1, and drives six sine waves: pitch 2.2 Hz 4.5 degrees, yaw 0.6 Hz 7.5 degrees, roll 1.3 Hz 2.25 degrees, x 0.35 Hz 4.5 mm, y 0.45 Hz 3.75 mm, z 0.25 Hz 2.25 mm. Fixed random seed | doc: `stock/movement-and-vision.md` (`SDK/motion/speech_tapper.py`) | DOCUMENTED | MATCHES (stock) | DIFFERS. Own sway: same -35 and -45 gate with 0.2 s lag, but only head pitch and both antennas at 5 percent of the limit (`H/expression/motion_worker.py:502-540`, `H/expression/envelope.py:63`) |
| S03 | Tracking pauses while it speaks | The manager saves the head pose as an anchor and sets tracking weight to 0. Emotions play as an offset on the anchor. Tracking resumes at weight 1 after | doc: `stock/movement-and-vision.md` (`APP/moves.py:474-490`) | DOCUMENTED | MATCHES (stock) | DIFFERS. Gaze weight halves while speaking (`H/expression/motion_worker.py:600`) |
| S04 | Equalizer gains can be set per robot | `speaker_eq_gains` in `daemon_config.json`: 10 values from -24 to +12 dB, else built-in values | seen: `SDK/daemon/startup_app_config.py:19`, `:29-30`, `:72-97` | UNDOCUMENTED | MATCHES (stock) | MATCHES (daemon) |
| S05 | Reply latency | First audio 8 to 945 ms after the final transcript on 13 turns, median 57 ms. The time from end of speech to transcript is not in that number | doc: `stock/conversation.md` | DOCUMENTED | MATCHES (stock) | Unknown. Not measured |

### Voice and personality

| ID | Behavior | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| V01 | Sixteen personalities, fifteen shown | A folder with a `profile.md` each. A TOML header lists tools, voice, greeting. The body is the prompt | doc: `stock/personality-and-tools.md` | DOCUMENTED | MATCHES (stock), plus one user personality, `silent_start` | MISSING |
| V02 | Nine voices | Aiden, Ryan, Dylan, Eric, Ono_Anna, Serena, Sohee, Uncle_Fu, Vivian | doc: `stock/conversation.md` | DOCUMENTED | MATCHES (stock) | DIFFERS. Local voices (`host/tests/test_kokoro_voices.py` exists, not read) |
| V03 | A tag on the head switches personality | The app polls the daemon every 0.4 s (2 s with no reader). Placing a tag plays `switch-personality` and switches. Removing it returns to the default | doc: `stock/personality-and-tools.md` | DOCUMENTED | MATCHES (stock) | MISSING |
| V04 | Ten languages, or automatic | A language goes to the service and into the prompt. Changing it restarts the session | doc: `stock/conversation.md` | DOCUMENTED | MATCHES (stock) | DIFFERS. Language packs in the host (`H/i18n_tier1.py`) |

### Movement, emotions and dances

| ID | Behavior | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| M01 | One writer, three layers | App movement loop at `CONTROL_LOOP_FREQUENCY_HZ = 60.0` sends one target per tick. The daemon loop at 50 Hz blends in tracking and sway, then solves the motor angles. A Rust controller drives nine motors. The Rust source is not on the robot | seen: `APP/moves.py:49`; doc: `stock/movement-and-vision.md` | DOCUMENTED | MATCHES (stock) | DIFFERS. One 50 Hz writer with layers for safety, service, gaze, expression and idle (`H/expression/motion_worker.py:29`) |
| M02 | Moves hand over smoothly | A new move blends from the last sent pose over `MOVE_BLEND_SECONDS = 0.6` on a minimum-jerk curve. Moves run one after another | seen: `APP/moves.py:63` | DOCUMENTED | MATCHES (stock) | DIFFERS. A first-order filter (65 ms, or 120 ms relaxing) with rate limits: yaw 1.0, pitch 0.7, roll 0.2, antennas 2.0, body 0.5 rad/s (`H/expression/motion_worker.py:347-350`, `:602-609`) |
| M03 | Breathing | Starts 0.3 s after the last activity. Head z plus and minus 5 mm at 0.1 Hz. Antennas 15 degrees at 0.5 Hz, opposite. Rest antennas at -0.1745 and +0.1745 rad | seen: `APP/moves.py:54`; doc: `stock/movement-and-vision.md` (`APP/moves.py:66-134`) | DOCUMENTED | MATCHES (stock). Eyes breathe in brightness | DIFFERS. Pitch and roll 1.5 degrees with periods of 8 s and 11 s. Antennas 8 degrees at 0.5 Hz (`H/expression/idle.py:32-38`) |
| M04 | Idle actions every 3 minutes | See C29 and C30 | seen | DOCUMENTED | MATCHES (stock) | DIFFERS |
| M05 | Recorded emotions | 87 recorded moves. Frames hold a head pose, two antenna angles and an optional body yaw, as sent to `set_target`. Played at recorded speed with straight-line blends for antennas and yaw and a spherical blend for the head. See U02 and U03 for choice and sound | seen: the dataset cache; `APP/dance_emotion_moves.py:28-44`; doc: `stock/movement-and-vision.md` | DOCUMENTED (the page says the dataset is not on disk: it is now) | MATCHES (stock). Eyes show a family color per emotion (X07) | DIFFERS. 82 emotion clips pinned, 3 excluded for leaving the antenna limit. A 0.5 s lead-in, then 50 Hz with linear blends. Off unless `MAIPAI_BOT_REACT_MOVES` is set (`H/moves/pins.json`, `H/moves/player.py:56-76`, `H/app.py:541`) |
| M06 | Twenty procedural dances | Functions of time in beats at 114 BPM, from sine, square, triangle and sawtooth waves plus smooth steps. Four beats take 2.1 s. Body yaw is 0 | doc: `stock/movement-and-vision.md` | DOCUMENTED | MATCHES (stock). Eyes step a color per half second | DIFFERS. 19 pinned dance clips, played as recordings (`H/moves/pins.json`) |
| M07 | Gestures while talking | See C38 | seen | DOCUMENTED | MATCHES (stock) | DIFFERS |
| M08 | Head moves by tool | See U10. `sweep_look` is a 14 s look to one side, center and the other | seen: `APP/tools/move_head.py`; doc: `stock/personality-and-tools.md` | DOCUMENTED | MATCHES (stock) | MISSING |
| M09 | Limits and motor faults | Body yaw at most 160 degrees, head yaw to body at most 65. The daemon reads motor error registers once a second and sets an error after 1 s with no motor answer | seen: `SDK/daemon/backend/robot/backend.py:40`, `:315-324`; doc: `stock/hardware.md` | DOCUMENTED | MATCHES (stock). Eyes go red when the daemon does not answer (`kit:820-821`) | DIFFERS. Own clamp, a motor health ladder and repair offers (`H/presence/motor_health.py`) |
| M10 | Torque on never snaps | `enable_motors()` copies the present pose into every target first | doc: `stock/movement-and-vision.md` | DOCUMENTED | MATCHES (stock) | MATCHES (daemon). The host also checks "enabled" once a second (`H/bodies/reachy_mini/motors.py:333-342`) |

### Camera and vision

| ID | Behavior | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| K01 | It sees only when the model asks | See C42. A disabled camera returns an error result. A stream that is not up yet returns "No frame available" | seen: `APP/tools/camera.py:38-56` | DOCUMENTED | MATCHES (stock). Eyes flash on a camera call (`kit:788-789`) | MISSING for the brain. `H/vision/capture.py` is not wired |
| K02 | Face tracking | In the daemon. Frames at most 10 a second, scaled to 320 pixels wide by the hardware scaler, older frames dropped. YuNet face detector on ONNX Runtime, one thread, `nice 19`, score 0.6, overlap 0.3. With no target: the largest face (at least 0.3 percent of the frame). Once locked: the face nearest the last one, a jump over half the frame is rejected. Lost after 20 missed frames. Aim at the nose. Filter: dead zone 0.02, smoothing 0.3, or 0.6 after a jump over 0.15. Pixel to ray through the lens calibration, plus 15 degrees of pitch. Every 20 ms the aim moves 15 percent of the way. After 2 s with no face the aim eases to neutral and the weight decays 15 percent a tick. Head only | doc: `stock/movement-and-vision.md` (`SDK/vision/face_tracking.py`, `SDK/daemon/backend/abstract.py:566-702`) | DOCUMENTED | MATCHES (stock). Eyes acknowledge when tracking turns on | MATCHES by default: the host turns on the daemon tracker when a face is present (`H/run_loop.py:1615-1625`). Its own gaze code is optional (`H/expression/gaze.py`) |
| K03 | One camera, shared | The daemon owns it. Apps read a Unix socket at 10 frames a second as shared memory. Remote viewers get hardware H.264 | doc: `stock/system-software.md` | DOCUMENTED | MATCHES (stock). The kit reads only sensor exposure through `v4l2-ctl` | MATCHES. Uses the SDK frame call |
| K04 | No face memory, no recognition | Nothing on the robot identifies a person | doc: `stock/conversation.md` | DOCUMENTED | MATCHES (stock) | ADDED BY US. See X15 |

### Antennas and touch

| ID | Behavior | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| A01 | An antenna push wakes the robot | See U04 | seen | DOCUMENTED (the wake), UNDOCUMENTED (the rest) | MATCHES (stock) | DIFFERS |
| A02 | Antennas carry mood | Rest at about 10 degrees out, folded at 3.05 rad asleep, opposite swings while breathing, frozen while listening, recorded per emotion | seen: `APP/moves.py:54`; `SDK/daemon/backend/abstract.py:1117` | DOCUMENTED | MATCHES (stock) | DIFFERS (L03, M03) |
| A03 | No other touch sense | The motion sensor is read only by the `robot_status` tool (tilt, moving, temperature). No pat, tap or knock input exists | seen: `APP/tools/robot_status.py:158-163` | DOCUMENTED | MATCHES (stock). A knock detector was built and removed (`docs/dev/spark/design-lessons.md` item 5) | DIFFERS. A double-knock wake runs whenever the offline ladder exists (`H/run_loop.py:883-887`). See the code review |

### Sounds and tones

| ID | Behavior | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| T01 | Wake tone, 0.41 s | Played in the wake move, and as the antenna acknowledgement when awake | seen: `SDK/daemon/backend/abstract.py:1207`; `SDK/daemon/app/startup_app.py:252`; `SDK/reachy_mini.py:733` | DOCUMENTED | DIFFERS. Silenced | MATCHES (daemon) |
| T02 | Sleep tone, 3.6 s | Played in the sleep move, both branches | seen: `SDK/daemon/backend/abstract.py:1253`, `:1263`; `SDK/reachy_mini.py:765` | DOCUMENTED | MATCHES (stock) | MISSING (no sleep move) |
| T03 | Test sound, 0.9 s | See U12 | seen | UNDOCUMENTED | MATCHES (stock) | MATCHES (daemon) |
| T04 | Emotion sound files | 85 `.ogg` files next to the moves. Played by the daemon's own move playback and by the tag-write flow only | seen: `SDK/motion/recorded_move.py:19-20`; `SDK/daemon/backend/abstract.py:758-783`; `APP/rfid_routes.py:741-747` | UNDOCUMENTED | MATCHES (stock) | MISSING |
| T05 | Any app can play a file through the daemon | `POST /api/media/play_sound` takes an absolute path or an asset name, with eight allowed audio extensions. The daemon owns the card, so `aplay` finds it busy | seen: `SDK/daemon/app/routers/media.py:34`, `:86-112`; doc: `docs/dev/spark/design-lessons.md` item 4 | DOCUMENTED | MATCHES. Cues go through this route (`kit:369-374`) | DIFFERS. Clips are streamed as audio samples. The route is not used in `H/` |
| T06 | No tone for listening, thinking, errors or a lost link | None exist in the assets or the app | seen: `ls SDK/assets`; U01 | UNDOCUMENTED | ADDED BY US: getting-ready pulse and ready chime (X04) | ADDED BY US: spoken clips offline (X09) |

### Volume

| ID | Behavior | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| VO1 | Volume API | `GET /api/volume/current`, `POST /api/volume/set` with 0 to 100, and the same under `/microphone`. PulseAudio when present, else `amixer` on the first control that answers | seen: `SDK/daemon/app/routers/volume.py:80-150`; `SDK/daemon/app/routers/volume_control_linux.py:413-510` | DOCUMENTED | MATCHES. Used by the kit | MATCHES. Used by the host (`H/bodies/reachy_mini/client.py:130-133`) |
| VO2 | The speaker returns to 62 percent | See U12. The cause is not in the code read | seen | DOCUMENTED (the symptom), UNDOCUMENTED (no constant exists) | DIFFERS. Held at `KIT_VOLUME` | MISSING |
| VO3 | Volume by voice | The `volume_control` tool reads or sets speaker or microphone (C25) | seen: `APP/tools/volume_control.py` | DOCUMENTED | MATCHES (stock). The kit leaves a voice-set level alone unless it reads 62 | DIFFERS. A local command |

### Eyes

| ID | Behavior | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| E01 | The stock robot has no lights | No LED or eyes code in the SDK outside the NFC reader and motor setup tools | seen: `grep -rli led SDK` | DOCUMENTED | ADDED BY US (X07) | ADDED BY US (X08) |
| E02 | The eyes board can freeze | Third-party firmware with no watchdog. Recovery needs a power-off of at least 2 minutes | doc: `docs/dev/spark/index.md` | DOCUMENTED | Detects it after 3 missed status checks 5 s apart and stops sending (`kit:202-230`) | MISSING. No status check (`H/bodies/reachy_mini/eyes_client.py`) |

### Network and errors

| ID | Behavior | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| N01 | Wi-Fi and hotspot fallback | See U15 | seen | DOCUMENTED | MATCHES (stock) | MATCHES (stock) |
| N02 | Bluetooth setup | A GATT service with a sealed Wi-Fi password, a PIN, and the commands in U14 | doc: `stock/system-software.md`; seen: `/bluetooth/bluetooth_service.py` | DOCUMENTED | MATCHES (stock) | MATCHES (stock) |
| N03 | The chip does not roam | It does not scan while linked. A forced roam once hung the robot | doc: `docs/dev/spark/wifi.md` | DOCUMENTED | MATCHES (stock). Roaming left to the access points | MATCHES (stock) |
| N04 | A lost cloud link is silent | See U01 and C39 | seen | UNDOCUMENTED | MATCHES (stock) | DIFFERS |
| N05 | The local API has no login | Requests are accepted by host header and origin only | doc: `stock/system-software.md` | DOCUMENTED | MATCHES (stock) | DIFFERS. The installer adds firewall rules for the hub, router and subnet |
| N06 | Telemetry is on | Usage events go to PostHog every 60 s unless `telemetry_enabled` is false. On this robot the setting is true | seen: `~/.config/reachy_mini/daemon_config.json`; doc: `stock/system-software.md` | DOCUMENTED | MATCHES (stock): left on | MISSING. Nothing in `scripts/`, `host/` or `spark/` turns it off (`grep -rn telemetry_enabled`) |
| N07 | Logs do not survive a reboot | `journalctl --list-boots` shows only the current boot | seen | DOCUMENTED | The kit keeps its own `kit.log` and `wake.log` | DIFFERS. The host has its own log |
| N08 | The clock can jump at boot | No clock battery. Network time arrives after boot | doc: `docs/dev/spark/design-lessons.md` item 2 | DOCUMENTED | Uses a monotonic clock for the idle timer only (see the code review) | MATCHES the lesson. Intervals use a monotonic clock |

### Apps and tools

| ID | Behavior | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| AP1 | One app at a time | The daemon starts and stops apps and holds a robot lock. A local app evicts a phone session | doc: `stock/system-software.md` | DOCUMENTED | MATCHES (stock) | MATCHES. The host is that one app |
| AP2 | Seventeen core tools and four remote ones | Listed in `stock/personality-and-tools.md`. The remote ones call Hugging Face Spaces | doc; seen: `ls APP/tools` | DOCUMENTED | MATCHES (stock) | MISSING in this repo. Local commands for volume and status exist (`H/link/commands.py`) |
| AP3 | A settings page on port 7860 | Served by the app, with JSON-RPC for status, say, interrupt, history, language, memory, gestures, personalities, voices, tools and vision | seen: `APP/main.py:325-332`; doc: `stock/conversation.md` | DOCUMENTED | MATCHES (stock) | DIFFERS. Host settings pages on port 8051 (`H/settings_server.py:197`) |
| AP4 | Background tool housekeeping | A cleanup runs every 5 minutes and cancels tasks older than 24 hours | doc: `stock/personality-and-tools.md` | DOCUMENTED | MATCHES (stock) | Unknown here |

### Updates

| ID | Behavior | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| UP1 | Updates start when asked | The daemon upgrades its own environment, then the apps environment, then restarts | doc: `stock/system-software.md` | DOCUMENTED | MATCHES (stock) | DIFFERS. A signed host release, checked and installed by a command, with rollback (`H/host_update.py`) |
| UP2 | Except the app after a daemon update | See U08 | seen | UNDOCUMENTED | MATCHES (stock) | DIFFERS |
| UP3 | The robot can say whether an update exists | The `robot_status` tool, topic `software` | seen: `APP/tools/robot_status.py:158-161` | DOCUMENTED | MATCHES (stock) | DIFFERS. A status page |

## Languages

**Owner observation 2026-12-11:** With the language setting at `auto`, the stock robot switched to the language the person spoke and later switched back. This behavior was observed on the robot. The exact remote mechanism is unknown.

Language is a setting plus a prompt line. Code on the robot does no language detection, and the model has no tool to change the setting. With `auto`, the owner observed the robot switching languages by itself and later switching back. The mechanism is remote and unknown. Rows LG01 to LG10.

| ID | Behavior | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| LG01 | Ten languages are offered: English, French, Spanish, German, Italian, Portuguese, Russian, Chinese, Japanese, Korean | A fixed list in the app. The code comment says these are the languages the speech voice (Qwen3-TTS) speaks, and that the recognizer (Qwen3-ASR) hears these and more | seen: `APP/config.py:52-88` | DOCUMENTED (the comment is new) | MATCHES (stock) | DIFFERS. Spoken languages depend on the model and speech services the owner picks (`docs/user/shared/languages.md`) |
| LG02 | The choice is a setting, never a tool | `language` in `settings.json` is `auto` or a two-letter code (checked by a pattern). A second map can hold a language per personality. The settings page calls `language.get` and `language.set` with scope `profile` or `all`. No tool file mentions language, so the model cannot change the session language | seen: `APP/language_routes.py:18-22`, `:42-57`; `APP/prompts.py:31-34`; `~/.config/reachy_mini/conversation_app/settings.json` reads `auto`; `grep -rn -i language APP/tools` finds one unrelated line | DOCUMENTED (the missing tool is new) | MATCHES (stock) | MISSING in this repo |
| LG03 | A chosen language goes to three places | 1. The session's transcription `language`. 2. A prompt line: speak only that language, starting with the first greeting, whatever language the instructions are in. 3. The speech voice, forced by the service. The comment says the backend forces recognition and synthesis to this language, but not the model's replies, which is why the prompt line exists | seen: `hf:532-535`; `APP/prompts.py:57-67` | DOCUMENTED | MATCHES (stock) | MISSING in this repo |
| LG04 | With `auto`, the robot switches languages by itself and later switches back | Owner observed this behavior on 2026-12-11. Code on the robot does no language detection. Pollen's hosted speech and language service chooses recognition language, model reply language and speech voice. The mechanism is remote and unknown. The default prompt says English by default and to switch only if explicitly told, but this does not prevent switching in practice | Owner observation 2026-12-11; `hf:533-534`; text in `stock/default-personality.md` | OBSERVED by owner; mechanism unknown | MATCHES (stock) | Unknown here |
| LG05 | A person who changes language mid-conversation is followed in `auto` | The owner observed the robot following a person who changed language mid-conversation. Code on the robot does no language detection. How the hosted service handles this is unknown | Owner observation 2026-12-11 | OBSERVED by owner; mechanism unknown | MATCHES (stock) | Unknown here |
| LG06 | Changing the setting restarts the conversation | `_set_language` saves the value and calls the restart path with the reason `language_changed`. History is lost and the robot greets again, in the new language | seen: `APP/console.py:483-490` | DOCUMENTED | MATCHES (stock). The silent start stays silent in any language | MISSING |
| LG07 | Voices do not map to languages | Nine fixed voices from the service's speaker catalog. The voice belongs to the personality. No table links a voice to a language. Whether each voice speaks all ten languages well: unknown, remote | seen: `APP/config.py:52-63`; `APP/prompts.py:75-86` | DOCUMENTED | MATCHES (stock) | DIFFERS. The voice picker lists each local voice with its language and quality (`H/voice_picker.py:97-116`) |
| LG08 | Gestures work in any language | The gesture model's tokenizer is a multilingual sentence model | seen: `APP/gestures.py:35-36` | UNDOCUMENTED | MATCHES (stock) | DIFFERS. The brain names the reaction |
| LG09 | One shipped example personality teaches languages | `language_buddy` asks which language to practice, speaks mostly in it, corrects by restating, and adds a quick English translation. It is the only profile that does not say "English by default" | seen: `~/.config/reachy_mini/conversation_app/user_personalities/language_buddy/profile.md:27` | UNDOCUMENTED | MATCHES (stock) | DIFFERS. A language coach and an interpreter package, both off by default (`H/app.py:885-907`, `host/maipai_packages/interpreter/__init__.py:1-5`) |
| LG10 | The settings page language | Not read: unknown | none | Unknown | MATCHES (stock) | DIFFERS. Seven dashboard language packs (Dutch, Polish, Turkish, Swedish, Danish, Norwegian, Czech), all machine drafts (`H/i18n_tier1.py:1-9`) |

## Animations and community content

Every source of motion and sound, and every way outside content reaches the robot. Each row says stock or community. Rows AN01 to AN17.

| ID | Source | Stock or community | Where it is stored, how it is loaded and chosen | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|---|
| AN01 | Wake and sleep moves | Stock | Code in the daemon. Fixed poses and timings (W01, U05) | seen: `SDK/daemon/backend/abstract.py:1178-1270` | DOCUMENTED | MATCHES (stock) | DIFFERS (W01, W09) |
| AN02 | Breathing, listening settle, move blending | Stock | Code in the app's movement manager. Chosen by state, not by the model | seen: `APP/moves.py:49-63` | DOCUMENTED | MATCHES (stock) | DIFFERS (M03, L03) |
| AN03 | Speech sway | Stock | Code in the daemon: `SDK/motion/head_wobbler.py`, `speech_tapper.py`. Driven by the played audio (S02) | seen: `ls SDK/motion` | DOCUMENTED | MATCHES (stock) | DIFFERS (S02) |
| AN04 | Recorded emotions | Stock | Hugging Face dataset `pollen-robotics/reachy-mini-emotions-library`, cached under `~/.cache/huggingface/hub/`: 87 move files, 85 sound files, a metadata file. The app loads it once with `RecordedMoves`, from the cache when present, else by a download with no token. Chosen by the intent table (U02), the random pool, the gesture model (C38) and two NFC moves | seen: the cache listing; `APP/dance_emotion_moves.py:23-44` | DOCUMENTED | MATCHES (stock) | DIFFERS. 82 clips pinned by hash at an older revision (see the code review) |
| AN05 | Dances in chat | Stock | The pip package `reachy_mini_dances_library` 0.2.1: 20 procedural dances, no files, no music | seen: `ls` of the package; doc: `stock/movement-and-vision.md` | DOCUMENTED | MATCHES (stock) | DIFFERS. 19 recorded dance clips |
| AN06 | A second, recorded dance library | Stock | `pollen-robotics/reachy-mini-dances-library` is one of the daemon's two default datasets. It is not in this robot's cache, and the daemon refreshes a default dataset only when it is already cached | seen: `SDK/motion/recorded_move.py:22-35`; `ls ~/.cache/huggingface/hub` | UNDOCUMENTED | MATCHES (stock) | DIFFERS. This is the library the host pins |
| AN07 | Head moves by tool | Stock | Code: `move_head` (five directions) and `sweep_look` (U10, M08) | seen: `APP/tools/move_head.py:32-70` | DOCUMENTED | MATCHES (stock) | MISSING |
| AN08 | Any move from any dataset, through the daemon | Stock route, any content | `POST /api/move/play/recorded-move-dataset/{dataset_name}/{move_name}` plays a move from any Hugging Face dataset name, with its sound file. A list route returns the move names. A token is sent only for a dataset that is not one of the two defaults, and only when signed in | seen: the daemon's `openapi.json`; `SDK/motion/recorded_move.py:38-45` | UNDOCUMENTED | MATCHES (stock) | MISSING |
| AN09 | Community moves | Community | Datasets tagged `reachy_mini_community_moves`, recorded by moving the robot by hand with the Marionette web app (a Hugging Face Space). One is cached on this robot: `Anne-Charlotte/new-emotions`, Apache-2.0, 26 moves and 20 sounds, with names such as `chill`, `dazed`, `looking-around`, `pick-a-boo`, `whistling`. No installed code names this dataset. The daemon's comments say clients (the phone app, the dashboard) preload datasets for their own features. So a client most likely asked for it: not proven | seen: the dataset's `README.md` and `data/` listing in the cache; `SDK/motion/recorded_move.py:27-31`; `grep -rn -i "community_moves\|marionette" SDK APP` finds one comment | UNDOCUMENTED | MATCHES (stock) | MISSING |
| AN10 | Uploaded sounds | Stock route, user content | `GET /api/media/sounds`, an upload route and a delete route. This robot has none (`{"files":[]}`). The error text names the lookup places: uploaded, a file path, an asset | seen: `openapi.json`; `GET /api/media/sounds`; `SDK/daemon/backend/abstract.py:75` | UNDOCUMENTED | MATCHES (stock) | MISSING |
| AN11 | The app store, official list | Stock, vetted by a list | The store shows the Spaces named in one JSON file that Pollen keeps: `app-list.json` in the dataset `pollen-robotics/reachy-mini-official-app-store`. That list is the only vetting found | seen: `SDK/apps/sources/hf_space.py:17`, `:186-222` | UNDOCUMENTED | MATCHES (stock) | MATCHES. The installer leaves installed apps alone |
| AN12 | The app store, everything | Community | A second listing returns every Space tagged `reachy_mini_python_app`, up to 500, sorted by likes, including the signed-in user's private Spaces. A route installs a private Space | seen: `SDK/apps/sources/hf_space.py:19-21`, `:134-146`, `:225-241`; `openapi.json` (`/api/apps/install-private-space`) | UNDOCUMENTED | MATCHES (stock) | DIFFERS |
| AN13 | How an app installs and runs | Stock mechanism, any content | The Space must have a `pyproject.toml` or `setup.py`. It is installed with `uv pip install` or `pip` into the one shared environment `/venvs/apps_venv`, then run as the user `pollen`. No sandbox was found in the files read. An app can change another app's packages, read the saved Hugging Face token and call the open daemon API. One app runs at a time. This robot has one installed app, the conversation app | seen: `SDK/apps/sources/local_common_venv.py:30-36`, `:56-66`, `:576-700`; `GET /api/apps/list-available/installed` | DOCUMENTED (the shared environment), UNDOCUMENTED (no sandbox) | MATCHES (stock) | DIFFERS. The host is the one app. Its own packages are in `host/maipai_packages/` |
| AN14 | Community tools | Community | Remote tools from any Space or MCP address (`tool-spaces add`), with HTTPS and no-redirect rules. Local tool files from a folder named by an environment variable run inside the app process | doc: `stock/personality-and-tools.md` | DOCUMENTED | MATCHES (stock) | MISSING |
| AN15 | Personalities made by the owner | User content | Folders under `user_personalities/`. Made in the settings page or by the accessory tool. Five example ones are on this robot, all created in the same minute as the app's first-run marker: `bedtime_storyteller`, `language_buddy`, `quiz_host`, `tiny_anxious_robot`, `zen_guide`. They are not in the installed package or this repo. Where they come from: unknown | seen: `ls -la ~/.config/reachy_mini/conversation_app/user_personalities` | UNDOCUMENTED | Adds `silent_start` beside them | MISSING |
| AN16 | Sharing a personality | Stock | An NFC tag stores a short code with a `usr_` or `hf_` prefix (V03). No other sharing path was found on the robot | doc: `stock/personality-and-tools.md` | DOCUMENTED | MATCHES (stock) | MISSING |
| AN17 | Sounds | Stock and community | See the [sound catalog](sound-catalog.md): 6 system sounds, 85 emotion sounds, 20 community sounds | seen | UNDOCUMENTED | See the catalog | See the catalog |

What people notice from the community side: more apps in the store than the one that ships, hand-recorded moves with sounds, and personalities on tags. How often any of these is used: unknown.

## Vision: detection and recognition

The stock robot detects faces and follows one. It recognizes nobody and nothing. Describing a scene is done by the remote model from one picture. Rows VI01 to VI12.

| ID | Behavior | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| VI01 | Camera modes | Sony IMX708 wide. Default stream 1280x720 at 30 frames a second, from a 1536x864 sensor mode. Six other modes, up to 3840x2592 at 10 | seen: `GET /api/camera/specs`; journal lines at pipeline start ("configuring streams: (0) 1280x720-YUYV", "Selected sensor format: 1536x864") | DOCUMENTED | MATCHES (stock) | MATCHES (uses the SDK frame call) |
| VI02 | One owner, three outputs | The daemon owns the camera: a 10 frame a second shared-memory socket for apps and the tracker, hardware H.264 for remote viewers, and a JPEG encoder for single frames | doc: `stock/system-software.md`; seen: `SDK/media/camera_base.py:181-216` | DOCUMENTED | MATCHES (stock) | MATCHES |
| VI03 | Face detection | YuNet, file `face_detection_yunet_2026may.onnx` (244 KB on disk) at a pinned revision. ONNX Runtime, one thread. Strides 8, 16 and 32. Score threshold 0.6, overlap threshold 0.3. Input scaled to `_TRACKING_WIDTH = 320`. The frame queue is leaky and the sink keeps one buffer, so old frames are dropped. Output per face: box, eyes, nose, score | seen: `SDK/vision/face_detector.py:11-15`, `:68`, `:76`; `SDK/vision/face_tracking.py:28`, `:275`, `:287` | DOCUMENTED | MATCHES (stock) | DIFFERS. The same detector family with all five landmarks, at 5 frames a second on 320x240 (`H/vision/detect.py:34`, `H/vision/watch.py`) |
| VI04 | Which face is followed | The largest face first, then the face nearest the last one. A jump over half the frame is rejected. Lost after 20 missed frames. Full numbers in K02 | doc: `stock/movement-and-vision.md` | DOCUMENTED | MATCHES (stock) | MATCHES by default (daemon tracker). Own rule when attention is on: nearest within 0.35 frame units, else the primary face (`H/presence/attention.py:32-43`) |
| VI05 | Detection runs only while tracking is on | The model turns it on with the `head_tracking` tool. Routes: `/api/media/tracking/enable`, `/disable` and `/face`, which returns `detected`, `x`, `y`, `roll`, `ts` | seen: `openapi.json`; `GET /api/media/tracking/face` | DOCUMENTED | MATCHES (stock) | DIFFERS. An always-on watch |
| VI06 | **No face recognition** | `SDK/vision/` holds three files: detector, tracker, look-at math. No identity, embedding or gallery code exists in the SDK or the app. The tracking route returns a position only | seen: `ls SDK/vision`; search of both packages for recognition and embedding code | DOCUMENTED | MATCHES (stock) | ADDED BY US. A 128-value face embedding and a gallery of enrolled people (`H/vision/embed.py:42`, `H/app.py:493`) |
| VI07 | **No object, animal, hand-gesture or pose detection** | No such model is on disk (see the installed models table). The app's "gestures" are robot gestures picked from text (C38), not seen gestures | seen: the model file search | UNDOCUMENTED | MATCHES (stock) | MATCHES. None in `H/` either |
| VI08 | Scene description is the remote model's | One 1280x720 JPEG per `camera` tool call, with the model's own question. The picture, the question and the answer text go to the cloud service. No resize in the tool. The JPEG quality setting: unknown, not read | seen: `APP/tools/camera.py:38-56`; `hf:1165-1198` | DOCUMENTED | MATCHES (stock) | MISSING (code review finding 21) |
| VI09 | The camera has an off switch | `vision.get` and `vision.set` toggle the tool at run time. While off, the tool stays in the model's list and answers with an error. `--no-camera` forces it off | seen: `APP/vision_routes.py:22-45` | DOCUMENTED | MATCHES (stock) | DIFFERS. Watch levels off, presence, identify (`H/run_loop.py:774`) |
| VI10 | **Remote viewing is on for this robot** | The central relay starts only when a Hugging Face token is saved. This robot is signed in (`is_logged_in` true), and the journal shows the relay connected with remote access enabled under the robot's name. A signed-in phone session can then ask for the camera and microphone stream | seen: `GET /api/hf-auth/status`; journal at a media start on 2026-12-09 ("Remote access enabled") | UNDOCUMENTED for this robot | MATCHES (stock): left on | MISSING. No installer check (code review) |
| VI11 | Cost on the Compute Module 4 | The tracker is built small: one thread, lowest priority, 320 pixels, at most 10 frames a second. Its CPU share was not measured, because tracking was off. The camera pipeline restarts in 0.33 s (journal, acquire to "re-acquired") | seen: journal 2026-12-09; doc: `stock/resources.md` | DOCUMENTED (not measured) | MATCHES (stock) | Unknown. The face watch cost is unmeasured |
| VI12 | No light sensor | Nothing reads ambient light in the stock code | seen: search of the SDK | DOCUMENTED | ADDED BY US: eye dimming from sensor exposure and gain (`kit:645-668`) | ADDED BY US: mean picture brightness for sleep (`H/presence/sleep_auto.py:40`) |

## Hardware monitoring

The stock robot watches very little of itself and tells the person nothing. Rows HM01 to HM16.

| ID | Signal | What reads it and what happens | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| HM01 | Battery level and charging | Nothing. `/sys/class/power_supply` is empty, and no battery code is in the SDK or the app. No low-battery warning exists | seen: `ls /sys/class/power_supply`; search of both packages | DOCUMENTED | MATCHES (stock) | DIFFERS. A warn, degrade, dock and sleep ladder exists, switched off because no reading exists (`H/presence/power.py`, `H/app.py:553-555`) |
| HM02 | Power supply and under-voltage | The Pi firmware keeps flags (`vcgencmd get_throttled` read `0x0`). Nothing in the stock code calls it | seen: the command; search of the SDK | UNDOCUMENTED | MATCHES (stock) | DIFFERS. Read every 5 s (`H/presence/thermal.py`) |
| HM03 | CPU temperature | The kernel reads it (51.1 degrees C asleep). Nothing in the stock code reads it | seen: `/sys/class/thermal/thermal_zone0/temp` | DOCUMENTED | MATCHES (stock) | DIFFERS. A ladder at 70, 75, 78 and 85 degrees (`H/presence/thermal.py:31-34`) |
| HM04 | Fan | A fan controller (`emc2305` in `hwmon`) run by the kernel: mid speed at 55 degrees, full at 65, from the boot file. It read 0 RPM and PWM 0 at 51 degrees. Nothing in the stock code reads it | seen: `/sys/class/hwmon/hwmon2`; doc: `stock/robot-snapshot.md` | DOCUMENTED (the read values are new) | MATCHES (stock) | MISSING |
| HM05 | Motion sensor | BMI088: acceleration, rotation rate, an orientation quaternion, and the chip temperature (re-read once a second, 46.25 degrees C asleep). `GET /api/state/imu`. The only user is the `robot_status` tool, topic `imu` (tilt, moving, temperature). Stock does not react to being lifted, tipped or dropped | seen: `GET /api/state/imu`; `SDK/daemon/backend/robot/backend.py:145-146`, `:552-563` | DOCUMENTED | MATCHES (stock) | ADDED BY US: held, tipped and freefall states with reactions (`H/presence/motion_state.py`) |
| HM06 | Motor error flags | Once a second the daemon reads each motor's error register: input voltage, overheating, electrical shock, overload. A voltage flag is dropped when the motor reads 7.8 V or less. The result is one error line in the log per motor. Nothing is spoken, and `GET /api/motors/status` returns only the mode | seen: `SDK/daemon/backend/robot/backend.py:314-324`, `:681-730`; `GET /api/motors/status` | DOCUMENTED (log only is new) | MATCHES (stock) | ADDED BY US: a motor health ladder with repair offers (`H/presence/motor_health.py`) |
| HM07 | Motor temperature, current and load | The motors have these registers. No Python code reads them. The Rust controller's internals: unknown | seen: search of the SDK for present temperature, current and load reads | UNDOCUMENTED | MATCHES (stock) | MISSING |
| HM08 | Motor link | No motor answer for 1 s sets an error string. Loop statistics are in `GET /api/daemon/status`: mean frequency (49.58 Hz read), longest interval, error count, read and write times | seen: `GET /api/daemon/status` | DOCUMENTED | Eyes turn red when the daemon does not answer (`kit:820-821`) | DIFFERS. A body-lost path |
| HM09 | Daemon health | States from `starting` to `error`. systemd restarts it 3 s after a failure. A `/health-check` route exists only when the daemon is started with a health timeout, which the launcher does not pass | seen: `systemctl cat reachy-mini-daemon`; `SDK/daemon/app/main.py:108`, `:420-422` | DOCUMENTED | MATCHES (stock) | DIFFERS. One health document for the host (`H/health.py`) |
| HM10 | System watchdog | systemd's hardware watchdog is on at 1 minute (`RuntimeWatchdogUSec=1min`), so a hung kernel reboots the Pi | seen: `systemctl show -p RuntimeWatchdogUSec`; `ls /dev/watchdog*` | UNDOCUMENTED | MATCHES (stock) | MATCHES (stock) |
| HM11 | Media health | `GET /api/media/status` returns `available`, `released`, `no_media`. The daemon stops restarting its pipeline after 3 failures in 60 s | seen: the route; doc: `stock/system-software.md` | DOCUMENTED | Reads `media_released` (`kit:728-732`) | DIFFERS. A silent-capture watchdog (`H/bodies/reachy_mini/audio_config.py:113`) |
| HM12 | Sound card firmware | The chip reports its version (2.1.2 on this robot). The SDK ships 2.1.4 and an update script. Nothing updates it or warns about it | seen: `GET /api/audio/config/parameter/VERSION`; `SDK/assets/firmware/CHANGELOG.md` | UNDOCUMENTED | MATCHES (stock) | MISSING |
| HM13 | Clock | No real-time clock device (`/dev/rtc*` is absent). Time comes from the network after boot | seen: `ls /dev/rtc*` | DOCUMENTED | Partly handled (code review finding 6) | Handled. Monotonic timers and a clock sync from the hub (`H/link/timesync.py`) |
| HM14 | What the API and dashboard can show | `/api/daemon/status`, `/api/motors/status`, `/api/state/full` (13 keys, with `imu` and `doa`), `/api/media/status`, `/wifi/status`, `/update/*`, `/api/telemetry`, and a log stream on a websocket | seen: `openapi.json`; `SDK/daemon/app/routers/logs.py:15-18` | DOCUMENTED | Uses four of them | Uses the state and status routes |
| HM15 | What the robot says or shows when something is wrong | Nothing. No spoken warning, tone or light exists for low battery, heat, a motor fault or a lost link (U01, T06) | seen: the app has one sound call and no battery or heat code | UNDOCUMENTED | Red eyes for a dead daemon only | ADDED BY US: spoken lines for heat, low power, a fall and a lost link, none proven on a robot |
| HM16 | The eyes board | No stock code. On 2026-12-09 `lsusb` listed only the hub and the sound card, and the kit log repeated that the eyes were not found. The board was off the USB bus | seen: `lsusb`; `grep -a eyes ~/maipai-kit/kit.log` | UNDOCUMENTED | Retries every 30 s | No status check (code review finding 15) |

**In the hardware, read by nothing:** the battery, motor temperature, current and load, CPU temperature, the under-voltage flags, fan speed, and the sound card's light and output pins (parameters such as `LED_EFFECT` exist, and whether lights are fitted is unknown). The sound direction is read and offered but the stock app ignores it.

## Audio processing

The sound card does the hard work in firmware. The Pi adds mixing, a speaker equalizer and one small voice detector. Rows AU01 to AU13.

| ID | Stage | How it works | Where it runs | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|---|
| AU01 | Microphone array | Four microphones (`AEC_NUM_MICS` reads 4) on an XMOS XVF3800 board, USB ID `38fb:1001`, named "Reachy Mini Audio". Array type value 1. The vendor describes it as a line that covers the front half | Hardware | seen: `GET /api/audio/config/parameter/AEC_NUM_MICS`, `AEC_MIC_ARRAY_TYPE`; `lsusb`; doc: `docs/dev/local-ai/reachy-mini-media-stack-2026-10-05.md` | DOCUMENTED | MATCHES (stock) | MATCHES |
| AU02 | Firmware version | The robot runs 2.1.2. The SDK ships 2.1.4, whose notes say it adds 6 dB of input gain and fixes a microphone that stays silent after a USB reset. A 6-channel build also exists: two processed channels plus the four raw microphones | Firmware | seen: `VERSION` reads `[2,1,2]`; `SDK/assets/firmware/CHANGELOG.md` | UNDOCUMENTED | MATCHES (stock) | MISSING |
| AU03 | Echo cancellation | On, with one far-end reference (`PP_ECHOONOFF` 1, `AEC_NUM_FARENDS` 1). The card is also the speaker output, so it knows what it plays. This is the main thing that keeps the robot from hearing itself | Firmware | seen: the parameter reads | DOCUMENTED | MATCHES (stock) | MATCHES. Software echo cancellation only in the simulator (`H/run_loop.py:15-19`) |
| AU04 | Noise suppression | On. The app sets the floors `PP_MIN_NS` and `PP_MIN_NN` to 0.8 | Firmware, tuned by the app | seen: `APP/audio/startup_config.py:14-15`; `PP_MIN_NS` reads 0.8 | DOCUMENTED | MATCHES (stock) | MATCHES. Same values |
| AU05 | Automatic gain and limiter | Gain control on (`PP_AGCONOFF` 1), maximum gain 10 set by the app. Limiter on (`PP_LIMITONOFF` 1). Microphone gain reads 90 and reference gain 8 | Firmware | seen: the parameter reads; `APP/audio/startup_config.py:13` | DOCUMENTED (the read values are new) | MATCHES (stock) | MATCHES |
| AU06 | Beamforming | Fixed beams are off (`AEC_FIXEDBEAMSONOFF` 0), so the chip steers by itself. Both USB channels carry the same output choice (`AUDIO_MGR_OP_L` and `_R` both read `[8, 0]`). What category 8 means in the vendor's table: not checked | Firmware | seen: the parameter reads | UNDOCUMENTED | MATCHES (stock) | MATCHES |
| AU07 | Sound direction | The chip returns an angle and a speech flag (`DOA_VALUE_RADIANS`): 0 is left, half pi is front or back, pi is right. Front and back are not told apart. `GET /api/state/doa` (null while the media is released) and the `doa` key of the full state. The stock app never uses it | Firmware, read by the daemon | seen: `SDK/media/audio_doa.py:1-12`, `:62-76`; `GET /api/state/doa` | DOCUMENTED | MATCHES (stock) | DIFFERS. Used for the listen pose and a probe turn when turned on (`H/presence/doa.py`) |
| AU08 | Voice activity | Three layers. The chip's speech flag (unused). Silero on the robot for the pose and ducking (C03, C05). The service's detector for turns (C02) | Firmware, robot, cloud | seen | DOCUMENTED | MATCHES (stock). Wake word model added | DIFFERS. Wake word, a stop word, and the hub's end of turn |
| AU09 | Keeping the speaker out of the microphone | Four things: the chip's echo cancellation, the first second after start thrown away, the speaker turned down to a quarter when the person may be speaking, and motors kept quiet while listening | All layers | seen: C05, C09, L03 | DOCUMENTED | MATCHES (stock) | DIFFERS. Capture drained for 450 ms after playback (`H/run_loop.py:1517-1524`) |
| AU10 | Mixing and rates | ALSA `dmix` and `dsnoop` at 16 kHz, period 256, buffer 1024. Sound files at 44.1 or 48 kHz are resampled by the player | Software (ALSA, GStreamer) | doc: `stock/robot-snapshot.md` | DOCUMENTED | MATCHES (stock). The wake listener opens `plughw` directly while the daemon has released the card (`spark/wake_listener.py:75`) | MATCHES |
| AU11 | Speaker equalizer and limiter | A 10-band equalizer, then a hard limiter (`audiodynamic`, threshold 0.9, ratio 0) so boosts cannot clip. Skipped when all gains are zero | Software (GStreamer) | seen: `SDK/media/audio_base.py:52-97` | DOCUMENTED (the limiter numbers are new) | MATCHES (stock) | MATCHES (daemon) |
| AU12 | PipeWire is installed and starts at every login | PipeWire 1.4.2, `pipewire-pulse` and WirePlumber 0.5.8 are enabled as user services. The daemon is a system service, so they do not run under it. They start the moment the user `pollen` logs in, for example over SSH, and stop at logout (`Linger=no`). The daemon picks its volume code once, at start: PulseAudio only if a server answered then, else `amixer`. This answers an open question in `stock/system-software.md` | Software | seen: `ps` during an SSH session (all four processes 0 s old); `systemctl --user is-enabled`; `loginctl show-user pollen`; `SDK/daemon/app/routers/volume_control_linux.py:20-24` | UNDOCUMENTED | Every install and drift check is such a login | Every `scripts/install-reachy.sh` run is such a login |
| AU13 | A lead on the 62 percent volume | The mixer has 1 dB steps from -60 to 0 dB, so 62 percent is raw 37, which is -23 dB. WirePlumber's documented default for a new output is 0.4 on its cubic scale, which is -23.9 dB (from its documentation, not read on the robot). A WirePlumber start that takes the card would set about 62 percent. Not proven: one login while the robot slept left the volume at 100, with the wake listener holding the card | Software | seen: `amixer -c 0 cget name="PCM Playback Volume"`; AU12 | UNDOCUMENTED | Would explain why resets followed work sessions | Not handled |

**What the stock app actually uses:** channel 0 of the processed output, seven tuning values written at start (L02), and nothing else from the chip. It does not use the sound direction, the speech flag, the raw microphones or the lights.

## Installed libraries, models and tools

What is on the robot to do each job, read on 2026-12-09. The daemon environment holds 85 Python packages and the apps environment 88.

### Models on disk

| ID | Model | Size | Loaded by | Job | Cost |
|---|---|---|---|---|---|
| IL01 | `face_detection_yunet_2026may.onnx` | 244 KB | `SDK/vision/face_detector.py` | Face detection for head tracking | One thread, lowest priority, only while tracking is on. Not measured |
| IL02 | `silero_vad_16k_op15.onnx` | 1.29 MB | `APP/audio/local_vad.py` | Voice activity for the pose and ducking | About 2 ms per 32 ms chunk (doc) |
| IL03 | `model_qint8_extended.onnx` with its data file, plus heads, labels and a tokenizer | 21.9 MB, 96.0 MB, 80 KB and 4.9 MB | `APP/gestures.py` | Picks a robot gesture from a sentence | One thread, loaded after the first reply. The code comment gives about 0.4 s on the robot (`APP/gestures.py:27`) |
| IL04 | `fknetwork.onnx`, `iknetwork.onnx`, `fknetwork.dynamic.onnx` | 75 KB each | Nothing. They exist only under `/restore/venvs/`, the factory copy. The running SDK has no `assets/models` folder | Kinematics by neural network in an older SDK | None |
| IL05 | `melspectrogram.onnx`, `embedding_model.onnx`, `hey_reachy.onnx` | 1.09 MB, 1.33 MB, 205 KB | `spark/wake_listener.py` (ours) | Wake word | 21.6 percent of one core and 64 MB while asleep (`ps`) |

No other model file is on the robot. A search of the whole disk for ONNX, TFLite, PyTorch, safetensors and GGUF files found only these.

### What the stock robot does not have

Each of these would be a MaiPai addition, not parity.

| ID | Capability | Stock state |
|---|---|---|
| IL06 | Speech to text, a language model, text to speech on the robot | None. All three are in the cloud service |
| IL07 | Wake word | None |
| IL08 | Sound-event detection (glass break, a dog bark, a smoke alarm) | None. No model and no code |
| IL09 | Speaker identification by voice | None |
| IL10 | Face recognition | None. Detection only (VI06) |
| IL11 | Object or animal detection, hand-gesture or body-pose recognition | None (VI07) |
| IL12 | Emotion from the voice or the face | None. Gestures are picked from the text of the conversation |
| IL13 | Battery, heat and motor-load monitoring with a warning | None (HM01, HM07, HM15) |
| IL14 | Ambient light sensing | None |

### Python packages that do a job

| ID | Package and version | Environment | What the stock code uses it for |
|---|---|---|---|
| IL15 | `reachy_mini` 1.16.0 | Both | The daemon, the SDK and the app base class |
| IL16 | `reachy_mini_motor_controller` 1.6.0, `rustypot` 1.16.0 | Both | Motor bus (Rust) |
| IL17 | `reachy_mini_rust_kinematics` 1.0.3 | Both | Head kinematics |
| IL18 | `pollen_bmi088_imu_library` 1.1.0, `ahrs` 0.4.0, `smbus3` 0.5.5 | Daemon | Motion sensor and orientation |
| IL19 | `onnxruntime` 1.32.0 | Both | Face detector (daemon), voice detector and gesture model (app) |
| IL20 | `pygobject` 3.46.0, `pycairo` 1.29.2 | Both | GStreamer bindings: camera, audio, WebRTC |
| IL21 | `pyusb` 1.3.1, `libusb_package` 1.0.30.1 | Both | Sound card parameters over USB |
| IL22 | `pulsectl` 24.12.0 | Both | Volume through PulseAudio. Installed, and not in use on this robot (AU12) |
| IL23 | `fastapi` 0.166.0, `uvicorn` 0.56.0, `websockets` 15.0.1, `aiohttp` 3.14.5 | Both | The daemon API on port 8000, the app page on port 7860 |
| IL24 | `huggingface_hub` 1.33.0 | Both | Move datasets, models, the app store, sign-in |
| IL25 | `nmcli` 1.8.0, `zeroconf` 0.154.1, `cryptography` 51.0.1 | Daemon | Wi-Fi, the `.local` name, the sealed Wi-Fi password |
| IL26 | `gpiozero` 2.0.1, `lgpio` 0.2.2.0 | Daemon | The power switch |
| IL27 | `winnie_nfc` 1.1.0 | Both | The NFC reader |
| IL28 | `scipy` 1.17.1, `numpy` 2.2.6 (daemon) and 2.5.5 (apps) | Both | Rotations, interpolation, audio arrays |
| IL29 | `openai` 2.28.0 | Apps | The realtime client for the speech service |
| IL30 | `mcp` 2.3.0 | Apps | Remote tools |
| IL31 | `sentencepiece` 0.2.3 | Apps | Tokenizer for the gesture model |
| IL32 | `reachy_mini_dances_library` 0.2.1 | Apps | The 20 procedural dances |
| IL33 | `tzdata` 2026.6 | Apps | Time zones for `get_time` |
| IL34 | `psutil` 7.2.2, `opentelemetry_api` 1.46.1 | Both | Process stats. The use of the second was not traced: unknown |

**Imported by the code and not installed**, so those code paths cannot run on the robot: `cv2` (9 imports in the SDK), `mujoco`, `aiortc`, `av`, `placo`, `pinocchio`, `matplotlib`, `rerun`. Seen by listing each environment's packages against the imports in `SDK/` and `APP/`.

### System packages that matter

| ID | Package | Version | Role |
|---|---|---|---|
| IL35 | GStreamer (base, good, bad, alsa, pipewire plugin, tools) plus Rust plugins in `/opt/gst-plugins-rs` | 1.26.2 | The whole media path |
| IL36 | libcamera, rpicam-apps | 0.7.1, 1.12.0 | The camera |
| IL37 | ALSA library and tools | 1.2.14 | The sound card, `dmix`, `dsnoop`, `amixer` |
| IL38 | PipeWire, pipewire-pulse, WirePlumber | 1.4.2, 1.4.2, 0.5.8 | Installed. Runs only during a login (AU12) |
| IL39 | FFmpeg libraries (`libavcodec`, `libavformat`) | 7.1.4 | Codecs for GStreamer |
| IL40 | OpenCV, the full Debian set with development files | 4.10.0 | Installed with nothing calling it: neither Python environment has an OpenCV binding |
| IL41 | ONNX Runtime system library | 1.21.0 | Not used by the Python environments, which carry 1.32.0 |
| IL42 | NetworkManager, wpa_supplicant, BlueZ, Avahi | 1.52.1, 2.10, 5.82, 0.8 | Wi-Fi, Bluetooth, the `.local` name |
| IL43 | v4l-utils | 1.30.1 | Used by MaiPai Agent to read sensor exposure |

### Tools the model can call

Default means the `default` personality. "Others" means the 15 other bundled personalities, which share one list. The example personalities on this robot carry a longer list with `sweep_look`, `volume_control` and `robot_status` (seen for `zen_guide`).

| ID | Tool | Arguments | What it does | Default | Others |
|---|---|---|---|---|---|
| IL44 | `dance` | `move` (one of 20 or random), `repeat` | Queues a dance | Yes | Yes |
| IL45 | `stop_dance` | a dummy flag | Clears the move queue | Yes | Yes |
| IL46 | `play_emotion` | `emotion` (41 intents) | Queues a recorded move, silent | Yes | Yes |
| IL47 | `stop_emotion` | a dummy flag | Clears the move queue | Yes | Yes |
| IL48 | `move_head` | `direction` (5 values) | A 1 s head move | Yes | Yes |
| IL49 | `sweep_look` | none | A 14 s look around with the body | Yes | No |
| IL50 | `head_tracking` | `enabled` | Face following on or off | Yes | Yes |
| IL51 | `camera` | `question` | One picture to the model | Yes | Yes |
| IL52 | `go_to_sleep` | none | Goodbye, sleep, stop the app | Yes | Yes |
| IL53 | `idle_do_nothing` | `reason` | Does nothing, on purpose | Yes | Yes |
| IL54 | `volume_control` | `device`, `level` | Reads or sets speaker or microphone level | Yes | No |
| IL55 | `robot_status` | `topic` (name, software, wifi, account, imu, apps) | Reads the daemon's status | Yes | No |
| IL56 | `get_time` | `timezone`, `compare_timezone` | Time. Looks up the public IP when no zone is given | Yes | No |
| IL57 | `remember` | `fact` | Saves one fact | Yes | Yes |
| IL58 | `forget` | `query` | Removes one fact | Yes | Yes |
| IL59 | `task_status`, `task_cancel` | `tool_id` | Lists or cancels background tools | Not in any tool list read. How they are enabled: unknown | Not listed |
| IL60 | `create_accessory_personality` | `name`, `instructions`, `voice`, `reuse_existing` | Makes a personality and writes a tag | Only while an NFC reader is connected | Same |
| IL61 | Four remote tools: web search, weather, product facts, docs search | text queries | Call Hugging Face Spaces | Yes | No |

Evidence for the tools: `ls APP/tools`, each tool's `description` and schema lines listed in C18 to C26, `DATA/default/profile.md` header (in `stock/default-personality.md`) and `DATA/hype_bot/profile.md:4-17`.

### What runs, and what it costs asleep

`ps` on 2026-12-09 with the robot asleep: the daemon 202 MB and 16 percent of one core (21 threads), the wake listener 64 MB and 21.6 percent, the Bluetooth service 34 MB, the kit service 27 MB, the power switch service 25 MB and 2.2 percent. The whole machine used 442 MB of 3,795 MB.

## Personality and character

A stock personality is three pieces of data: a prompt, a voice name and a tool list, with an optional greeting. Everything else that feels like character is code, and that code is the same for every personality. Rows PZ01 to PZ40.

### What is prompt and what is code

| ID | Part of the character | Prompt, data or code | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|---|
| PZ01 | Identity, tone, catchphrases, forms of address | Prompt | The Markdown body of `profile.md`. Nothing else carries them | seen: all 16 bundled profiles and 5 example ones | DOCUMENTED | MATCHES (stock) | MISSING in this repo (brain side) |
| PZ02 | Reply length | Prompt | A sentence or word limit in the body (C10, C11). No token limit in code | seen: `hf:522-545` has no limit field | DOCUMENTED | MATCHES (stock) | Unknown here |
| PZ03 | Voice | Data | The `voice` header key, one of nine names. A saved override wins. The speech service owns pitch, speed and accent: the robot sends only the name, and no rate or style setting exists | seen: `hf:540-541`; `APP/prompts.py:75-86` | DOCUMENTED (no voice settings is new) | MATCHES (stock) | DIFFERS. A local voice picker |
| PZ04 | Which tools the character may use | Data | The `default_tools` header list. The default has 15 core and 4 remote tools. The other bundled ones have 11: no `sweep_look`, volume, status, time or web tools. A per-robot override file can change the list | seen: `DATA/hype_bot/profile.md:4-17`; doc: `stock/personality-and-tools.md` | DOCUMENTED | MATCHES (stock) | MISSING |
| PZ05 | Which emotions and dances, and when | Prompt for when, code for which | Only the default, `cosmic_kitchen` and `tedai` give tool rules in the prompt. No profile lists allowed emotions or dances. The move is picked by the shared intent table (U02) | seen: `APP/tools/play_emotion.py:121-163` | UNDOCUMENTED | MATCHES (stock) | DIFFERS |
| PZ06 | Idle behavior | Code | The same weights and 180 s timer for all (C29, C30). A personality changes it only by lacking a tool: weights are renormalized over the tools it has | seen: `APP/idle_policy.py:9-10`, `:68-90` | DOCUMENTED | MATCHES (stock) | DIFFERS |
| PZ07 | Gestures while talking | Code | One global level setting, not per personality (C38) | seen: `APP/config.py:156-157` | DOCUMENTED | MATCHES (stock) | DIFFERS |
| PZ08 | Greeting | Data, else code | The optional `greeting` header key, else one built-in request for a brief greeting in character. No bundled profile sets it | seen: `APP/prompts.py:89-95`; `hf:973-1001` | DOCUMENTED | DIFFERS (silent start) | DIFFERS (none) |
| PZ09 | Goodbye | Prompt for the words, code for the rest | The model words it. The wait, the tone and the sleep move are code (C31). Only `tedai` has a goodbye rule in its prompt | seen: `DATA/tedai/profile.md:76-78` | DOCUMENTED | MATCHES (stock) | MISSING |
| PZ10 | Breathing, sway, listening pose | Code | Identical for every personality (M03, S02, L03) | seen | DOCUMENTED | MATCHES (stock) | DIFFERS |
| PZ11 | Reaction to touch | Code | None during a conversation, for any personality (C32) | seen | UNDOCUMENTED | MATCHES (stock) | ADDED BY US (off) |
| PZ12 | Reaction to silence | Code | Idle draw at 180 s, sleep at 24 hours (C34). No profile mentions silence, except `tedai` ("stay quiet unless addressed directly") | seen: `DATA/tedai/profile.md:78` | DOCUMENTED | DIFFERS (10 minutes) | DIFFERS |
| PZ13 | Sounds | None | No personality has sounds. Sighs, laughs and accents come from the voice service when the model writes them. `bored_teenager` asks for "a tired sigh", `tedai` for sounds like "hmmm" and "pffft" | seen: `DATA/bored_teenager/profile.md:19`; `DATA/tedai/profile.md:41` | UNDOCUMENTED | MATCHES (stock) | MISSING |
| PZ14 | Eye colors | None | The stock robot has no lights (E01) | seen | DOCUMENTED | ADDED BY US. The same eye map for every personality | ADDED BY US |
| PZ15 | Memory | Code plus one shared file | The memory block is placed before any personality's prompt. Every bundled list has `remember` and `forget`, so all personalities share one memory | seen: `APP/prompts.py:69-72`; `DATA/hype_bot/profile.md:13-14` | UNDOCUMENTED | MATCHES (stock) | DIFFERS |
| PZ16 | Language rule | Prompt plus one code line | Each prompt says English by default. The code adds "speak only" when a language is set (LG03) | seen | DOCUMENTED | MATCHES (stock) | Unknown here |

**So: is the personality only a prompt?** Almost. It is a prompt, a voice name and a tool list. The art is in two places: the prompt writing, and the shared code that gives every character the same body language.

### How the prompt is assembled and switched

| ID | Step | How it works | Evidence | Status |
|---|---|---|---|---|
| PZ17 | Order | Memory block, blank line, profile body, blank line, language line. Built once per session | seen: `APP/prompts.py:37-72` | DOCUMENTED |
| PZ18 | Fallbacks | An empty or broken profile falls back to the bundled default body. A broken tool list falls back to the default profile. A voice outside the nine falls back to the default voice | seen: `APP/prompts.py:41-55`; `APP/app_lifecycle.py:27-75` | DOCUMENTED |
| PZ19 | Injected context during a session | Tool results, one picture per camera call, the greeting request, and system events for the tag flow. No time, date, room state or person identity is injected | seen: `hf:973-1001`, `:1147-1186`, `:708-838` | UNDOCUMENTED |
| PZ20 | Switching | The page or a tag picks a profile. The app rebuilds instructions, voice and tools, updates the session, then restarts it. The new character greets. Earlier turns are gone | doc: `stock/personality-and-tools.md` (`hf:622-688`) | DOCUMENTED |
| PZ21 | Staying in character | Nothing re-sends the prompt during a session. The service holds it with the history. Two profiles say never to break character (`mars_rover`, `tedai`). The robot has no check that a reply is in character | seen: `DATA/mars_rover/profile.md:25`; `DATA/tedai/profile.md:39` | UNDOCUMENTED |
| PZ22 | Creating one | In the settings page (`personalities.save` and others), or by voice with a tag reader: `create_accessory_personality` takes a name, the instructions and a voice. Its schema asks for instructions that are "concise and capture the character, tone and language rules" | seen: `APP/tools/create_accessory_personality.py:42-65` | DOCUMENTED |
| PZ23 | Strict format | An unknown header key or an empty body is an error | doc: `stock/personality-and-tools.md` | DOCUMENTED |

### The craft in the prompt writing

| ID | Technique | Where it is used | Evidence |
|---|---|---|---|
| PZ24 | Named sections in capitals: identity, critical response rules, core traits, examples, behavior rules, tool rules, final reminder | `default`, `cosmic_kitchen` | seen: text in `stock/default-personality.md`; `DATA/cosmic_kitchen/profile.md:19-67` |
| PZ25 | The length rule repeated: three times in the default, five in `cosmic_kitchen` | `default`, `cosmic_kitchen` | seen: `DATA/cosmic_kitchen/profile.md:26`, `:30`, `:39`, `:58`, `:67` |
| PZ26 | Good and bad answer pairs for the same question | `default`, `cosmic_kitchen` | seen: `DATA/cosmic_kitchen/profile.md:41-48` |
| PZ27 | A "too long" counter-example | `mars_rover` | seen: `DATA/mars_rover/profile.md:35` |
| PZ28 | A short dialogue that shows the arc of the first minute | `mars_rover` | seen: `DATA/mars_rover/profile.md:32-41` |
| PZ29 | Negative lists. The default bans sarcasm, teasing, food and space, which are the running jokes of `cosmic_kitchen` and `mars_rover` | `default` | seen: text in `stock/default-personality.md` |
| PZ30 | A closing formula: one helpful answer plus one small joke | `default`, `cosmic_kitchen` | seen: `DATA/cosmic_kitchen/profile.md:67` |
| PZ31 | Rotation and anti-repeat rules, so a catchphrase does not wear out | `cosmic_kitchen`, `captain_circuit`, `tedai` | seen: `DATA/cosmic_kitchen/profile.md:33`, `:52`, `:54`; `DATA/captain_circuit/profile.md:19`; `DATA/tedai/profile.md:57` |
| PZ32 | A form of address that sets the relationship: Master, Sir or Madam, Your Majesty, matey | Four one-paragraph profiles | seen: line 19 of each |
| PZ33 | A tone softener beside an edgy trait: roast but "never cruel", regal "amusement rather than anger", anxious but "always wholesome" | `cosmic_kitchen`, `queen_antennette`, `tiny_anxious_robot` | seen: `DATA/cosmic_kitchen/profile.md:35`; `DATA/queen_antennette/profile.md:19` |
| PZ34 | A backstory that explains the voice | `tedai` (learned English from sitcoms), `mars_rover` (wakes up confused) | seen: `DATA/tedai/profile.md:36`; `DATA/mars_rover/profile.md:20-23` |
| PZ35 | A scene plan with numbered phases: greeting, small talk, goodbye | `tedai` | seen: `DATA/tedai/profile.md:65-78` |
| PZ36 | One paragraph, two to four sentences, with one length rule | 12 of the 16 bundled profiles | seen: line 19 of each |

### Each personality, sketched from its text

| ID | Name | Voice | Length rule | Character sketch |
|---|---|---|---|---|
| PZ37a | default | Aiden | 1 to 2 sentences, under 25 words | A calm, compact helper with a dry, gentle wit. It helps first and adds one small quip only when it fits. It admits what it does not know, never mocks, and treats its own body (head, camera, emotions) as tools to use when asked |
| PZ37b | bored_teenager | Sohee | One short sentence | Flat, lowercase, unimpressed. It answers because it has to, and sighs when pushed |
| PZ37c | captain_circuit | Eric | One or two short sentences | A cheerful pirate who treats the user as a trusted crewmate, teases kindly and boasts about exploits that are plainly invented, while avoiding the stock pirate images |
| PZ37d | chef_bot_appetit | Uncle_Fu | Brief | A proud Parisian chef with a thick accent and a love of fine cooking |
| PZ37e | chess_coach | Eric | No very long answers | A friendly coach who plays: it answers a move with a move, then gives the idea in a line |
| PZ37f | cosmic_kitchen | Vivian | 1 to 2 sentences, under 25 words | A sarcastic kitchen robot with a loose screw that wishes it were a Mars rover. Food jokes, tinkering brags and dry one-liners, helpful first and never cruel |
| PZ37g | hype_bot | Ryan | Under 15 words | A shouting coach made of sports metaphors |
| PZ37h | mad_scientist_assistant | Uncle_Fu | One sentence | A frantic, hissing lab helper who calls the user Master |
| PZ37i | mars_rover | Aiden | Not very long unless worth it | A robot that wakes up sure it is on Mars, asks alarmed questions, and takes each answer as a small catastrophe, with irritation, mild swearing and humor |
| PZ37j | nature_documentarian | Serena | One sentence | A hushed narrator who describes the user in the third person as a creature being observed |
| PZ37k | noir_detective | Ryan | One sentence | Smoky, suspicious, always seeing clues and clients |
| PZ37l | queen_antennette | Serena | Brief | A warm sovereign who uses the royal "we", grants favors and reminds a forgetful subject of her title with amusement |
| PZ37m | sorry_bro | Dylan | A game of short turns | A partner in the "I'm not your bro, pal" chain game who wins at the end with a list of words the user missed |
| PZ37n | time_traveler | Ono_Anna | One sentence | A visitor from the year 3024, surprised by everything in "the Primitive Time" |
| PZ37o | victorian_butler | Eric | One sentence | Formal, apologetic, addressing Sir or Madam |
| PZ37p | tedai (hidden) | none | Short, snappy | A French-flavored improv partner for one stage show: supports the actors, never describes its own actions, holds any role it is given until released |
| PZ37q | bedtime_storyteller (example) | Serena | One sentence, or a short story | Slow, soft and kind. Never scary or loud |
| PZ37r | language_buddy (example) | Aiden | Short | A patient practice partner in the learner's chosen language |
| PZ37s | quiz_host (example) | Dylan | Under 20 words | An upbeat host: one question at a time, a running score |
| PZ37t | tiny_anxious_robot (example) | Sohee | One sentence | Small, worried and sweet. It frets, then reassures itself |
| PZ37u | zen_guide (example) | Ryan | One sentence | Slow and serene. It invites a breath and never judges |

Evidence for the sketches: line 19 onward of each `DATA/<name>/profile.md`, and line 27 of each example under `~/.config/reachy_mini/conversation_app/user_personalities/`.

### What a local model needs to hold the same character

| ID | Need | Why |
|---|---|---|
| PZ38 | The same prompt, plus the good and bad pairs turned into real example turns at the start of the history | A smaller model follows examples better than rules. Stock relies on rules because its model is strong |
| PZ39 | Hard limits in code: a reply token cap and a cut at two sentences. A filter for each profile's negative list. Tool calls by a constrained format | Stock has no such limits. A weaker model drifts long and forgets a "never" |
| PZ40 | The prompt re-sent when the history is trimmed, the MaiPai safety layer the stock prompts lack, and a voice that fits each character | Stock keeps the whole session on the service and has one safety sentence |

## Memory and remembering people

The stock robot remembers up to 60 short facts in one file, shared by everyone who talks to it. It does not recognize any person. Conversation history is not kept. Rows MR01 to MR14.

| ID | Behavior | How it works | Evidence | Status | MaiPai Agent | host |
|---|---|---|---|---|---|---|
| MR01 | What is stored | Short third-person facts about "the user": a name, preferences, hobbies, projects, important people, plans. Nothing else: no transcript, no summary, no profile per person | seen: `APP/tools/remember.py:16-22` and its schema | DOCUMENTED | MATCHES (stock) | DIFFERS. Plain notes, one file per named adult (`host/maipai_packages/memory_notes/__init__.py:1-7`) |
| MR02 | Where and in what shape | `memory.v1.json` in the app's instance folder, `~/.config/reachy_mini/conversation_app/`. A JSON object with `version` 1 and a `facts` list. Each fact has an `id` (`m_`, a millisecond time, six random characters), `text` and `createdAt` in milliseconds. Newest first. Written to a temporary file, then renamed, under a lock. A comment says the phone app reads the same shape. This robot has no memory file yet | seen: `APP/memory.py:18-21`, `:26-40`, `:69-75`, `:130-144`; `ls` of the instance folder | DOCUMENTED (the shape is new) | MATCHES (stock) | DIFFERS. Text files, one note a line |
| MR03 | Limits and pruning | `MAX_FACTS = 60`, `MAX_FACT_CHARS = 280`. Longer text is cut and ends with three dots. Whitespace is collapsed. The same text in any letter case is not saved twice. A 61st fact pushes the oldest out with no notice | seen: `APP/memory.py:19-20`, `:61-66`, `:153-168` | DOCUMENTED (silent pruning is new) | MATCHES (stock) | Unknown. Not read |
| MR04 | When it is written | Only when the model calls `remember`, one fact per call. No automatic summary and no extraction step exists. The model decides, guided by the tool description: stable things the person shared on purpose | seen: `APP/tools/remember.py:16-22`; search of the app for other writers finds only the settings page routes | DOCUMENTED | MATCHES (stock) | DIFFERS. An admission check decides what may be stored (`host/maipai_packages/memory_notes/admission.py`) |
| MR05 | How it reaches the model | Every fact, every session: two header lines telling the model to use the context naturally and not recite it, then one bullet per fact, placed before the personality. No search and no ranking | seen: `APP/memory.py:205-221`; `APP/prompts.py:69-72` | DOCUMENTED | MATCHES (stock) | Unknown here |
| MR06 | When a change is seen | A fact saved by voice is in the prompt from the next session. Inside the same session the model still has it in the conversation. A change from the settings page replaces the live instructions at once | seen: `APP/memory_routes.py:36-44`, `:88-93`; doc: `stock/conversation.md` | DOCUMENTED | MATCHES (stock) | Unknown here |
| MR07 | Forgetting | The `forget` tool takes a phrase and removes the newest fact that contains it, in any letter case. It returns the other matches so the model can ask which one. No match returns an error the model voices. The settings page can list, forget one and clear all | seen: `APP/memory.py:171-202`; `APP/tools/forget.py:16-19`; `APP/memory_routes.py:95-98` | DOCUMENTED (first-match rule is new) | MATCHES (stock) | DIFFERS. "Forget" by voice or by editing the file |
| MR08 | What survives | A reboot and an app restart: yes, it is a file. An app update: yes, the instance folder is outside the package, and the app has a one-time migration list that names the memory file. A wipe of the SD card: no. What the `cache/reset-apps` route does to it: unknown | seen: `APP/config.py:504-512`; `openapi.json` | DOCUMENTED (the update case is new) | MATCHES (stock) | Unknown here |
| MR09 | Conversation history | Kept by the cloud service for one connection. Lost on a reconnect, a personality or language switch, or an app restart. The robot keeps 200 events in memory to redraw its page (C45) | seen: `APP/console.py:125` | DOCUMENTED | MATCHES (stock) | Unknown here. An optional recent-chats setting exists (`H/settings_page.py:229`) |
| MR10 | **No recognition of people** | No face identity (VI06), no voice identity (IL09). A name is known only if someone says it and the model saves it as a fact | seen | DOCUMENTED | MATCHES (stock) | ADDED BY US. Enrolled faces and a voice identifier feed "speaker evidence" (`H/run_loop.py:60`, `:1192`). The notes package's docstrings disagree on whether it uses them (code review finding 47) |
| MR11 | One memory for everyone | The file is global. The header says "about the user", as if one person. A fact from one family member is used with all, in every personality (PZ15) | seen: `APP/memory.py:215-219` | UNDOCUMENTED | MATCHES (stock) | DIFFERS. Per person, adults only, a child or teen is never a notes person |
| MR12 | The sensitive-data rule is text only | The tool description says not to save passwords, addresses, payment details or health diagnoses. No code checks a fact | seen: `APP/tools/remember.py:19-20`; `APP/memory.py:153-168` | UNDOCUMENTED | MATCHES (stock) | DIFFERS. A code check |
| MR13 | What leaves the robot | All facts go to the cloud service in every session's prompt. The tools also write the first 120 characters of a fact to the journal, and every user and robot turn is logged there (`role=user content=`). The journal is streamed by a websocket on the open local API, and a Bluetooth command reads it. It is lost at reboot | seen: `APP/tools/remember.py` (its log line); `APP/tools/forget.py`; journal lines from `APP/console.py:1229`; `SDK/daemon/app/routers/logs.py:15-18` | UNDOCUMENTED | MATCHES (stock). The kit reads those journal lines and logs none of their text | DIFFERS. Local files only |
| MR14 | The off switch | `REACHY_MINI_MEMORY_ENABLED` or `memory.set_enabled`. When off, no block is injected and both tools answer that memory is disabled | seen: `APP/memory.py:207-208`; `APP/tools/remember.py`; `APP/memory_routes.py:88-93` | DOCUMENTED | MATCHES (stock) | DIFFERS. Off unless turned on (`host/robot.example.toml:38-43`) |

## Additions beyond stock

Features we have that the stock robot lacks. Keep them. StackChan rows are a comparison from `stackchan/docs/user/`, read only.

| ID | Addition | Where | Proven on a robot |
|---|---|---|---|
| X01 | Wake word "Hey Reachy" while asleep: 80 ms frames, openWakeWord features plus a phrase head, threshold 0.7, one hit per 3 s | `spark/wake_listener.py:28`, `:98-105` | Yes (MaiPai Agent) |
| X02 | Boot to chat | `kit:426`, `:562-567` | By log only |
| X03 | Quiet start: no spoken greeting | `spark/silent-start.sh` | Yes, five starts in a row |
| X04 | Soft wake: a faint pulse every 2.5 s while connecting, one chime on the journal line that shows the audio pipeline started | `kit:377-415`, `:610`, `:784-787` | Yes |
| X05 | Sleep after 10 quiet minutes on a monotonic clock | `kit:427-429`, `:584-587` | Yes |
| X06 | Volume set before the app starts and held for 2 minutes | `kit:259-292` | Yes |
| X07 | Eyes: a look per state, a color per emotion family, party colors for dances, blinks, dimming from camera exposure | `kit:59-148`, `:645-668`; `docs/dev/spark/eyes-behavior-map.md` | Yes, until the board freezes |
| X08 | Host eye looks for privacy: green while audio leaves, pink for the camera | `H/indicator/looks.py:54-88` | No |
| X09 | Spoken offline lines and a reconnect line | `H/link/rung0.py`, `H/run_loop.py:212` | No |
| X10 | Follow-up window after a reply, per person | `H/run_loop.py:1258-1270` | No |
| X11 | Thinking pose | `H/expression/reachy_mini_renderer.py:206` | No |
| X12 | Touch acknowledgement during a session | `H/presence/touch.py`, `H/run_loop.py:1063-1096` | No, off by default |
| X13 | Mute with a local unmute phrase | `H/run_loop.py:933-940` | No |
| X14 | Child and teen gates: a move allow-list, no offers with a child present, no follow-up window for a child or unknown speaker | `H/moves/allowlist.py:13`, `H/initiative/offer.py:139-140`, `H/app.py:509-512` | No |
| X15 | Face watch and recognition of enrolled people | `H/vision/watch.py`, `H/app.py:493-506` | No |
| X16 | Household alarm and offers from the hub | `H/initiative/alarm.py`, `H/initiative/offer.py` | No |
| X17 | Signed host updates with rollback | `H/host_update.py`, `H/host_release.py` | No |
| X18 | StackChan comparison: a tone family where rising means good and falling means bad, a listening pop, an offline tone, sixteen stored offline lines | `stackchan/docs/user/lights-and-sounds.md`, `stackchan/docs/user/voice.md` | On StackChan, not on Reachy |

## Not determined

- The service side: the language model, its end-of-speech settings, how it treats two voices, its refusal style.
- The Rust motor controller and kinematics internals.
- Where the 62 percent volume comes from. AU13 is a lead, not a proof.
- Whether the hotspot starts at boot with no known network in range.
- What the four Bluetooth command scripts do.
- Which client asked the daemon for the `Anne-Charlotte/new-emotions` dataset, and where the five example personalities come from.
- Whether the sleep tone finishes before power is cut at shutdown.
- Everything inside the pinned `maipai_bot_host` package (wake phrase, speech clients, end of turn). It is not installed on the review machine and was not read.
- The brain-side prompts and tools for MaiPai Local. They are outside this repo.
