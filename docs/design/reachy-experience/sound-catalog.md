---
title: "Sound catalog: every tone and sound the stock Reachy Mini can make"
type: reference
audience: developer
---
# Sound catalog: every tone and sound the stock Reachy Mini can make

The stock robot holds 111 sound files: 6 system sounds, 85 emotion sounds and 20 community sounds. A conversation plays two of them, the wake and sleep tones. This catalog lists each file, its measured level, its trigger and what MaiPai does.

## Read the catalog

- **How it was measured.** The files were copied from one robot on 2026-12-09 and measured on another computer with `ffprobe` and the `volumedetect` filter of `ffmpeg`. Nothing was played. "Mean" and "peak" are in dB relative to full scale: 0 is the loudest a file can be, and a lower number is quieter.
- **Playback level.** No per-sound gain was found in the code. Every sound plays at the system volume (0 to 100 through `/api/volume/set`), after the speaker equalizer and limiter. So the file levels below are the differences a person hears.
- **Overlap with speech.** The speaker device is an ALSA mixer (`dmix`), so a sound and the voice can play together. Whether the daemon's player queues or mixes two sounds: not tested.
- **Repeats and cooldowns.** None were found. `POST /api/media/stop_sound` stops a sound.
- **Short names.** `SDK/` and `APP/` are Pollen's packages on the robot, `kit` is `spark/kit_service.py` and `H/` is `host/maipai_body/`, as in the [experience map](experience-map.md). U03 and similar IDs point at rows there.
- **MaiPai column.** MATCHES, DIFFERS, MISSING or MUTED BY US, for MaiPai Agent and for `host/`.

## System sounds

Path: `SDK/assets/`. All are WAV, 44.1 kHz, stereo.

| File | Format | Length | Mean | Peak | What it is | When it plays | Who plays it | MaiPai |
|---|---|---|---|---|---|---|---|---|
| `wake_up.wav` | 16-bit | 0.41 s | -21.1 | -12.0 | The wake tone, called a loud "toudoum" in `docs/dev/spark/design-lessons.md`. Not listened to for this catalog | 1. The wake move, after the head reaches neutral. 2. An antenna push while the robot is awake with no app, as an acknowledgement. Not at power on | The daemon backend (`SDK/daemon/backend/abstract.py:1207`, `SDK/daemon/app/startup_app.py:252`) and the SDK wake call an app makes (`SDK/reachy_mini.py:733`) | MaiPai Agent: MUTED BY US. The file on the robot is now silence, measured at -91 dB (`kit:344-366`). The original is kept in `~/maipai-kit/`. host: MATCHES when the daemon wakes the robot. The host's own wake path plays nothing |
| `go_sleep.wav` | 24-bit | 3.6 s | -17.0 | -0.4 | The sleep tone. Not listened to. Its peak is about 12 dB above the wake tone | The sleep move, in both branches, even when the head is already down (U05). Likely also at shutdown, when the daemon resets to sleep (U06): not confirmed | The daemon backend (`SDK/daemon/backend/abstract.py:1253`, `:1263`) and the SDK sleep call (`SDK/reachy_mini.py:765`) | MaiPai Agent: MATCHES. host: MISSING. Nothing calls the sleep move |
| `impatient1.wav` | 16-bit | 0.9 s | -23.9 | -15.5 | A short cue with the name of an emotion. Not listened to | Only the test button: `POST /api/volume/test-sound` | The daemon (`SDK/daemon/app/routers/volume.py:102-107`). Dashboard only | MaiPai Agent: MATCHES. host: MATCHES (daemon) |
| `count.wav` | 16-bit | 0.66 s | -22.9 | -12.8 | Unknown. Not listened to | Never. No code names this file | Nobody | Not applicable |
| `dance1.wav` | 16-bit | 0.99 s | -13.6 | -4.5 | Unknown. Not listened to. The loudest system file by mean level | Never. No code names this file | Nobody | Not applicable |
| `confused1.wav` | 24-bit | 5.71 s | -28.9 | -15.6 | Unknown. Not listened to. The same length as the `confused1` emotion sound | Never. No code names this file | Nobody | Not applicable |

## Sounds that do not exist

