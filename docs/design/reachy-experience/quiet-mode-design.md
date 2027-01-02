---
title: "Quiet mode: how Reachy stops talking, stays quiet and asks to speak again"
type: reference
audience: developer
---
# Quiet mode: how Reachy stops talking, stays quiet and asks to speak again

A design for "be quiet". The body stops speech at once, holds the speaker at zero, and stays quiet for a timer that grows each time the owner says no to a whispered "may I talk again?". The body decides and enforces, so it works on MaiPai-enabled brain options; Stock has no MaiPai behavior. Nothing is built or tested yet.

## How to read this page

- **Status.** Design only. Every number is a starting value, unverified until its slice in section 10 measures it.
- **Names.** "Hush" is the first two seconds, when speech is cut. "Quiet" is the held state. "Stage" is a rung of the duration ladder. "Ask" is the whispered permission request.
- **Code references.** `kit` is `spark/kit_service.py`. Experience-map rows (C04, U07, AP3, VO1, L05, IL08) are in [experience-map.md](experience-map.md). Sound facts are in [sound-catalog.md](sound-catalog.md). Screens and calls are in [people-and-sources-design.md](people-and-sources-design.md).
- **Research status.** Each source in section 11 is marked READ (the page was opened), SNIPPET (only a search-result summary was seen) or UNVERIFIED (not opened).
- **What I could not read.** The Home safety document named in the brief, `docs/SAFETY.md`, was not reachable from this session, so section 6 states the safety rule as a requirement for Home to confirm.

## 1. The behavior in one page

Four short scenes. "R" is the robot.

**Scene 1: the first hush.** R is answering a long question.

> Owner: "Okay, that's enough."
> R stops mid-word. Eyes go dim, antennas lower. It says nothing.
> Ten minutes later, in a whisper, only if someone is in the room: "May I talk again?"
> Owner: "Yes."
> R: antennas lift, eyes brighten. It answers the next thing it is asked.

**Scene 2: the owner says no.**

> Owner: "Shh." (at the ask)
> R stays quiet, no words. The quiet is now one hour.
> An hour later, whisper: "Is it okay to talk now?"
> Owner: "No."
> R stays quiet until 7 the next morning. It does not ask again today.

**Scene 3: a hint, not a command.**

> Owner, to a friend: "I need some quiet time to work."
> R does not change state. If it was addressed, it dips its antennas once. The brain may offer quiet; the body never starts it on a hint.

**Scene 4: quiet, then a direct question.**

> R is in stage 1 quiet. Owner: "Hey Reachy, is it going to rain?"
> R looks up, nods its head once (heard you). At most once in 10 minutes, in a whisper: "Want me to answer?"
> Owner: "Yes." R answers aloud, and the quiet ends.
> Owner: "No." R says nothing. The question and answer wait on the dashboard captions.

What the owner gets: a command that works the first time, a robot that does not drift back to talking, a question rather than a surprise when quiet ends, and a longer rest each time the answer is no.

## 2. States and transitions

### The states

| State | Meaning | Speech | Visible look |
|---|---|---|---|
| S0 TALKING | Normal conduct | Allowed | Normal |
| S1 HUSHED | Two seconds after an accepted command: speech cut, queue flushed, speaker held at zero | Cut | Quiet look starts |
| S2 QUIET (stage 1) | Held, timer running. Default 10 minutes | None | Quiet look |
| S3 ASKING | Timer ended and the ask preconditions hold. One ask is open for 20 s | One whispered ask | Ask look: antennas half up, eyes slow pulse |
| S4 EXTENDED (stage 2 or 3) | Held, longer timer. Stage 3 runs to the natural point | None | Quiet look |
| S5 RESUMED | Talking again. The ladder position is remembered for the decay window (120 minutes) | Allowed | Normal |

S5 behaves like S0. The difference is memory: a new quiet command inside the decay window goes to the next stage, not back to stage 1. When the window passes with no command, S5 becomes S0 and the ladder resets.

### Transitions

| From | Event | To | Notes |
|---|---|---|---|
| S0 or S5 | Accepted quiet command (section 3) | S1 | From S5 the stage is the next one up; from S0 it is stage 1 |
| S1 | Speaker read back at zero, or 2 s passed | S2 or S4 | Persist the state file before leaving S1 |
| S2, S4 | Timer ends, stage 1 or 2, ask preconditions hold | S3 | Preconditions in section 5 |
| S2, S4 | Timer ends, preconditions do not hold | Same state, wait | Re-check every 30 s for at most 2 hours, then S5 silently |
| S4 stage 3 | Natural point reached | S3 at the first presence after it | Night gate applies |
| S3 | Yes-class answer | S5 | Flush any reply to the answer, then lift the speaker |
| S3 | No-class answer | S4, next stage | Stage 3 repeats |
| S3 | Silence for 20 s | S3 once more, then S4 next stage | Silence is never a yes |
| S3 | Ambiguous answer | S3 once more | Counts toward the two-ask limit |
| S2, S4 | Addressed quiet command | Next stage up, capped at 3 | A repeat means the quiet leaked |
| S2, S4 | Resume phrase, dashboard Resume, or a distress phrase | S5 | Distress also lifts the speaker at once |
| S1, S2 within 20 s | Undo phrase ("not you", "keep going") | S0 | No escalation, counted as a false positive |

### How other states interact

