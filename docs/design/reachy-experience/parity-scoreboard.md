---
title: "Parity scoreboard: each stock Reachy behavior on the four brain options"
type: reference
audience: developer
---
# Parity scoreboard: each stock Reachy behavior on the four brain options

One row per first-pass stock behavior in the experience map (138 rows), with its status on Stock, Local Mini, Own and Home, the closing slices and where the brain half is built. Home carries full parity: 48 of 118 rows today, 118 planned by day 13. Local Mini covers the basics: 48 of 81 today.

> **Not available yet.** MaiPai Local, the full local AI for Reachy Mini, is not ready and has not been tested on a robot. What runs on the robot today is [MaiPai Agent](../../dev/agent/index.md).

## Counts

<!-- counts:start -->
| Status | Stock | Local Mini | Own | Home |
|---|---|---|---|---|
| MATCH | 116 | 48 | 48 | 48 |
| MISSING | 4 | 34 | 11 | 71 |
| Not a goal | 0 | 37 | 0 | 0 |
| User's stack | 0 | 0 | 60 | 0 |
| N/A | 18 | 19 | 19 | 19 |
| Total | 138 | 138 | 138 | 138 |
<!-- counts:end -->

| Option | Its job | Target | Daily number |
|---|---|---|---|
| Stock | Pollen's own software and hosted service, as shipped: the baseline | 120 in-scope rows, reached on day 3 | none after day 3 |
| Local Mini | Proves local works quickly and covers the basics | 81: the 51 body rows plus 30 basics | Mini basics count |
| Own | The body works with the user's own speech and model endpoints, honest about what their stack lacks | 58: the 51 body rows plus 7 talk-loop rows; the rest follows the user's stack | Own count |
| Home | The whole stock experience and more | 118: every row except the 18 decided N/A, UP1 and UP3 | Home parity count, the headline |

Counted on 2026-12-10 from the rows below; slice 1 adds a counter that rewrites this block. The [daily plan](daily-plan.md) gives the counts per day.

## Read and update the board

**The four options** are four products, not a quality ladder. Stock is the bot maker's own software left as shipped (for Reachy, Pollen's app and its hosted realtime service, so its privacy notice applies). Local Mini is the catalog install of MaiPai Mini AI on one nearby computer, any of its four tiers. Own is the user's own speech-to-text, model and text-to-speech endpoints, with no hub. Home is the MaiPai Home hub, where the brain half of the stock product layer is built. The robot runs the body only under every option.

**Statuses.**

| Status | Meaning |
|---|---|
| MATCH | The robot does it the stock way on that option, a proof passed, and on Local Mini, Own and Home nothing leaves the home |
| MISSING | Not built or not proven on that option yet |
| Not a goal | Outside Local Mini's basics; Home covers it |
| User's stack | Depends on the endpoints the user brings; the dashboard says which of their features work |
| N/A | We chose not to copy it (a privacy rule or an owner decision in the daily plan). Counts as done, never as MATCH |

**Today** means MaiPai Agent on the robot (`spark/`), Pollen's conversation app 1.3.1 on its hosted service, daemon 1.16.0. Body rows marked MATCH were read on the robot on 2026-12-09 and 2026-12-10; slice 6 adds the script that proves the stock code is unchanged (`robot-inventory`). Body rows hold the same status on every option, because the body is the same.