The stock robot has no sound for any of these. Each is a row with no file and no trigger.

| Moment | Stock | MaiPai |
|---|---|---|
| Power on, boot finished | None | MaiPai Agent: none. host: none |
| Listening started, or "I heard you" | None | MaiPai Agent: none (an eye blink). host: none (a move) |
| Thinking | None | None |
| Ready to talk after a wake | None | MaiPai Agent: ADDED, `ready.wav` |
| Connecting | None | MaiPai Agent: ADDED, `getting-ready.wav` |
| Error, lost connection, reconnected | None | MaiPai Agent: none. host: ADDED, spoken clips, not proven on a robot |
| Wi-Fi joined, hotspot started | None | None |
| Low battery, overheating | None | host: ADDED, spoken lines, not proven |
| Camera picture taken | None | None |
| Shutdown, apart from the sleep tone | None | None |

## MaiPai Agent cues (ours)

Path: `~/maipai-kit/sounds/`. Written once by `kit:325-341`. WAV, 22.05 kHz, mono, 16-bit.

| File | Length | Mean | Peak | What it is | When it plays | Who plays it |
|---|---|---|---|---|---|---|
| `getting-ready.wav` | 1.1 s | -31.5 | -20.2 | A faint low pulse at 262 Hz | Every 2.5 s while the chat app starts, for at most 45 s | The kit, through `POST /api/media/play_sound` (`kit:369-374`, `:401-405`) |
| `ready.wav` | 1.38 s | -22.8 | -9.8 | Two soft rising notes, 659 and 988 Hz | Once, when the journal shows the audio pipeline started | The kit (`kit:407-415`, `:784-787`) |

## Emotion sounds

Path: `~/.cache/huggingface/hub/datasets--pollen-robotics--reachy-mini-emotions-library/snapshots/<revision>/`. One `.ogg` beside each move's `.json`. All 85 are Ogg Opus, 48 kHz, mono. Two moves have no sound: `switch-personality` and `waiting`.

**Who plays them.** The daemon, when the daemon plays the move: `POST /api/move/play/recorded-move-dataset/{dataset}/{move}` or a remote session's play command (`SDK/daemon/backend/abstract.py:758-783`). The dashboard and the phone app use that path.

**Silent in chat (U03).** The conversation app plays the same moves frame by frame and never plays the file. So every row below is audible from the dashboard and silent in a conversation. The one exception is `write-tag`, which the app plays itself when it writes an NFC tag (`APP/rfid_routes.py:741-747`).

**Columns.** "Chat trigger" is the intent that picks this move first in `APP/tools/play_emotion.py:121-163`. "Pool" means the move can also come from the random pool of 47 (idle actions and unknown requests). "Backup" means it is picked only if the first move of an intent is missing. "None" means the conversation cannot reach it through the intent table or the pool. The gesture model may still pick it: its label list was not read. The MaiPai Agent column is the eye color family the kit shows (`kit:77-103`). The host column says whether `H/moves/pins.json` pins the move. The host plays no sound for any of them.