| Other state | Rule |
|---|---|
| Sleep | Quiet survives sleep. The robot does not wake itself to ask. Waking by touch or wake word keeps quiet on. Sleep tones are silent because the speaker is held at zero |
| Awake, auto-sleep timer | Unchanged: 10 quiet minutes on MaiPai Agent (X05). Quiet speech does not count as activity |
| `call` mode | A room person can set quiet. It then also covers remote people: nobody on the call gets a spoken reply. No ask is played, because the call would carry it |
| `call_suspected` | The ask waits. The one question the call design allows ("Is that a call I should join?") is shown by look, not by voice |
| `playback` (TV, film, stream) | Words from a screen never start, extend or end quiet. The echo guard drops screen speech that repeats the robot's last reply |
| Alarm or timer ringing | Plays on top of quiet (section 6) |
| Mic off (listen level 3, section 7) | Quiet holds. Only the dashboard, touch or the timer can end it |

## 3. Triggers and phrases

### Who decides

The body is the sole authoritative state holder and enforces quiet. Home mirrors state for its UI and never persists a competing quiet state. The body decides. The matcher is a small deterministic grammar on the transcript, so it is instant, offline and the same for every brain. A brain may also ask for quiet through a tool, and the body then runs the same state machine. The brain never holds the state.

| Brain | Where the transcript comes from | Who matches | How the body mutes | What the brain knows |
|---|---|---|---|---|
| Stock | No MaiPai transcript matcher or quiet behavior | None | None | None |
| MaiPai Agent (hosted brain, kit on) | Daemon journal line | Kit body | Interrupt, stop sound, hold volume at 0 | Nothing; hosted service cannot be changed |
| Local Mini | The hub speech stream into the body | The body, plus a brain tool `quiet.request` | Speech gate at the playback seam, volume as the fallback | A `quiet.state` message, so it stops rendering speech |
| Own | Same as Local Mini, through the Own protocol | The body | Speech gate at the playback seam. Any brain output is dropped | The same message, which a simple brain may ignore |
| Home | The hub speech stream | The body for hard commands, Home's model for soft requests through the tool; the body is the sole authoritative state holder | Speech gate, and Home skips text-to-speech | `quiet.state`, plus Home's own scheduled quiet hours (CR-14) feed the same check |

A body-level gate is the key choice. It works when the brain is Pollen's service, when the brain computer is off and when a brain ignores the message.

### Stock: how it works and what it costs

The kit sees the user's words in the journal after the service finishes the transcript. On a match it runs, in order:

1. Interrupt the stock app: the JSON-RPC `interrupt` on its settings page, port 7860 (AP3).
2. `POST /api/media/stop_sound` for any emotion or cue sound in flight.
3. `POST /api/volume/set` with 0, then hold it at 0 with a 1 s check.
4. Show the quiet look.

What this costs on MaiPai Agent with the hosted brain and kit enabled:

- **The model keeps working.** It hears every turn, replies, and its audio plays at volume 0. Cloud cost and the reply text on the page continue. The page shows the reply the person never hears.
- **A leak window.** The hosted app already stops its voice when the owner talks over it (C04). The risk is the reply to "be quiet" itself: "Okay, I'll be quiet." The journal line comes after the final transcript, and first audio can follow in 8 to 945 ms after final transcript on 13 turns (S05; median 57 ms). First syllables can leak on the hosted brain. Set Q1's pass bar to reply cut within 500 ms of first audio in 9 of 10 runs; this path exists only if hosted brain with kit remains selectable.
- **Volume resets.** The app resets the speaker to 62 at start and on connect, and the kit's own `set_volume_now`, `hold_volume` and `default-volume.sh` all push the speaker to `KIT_VOLUME` (design lesson 1). All four must read the quiet state first, or quiet breaks on every wake.
- **Idle moves continue.** The stock idle draw (dance 0.16, emotion 0.16, look 0.08 every 180 s, C29 and C30) is the app's. Its sounds are muted by volume 0. Its motion is not. Stopping a move through the daemon is not verified.
- **No safety floor.** Stock has no refusal or crisis policy on the robot (C15). The body cannot make Pollen's model speak a protected line. The distress-phrase rule in section 6 is the only cover.
- **Zero may not be silence.** The speaker mixer runs raw 0 to 60 in 1 dB steps from -60 to 0 dB (U12, AU13). 0 percent is probably -60 dB, quiet but not proven silent. Slice Q1 records it.
- **Hearing continues.** The app streams the microphone to the hosted service the whole session (C01). Section 7.

For MaiPai Agent with hosted brain and kit, long quiet can use the kit sleep path, which stops the app, ends the stream and leaves the local wake listener on. The measured wake is 10 to 17 s. Make this an owner choice for stage 3, not the default.

### Phrase classes

A phrase must pass two gates: the words (this table) and the context (next section).

| Class | Examples | Action |
|---|---|---|
| A. Command | "be quiet", "quiet please", "stop talking", "shh", "shush", "hush", "that's enough", "enough", "no more talking", "zip it", "not now, be quiet", "shut up" | Hush, stage per ladder. "Shut up" is rude and still obeyed. The robot never answers rudeness |
| B. Request with detail | "could you be quiet for a while", "please be quiet for 20 minutes", "stay quiet until tomorrow", "you can stop talking now", "be quiet for the rest of the day" | Hush. Parse the duration (section 4) |
| C. Interrupt only | "stop", "wait", "hold on", "okay okay" | Stop the current reply. State stays S0. Two interrupts in 5 minutes count as one class A |
| D. Hint | "I need some quiet time to work", "it's loud in here", "I'm on a call", "I'm trying to concentrate" | No state change. One antenna dip if addressed. The brain may offer quiet through the tool |
| E. Resume | "you can talk now", "talk to me", "it's okay to talk", "go ahead and talk", "turn it up", "louder", "you can speak" | S5. Resets the ladder when the owner says it without an ask open |
| F. Undo | "not you", "I wasn't talking to you", "keep going", "go on", "continue", "sorry, keep talking" | Within 20 s of a hush: back to S0, no escalation |
| G. Distress | "help", "I'm hurt", "call for help", "emergency", plus the Home list | Ends quiet at once, lifts the speaker, passes the turn to the brain. Section 6 |