**Columns.** Slices gives the Local Mini slice, then the Home slice (Reachy's consumer side); body rows give one slice. Brain half lives in names the Home-track slice (H1 to H10 in the daily plan) that builds the brain side in the Home repo.

**How a slice updates the board.**

1. The proof prints a PASS line per option, one option per run, on the sha that lands. Stock is the baseline for every later slice.
2. In the same commit, set the row to MATCH (or N/A for a decided difference) and run the parity counter with `--write` (an interim copy from slice 1; the shared one after slice 41).
3. Put the PASS lines and the counts line in the commit message (`Test:` line).
4. A row whose proof later fails goes back to MISSING that day, in its own commit.

**Coverage rule.** No row or slice may add a definition in this repo that belongs in the "Shared pieces" table of the daily plan. The scoreboard format and its counter are shared pieces (proposal C1); this page is Reachy's data in that format.

## Undocumented findings

| ID | Behavior | Stock mechanism | Stock | Local Mini | Own | Home | Slices (Mini; Home) | Brain half lives in |
|---|---|---|---|---|---|---|---|---|
| U01 | A failed connection is silent | error event logged, nothing played | N/A | N/A | N/A | N/A | 22 | decided |
| U02 | An emotion intent always plays the same move | first available move per intent | MATCH | MISSING | User's stack | MISSING | 17; 30 | Home (H2) |
| U03 | Emotions are silent in chat | app streams frames, no sound | MATCH | MISSING | User's stack | MISSING | 17; 30 | Home (H2) |
| U04 | Antenna push wakes it, ignored in a session | daemon antenna watcher | MATCH | MATCH | MATCH | MATCH | 6 | body |
| U05 | Sleep tone 3.6 s, wake tone 0.41 s | daemon sleep and wake moves | MISSING | MISSING | MISSING | MISSING | 11 | body |
| U06 | Power switch runs the sleep move | GPIO 23 service, reset to sleep | MATCH | MATCH | MATCH | MATCH | 6 | body |
| U07 | The goodbye cannot be interrupted | deaf flag after the sleep tool | MATCH | MISSING | User's stack | MISSING | 21; 34 | Home (H5) |
| U08 | App updates itself after a daemon update | boot check of the Hub | N/A | N/A | N/A | N/A | 13 | decided |
| U09 | Every scripted line goes through the model | say() injects a user message | MATCH | MISSING | MISSING | MISSING | 17; 29 | Home (H1) |
| U10 | move_head flattens antennas and body, 1 s | goto with antennas at 0 | MATCH | Not a goal | User's stack | MISSING | -; 30 | Home (H2) |
| U11 | Waking an awake robot does nothing | target tolerance check | MATCH | MATCH | MATCH | MATCH | 6 | body |
| U12 | Volume page test sound | volume router plays a WAV | MATCH | MATCH | MATCH | MATCH | 6 | body |
| U13 | "Look" never asks, saves stay quiet | rules in tool descriptions | MATCH | Not a goal | User's stack | MISSING | -; 37 | Home (H7) |
| U14 | Bluetooth runs four maintenance commands | Bluetooth service command list | MATCH | MATCH | MATCH | MATCH | 6 | body |
| U15 | Hotspot returns after a failed join | daemon starts its access point | MATCH | MATCH | MATCH | MATCH | 6 | body |
| U16 | Three sounds ship unused | files present, never named | MATCH | MATCH | MATCH | MATCH | 6 | body |

## Conduct and conversation

| ID | Behavior | Stock mechanism | Stock | Local Mini | Own | Home | Slices (Mini; Home) | Brain half lives in |
|---|---|---|---|---|---|---|---|---|
| C01 | Open microphone for the whole session | 20 ms blocks streamed | MATCH | Not a goal | User's stack | MISSING | -; 32 | Home (H4) |
| C02 | The server decides end of speech | server_vad session setting | MATCH | Not a goal | User's stack | MISSING | -; 32 | Home (H4) |
| C03 | Local detector drives pose and duck | Silero on the robot, 160 and 400 ms | MATCH | Not a goal | User's stack | MISSING | -; 32 | Home (H4) |
| C04 | Stops at once on confirmed speech | epoch flush on speech_started | MATCH | Not a goal | User's stack | MISSING | -; 32 | Home (H4) |
| C05 | Ducks to a quarter on suspected speech | stricter local detector, gain 0.25 | MATCH | Not a goal | User's stack | MISSING | -; 32 | Home (H4) |
| C06 | Two people are one voice | one channel, no separation | MATCH | Not a goal | User's stack | MISSING | -; 35 | Home (H4) |
| C07 | One reply at a time | serial worker, 5 retries | MATCH | MISSING | MISSING | MISSING | 17; 29 | Home (H1) |
| C08 | Speaks the moment audio arrives | 20 ms chunks, 0.1 s lead | MATCH | MISSING | MISSING | MISSING | 17; 29 | Home (H1) |
| C09 | Ignores its own start-up noise | first second dropped | MATCH | Not a goal | User's stack | MISSING | -; 32 | Home (H4) |
| C10 | One to two sentences, under 25 words | prompt text | MATCH | MISSING | User's stack | MISSING | 21; 31 | Home (H3) |
| C11 | Each personality sets its length | prompt text per profile | MATCH | Not a goal | User's stack | MISSING | -; 39 | Home (H10) |
| C12 | Nothing asks for a long answer | prompt text | MATCH | MISSING | User's stack | MISSING | 21; 31 | Home (H3) |
| C13 | Tool results summarized briefly | prompt text | MATCH | Not a goal | User's stack | MISSING | -; 30 | Home (H2) |
| C14 | Kind, no sarcasm | prompt text | MATCH | MISSING | User's stack | MISSING | 21; 31 | Home (H3) |
| C15 | No refusal policy | none on the robot | N/A | N/A | N/A | N/A | 21, 31 | decided |
| C16 | One safety sentence | prompt text | MATCH | MISSING | User's stack | MISSING | 21; 31 | Home (H3) |
| C17 | No child handling | none | N/A | N/A | N/A | N/A | 21, 31 | decided |
| C18 | Memory never stores secrets, saves quietly | remember tool description | MATCH | Not a goal | User's stack | MISSING | -; 36 | Home (H6) |
| C19 | Honest about limits | prompt text | MATCH | MISSING | User's stack | MISSING | 21; 31 | Home (H3) |
| C20 | English unless told otherwise | prompt text plus language line | MATCH | MISSING | User's stack | MISSING | 21; 31 | Home (H3) |
| C21 | A request to emote moves it that turn | prompt text | MATCH | MISSING | User's stack | MISSING | 21; 30 | Home (H2) |
| C22 | "Look" acts at once | camera tool description | MATCH | Not a goal | User's stack | MISSING | -; 37 | Home (H7) |
| C23 | Sleeps only when clearly asked | sleep tool description | MATCH | MISSING | User's stack | MISSING | 21; 30 | Home (H2) |
| C24 | Asks before canceling, never overwrites | tool descriptions | MATCH | Not a goal | User's stack | MISSING | -; 30 | Home (H2) |
| C25 | Relative volume reads first | volume tool description | MATCH | MISSING | User's stack | MISSING | 21; 30 | Home (H2) |
| C26 | A time answer explains its caveat | time tool description | MATCH | MISSING | User's stack | MISSING | 21; 31 | Home (H3) |
| C27 | A stage personality stays quiet | tedai prompt | MATCH | Not a goal | User's stack | MISSING | -; 39 | Home (H10) |
| C28 | Greets at every session start | injected greeting request | N/A | N/A | N/A | N/A | 21, 31 | decided |
| C29 | Never speaks first after the greeting | idle results not sent to the model | MATCH | MISSING | User's stack | MISSING | 21; 33 | Home (H5) |
| C30 | Idle fidgets are random, mostly nothing | weights 60, 16, 16, 8 | MATCH | MISSING | User's stack | MISSING | 21; 33 | Home (H5) |
| C31 | Goodbye from the model, then lies down | sleep tool, wait, sleep move | MATCH | MISSING | User's stack | MISSING | 21; 34 | Home (H5) |
| C32 | Touch in a conversation does nothing | watcher blocked while an app runs | MATCH | MATCH | MATCH | MATCH | 6 | body |
| C33 | A face appearing causes no reaction | tracking off until the tool | MATCH | MISSING | User's stack | MISSING | 21; 33 | Home (H5) |
| C34 | Sleeps after 24 quiet hours | app timeout 1440 minutes | N/A | N/A | N/A | N/A | 18 | decided |
| C35 | An unknown tag starts a guided script | NFC system events | MATCH | Not a goal | User's stack | MISSING | -; 39 | Home (H10) |
| C36 | Tools never block speech, one follow-up | background tasks, 30 s wait | MATCH | Not a goal | User's stack | MISSING | -; 30 | Home (H2) |
| C37 | Emotion move fixed per intent | see U02 | MATCH | MISSING | User's stack | MISSING | 17; 30 | Home (H2) |
| C38 | Gestures picked from the words | MiniLM classifier on the robot | MATCH | Not a goal | User's stack | MISSING | -; 30 | Home (H2) |
| C39 | A stuck link is dropped fast | 5 s send timeout, retries | MATCH | Not a goal | User's stack | MISSING | -; 29 | Home (H1) |
| C40 | A slow model gets no filler | nothing plays while waiting | MATCH | MISSING | MISSING | MISSING | 17; 29 | Home (H1) |
| C41 | Errors voiced only when the model hears | tool error forces a follow-up | MATCH | Not a goal | User's stack | MISSING | -; 30 | Home (H2) |
| C42 | A picture is a separate message | camera tool, then image message | MATCH | Not a goal | User's stack | MISSING | -; 37 | Home (H7) |
| C43 | Three prompt layers | memory, profile, language line | MATCH | Not a goal | User's stack | MISSING | -; 36 | Home (H6) |
| C44 | A personality switch restarts the talk | session rebuilt | MATCH | Not a goal | User's stack | MISSING | -; 39 | Home (H10) |
| C45 | History lives per connection | server holds it | MATCH | MISSING | MISSING | MISSING | 17; 29 | Home (H1) |
| C46 | The voice belongs to the personality | profile voice key | MATCH | Not a goal | User's stack | MISSING | -; 38 | Home (H8) |
| C47 | The tool description is the rule book | descriptions carry rules | MATCH | Not a goal | User's stack | MISSING | -; 30 | Home (H2) |
| C48 | No fixed lines | see U09 | MATCH | Not a goal | User's stack | MISSING | -; 29 | Home (H1) |

## Power, wake, listening and speaking

| ID | Behavior | Stock mechanism | Stock | Local Mini | Own | Home | Slices (Mini; Home) | Brain half lives in |
|---|---|---|---|---|---|---|---|---|
| B01 | Boot takes 18.7 s to the daemon | systemd unit after network | MATCH | MATCH | MATCH | MATCH | 6 | body |
| B02 | Service files heal at boot | launcher rewrites units | MATCH | MATCH | MATCH | MATCH | 6 | body |
| B03 | Boots asleep and silent | no wake on start | MISSING | MISSING | MISSING | MISSING | 11 | body |
| B04 | Startup app starts at the first wake | one-shot wake callback | MATCH | MATCH | MATCH | MATCH | 6 | body |
| B05 | App may update itself at boot | see U08 | N/A | N/A | N/A | N/A | 13 | decided |
| B06 | Move libraries refresh every 24 hours | daemon dataset task | N/A | N/A | N/A | N/A | 13 | decided |
| B07 | Power off runs the sleep move | see U06 | MATCH | MATCH | MATCH | MATCH | 6 | body |
| W01 | The wake move with its tone | neutral, tone, 20 degree roll | MISSING | MISSING | MISSING | MISSING | 11 | body |
| W02 | Wake to talking in 10 to 17 s | app start and session connect | MATCH | MISSING | MISSING | MISSING | 17; 29 | Home (H1) |
| W03 | The app wakes a sleeping robot | pose check, wake move | MATCH | MATCH | MATCH | MATCH | 6 | body |
| W04 | The sleep move | see U05 | MATCH | MATCH | MATCH | MATCH | 6 | body |
| W05 | After an app stops: limp or neutral | daemon app manager | MATCH | MATCH | MATCH | MATCH | 6 | body |
| W06 | A dashboard stop does not sleep it | stop closes the stream only | MATCH | MATCH | MATCH | MATCH | 6 | body |
| W07 | Sleeps after 24 quiet hours | see C34 | N/A | N/A | N/A | N/A | 18 | decided |
| W08 | A freed lock resets to sleep in 1.5 s | daemon lock handler | MATCH | MATCH | MATCH | MATCH | 6 | body |
| W09 | Asleep means motors off, head limp | sleep pose, torque cut | MATCH | MATCH | MATCH | MATCH | 6 | body |
| L01 | Microphone path, channel 0 | ALSA dsnoop at 16 kHz | MATCH | MATCH | MATCH | MATCH | 6 | body |
| L02 | Seven sound card values at start | app writes and verifies | MATCH | MATCH | MATCH | MATCH | 6 | body |
| L03 | Listening pose | antennas freeze, head settles | MATCH | Not a goal | User's stack | MISSING | -; 35 | Home (H4) |
| L04 | No "I heard you" sound | none (MaiPai Agent adds an eye look) | MATCH | MATCH | MATCH | MATCH | 6 | body |
| L05 | Settings page mutes the microphone | page setting | MATCH | MATCH | MATCH | MATCH | 6 | body |
| L06 | Sound direction is not used | chip angle ignored | MATCH | MATCH | MATCH | MATCH | 6 | body |
| S01 | Speaker path with equalizer and limiter | daemon player to dmix | MATCH | MATCH | MATCH | MATCH | 6 | body |
| S02 | Speech sway on six axes | daemon sway from played audio | MATCH | MISSING | User's stack | MISSING | 17; 29 | Home (H1) |
| S03 | Tracking pauses while it speaks | tracking weight to 0 | MATCH | Not a goal | User's stack | MISSING | -; 33 | Home (H5) |
| S04 | Equalizer gains per robot | daemon config | MATCH | MATCH | MATCH | MATCH | 6 | body |
| S05 | Reply latency, the person's real wait about 1.1 s | one socket, audio as it arrives | MATCH | MISSING | MISSING | MISSING | 17; 35 | Home (H4) |
| V01 | Sixteen personalities, fifteen shown | profile folders | MATCH | Not a goal | User's stack | MISSING | -; 39 | Home (H10) |
| V02 | Nine voices | speaker catalog of the voice model | MATCH | Not a goal | User's stack | MISSING | -; 38 | Home (H8) |
| V03 | A tag switches personality | NFC poll every 0.4 s | MATCH | Not a goal | User's stack | MISSING | -; 39 | Home (H10) |
| V04 | Ten languages or automatic | setting plus prompt line | MATCH | Not a goal | User's stack | MISSING | -; 38 | Home (H8) |

## Body, sounds, network and apps

| ID | Behavior | Stock mechanism | Stock | Local Mini | Own | Home | Slices (Mini; Home) | Brain half lives in |
|---|---|---|---|---|---|---|---|---|
| M01 | One writer, three layers | app loop, daemon blend | MATCH | MATCH | MATCH | MATCH | 6 | body |
| M02 | Moves hand over smoothly | 0.6 s minimum-jerk blend | MATCH | MATCH | MATCH | MATCH | 6 | body |
| M03 | Breathing | z 5 mm at 0.1 Hz, antennas 15 degrees | MATCH | MATCH | MATCH | MATCH | 6 | body |
| M04 | Idle actions every 3 minutes | see C29, C30 | MATCH | MISSING | User's stack | MISSING | 21; 33 | Home (H5) |
| M05 | Recorded emotions | 87 moves at recorded speed | MATCH | MISSING | User's stack | MISSING | 17; 30 | Home (H2) |
| M06 | Twenty procedural dances | functions of time at 114 BPM | MATCH | MISSING | User's stack | MISSING | 17; 30 | Home (H2) |
| M07 | Gestures while talking | see C38 | MATCH | Not a goal | User's stack | MISSING | -; 30 | Home (H2) |
| M08 | Head moves by tool | see U10, plus sweep_look | MATCH | Not a goal | User's stack | MISSING | -; 30 | Home (H2) |
| M09 | Limits and motor faults | daemon limits, error reads | MATCH | MATCH | MATCH | MATCH | 6 | body |
| M10 | Torque on never snaps | targets copied before enable | MATCH | MATCH | MATCH | MATCH | 6 | body |
| K01 | Sees only when the model asks | camera tool | MATCH | Not a goal | User's stack | MISSING | -; 37 | Home (H7) |
| K02 | Face tracking | daemon tracker, a tool turns it on | MATCH | Not a goal | User's stack | MISSING | -; 30 | Home (H2) |
| K03 | One camera, shared | daemon owns it | MATCH | MATCH | MATCH | MATCH | 6 | body |
| K04 | No face memory | nothing identifies a person | MATCH | MATCH | MATCH | MATCH | 6 | body |
| A01 | Antenna push wakes it | see U04 | MATCH | MATCH | MATCH | MATCH | 6 | body |
| A02 | Antennas carry mood | rest, fold, sway, freeze | MATCH | MATCH | MATCH | MATCH | 6 | body |
| A03 | No other touch sense | IMU read by a tool only | MATCH | MATCH | MATCH | MATCH | 6 | body |
| T01 | Wake tone, 0.41 s | daemon wake move | MISSING | MISSING | MISSING | MISSING | 11 | body |
| T02 | Sleep tone, 3.6 s | daemon sleep move | MATCH | MATCH | MATCH | MATCH | 6 | body |
| T03 | Test sound, 0.9 s | see U12 | MATCH | MATCH | MATCH | MATCH | 6 | body |
| T04 | Emotion sound files | played by the daemon's move path | MATCH | MATCH | MATCH | MATCH | 6 | body |
| T05 | Any app plays a file through the daemon | POST /api/media/play_sound | MATCH | MATCH | MATCH | MATCH | 6 | body |
| T06 | No tone for listening, errors or a lost link | none exist | N/A | N/A | N/A | N/A | 22 | decided |
| VO1 | Volume API | /api/volume routes | MATCH | MATCH | MATCH | MATCH | 6 | body |
| VO2 | Speaker returns to 62 percent | cause unproven | N/A | N/A | N/A | N/A | 5 | decided |
| VO3 | Volume by voice | volume tool | MATCH | MISSING | User's stack | MISSING | 21; 30 | Home (H2) |
| E01 | The stock robot has no lights | none | N/A | N/A | N/A | N/A | 18 | decided |
| E02 | The eyes board can freeze | third-party firmware | N/A | N/A | N/A | N/A | 14 | decided |
| N01 | Wi-Fi and hotspot fallback | see U15 | MATCH | MATCH | MATCH | MATCH | 6 | body |
| N02 | Bluetooth setup | GATT service with a PIN | MATCH | MATCH | MATCH | MATCH | 6 | body |
| N03 | The chip does not roam | no scan while linked | MATCH | MATCH | MATCH | MATCH | 6 | body |
| N04 | A lost cloud link is silent | see U01 | N/A | N/A | N/A | N/A | 22 | decided |
| N05 | The local API has no login | host and origin checks only | N/A | N/A | N/A | N/A | 4 | decided |
| N06 | Telemetry is on | usage events every 60 s | N/A | N/A | N/A | N/A | 4 | decided |
| N07 | Logs do not survive a reboot | volatile journal | N/A | N/A | N/A | N/A | 8 | decided |
| N08 | The clock can jump at boot | no clock battery | MATCH | MATCH | MATCH | MATCH | 6 | body |
| AP1 | One app at a time | daemon app manager | MATCH | MATCH | MATCH | MATCH | 6 | body |
| AP2 | Seventeen core tools, four remote | tool folder | MATCH | Not a goal | User's stack | MISSING | -; 30 | Home (H2) |
| AP3 | Settings page on port 7860 | served by the app | MATCH | MATCH | MATCH | MATCH | 6 | body |
| AP4 | Background tool housekeeping | cleanup every 5 minutes | MATCH | MATCH | MATCH | MATCH | 6 | body |
| UP1 | Updates start when asked | daemon updater | MATCH | MATCH | MATCH | MATCH | 13 | body |
| UP2 | Except the app after a daemon update | see U08 | N/A | N/A | N/A | N/A | 13 | decided |
| UP3 | The robot says whether an update exists | status tool, software topic | MATCH | N/A | N/A | N/A | 13 | decided |

UP1 and UP3 become N/A on Local Mini, Own and Home in slice 13: with outbound traffic closed under those options, updates run only through our maintenance window (lesson 19 in [lessons learned](lessons-learned.md)). V03 and C35 also need an NFC tag on the head, which only the owner can place.

## Second-pass rows, tracked by group

These rows are not in the counts.

| Rows | Area | Where it lands | Slices |
|---|---|---|---|
| LG01 to LG10 | Languages | Home (H8); Stock as shipped | 38 |
| AN01 to AN07 | Stock motion sources | Body, with moves chosen by the brain | 17, 30 |
| AN08 to AN17 | Community moves, apps, sounds, personalities | N/A off Stock for the app store and remote tools (privacy); stock sounds checked | 4, 13, 22 |
| VI01 to VI05, VI07, VI09, VI11, VI12 | Camera and face detection | Body (daemon) | 30 |
| VI06, VI08 | Recognition (a Home addition), scene description | Home (H7) | 37 |
| VI10 | Remote viewing while signed in | Stock as shipped, named in the notice; N/A elsewhere, blocked by the egress rule | 12, 13 |
| HM01 to HM16 | Hardware monitoring | Body; our readings are additions | 19, 28 |
| AU01 to AU13 | Audio processing | Body; AU12 and AU13 handled by the volume slice | 5, 19, 35 |
| IL01 to IL61 | Installed libraries, models, tools | Fixture, compared at each visit | 6 |
| PZ01 to PZ40 | Personality and character | Home (H3, H10); Local Mini keeps one default character | 21, 31, 39 |
| MR01 to MR14 | Memory | Home (H6) | 36 |

## Beyond stock

Additions the stock robot lacks. They never count toward parity, and each can be switched off.

| ID | Addition | Status today | Slice |
|---|---|---|---|
| Dashboard | Shared dashboard with robot state and the four-option brain switch | none | 26, 27a (both proven 2026-12-11; Stock consent: 27b, waits for the consent tag) |
| Clips | Canned lines when the nearby computer is down or lost, played on the robot | none | 22, 25 |
| X01 | Wake word while asleep | MaiPai Agent, with a non-commercial model | 24 |
| X02 | Boot to chat | MaiPai Agent, on by default; becomes off by default | 11 |
| X03 | Quiet start, no spoken greeting | MaiPai Agent, proven five times | 21, 31 |
| X04 | Getting-ready pulse and a ready chime from a real signal | MaiPai Agent | 11, 32 |
| X05 | Sleep after 10 quiet minutes | MaiPai Agent | 18 |
| X06 | Volume set before audio starts, held | MaiPai Agent, holds only against 62 | 5 |
| X07, X08 | Eyes: a look per state; privacy looks | MaiPai Agent until the board freezes; host unproven | 14, 18 |
| X09, X18 | Notice when the brain is lost; rising and falling tones | host unproven; StackChan only | 22 |
| X10, X11, X13 | Follow-up window, thinking pose (off by default), mute phrase | host, unproven | 32 |
| X12 | Touch acknowledgement in a session | host, off by default | 20 |
| X14, X15, X16 | Child and teen gates, recognition, household alarms and offers | host, unproven | Home (31, deferred) |
| X17 | Signed host updates with rollback | host, unproven | 42 |
| MD06, MD28, MD35 | One cue channel, deaf window, sound sentry | none | 32 |
| MD11, MD12 | Emotion sound with the move (option, off by default) | none | 30 |
| MD51, MD61, MD62 | Health names the motor, start versus fault, clock ceiling | none | 28 |
| MD05, MD55 | Goodbye that finishes, hold before limp | none | 16, 34 |
| MD58, MD64 | Battery probe, voltage log | none | 19 |
| Later | Look-around, energy and dozing, sound events, timers, voice seed, lifetime record | none | deferred |

## Proven on the robot so far

Result lines from `.runs/proofs.tsv`, 2026-12-10. Slices 1 to 5 are tooling and robot hygiene: they change no row's status.

| Slice | Proof | Result |
|---|---|---|
| 1 | `bash scripts/verify.sh robot`; `bash scripts/parity-count.sh --check` | PASS daemon=1.16.0 loop_hz=49.7; PASS stock=116 mini=48 own=48 home=48 total=138 |
| 2 | `bash scripts/verify.sh spark-deploy` | PASS stamp=ok hashes=ok kit_running=1 rollback_ok=1 |
| 3 | `bash scripts/verify.sh host`; `bash scripts/verify.sh host-reach` | PASS daemon=1.16.0 state_read_ms<=200 robot_lock=not_taken |
| 4 | `bash scripts/verify.sh robot-egress`; `bash scripts/verify.sh robot-ports` | PASS telemetry=false posthog_conns=0 (180 s asleep); PASS allowed=200 denied=timeout ssh_ok=1 |
| 5 | `bash scripts/verify.sh robot-volume` | PASS at_130s=setting max_off_s=0 login_changes=0 (the run saw no reset, so it shows the hold, not the cause of AU13) |
| 8 (A) | `bash scripts/verify.sh robot-journal` | PASS config=ok journal_dirs=1 used_mb=17; reboot_proof=pending (run with `ROBOT_JOURNAL_REBOOT=1` or after a planned power cycle) |
| B | `bash scripts/verify.sh robot-wifi` | PASS powersave_off=3/3 loss=0/60 p95_ms=7.18 max_ms=34.3 |
| C | `bash scripts/verify.sh robot-link` | PASS down_checks=9 recovery_action=1 stood_down=1 (dry run; real `nmcli` not run by the proof) |
| 7 | `bash scripts/verify.sh mini-install` | FAIL (not DONE): the install and 3 typed turns work (tier=small, non_lan=0, tiers_offered=4), but the model server's RSS is 8.03 GB against the 3.5 GB the catalog states for Small on this Mac; reported to bot-host as a finding, threshold not loosened |
| 26 | `bash scripts/verify.sh dashboard` | PASS http=200 state_matches_daemon=1 page_renders=1 within the first minute; OPEN BUG: the dashboard's robot feed stops after about 140 s ("body lost", websocket keepalive timeout) although a standalone feed client runs 90 s fine; not yet explained (caffeinate did not fix it) |
| 28 | `bash scripts/verify.sh brain-switch` (rerun after the shell change) | NOT PASS, environment: switch to Local Mini 30.3 to 31.4 s against the 30 s limit, front start 35.5 to 37.6 s; the previous release fails the same way on the same day, so the shell change is not the cause. Everything else holds: no fallback to Stock, health shown, missing brain hidden. Pages proven by `host/tests/test_dashboard_shell.py` and the screenshots in `screens/shell-*.png` |