| File | Length | Mean | Peak | Chat trigger (silent) | MaiPai Agent eyes | host move |
|---|---|---|---|---|---|---|
| `amazed1.ogg` | 3.48 s | -27.0 | -17.3 | First pick for: amazed. Pool | surprised | Pinned |
| `anxiety1.ogg` | 7.25 s | -26.9 | -16.3 | First pick for: anxious. Pool | scared | Pinned |
| `attentive1.ogg` | 4.98 s | -34.3 | -19.3 | First pick for: attentive. Pool | curious | Pinned |
| `attentive2.ogg` | 6.28 s | -36.5 | -16.5 | Backup. Pool | curious | Pinned |
| `boredom1.ogg` | 16.62 s | -39.2 | -16.5 | Backup. Pool | sad | Pinned |
| `boredom2.ogg` | 15.2 s | -26.0 | -2.6 | First pick for: bored. Pool | sad | Pinned |
| `calming1.ogg` | 7.37 s | -24.7 | -7.5 | First pick for: calming | calm | Pinned |
| `cheerful1.ogg` | 3.79 s | -28.4 | -12.3 | None | happy | Pinned |
| `come1.ogg` | 2.14 s | -39.4 | -16.5 | None | curious | Pinned |
| `confused1.ogg` | 5.71 s | -25.9 | -12.7 | First pick for: confused. Pool | unsure | Pinned |
| `contempt1.ogg` | 3.19 s | -32.0 | -16.8 | None | disgust | Pinned |
| `curious1.ogg` | 9.94 s | -27.5 | -10.7 | None | curious | Pinned |
| `dance1.ogg` | 4.01 s | -19.6 | -4.6 | None | party | Pinned |
| `dance2.ogg` | 16.5 s | -29.6 | -16.3 | First pick for: dance. Pool | party | Pinned |
| `dance3.ogg` | 18.78 s | -27.7 | -3.0 | First pick for: excited. Pool | party | Pinned |
| `disgusted1.ogg` | 5.01 s | -27.9 | -17.5 | First pick for: disgusted. Pool | disgust | Pinned |
| `displeased1.ogg` | 3.49 s | -31.6 | -18.2 | First pick for: displeased. Pool | rage | Pinned |
| `displeased2.ogg` | 2.65 s | -29.9 | -11.9 | Backup. Pool | rage | Pinned |
| `downcast1.ogg` | 6.56 s | -19.6 | -7.6 | First pick for: downcast. Pool | sad | Pinned |
| `dying1.ogg` | 5.81 s | -25.6 | -3.4 | First pick for: dying. Pool | dying | Pinned |
| `electric1.ogg` | 4.25 s | -17.7 | -2.4 | First pick for: electric | electric | Pinned |
| `enthusiastic1.ogg` | 4.09 s | -20.3 | -6.3 | None | happy | Pinned |
| `enthusiastic2.ogg` | 4.47 s | -24.4 | -8.0 | None | happy | Pinned |
| `exhausted1.ogg` | 16.91 s | -32.4 | -7.6 | First pick for: tired. Pool | sad | Pinned |
| `fear1.ogg` | 3.2 s | -20.6 | -6.2 | Backup. Pool | scared | Pinned |
| `frustrated1.ogg` | 3.92 s | -25.4 | -13.8 | None | rage | Pinned |
| `furious1.ogg` | 6.46 s | -31.1 | -17.6 | None | rage | Pinned |
| `go_away1.ogg` | 4.19 s | -25.8 | -15.6 | First pick for: go_away | rage | Pinned |
| `grateful1.ogg` | 2.91 s | -28.8 | -13.7 | First pick for: grateful. Pool | happy | Pinned |
| `helpful1.ogg` | 3.96 s | -28.0 | -14.5 | First pick for: helpful. Pool | calm | Pinned |
| `helpful2.ogg` | 5.03 s | -31.0 | -16.2 | None | calm | Pinned |
| `impatient1.ogg` | 4.63 s | -31.0 | -15.6 | None | annoyed | Pinned |
| `impatient2.ogg` | 4.06 s | -29.4 | -19.2 | First pick for: impatient. Pool | annoyed | Pinned |
| `incomprehensible2.ogg` | 3.94 s | -31.3 | -15.3 | None | unsure | Pinned |
| `indifferent1.ogg` | 3.31 s | -25.1 | -9.0 | None | unsure | Pinned |
| `inquiring1.ogg` | 3.27 s | -27.0 | -8.7 | None | curious | Pinned |
| `inquiring2.ogg` | 4.59 s | -24.7 | -6.5 | None | curious | Pinned |
| `inquiring3.ogg` | 4.53 s | -23.7 | -5.2 | None | curious | Pinned |
| `irritated1.ogg` | 3.13 s | -28.7 | -13.2 | First pick for: irritated. Pool | annoyed | Pinned |
| `irritated2.ogg` | 4.15 s | -30.4 | -18.4 | Backup. Pool | annoyed | Pinned |
| `laughing1.ogg` | 4.38 s | -28.0 | -10.9 | Backup. Pool | laugh | Pinned |
| `laughing2.ogg` | 2.98 s | -28.4 | -11.0 | First pick for: happy. Pool | laugh | Pinned |
| `lonely1.ogg` | 8.32 s | -33.8 | -19.9 | First pick for: lonely. Pool | sad | Pinned |
| `lost1.ogg` | 7.04 s | -26.0 | -11.5 | None | unsure | Pinned |
| `loving1.ogg` | 5.27 s | -22.8 | -11.0 | First pick for: loving, goodbye. Pool | love | Pinned |
| `mini-deep-sleep.ogg` | 16.04 s | -17.5 | -0.3 | None | sleep | Excluded (antenna limit) |
| `no1.ogg` | 3.25 s | -35.0 | -18.0 | First pick for: no, no_firm. Pool | no | Pinned |
| `no_excited1.ogg` | 4.62 s | -28.8 | -11.1 | First pick for: no_excited. Pool | no | Pinned |
| `no_sad1.ogg` | 6.66 s | -31.8 | -16.9 | First pick for: no_sad. Pool | sadyesno | Pinned |
| `oops1.ogg` | 3.24 s | -33.8 | -11.6 | None | surprised | Pinned |
| `oops2.ogg` | 4.74 s | -38.0 | -13.9 | None | surprised | Pinned |
| `proud1.ogg` | 5.46 s | -24.7 | -11.5 | None | happy | Pinned |
| `proud2.ogg` | 3.52 s | -27.4 | -9.0 | None | happy | Pinned |
| `proud3.ogg` | 4.02 s | -27.8 | -6.9 | None | happy | Pinned |
| `rage1.ogg` | 4.09 s | -28.2 | -17.0 | First pick for: angry. Pool | rage | Pinned |
| `relief1.ogg` | 3.63 s | -20.6 | -1.7 | First pick for: relief | calm | Pinned |
| `relief2.ogg` | 6.23 s | -29.6 | -9.0 | Backup | calm | Pinned |
| `reprimand1.ogg` | 3.84 s | -21.0 | -5.5 | Pool | rage | Pinned |
| `reprimand2.ogg` | 8.26 s | -26.7 | -8.1 | Pool | rage | Pinned |
| `reprimand3.ogg` | 5.99 s | -35.8 | -15.0 | None | rage | Pinned |
| `resigned1.ogg` | 4.56 s | -41.0 | -16.8 | Pool | sad | Pinned |
| `sad1.ogg` | 6.9 s | -33.1 | -17.5 | First pick for: sad. Pool | sad | Pinned |
| `sad2.ogg` | 5.7 s | -39.9 | -18.9 | Backup. Pool | sad | Excluded (antenna limit) |
| `scared1.ogg` | 6.24 s | -18.8 | -2.9 | First pick for: scared. Pool | scared | Pinned |
| `serenity1.ogg` | 5.53 s | -33.3 | -19.8 | None | calm | Pinned |
| `shy1.ogg` | 7.3 s | -26.7 | -9.2 | First pick for: embarrassed. Pool | shy | Pinned |
| `sleep1.ogg` | 16.04 s | -17.5 | -0.5 | First pick for: sleepy. Pool | sleep | Pinned |
| `success1.ogg` | 2.85 s | -18.8 | -3.1 | First pick for: success. Pool | happy | Pinned |
| `success2.ogg` | 2.93 s | -22.3 | -8.1 | Backup. Pool | happy | Pinned |
| `surprised1.ogg` | 3.1 s | -23.0 | -6.5 | First pick for: surprised. Pool | surprised | Pinned |
| `surprised2.ogg` | 3.61 s | -28.6 | -6.4 | Backup. Pool | surprised | Pinned |
| `thoughtful1.ogg` | 5.67 s | -36.4 | -19.2 | First pick for: thinking. Pool | thinking | Pinned |
| `thoughtful2.ogg` | 6.25 s | -46.6 | -28.3 | Backup. Pool | thinking | Pinned |
| `tired1.ogg` | 9.13 s | -32.0 | -17.9 | None | sad | Pinned |
| `toc-toc-toc.ogg` | 13.44 s | -46.5 | -12.9 | None | knock | Pinned |
| `uncertain1.ogg` | 5.45 s | -30.6 | -14.3 | First pick for: uncertain. Pool | unsure | Pinned |
| `uncomfortable1.ogg` | 6.23 s | -32.3 | -18.9 | None | unsure | Pinned |
| `understanding1.ogg` | 4.17 s | -28.1 | -11.1 | None | calm | Pinned |
| `understanding2.ogg` | 2.92 s | -34.1 | -17.0 | First pick for: yes_understanding. Pool | calm | Pinned |
| `wake-mini-up.ogg` | 15.72 s | -24.3 | -8.8 | None | wake | Excluded (antenna limit) |
| `welcoming1.ogg` | 4.9 s | -17.8 | -7.0 | None | happy | Pinned |
| `welcoming2.ogg` | 3.74 s | -26.8 | -12.9 | First pick for: welcoming, greeting. Pool | happy | Pinned |
| `write-tag.ogg` | 5.07 s | -23.7 | 0.0 | Not by intent. Played with sound by the tag-write flow | tag | Not pinned |
| `yes1.ogg` | 3.95 s | -35.2 | -18.9 | First pick for: yes. Pool | yes | Pinned |
| `yes_sad1.ogg` | 5.61 s | -35.8 | -17.6 | None | sadyesno | Pinned |