The first release is English only. Phrase tables are data files per language, so the existing language work (`i18n_tier1.py`) can add more.

### Negative cases that must not trigger

| Case | Why | Rule that stops it |
|---|---|---|
| "I need some quiet time to work" | Statement about the speaker, not an imperative to the robot | Class D: no imperative verb, no "you" |
| "Tell the kids to be quiet" | Third person | Reject when the verb phrase follows "tell", "ask", "get" or names another person |
| "The baby is finally quiet" | "Quiet" as an adjective | Reject: needs a quiet verb phrase, not the word alone |
| "Why are you so quiet?" or "How do I make it quiet?" | A question about quiet | Reject questions: leading wh-word, or a rising question frame |
| A song lyric, a quote, a film line | Playback | `playback` source rule: words from a screen never start quiet |
| "Quiet" said to a pet or a child in the room | Not addressed | Context gate below |
| The robot's own words: "Quiet is on" | Echo | Drop transcripts that overlap the robot's last reply by 0.8 or more within 5 s |
| A long sentence with "shh" inside it | Not a command | Class A and B must be the whole utterance after filler and the wake word are stripped, at most 8 words |
| "Do you know the song 'Be Quiet'?" | Title | Reject questions, and reject when the matched words sit inside quotation-like frames ("the song", "the movie called") |

### The context gate

A command acts only when at least one holds:

1. The robot is speaking, or spoke in the last 6 seconds, and a room person says it. Talking over the robot is the strongest signal of intent, and it matches how stock barge-in already works.
2. The utterance follows the wake word or the robot's name.
3. The follow-up window is open (the short span after a reply where no wake word is needed; hosts have one, Stock keeps the session open).
4. A tool call from the brain asks for it (a semantic decision by the model).

Otherwise the phrase is logged as "heard, not addressed" and ignored. This one rule removes most false positives from room talk. the voice assistant and Google reached the same design for bare "stop": it works only while something is playing or ringing (section 11).

### Safety against a wrong hush

- The 20 s undo window (class F).
- The first hush of a day shows a clear look and no escalation, so a false positive costs 10 minutes at most.
- The log keeps the phrase id, the class, the gate that passed and the state change. It keeps no transcript text.
- A weekly count of undone hushes goes to the status page. A high count means the grammar is too loose.

## 4. Durations and escalation

### Ladder defaults

Every value is an owner setting (section 8).

| Stage | How it starts | Default length | At the end |
|---|---|---|---|
| 1 | First quiet command, or any command after the decay window | 10 minutes | Ask |
| 2 | "No"-class answer at a stage 1 ask, or an addressed quiet command during stage 1, or a command inside the decay window | 60 minutes | Ask |
| 3 | "No"-class answer at a stage 2 ask, or a third step | Until the natural point | Ask at the first presence after it |
| 3 again | "No" at the stage 3 ask | Until the next natural point | Ask |

The decay window is 120 minutes after S5 begins. A quiet command inside it moves up one stage. After it, the ladder resets. An owner "you can talk now" with no ask open resets the ladder at once.

### Explicit durations

| Said | Result |
|---|---|
| "for 5 minutes", "for an hour", "for two hours" | That length, capped at 24 hours. The ladder position still advances by one for the next ask |
| "until tomorrow", "for the rest of the day", "until morning" | Stage 3 length |
| "until dinner", "until 6" | Parsed only for a clock time or a named daypart the owner set. Otherwise the default stage and a nod |
| A length under 1 minute | Treated as 1 minute |

### The natural point

The natural point is the next 07:00 local time (setting `wake_time`), with a floor: if it is under 2 hours away, use the one after. It ends quiet because a day boundary is the one moment when the owner's reason for silence has usually passed. The robot never speaks first anyway (C29), so at that moment it does nothing until a person is present; then it asks.

Options kept for later and off now: the room empties for 60 minutes and someone returns (needs presence, Home only), and a calendar end.

### Clocks and persistence

- **Counting.** Timers run on the monotonic clock. The robot has no real-time clock and jumps forward at boot (SL1, design lesson 2), so wall time never drives a countdown.
- **The natural point** is a wall-clock time. It is computed only when the clock is trusted (network time confirmed). If it is not trusted at boot, quiet holds on the saved remaining time.
- **State file.** The body writes one small JSON file after every transition and every 30 s while quiet: format version, state, stage, set-by (voice, dashboard, brain), phrase id, wall deadline, monotonic seconds remaining at the last save, decay deadline, asks used, the volume before quiet. It carries no transcript and no name. The write is atomic (temp file, then rename).
- **Restart or reboot.** The state loads before any code touches the speaker. If the wall clock is trusted, remaining = deadline minus now. If not, remaining = the saved value, and power-off time does not count until time syncs. Fail toward quiet, never toward loud.
- **Corrupt or missing file.** Start in S0 and log one line. Quiet is a courtesy; a lost file never blocks the robot.
- **Brain switch or app restart.** The state belongs to the body, so it survives both.
- **Not the same file as `scripts/quiet-window.sh`.** That untracked script holds the speaker at 0 from a Mac for a fixed window and writes a marker file for dev sessions. It is the manual form of slice Q1 and shows the reset problem: it must re-set 0 every 15 s because a wake resets the volume. Quiet mode runs on the robot, holds at 1 s, and reads its own state file.