Loudest by peak: `write-tag` (0.0), `mini-deep-sleep` (-0.3), `sleep1` (-0.5), `relief1` (-1.7), `electric1` (-2.4). Quietest by mean: `thoughtful2` (-46.6) and `toc-toc-toc` (-46.5). The spread is over 25 dB, so a build that plays these in chat should level them first.

## Dance sounds and music

- The 20 dances in conversation are procedural and have no sound or music (`reachy_mini_dances_library` holds no audio file).
- Three emotion moves are named as dances and have sounds: `dance1.ogg`, `dance2.ogg` and `dance3.ogg` (in the table above). The intents "excited" and "dance" pick `dance3` and `dance2`, silently.
- The recorded dance library (`pollen-robotics/reachy-mini-dances-library`) is not on this robot. Whether its moves have sounds: unknown.

## Community sounds

Path: `~/.cache/huggingface/hub/datasets--Anne-Charlotte--new-emotions/snapshots/<revision>/data/`. A community dataset of 26 moves, 20 with a sound. Ogg Opus, 48 kHz, mono. Nothing in the installed code names this dataset. A client can play any of them through the daemon's dataset route. Three files match stock files in length, level and size: `mini-deep-sleep`, `toc-toc-toc` and `wake-mini-up`. Two more match a stock file under a new name: `deep-sleep` and `toc-toc`.