## 5. The whispered permission ask

### Producing a whisper with no model on the robot

| Option | How | Fit |
|---|---|---|
| W1 Pre-rendered soft clips | Render a small pack offline with the pack's TTS (the MaiPai Agent clip pack uses KittenTTS mini, voice Bruno, 24 kHz). Post-process at build time to a breathy, low-level voice. Play through the daemon `play_sound` like every other clip | Works on all four brains, offline, with the brain down. Quality of a synthetic "whisper" is unverified |
| W2 Attenuated normal voice | The same clips at a lower level, no processing | Cheapest. A soft voice, not a whisper |
| W3 Recorded human whisper | One person records about 8 short lines | Best sound. Needs a voice and a license. Owner choice |
| W4 Brain text-to-speech whisper | Ask the brain's TTS for a whisper style | Not relied on. Few engines support it and Stock has none |

Recommendation: W1 with W2 as the first cut, W3 as an upgrade, brain TTS never required. The ask must work when the brain is down, so it cannot depend on the brain.

The whisper is made by the build step, not on the robot. The pack carries a manifest with each clip's text, hash and measured level, like `spark/clips/manifest.json`.

### The volume window

Quiet holds the speaker at 0, so the ask needs a short window.

1. Interrupt, so no brain reply is in flight. Require 3 s with no robot or person speech.
2. Set the speaker to the ask level (start at 40 percent) and play the clip.
3. Wait for the clip length plus 300 ms.
4. Set the speaker back to 0.

The clip is rendered 18 dB below normal speech level so a leak during the window is soft. Both numbers are starting values; slice Q4 measures the level at 1 m and aims for about 10 dB below the robot's normal speech. The quiet state, not the old volume hold, owns the speaker during the window, so the two never fight.

### Wording

At most 6 words, a yes-or-no question, no name, no filler.

| Use | Line |
|---|---|
| Stage 1 end | "May I talk again?" |
| Stage 2 end | "Is it okay to talk now?" |
| Stage 3 end | "Good morning. May I talk?" only before 11:00, else "May I talk again?" |
| Re-ask after silence | "May I talk?" |
| After a wake word during quiet | "Want me to answer?" |

### When it may ask

All must hold:

- A person was present in the last 5 minutes (a face, or speech heard). The robot does not whisper to an empty room; it waits for presence, up to 2 hours, then ends quiet silently into S5.
- Not asleep. Never wakes the robot to ask.
- Not in `call` or `call_suspected`.
- Outside the night gate (default 22:00 to 07:00). Inside it, stage ends are held.
- No speech from anyone for 3 s. It waits for a gap rather than cutting in.
- No safety alarm active.
- The owner has not turned asks off. Then quiet ends silently into S5 at the end of stage 1, and stages 2 and 3 never come.

### How many times

- Two asks per stage end. After a silent first ask, a re-ask 5 minutes later.
- After two silent asks the answer is treated as "no": the next stage starts.
- One extra ask per 10 minutes when the owner addresses the robot during quiet (scene 4), at stages 1 and 2 only.
- No ask during stage 3, except the one at its end.

### Answer handling

| Answer | Class | Result |
|---|---|---|
| "Yes", "yes please", "sure", "go ahead", "okay", "you can", "talk" | Yes | S5. The ladder is remembered |
| "No", "not yet", "later", "still no", "shh", "shush", "quiet", "be quiet", "stay quiet", "don't" | No | Next stage |
| "Maybe", "um", unrelated speech, speech not addressed | Ambiguous | One re-ask |
| Nothing for 20 s | Silence | Re-ask once, then next stage |
| A yes and a no in one utterance ("okay, no, shh") | Conflict | No wins. Stay quiet on doubt |
| Different people, one yes and one no | Conflict | No wins |

With the hosted brain and kit enabled, the model also hears the answer and replies, at volume 0. On a yes, the body interrupts that reply before it lifts the speaker, so the first words the owner hears are not a confused answer to "yes".

## 6. What stays quiet and what never does

| Output | In quiet | Reason |
|---|---|---|
| Model speech and replies | Silent | The point of the mode |
| Greetings, offers, initiative lines | Silent | The robot never starts talking in quiet |
| Canned clips (`KIT_CLIPS`: brain lost, back, retry, error, hello, goodbye) | Silent. A visual look replaces each | Information is not worth breaking the owner's request |
| Wake chime and ready chime | Silent. The visual acknowledgment stays | The wake word still deserves a sign that it was heard: eyes turn cyan, antennas perk |
| Thinking, listening and error tones | Silent | Same |
| Emotion sounds, dance music, idle sounds | Silent | They play at system volume, so volume 0 covers them |
| Sleep tone (`go_sleep.wav`, peak -0.4 dB) | Silent | The loudest system file |
| Dashboard test sound | Plays | The owner pressed a button |
| Low-battery voice line | Silent, replaced by an eyes look. A critical-level shutdown tone plays | Open question 7 |
| Safety alarm from the hub (`H/initiative/alarm.py`) | Plays, at its own volume floor, then quiet resumes | Safety. Code review finding 13 shows the floor is not applied yet, so slice Q6 depends on that fix |
| A smoke or glass-break detector | Plays. None exists today (IL08) | Safety. Any future detector overrides quiet |
| A timer or alarm the owner set | Rings as a tone, no speech. Starts soft, rises | The owner asked for it. the voice assistant's Do Not Disturb also keeps alarms and timers (section 11) |
| Safety and crisis lines from a brain | Plays, flagged `priority: safety` in the reply | Conduct rule: safety lines must always be able to speak |
| A distress phrase from a person | Ends quiet, lifts the speaker, the brain answers normally | Covers Stock, which has no flag |
| The ask whisper and the resume cue | Plays | They are the mode's own outputs |

### The safety rule, stated plainly

Quiet never blocks a safety path. Three layers:

1. **Brain flag.** Home, Own and Local Mini replies carry a `priority` field (`normal` or `safety`). The body's speech gate passes `safety` and drops the rest. Home's safety rules own which replies get the flag; this design only needs the field.
2. **Body distress list.** A short phrase list (class G) ends quiet and passes the turn, so a person who says they are hurt gets a spoken answer on every brain. The list must come from Home's safety work; I could not read it, so the list here is a placeholder to confirm. A false positive costs one early resume, which is cheap.
3. **Hosted-brain gap.** The kit cannot add a safety floor to the hosted model. This applies only to the hosted-brain-with-kit mode.

### Motion and eyes while quiet

| Part | Rule |
|---|---|
| Quiet look (eyes) | Dim white at 15 percent, steady, no breathing, one slow blink every 10 s. It differs from idle (white, breathing), listening (cyan, steady) and the sad family (blue, dim, long blinks). Added to the eyes map as one row |
| Antennas | Lowered to a fixed relaxed angle while quiet. Whether a held antenna pose fights the antenna-touch wake is not tested |
| Breathing | Allowed. It is silent and shows the robot is alive |
| Look toward a speaker | Allowed, slow. Same as awake |
| Nod and shake | Allowed. They are the quiet answers to yes-or-no questions |
| Dances and emotion moves | Off where the host owns idle. With the hosted brain and kit enabled the app owns them, so they continue with sound muted |
| Servo noise | Motors are audible. Quiet cuts the idle draw and keeps head moves to those a person triggers |
| Ask look | Antennas half up, eyes pulse slowly, only during an ask |

Precedent for a visible indicator: the voice assistant shows a purple light after a request when Do Not Disturb is on, and a purple bar while Whisper Mode is on (both READ).

## 7. How it is heard

Quiet stops output. It does not stop listening, and the owner must be told so. Speech to text keeps running so the robot can hear "you can talk now".

| Listen level | What hears | Resume paths | Where it is available |
|---|---|---|---|
| L0 normal | Full stream to the brain | Any | All |
| L1 quiet (default) | Full stream to the brain. Output is held | Voice, dashboard, timer, touch | Hosted-brain-with-kit only. The stream goes to Pollen's hosted service (C01) |
| L2 quiet, local hearing only | Audio is not sent out. A small on-robot spotter listens for the resume list and the wake word only | Voice from the short list, dashboard, timer | Host brains only, after a measured on-robot spotter. Not with the hosted brain and kit; that mode streams for the whole session |
| L3 mic off | Nothing | Dashboard, touch, timer | All. Microphone volume 0 through the daemon route (VO1), or the host mute (L05) |

Rules:

- The dashboard card says in plain words: "Quiet stops me talking. I can still hear you." and names where the audio goes for the current brain.
- L2 and L3 are owner options, off by default. A "stop listening" phrase is a separate command from "be quiet", never an alias.
- L3 has no voice resume by design.
- The host already has a mute with a local unmute phrase (L05); L2 generalizes it.
- No raw audio and no transcript is written to the quiet log or state file.

## 8. Controls and visibility

### Dashboard card

Host brains: a Quiet card on the host settings page (port 8051). MaiPai Agent with hosted brain and kit: the Pollen page on port 7860 cannot change, so the card lives on the kit status page.

| Control | Behavior |
|---|---|
| Status line | "Quiet until 14:35, stage 1 of 3. Started by voice, 'be quiet'. I can still hear you." Or "Talking" |
| Quiet now | Buttons: 10 minutes, 1 hour, rest of the day, until I say |
| Resume | Ends quiet at once and resets the ladder |
| Ladder | Stage lengths, `wake_time`, decay window, and the stage 3 repeat rule |
| Ask | On or off, style (whisper, tone and look, look only), ask volume |
| Listen level | L1, L2 (when available), L3 |
| Timers in quiet | Ring (default) or look only |
| History | Last 10 events: time, how it started, stage, how it ended. Phrase ids only |

### Overrides and profiles

- **Adult override.** The dashboard is the override. Anyone with dashboard access is an adult by definition on Home; on a single-owner robot the page is the owner's.
- **Adult lock.** With speaker identity (Home only), an adult may set a lock: a child or guest voice cannot end or shorten that quiet. A lock is shown on the status line. Without identity there is no lock, and the card says so.
- **Child profile.** A child's voice may start quiet. Hushing is always safe. A quiet started by a child is capped at stage 2 (1 hour) unless an adult extends it. A child's "yes" does not end a quiet an adult started. A child cannot change the ladder, the ask or the listen level.
- **Guests.** A guest may hush the robot. A guest cannot resume a quiet an adult started.
- **Everyone, with no speaker identity.** Rules that name a person fall back to "any voice", and the card says so.