| File | Length | Mean | Peak | When it plays | MaiPai |
|---|---|---|---|---|---|
| `chill.ogg` | 22.08 s | -31.0 | -5.3 | Only when a client asks the daemon to play this dataset's move | MaiPai Agent: MATCHES. host: MISSING |
| `dazed.ogg` | 9.02 s | -19.0 | -11.0 | Only when a client asks the daemon to play this dataset's move | MaiPai Agent: MATCHES. host: MISSING |
| `deep-sleep.ogg` | 16.04 s | -17.5 | -0.3 | Only when a client asks the daemon to play this dataset's move | MaiPai Agent: MATCHES. host: MISSING |
| `discovering.ogg` | 4.56 s | -22.4 | -8.6 | Only when a client asks the daemon to play this dataset's move | MaiPai Agent: MATCHES. host: MISSING |
| `hanging-out.ogg` | 14.78 s | -23.6 | -9.6 | Only when a client asks the daemon to play this dataset's move | MaiPai Agent: MATCHES. host: MISSING |
| `looking-above.ogg` | 2.36 s | -23.2 | -10.7 | Only when a client asks the daemon to play this dataset's move | MaiPai Agent: MATCHES. host: MISSING |
| `looking-around.ogg` | 6.86 s | -20.5 | -11.5 | Only when a client asks the daemon to play this dataset's move | MaiPai Agent: MATCHES. host: MISSING |
| `looking-down.ogg` | 2.2 s | -22.4 | -11.1 | Only when a client asks the daemon to play this dataset's move | MaiPai Agent: MATCHES. host: MISSING |
| `looking-left.ogg` | 2.24 s | -26.5 | -10.4 | Only when a client asks the daemon to play this dataset's move | MaiPai Agent: MATCHES. host: MISSING |
| `looking-right.ogg` | 1.74 s | -21.3 | -7.7 | Only when a client asks the daemon to play this dataset's move | MaiPai Agent: MATCHES. host: MISSING |
| `mini-deep-sleep.ogg` | 16.04 s | -17.5 | -0.3 | Only when a client asks the daemon to play this dataset's move | MaiPai Agent: MATCHES. host: MISSING |
| `no-way.ogg` | 3.56 s | -29.3 | -14.0 | Only when a client asks the daemon to play this dataset's move | MaiPai Agent: MATCHES. host: MISSING |
| `nodding.ogg` | 2.18 s | -20.3 | -10.4 | Only when a client asks the daemon to play this dataset's move | MaiPai Agent: MATCHES. host: MISSING |
| `pick-a-boo.ogg` | 3.38 s | -28.1 | -10.7 | Only when a client asks the daemon to play this dataset's move | MaiPai Agent: MATCHES. host: MISSING |
| `surprise.ogg` | 1.44 s | -21.8 | -9.1 | Only when a client asks the daemon to play this dataset's move | MaiPai Agent: MATCHES. host: MISSING |
| `toc-toc-toc.ogg` | 13.44 s | -46.5 | -12.9 | Only when a client asks the daemon to play this dataset's move | MaiPai Agent: MATCHES. host: MISSING |
| `toc-toc.ogg` | 13.44 s | -46.5 | -12.9 | Only when a client asks the daemon to play this dataset's move | MaiPai Agent: MATCHES. host: MISSING |
| `wake-me-up.ogg` | 16.78 s | -23.4 | -7.2 | Only when a client asks the daemon to play this dataset's move | MaiPai Agent: MATCHES. host: MISSING |
| `wake-mini-up.ogg` | 15.72 s | -24.3 | -8.8 | Only when a client asks the daemon to play this dataset's move | MaiPai Agent: MATCHES. host: MISSING |
| `whistling.ogg` | 2.32 s | -25.4 | -13.6 | Only when a client asks the daemon to play this dataset's move | MaiPai Agent: MATCHES. host: MISSING |