### Where code lives

Bot-neutral parts are proposals for commons `bot-host` (section 10). The dashboard card, settings keys and status line are shared pieces; the kit status page version is body-specific.

## 9. Edge cases

| Case | Behavior |
|---|---|
| Two people disagree: A says quiet, B says talk | No wins. Any quiet-class phrase within 60 s of a resume re-hushes at the next stage. If B insists, the robot asks once in a whisper, and the answer decides |
| Quiet during a call | Applies to the whole robot. No spoken replies to remote people either. No ask is played. Words from the screen never count |
| A call starts while quiet | Quiet continues. The call question is shown by look |
| The quiet command comes from a child or guest | Obeyed (section 8). Duration and resume rules apply |
| A false positive | Undo window, then the weekly count. A hush from a TV line is blocked by the `playback` rule |
| A direct question while quiet | Nod or shake for a yes-or-no question. Otherwise a look and the dashboard caption. At most once in 10 minutes, a whispered "Want me to answer?" at stages 1 and 2. Whispered one-word answers are an owner option, off by default |
| The wake word during quiet | Visual acknowledgment only. It does not end quiet |
| Wake from sleep during quiet | Wakes silent, with the quiet look. Stays quiet |
| A quiet command while the robot is silent and not addressed | Ignored and logged |
| "Louder" or a volume voice command while quiet | Counts as a resume phrase. The kit's rule that a voice-set volume wins ends the volume hold, so the quiet state must own that case |
| The app resets the speaker to 62 during quiet | Re-set to 0 on the next 1 s check. Worst case about 1 s of leak, likely silent because the greeting is off (`silent-start.sh`) |
| A brain switch (Stock to Home) | State persists. The new brain gets `quiet.state` |
| The brain computer is off | The ask still works (clips are local). Replies are gone anyway |
| Two rapid hushes | One state change. A second inside 2 s only refreshes the look |
| The owner says "be quiet" in another language | Not matched until that language's phrase table exists. The robot does nothing and logs "heard, not understood" |
| Battery critical while quiet | Open question 7 |
| Power loss mid-ask | The state file says S3. On restart treat it as an unanswered first ask |
| Clock jump during quiet | No effect on countdown (monotonic). A jump over the natural point is checked once time syncs |
| A whisper ask wakes a sleeping child | The night gate and the presence rule limit it. The ask volume is a setting. A child's room robot can set asks to look only |

## 10. Build and proof plan

Crawl before walk. Each slice is at most one day. "Silent" means the proof runs with a fake daemon, a fake clock and no sound card. Fixtures are the existing fake daemon (`spark/tests/fake_daemon.py`) and the host fakes (`host/tests/own_stack_fake.py`, `host/tests/stand_in_hub.py`).

### Slices

| # | Slice | Half | Files (expected) | Proof (silent, offline) |
|---|---|---|---|---|
| Q1 | **MaiPai Agent body hush.** One command grammar (classes A, B, E, F only). On a match: interrupt (port 7860), stop sound, volume 0, hold at 0 with a 1 s check for a fixed 10 minutes, then restore the target. Quiet state read by `set_volume_now`, `hold_volume` and `default-volume.sh`. State file | Body (MaiPai Agent kit) | `spark/quiet_core.py` (pure, injected clock), `spark/quiet_phrases.py` or a data file, a small hook in `spark/kit_service.py`, `spark/tests/test_quiet_core.py`, `spark/tests/test_quiet_kit.py`, `spark/tests/fixtures/quiet_phrases.json` | Phrase fixture (positive and negative, at least 60 lines). Fake clock: quiet ends at 600 s and the target volume returns. Fake app resets volume to 62 at 3 s and the hold fixes it by 4 s. Restart with a state file keeps quiet. Interrupt, stop-sound and volume calls arrive in order at the fake daemon |
| Q2 | **The ladder.** Stages 1 to 3, decay window, explicit durations, natural point, undo, resume, unsynced clock | Body, written to lift into commons | `spark/quiet_core.py` extended, `spark/tests/test_quiet_ladder.py`, `spark/tests/fixtures/quiet_ladder.json` | A table-driven test of event sequences against expected states. Fake wall clock jumps over the natural point. Unsynced boot holds on the saved remaining time. Corrupt file starts in S0 |
| Q3 | **Context gate and negatives.** Speaking-or-addressed gate, echo guard, interrupt-only class, questions rejected | Body | `spark/quiet_gate.py`, `spark/tests/test_quiet_gate.py` | The Q1 negative fixture grows to 120 lines, including lyrics, third person, questions, quoted titles. Precision on negatives must be 100 percent; recall on positives at least 95 percent in the fixture |
| Q4 | **Whisper clip pack and loudness.** Offline build script, manifest, loudness limits | Body | `scripts/build-quiet-clips.py`, `spark/clips/quiet/manifest.json`, `spark/tests/test_quiet_clips.py` | Each clip at most 2.5 s, mean level in the manifest band, hash matches. No playback needed. The 1 m level target is measured later (Q10) |
| Q5 | **The ask.** S3, answers, silence, caps, gating (presence, sleep, call, night), volume window sequence | Body | `spark/quiet_ask.py`, `spark/tests/test_quiet_ask.py` | Fake clock and fake play seam. Asserts the exact sequence: interrupt, volume to ask level, play, wait, volume to 0. No ask when asleep, in a call, in the night gate, with no presence. Two silent asks give the next stage |
| Q6 | **Protected sounds and distress.** Alarm, owner timer and distress phrase over quiet; `priority: safety` pass-through | Body (and brain field) | `spark/quiet_protect.py`, tests | Fake alarm during quiet raises the speaker, plays, restores 0. Distress fixture ends quiet and lifts the speaker. Needs the alarm volume-floor fix (code review 13) on the host side |
| Q7 | **Indicator.** Quiet look, antennas, idle moves off where the host owns idle | Body | eyes client call, one row in `docs/dev/spark/eyes-behavior-map.md`, tests with `host/tests/eyes_fakes.py` | The fake eyes board receives the quiet look within 1 s of S2. 1,000 simulated idle draws in quiet produce no dance or emotion |
| Q8 | **Host brains.** Speech gate at the playback seam, `quiet.state` to the brain, the `quiet.request` tool | Body and brain | Host speech seam, brain adapter, spec fixture | With `own_stack_fake`, a brain that ignores the message still gets its audio dropped. A `safety` reply passes. A `quiet.request` tool call starts S1 |
| Q9 | **Dashboard card and keys.** Status line, buttons, settings keys | Body, after the commons proposal lands | Settings page work in the host, kit status page | Settings page tests with the existing JS harness; the status line text matches fixtures |
| Q10 | **Robot proofs, owner present.** Volume 0 silence, hush latency, leak window, whisper level, wake from sleep, antenna pose | Body | `scripts/verify-robot-quiet.sh` | The one non-silent slice. Pass: recorded level at volume 0 under -50 dB, hush latency from journal line to volume 0 measured and reported, no spoken reply to "be quiet" in 10 of 10 runs, ask level about 10 dB below speech at 1 m, wake from sleep keeps quiet |

Order: Q1 first, alone, on MaiPai Agent with hosted brain and kit enabled, if the owner keeps that mode. It is the smallest piece that gives the owner a real "be quiet" and it exercises the hardest integration (volume ownership). Q2 and Q3 follow so Q1's single 10-minute timer does not harden into the design. Q4 and Q5 add the ask. Q6 adds the safety paths before the ask is switched on by default. Q8 and Q9 bring the other brains and the dashboard. Q10 runs after Q1 for a first measurement and again at the end.

Nothing ships as available until Q10's proof passes on a real robot. MaiPai Agent changes keep `spark/` and the robot identical (`scripts/robot-drift.sh`).

### Proposals for commons `bot-host` (owned by another session; no edits here)

1. A capability name `quiet_mode` in `capabilities.KNOWN`, so shared pages hide the card where it is not supported.
2. A bot-neutral core, `maipai_bot_host/quiet.py`: state machine, ladder, grammar loader, state-file format, clock seams. Slice Q2's `spark/quiet_core.py` is written to lift there unchanged. The body seams stay here: mute output, hold volume, show the look, play a clip.
3. Settings, under the prefix `quiet.`: stage 1 and stage 2 lengths, the stage 3 rule, the wake time, the decay window, ask on or off, ask style, ask volume, listen level, timers in quiet, and the night gate start and end. Exact key names come with the proposal.
4. Spec additions: a `quiet.state` message to the brain, a `quiet.request` tool, a `priority` field on replies.
5. The Quiet dashboard card and status line, with `@@bot@@` tokens in the shared user page.

I will not edit `identity.py`, `seams.py` or `settings_*`.

### Open questions for the owner

1. **Ladder defaults:** 10 minutes, 1 hour, until 07:00. Are these right, and is 07:00 the right natural point?
2. **Whisper voice:** start with a processed synthetic soft voice (fast, unverified quality), or record a human whisper (better, needs a voice and a license)?
3. **Hosted brain with kit:** should this remain selectable, and is volume 0 with the model still running acceptable, or should long stages put the robot to sleep?
4. **Distress list:** may the body end quiet on a short phrase list? It needs Home's safety review, and I could not read the Home safety document.
5. **Hearing:** is "quiet keeps listening" the right default, with local-only hearing as a later option?
6. **Addressed during quiet:** should the wake word trigger a whispered "Want me to answer?" (rate-limited), or stay purely visual?
7. **Battery:** should a critical-battery tone play during quiet, and at what level?
8. **Children:** is the 1 hour cap on a child's quiet right?

## 11. Research notes

Status key: READ means the page was opened. SNIPPET means only a search-result summary was seen. UNVERIFIED means no page was opened; nothing is claimed from it. Fetched 2026-12-11. A search engine started blocking requests partway, so several robots were not researched.

### Voice assistants