## Sounds inside the voice

The reply audio from the speech service is 16 kHz mono speech. Sighs, laughs, whispers and accents that some personalities ask for (`bored_teenager`, `nature_documentarian`, `tedai`) are made by the service's voice when the model writes them. No file on the robot holds them. What the service adds by itself: unknown, remote.

## Uploaded sounds

`GET /api/media/sounds` lists sounds a client uploaded (`POST /api/media/sounds/upload`). This robot has none. Any uploaded file can be played with `POST /api/media/play_sound`.

## Triggers without a file, and files without a trigger

**A trigger whose file is missing:** none found. The wake tone is the nearest case: the trigger fires and the file is silent on this robot, because MaiPai Agent replaced it.

**Moves that play with no sound file:** `switch-personality` and `waiting`.

**Files with no trigger at all:** `count.wav`, `dance1.wav` and `confused1.wav` in `SDK/assets/`.

**Files a conversation can never play:** all 85 emotion sounds except `write-tag`, and all 20 community sounds.

**Emotion moves a conversation cannot reach by intent or random pool (32):** `cheerful1`, `come1`, `contempt1`, `curious1`, `dance1`, `enthusiastic1`, `enthusiastic2`, `frustrated1`, `furious1`, `helpful2`, `impatient1`, `incomprehensible2`, `indifferent1`, `inquiring1`, `inquiring2`, `inquiring3`, `lost1`, `mini-deep-sleep`, `oops1`, `oops2`, `proud1`, `proud2`, `proud3`, `reprimand3`, `serenity1`, `tired1`, `toc-toc-toc`, `uncomfortable1`, `understanding1`, `wake-mini-up`, `welcoming1`, `yes_sad1`. They play only from the dashboard, a remote session or, perhaps, the gesture model.

## What MaiPai should decide

1. Keep or restore the wake tone. Its level is modest (peak -12 dB). The complaint was its timing, not its sound.
2. Play emotion sounds in conversation or stay silent like stock. Playing them is an addition, and the files need leveling.
3. Add the missing cues people expect: listening, error, offline and back online. StackChan has that family.

The proof script for this catalog is plan entry P26 in the [build and prove plan](build-and-prove-plan.md).