| Source | Status | What it says | Used for |
|---|---|---|---|
| the voice assistant Do Not Disturb, Smart Home Focus (third party, 2026-12-06) | READ | DND holds announcements, notifications, calls, Drop In and doorbell chimes on one Echo. Alarms, timers and voice requests still work. A purple light flashes after a request. The microphone stays on. Per device, with a schedule | the voice assistant DND is not "stop talking": it blocks incoming interruptions, not replies. It shows that alarms and timers stay audible, that a visible indicator is normal, and that quiet is not private |
| the voice assistant Whisper Mode, Techlicious (2024-07-01) | READ | the voice assistant answers in a whisper when it is whispered to, since 2018. A purple bar shows the mode. With Follow-Up Mode on, a normal-voice follow-up can get a loud reply | Mirroring volume is the reverse of our case. The failure it shows: the mode must hold when the person's voice changes |
| [Amazon: Turn Do Not Disturb on or off](https://www.amazon.com/gp/help/customer/display.html?nodeId=G2DE4XF7SW2HG3CJ) and [Schedule Do Not Disturb](https://www.amazon.com/gp/help/customer/display.html?nodeId=GD5ASEH6Z2KTFS3T) | SNIPPET | The the voice assistant app turns DND on or off and schedules it per Echo | Schedules exist as the main quiet-hours form |
| [Google Assistant community: Just say "Stop"](https://support.google.com/assistant/thread/5822719/just-say-“stop”-to-turn-off-your-timer-or-alarm?hl=en) | SNIPPET | "Simple Stop" lets a person say "Stop" to end a ringing timer or alarm, or music, without "Hey Google", on some speakers in English | Bare "stop" is accepted only while something is ringing or playing: our context gate |
| [Nest community thread on bare "Stop" failing](https://www.googlenestcommunity.com/t5/Home-Automation/Direct-quot-Stop-quot-Command-without-quot-Ok-Hey-Google-quot-do-not-work/m-p/239805) | SNIPPET | Users report the wake-free "Stop" stopped working after an update | Bare commands are fragile; keep a fixture and a measurement |
| the home speaker platform quiet hours, Downtime | UNVERIFIED | The Nest help page fetched listed features and did not mention them | Nothing claimed |
| [Apple HomePod User Guide](https://support.apple.com/guide/homepod/siri-commands-apd7b1a3f1d4/homepod) | READ (landing page only) | Example: "Hey Siri, stop playing in 30 minutes" | A timed stop is a familiar phrase form. No quiet mode found in what was read |

### Robots

| Source | Status | What it says | Used for |
|---|---|---|---|
| [iRobot Do Not Disturb FAQ](https://homesupport.irobot.com/s/article/32709) | SNIPPET | DND schedules times when the robot will not run, make noise or empty its bin | A schedule that also silences the robot's own noise |
| [Roborock DND, hjalp.ai](https://www.hjalp.ai/article/setting-up-do-not-disturb-mode-on-roborock/) and a [Roborock S8+ video](https://www.youtube.com/watch?v=ct5K53qd4_4) | SNIPPET | Default window 22:00 to 08:00. No automatic cleaning, lower or silenced voice prompts | The night gate default |
| Anki Vector, Embodied companion robot, Jibo, Temi, Pepper | UNVERIFIED | Searches were blocked and two direct pages failed (a rate limit, a missing page) | Nothing claimed. A follow-up should read their user guides |

### Interruption and politeness

| Source | Status | What it says | Used for |
|---|---|---|---|
| [Cao and others, Interruption Handling for Conversational Robots, arXiv 2501.01568](https://arxiv.org/abs/2501.01568) | READ (abstract) | A system detects user interruptions and manages them by intent: cooperative agreement, assistance, clarification, disruptive. It handled 93.69 percent (104 of 111) in a study of 21 people | Intent classes for a user interruption. A "be quiet" is a disruptive interruption the robot must yield to at once |
| [Interrupting Politely, robot-initiated interruptions and politeness](https://www.tandfonline.com/doi/full/10.1080/10447318.2026.2693611) | SNIPPET | A video study with 275 adults aged 65 and over rated direct, positive, negative and indirect politeness strategies for robot prompts | A robot interrupting a person is a social cost. Asking permission before it speaks again is the polite form |
| [How People Envision Robot Interruption Behaviors](https://sven-mayer.com/wp-content/uploads/2026/08/leusmann2026how.pdf) | SNIPPET | An interview study on when and how robots should interrupt, and on the context that matters | Context decides acceptability: presence, activity, time |
| [Politeness in Human-Robot Interaction, Springer](https://link.springer.com/article/10.1007/s12369-022-00911-z) | SNIPPET | Eight studies of three politeness levels on non-humanoid robots, based on Lakoff's theory | Politeness changes how a robot is judged. No numbers used |

### Detecting a command versus the word

| Source | Status | What it says | Used for |
|---|---|---|---|
| [Apple, Device-Directed Speech Detection, arXiv 2203.15975](https://arxiv.org/abs/2203.15975) | SNIPPET | Detecting speech that is directed at a device, for false trigger mitigation | Supports the idea that "addressed or not" is a separate decision from "what was said", and that false triggers hurt the experience |
| [Apple, Streaming On-Device Detection of Device Directed Speech](https://machinelearning.apple.com/research/streaming-on-device) | SNIPPET | Voice-trigger systems are a gate on device input; directedness detection runs on the device | Our gate is a rule list, not a model, for the first release. A learned classifier is a later option |

### Backoff

| Source | Status | What it says | Used for |
|---|---|---|---|
| [AWS Builders' Library, Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) | READ | Exponential backoff grows the wait after each attempt, with a cap, a limit on tries and jitter to avoid synchronized retries | The ladder is a capped, stepped backoff on the robot's own requests. Unlike service retries, no jitter is needed: one robot, one person. The cap is the natural point |

### What the research does not give us

No big-vendor product ships "stop talking and stay quiet for a while with a permission question". the voice assistant's Do Not Disturb, the robot vacuums' quiet hours and Google's Simple Stop each cover one piece: silenced interruptions, a schedule, a context-gated stop. The ladder, the whispered ask and the body-level enforcement across brains are this design's own, and the owner's tests decide whether they feel right.
