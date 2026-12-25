---
title: "People and sound sources: how Reachy learns who is in the room, who is on a call and what is only playback"
type: reference
audience: developer
---
# People and sound sources: how Reachy learns who is in the room, who is on a call and what is only playback

A MaiPai Home feature. Reachy answers a voice only when the hub can tie it to a person, in the room or on a live call. A screen is a source with modes, playback or call. People it meets get recognition in tiers that age out, never access. Other brains get none of it. Nothing is built yet.

> **Not available yet.** This page is a design for MaiPai Local with the MaiPai Home brain. It is not ready and has not been tested on a robot. What works today is [MaiPai Spark](../../dev/agent/index.md).

Code references use prefixes. `BH/` is commons `bot-host/src/maipai_bot_host/` at `origin/main` `532d35ed8`, and `SPEC/` is commons `spec/schemas/` at the same commit. `HOME/` is the Home repository at `30b1214ce`, `BOT/` the bot repository and `STACK/` the Stack repository. Bare paths are this repository. Every threshold below is a starting value and is unverified until its slice in section 9 measures it. Voice scores quoted from bot-host are for CAM++; Home's TitaNet-small needs its own (slice HP10).

## 1. The goal, and what exists today

### What the owner asked for

| # | Requirement | Where this page answers it |
|---|---|---|
| R1 | Register a new face or voice in memory with no enrollment step | Sections 2 and 5 |
| R2 | Keep people who matter or recur, let the rest age out, keep storage bounded | Section 5 |
| R3 | Attach facts as they come up (a name first); a spoken correction wins | Section 5 |
| R4 | Bind a voice to a face and a face to facts | Section 2 |
| R5 | With two strangers and one known person in the room, tell who is speaking | Sections 2 and 3 |
| R6 | Tell live people from playback (TV, YouTube, podcasts) by finding the source | Sections 3 and 4 |
| R7 | Answer a voice that belongs to a person; stay silent for one that does not | Section 3 |
| R8 | Explain the room from the combination ("I see Sage, I hear a voice with no face, it sounds like a movie review, so it is playback") | Section 2 |
| R9 | Use sound direction to turn, to pinpoint sources and to keep a map of sources against visible people and screens | Section 4 |
| R10 | Talk with, track and remember a person on a video call: a screen is a source class with modes, not a veto (owner correction, 2026-12-11) | Section 3 |
| R11 | Use prebuilt components and current models where they exist (owner additions, 2026-12-11) | Sections 11 and 12 |
| R12 | Home only. Local Mini, Own and Stock get none of it (owner decision, 2026-12-11) | Sections 6 and 9 |

### What the stock robot does

| Fact | Evidence |
|---|---|
| Face detection only (YuNet, 244 KB), on while head tracking is on; it follows the largest face | `experience-map.md` rows VI03 to VI05 |
| No face identity, no voice identity | `experience-map.md` rows VI06, IL09, IL10, MR10 |
| Four microphones on an XMOS XVF3800; an angle and a speech flag about 10 times a second; 0 is left, half pi is front or back, pi is right; the stock app ignores it | `experience-map.md` rows AU01, AU07, L06; `prior-art/01-pollen-platform.md:72` |
| Two people are one voice; no rule for a second speaker | `experience-map.md` row C06 |
| Memory is one global list of at most 60 facts of 280 characters, with silent pruning and no per-person structure | `experience-map.md` rows MR01 to MR03, MR11 |
| Nothing checks whether a voice comes from a person or a loudspeaker | No such code in the SDK or the app (rows IL08 to IL12) |

### What our shared code does

| Piece | Behavior today | Evidence |
|---|---|---|
| Voice evidence | A CAM++ embedding of at least 2.0 s of speech is matched to enrolled voices. The answer is known, unknown with two candidates, or unknown with none | `BH/speech/voiceprint.py:3-8`, `:41-46`, `:198-213` |
| Voice enrollment | Refused without a consent record for that person. Never silent for a guest. No method updates a template from a match. The file is plain JSON, mode 0600 | `BH/speech/voiceprint.py:10-13`, `:117-138`, `:164-182` |
| Direction and voice | A bearing ties a recent known voice to a track within 0.35 rad for 30 s. It never identifies anyone | `BH/speech/voiceprint.py:42-43`, `:254-261` |
| Face watch | YuNet at 5 Hz on 320x240, an SFace embedding per track every 2 s, matched to synced prints only. A visitor matches nothing. No embedding is kept or compared across appearances | `BH/vision/watch.py:3-22`, `:50-57`, `:87-98` |
| Face verdict | One face signal alone is never `confirmed`. Thresholds 0.363 and margin 0.05 are starting values | `BH/vision/gallery.py:14-20`, `:98-99` |
| Fusion | With two or more faces in view, no face is attached to the speaker, because the bearing from the array to a face is unverified | `BH/speaker_fusion.py:15-19`, `:64-76` |
| Access | Only `confirmed` or signed-in evidence opens the content ceiling and sensitive records. An unknown speaker is held to the child band | `BH/speaker_evidence.py:65-71`, `:86-98` |
| Private reply recheck | A sensitive reply is rechecked at delivery: the speaker must still be the only one present | `BH/run_loop.py:1218`, `:1319-1326` |
| Front and back | A face within 20 degrees confirms a bearing. Near the sides, a 20 degree probe turn over 0.6 s decides. The angle offset is unverified on hardware | `BH/presence/doa.py:13-17`, `:28-44`, `:98-113` |
| Handling | Face tracks and heard voices are dropped when the body is picked up | `BH/run_loop.py:1836-1837` |
| This repository | Wraps the SDK angle call and the 10 Hz state feed with direction; keeps five YuNet landmarks, two of them mouth corners | `host/maipai_body/bodies/reachy_mini/client.py:317-323`, `:404-407`; `host/maipai_body/vision/detect.py:1-10` |
| Home | Hub-owned, consented, guided enrollment. Prints are AES-256-GCM encrypted. A child never consents alone. Anyone may revoke their own print | `HOME/docs/dev.md:32321-32372` |

The gap: today's code recognizes enrolled people only, attaches no face to a speaker when two faces are in view, and has no idea of a sound source that is not a person in the room.

## 2. The scene model

The scene model is one in-memory picture of the room, rebuilt from sensors and held on the hub: tracks and the source map in the robot's host, identities in Home. Of the people rows, only candidates, familiar people and household members are written to disk. Stored screens and devices are too.

### Entities

| Entity | What it is | Created when | Bound to | Expires |
|---|---|---|---|---|
| Face track | One face followed across frames: box, bearing, size, lip activity, and where it is (`in_room`, `on_screen` or `still`) | A face is detected and no live track is near it | A voice track, an identity, a screen | 1 s after the last detection (`BH/vision/watch.py:55`) |
| Voice track | One continuous talker in this session: a running speaker embedding, bearings, speech seconds | Speech of 2 s or more that matches no live voice track | A face track, a sound source, an identity | 30 s after the last speech (`BH/speech/voiceprint.py:42`) |
| Sound source | A direction that makes sound. Class is `person`, `screen`, `device`, `robot_self` or `unknown` | Sound from a bearing that no live source covers | A face track, a screen, the voices heard there | Person: 30 s. Unknown: 2 min. Screen or device: decays over 7 days. All wiped when the robot is moved |
| Screen | A TV, monitor, laptop or phone seen by the camera, or inferred from a fixed bearing. It has a mode: `playback`, `call_suspected` or `call` (section 3) | The object detector returns `tv`, `laptop` or `cell phone`, or a bearing collects media votes | Its loudspeaker (a sound source, which may sit at another bearing) and the faces shown on it | Same as a screen sound source; the mode resets when the call ends |
| Person, trace | A face track, a voice track or a bound pair that belongs to a real person, in the room or on a call. RAM only. Presence is `in_room` or `remote` | An in-room face passes the test below, a voice is attributed to a person, or a call is confirmed | Its tracks | 8 hours after it was last seen or heard |
| Person, candidate or familiar | An observed identity in Home's encrypted store: exemplar embeddings, counters, an optional name | A trace recurs, speaks with the robot, or is given a name (section 5) | Exemplars, facts, an optional Home person | The aging table in section 5 |
| Person, household | An enrolled person with a consent record, as today | An adult completes enrollment | Enrolled prints, the Home person record | Only by revocation or deletion |
| Room | The sources, screens and people now, plus one scene sentence | Perception starts | The robot's base position | Rebuilt when the robot is moved |

### Where a face is

| Class | Test | What it can be |
|---|---|---|
| `in_room` | Not inside a screen box and not at a known screen bearing; it moved or changed expression; its size fits a person at 0.3 m to 4 m | A person in the room |
| `on_screen` | Its center is inside a screen box, or its bearing is a known screen | A remote person while that screen is in `call` mode. A picture while it is in `playback`: never bound, never saved |
| `still` | No motion during the track (a poster, a photo) | Nothing |

### How a voice is bound to a face

For each stretch of speech the model computes two numbers per face track: the bearing gap `B` between the array's angle and the face's bearing, and the lip activity `L` during that stretch.

| Check | Face in the room | Face on a screen in call mode |
|---|---|---|
| Direction | `B` of 20 degrees or less to the face itself | The angle is compared with the screen's loudspeaker source, not with the face. A TV with a soundbar or a phone on a wireless speaker puts the two apart. The pairing is learned: the source that is active whenever lips on that screen move, three times |
| Lip activity | `L` of 0.6 or more for 0.5 s | `L` of 0.5 or more over 1.0 s, allowing the sound to lead or lag the picture by up to 300 ms. Call video is compressed, often 15 frames a second, and re-filmed by our camera. All unmeasured |
| Face size | 64 pixels wide for an exemplar | The size test is dropped. A 6 cm face on a phone at 0.5 m is about 62 pixels wide; on a TV it can be larger than life |
| Several faces | The nearest face with moving lips; if two are within 20 degrees and `L` within 0.15, nobody is bound and both are carried as candidates | The tile whose lips move; the call app's highlighted tile is a second cue; if unclear, voice only |
| Liveness and spoofing | The in-room test above plus the media score | None is possible: a call can carry a recording or a synthetic face. Remote evidence is therefore capped at `tentative` for everyone, an enrolled household member included, and a call always counts as "not alone" |
| Voice match | Room exemplars | The codec and the far microphone change the voice. Exemplars carry a `channel` tag; a match across channels counts only at the stricter update score. Unmeasured |

A bound stretch adds one to a counter between that voice track and that face track. Three bound stretches totalling 4 s of speech make the pair one person trace. One contradiction (the voice is heard while that face is still and another face is speaking) removes two.

### The scene sentence

The model writes one short structured summary on every change and passes it to the brain as runtime scene input. It reuses the runtime-only `SceneObservation` record (`SPEC/scene-observation.schema.json`), which already has `person_here`, `people_count` and `sound_event` kinds.

Example: "In view: Sage (household, confirmed). Heard: one unknown voice from the left, no in-room face there, a screen was seen there in playback mode, content sounds like a movie review. Judgment: playback. Action: no reply." This lets the robot say later that a review was playing to its left.

## 3. The decision flow

### The order of checks

For each finished stretch of speech the gate runs these checks in order. The first that fires decides. Source comes before identity: a known voice from a screen is a remote or recorded voice, never a person in the room. A bound face in the room comes before any screen, and a call that is on comes before the media score.

1. **Self.** The robot was playing sound, or the words are its own reply coming back from the far side of a call. Drop it.
2. **Live and seen.** The voice is bound to a face in the room. Eligible to answer. A person with moving lips wins over a screen at the same bearing. Where the bearing is also a screen or device source, binding needs `L` of 0.7 over 1.0 s.
3. **Screen, call.** A call is on, and the voice comes from that screen, from its paired loudspeaker, or from no face in the room and no other known source. The voice belongs to a remote person. Eligible to answer. The media score is not consulted.
4. **Screen, call suspected.** No call is on, the source is a screen or device, and its call score `C` is 0.5 or more. No reply. The robot looks at the screen and may ask the room once.
5. **Screen or device, playback.** The bearing belongs to a screen or device source, or the media score `M` is 0.7 or more. No reply. A source event is noted and no person is made.
6. **Live and known, unseen.** The voice matches an enrolled or familiar person at 0.55 or more, and the bearing is not a screen or device. Look toward it. Eligible to answer.
7. **Unattributed.** Anything else. No reply. One glance toward the bearing if the last glance there was over 10 minutes ago.

An eligible turn then passes the addressee check. In the room: the wake word was said, or the robot is inside an open conversation with that person and the person faces the robot (head yaw within 30 degrees). On a call: the remote person says the wake word or the robot's name, which opens a 20 s window that each new turn renews. Gaze is not used for a remote person, who looks at their own screen.

### Screens and their modes

A screen is a class of source. What the robot does with it depends on its mode, and every screen or device that makes sound starts in `playback`.

| Mode | Meaning | Answered | Remembered |
|---|---|---|---|
| `playback` | A film, YouTube, a podcast, news, a stream with no way back | No | A source event only: what kind of content, where, how long. Never a person, unless an adult names someone on it ("that is Marlow, remember them") |
| `call_suspected` | The cues say a two-way call and nobody has said so | No, never. The robot looks at the screen, shows that it listens, and may ask the room person once: "Is that a call I should join?" Only a yes from a person in the room starts a call | Nothing |
| `call` | A person in the room started call mode: a live person is on the other side | Yes, as a remote person | The same tiers and controls as anyone, with presence `remote`, after the join notice in section 8 |

In the first release only an explicit signal from the room starts a call. Inference earns a question and nothing more.

| Layer | Signal | Effect |
|---|---|---|
| Explicit | A person in the room (bound to an in-room face, or a known household voice) says "we are on a call with Marlow", "join the call" or "this is a call", or answers yes to the robot's one question | `call`. Words from a screen never set the mode |
| Explicit | The Call mode switch on the dashboard or in Home, per robot | `call` until switched off or ended |
| Hint | A local hint. None is proven safe yet. Candidates: Home Assistant's Android phone-state sensor (users report missed states; no iPhone equivalent), a microphone-in-use signal from the computer that runs the call | Adds to `C` only. Never joins by itself, and never asks the call provider anything |
| Inferred | The call score `C` below reaches 0.5 | `call_suspected`. The robot may ask. It never answers the screen |
| Deferred | Joining a call from the score alone, or because the screen said the robot's name | Not in the first release. A recorded call or a film scene can supply a layout, chimes, matching lips and apparent turn-taking (owner question 13) |
| Default | Anything else | `playback`. When unsure the robot stays silent and visibly attentive |

`C` is the sum of the weights of the cues that hold, clipped to the range 0 to 1.

| Cue | Weight |
|---|---|
| Reciprocal turns: a room person speaks facing the screen and the screen answers within 0.2 to 2 s, three times in 60 s | 0.4 |
| The screen falls quiet while the room person talks. A film talks over the room | 0.15 |
| A call layout in the picture: tiles, a small self-view, a hang-up button. Read from one frame by Qwen3-VL where the hub serves it (slice HP6); skipped elsewhere | 0.15 |
| A face on the screen whose lips match the screen's sound. True for a news anchor too, so it is weak | 0.1 |
| A ringtone or a join chime before the speech (YAMNet has both classes) | 0.1 |
| A local hint | 0.2 |
| Music, a score, effects or a laugh track under the speech | -0.3 |
| Three or more voices from the screen with no room person taking turns | -0.2 |
| Over 60 s of speech with no pause and no room turn, before any reciprocal turn | -0.2 |

Narrow-band sound is not a cue. Zoom uses Opus and FaceTime uses AAC-ELD, both wide band (section 10).

Film characters take turns with each other and never with the room, keep talking while the room talks, and sit on a score. A YouTube reviewer never pauses for the room. Both should stay under 0.5. A recorded call is the hard case, since it can earn most cues. That is why the score only earns a question.

A call ends when a person in the room says so ("the call is over", "leave the call") or the switch is turned off. It also ends on a hang-up tone followed by 20 s of silence from the screen, after 10 minutes with no speech from the screen, or when the robot is moved. What the screen shows never ends a call: a shared document, a dark screen or a changed layout does not. A remote person who listens in silence does not either. At the end the robot says nothing and the screen returns to `playback`.

| Call detail | Rule |
|---|---|
| Two or more remote people | Each tile is a face track. Lips and voice tracks separate them, and each is a remote person. Under 32 pixels a tile is voice only |
| Screen sharing | No faces. Remote people are voice only. The call stays on. The robot does not read shared content |
| The remote person talks for minutes while the room is quiet | The mode holds while the screen keeps speaking and no playback cue appears |
| Where the robot speaks | To the room, through its own speaker. The call's microphone carries it to the far side like any room voice. No audio link into the call app (owner question 17). Call noise suppression may thin a synthetic voice: unknown |
| The robot hears itself come back | The far side's echo returns its words 0.2 to 2 s later from the screen, past the chip's 192 ms echo tail. Guard: drop screen speech whose words overlap the last reply by 0.8 or more within 5 s |
| What the robot may say | A call is a shared surface with a listener outside the home. The `present` list holds the remote person, so the existing alone test fails and sensitive records stay withheld (`BH/speaker_evidence.py:101-113`). A remote person is held to the robot's unknown-speaker band. The robot speaks no stored name or fact on a call except to the person it belongs to |
| Nobody in the room | The robot does not join (owner question 19) |

### Cases

| # | Case | Evidence | Verdict | What the robot does |
|---|---|---|---|---|
| 1 | A known face speaks in the room | One in-room face, `B` 20 degrees or less, `L` 0.6 or more; face 0.363 or more with margin 0.05; voice 0.35 or more for the same person | Live and seen | Respond, by name if the tier allows |
| 2 | A known voice, no face in view | Voice 0.55 or more with margin 0.08; no screen or device within 20 degrees | Live and known, unseen | Look toward it, probe front or back if needed, respond. If the look finds a screen there, re-run the checks for that screen |
| 3 | An unknown voice; an in-room face there moves its lips | `B` 20 degrees or less; `L` 0.6 or more for 0.5 s | Live and seen, unknown | Look, track and respond at the robot's unknown-speaker band (`BH/speaker_evidence.py:86-98`). Start a trace |
| 4 | An unknown voice; no in-room face; a screen at that bearing | Screen box within 20 degrees, or a stored screen; `C` under 0.5 | Playback | Stay silent. Note a source event. Save nothing about the voice |
| 5 | An unknown voice; no face; no screen | No face within 20 degrees after one look; `M` under 0.7 | Unattributed | Stay silent, glance once, keep a voice track for 30 s only |
| 6 | Two strangers and a friend; one speaks | Three in-room faces. The speaker is the face with the smallest `B` whose `L` is 0.6 or more | Live and seen | Look at the speaker and respond to that person. The friend's name is used only when the friend speaks |
| 7 | The owner watches a film or a YouTube review | The owner's face is still (`L` 0.3 or less); the voices come from the screen; no reciprocal turns; a score or one endless voice | Playback | Stay silent, do not look at the screen again for 10 minutes, keep following the owner. If the owner then speaks, case 1 |
| 8 | A talking-head news anchor on TV | An on-screen face whose lips match; no reciprocal turns; `C` about 0.1 | Playback | Stay silent. The face is never bound or saved |
| 9 | A presenter on a screen addresses the room (a webinar, a stream, a remote class) | "Hello everyone" from the screen; the room does not answer and get answers | Playback | Stay silent. If the room starts taking turns with the screen, case 12 |
| 10 | The wake word comes from a screen in playback | Wake word heard; `C` under 0.5 | Playback | Stay silent. Play no chime |
| 11 | A familiar voice from a screen (a recorded video of a relative) | Voice 0.55 or more; the screen is in playback | Playback | Stay silent. Update no template |
| 12 | A call nobody declared | `C` of 0.5 or more; no call is on | Call suspected | Look at the screen, stay silent, ask the room person once. A yes starts the call; nothing else does |
| 13 | A known remote face speaks on a call | A call is on, whatever the media score says; the tile's lips match; face 0.363 or more or voice at the update score for a saved person | Remote person, `tentative` | After the wake word or its name: respond by name and look at the tile |
| 14 | An unknown remote person on a call | `call` mode; no match | Remote person, unknown | Respond at the unknown-speaker band. Start a remote trace only after the join notice |
| 15 | A phone call on speaker, not declared | The far voice comes from the person's own bearing while the person's lips are still | Playback (device) until `C` or a person says otherwise | Stay silent for the far voice. The person's own speech fails the addressee check unless the wake word is said |
| 16 | A call on earbuds | Only the room person is heard; lips move; the person does not face the robot | Live and seen, not addressed | Stay silent. A wake word still gets an answer |
| 17 | A guest says "no, my name is Marlow" | The speaker is bound to a trace or a saved identity, in the room or on a call; the sentence is about themself | Correction | Replace the name on that speaker's own identity, confirm once ("Marlow. Got it."), keep the old name as superseded |
| 18 | A dark room | No face can be detected | Known voices: live and known. Unknown voices: unattributed | Respond to enrolled and familiar voices; stay silent for unknown ones, wake word or not (accepted decision 3) |
| 19 | A person speaks beside a TV that is playing | An in-room face within 20 degrees of a stored screen; `L` 0.7 or more over 1.0 s | Live and seen | Respond to the person. The TV's own speech stays playback |
| 20 | A recording of a call plays on a screen, with chimes, a call layout and the robot's name | `C` may pass 0.5; nobody in the room starts a call | Call suspected at most | Stay silent; at most the one question |
| 21 | A call switches to a shared document, or the remote person listens in silence for minutes | A call is on | Call | The mode holds |

### The media score

`M` is the sum of the weights of the cues that hold, clipped to 1. It answers one question: does this sound come from a person in the room, or from a screen or device. No single cue is proof, and the weights are for slice HP7 to fit on recordings.

| Cue | Weight |
|---|---|
| A screen or device box within 20 degrees of the bearing, and no in-room face there | 0.5 |
| After a look, no face within 20 degrees | 0.2 |
| A fixed bearing with three or more distinct voices in 5 minutes | 0.3 |
| Music, jingles or effects under the speech (sound-event tagger) | 0.2 |
| Speech runs over 60 s with no pause longer than 1 s | 0.1 |
| The brain rates the transcript as broadcast-style (a review, news, narration, an ad) | 0.2 |
| An in-room face at the bearing with moving lips | Sets `M` to 0 |

## 4. Direction, head turning and the source map

### Geometry

| Quantity | Value | Evidence or status |
|---|---|---|
| Array reading | 0 at the left, half pi at the front or the back, pi at the right | `prior-art/01-pollen-platform.md:72`; `BH/presence/doa.py:38-44` (offset unverified) |
| Head-relative bearing | `beta = pi/2 - reading`, left positive | `BH/presence/doa.py:38-44` |
| Base-frame angle | Front hypothesis `psi + beta`; back hypothesis `psi + (pi - beta)`; `psi` is the head yaw in the base frame | Derived |
| Camera view | About 102 degrees wide and 67 high for a Raspberry Pi Camera Module 3 Wide. The Reachy lens is unverified | [Raspberry Pi Camera Module 3 documentation](https://www.raspberrypi.com/documentation/accessories/camera-module-3.html) (snippet) |
| Bearing to pixel column | `x = 640 - 518 * tan(beta)` at 1280 pixels wide, before lens correction | Derived from `f = 640 / tan(51 degrees)`; the edge error in lesson L-01-18 applies |
| Face width in pixels | `518 * 0.16 / d`: 83 at 1 m, 55 at 1.5 m, 41 at 2 m, 28 at 3 m | Derived for a 16 cm face |
| Neck and body range | Head 65 degrees from the body, body 160 degrees | `BH/presence/doa.py:32-33` |
| Direction tolerance | 20 degrees, which is 0.73 m sideways at 2 m | `BH/presence/doa.py:28` |

Three consequences follow.

- The array hears the whole front half and a mirror of the back. The camera sees 51 degrees to each side. A source between 51 and 90 degrees is heard and not seen, so it needs a look.
- At 1280x720 a face is large enough for a good embedding only within about 1.5 m. Past that, identity falls back to voice. A larger sensor mode (row VI01) would extend this; unmeasured.
- Two people closer than 0.7 m to each other at 2 m cannot be separated by direction. Lip activity decides.

### Front and back

The array is a line, so a source in front and its mirror behind read the same. When the head turns by `delta`, the true hypothesis keeps its base-frame angle and the wrong one moves by `2 * delta`. A turn of 10 degrees separates them by 20.

1. If an in-room face or a screen is within 20 degrees of the front hypothesis, the source is in front.
2. Otherwise each source keeps two weights. Every head move of 10 degrees or more while the source keeps sounding updates them. Idle motions do this for free.
3. If the weights are within 0.2 of each other and the robot needs to answer, it makes the existing 20 degree probe turn over 0.6 s (`BH/presence/doa.py:30-31`).
4. A source judged behind gets the existing two-step body turn, head leading (`BH/presence/doa.py:16-17`).

A linear array also folds height into the angle: a source well above or below reads nearer the front. This is unmeasured.

### The source map

The map is a list of at most 12 sources in the base frame. Each holds: class, mode (for a screen), angle and spread, front and back weights, last active time, a visual anchor, the voice tracks heard there, and a confidence from 0 to 1.

| Event | Effect on the map |
|---|---|
| Speech flag on, angle stable for 0.5 s, head still | Update the nearest source within 20 degrees, or add one with class `unknown` |
| An in-room face is bound to the voice | Class becomes `person`; the source follows the face |
| A screen box is seen at the angle on two separate looks | Class becomes `screen`; the angle is stored |
| A sound source is active whenever lips on a screen move, three times | It is paired with that screen as its loudspeaker |
| The media score fires with no box seen | Class becomes `device`, confidence 0.5 |
| No sound from a `person` source for 30 s, or an `unknown` one for 2 min | Remove it |
| A `screen` or `device` source is not seen or heard | Confidence halves every 7 days; removed under 0.1 |
| The robot is lifted or carried (motion state) | Wipe the map, the modes, the face tracks and the voice tracks |
| The robot plays sound | Ignore every reading until 450 ms after playback ends (row AU09) |

Readings taken while the head or body moves are dropped, because motor noise raises the noise floor (lesson L-01-20) and motion biases the angle.

### Looks that feel natural

| Behavior | Rule | Starting numbers |
|---|---|---|
| Listen first, then move | Collect a stable angle before any turn. Hold still while a person speaks to the robot | 0.5 s |
| Glance | Turn the head toward an unattributed sound, hold, return if nothing is there. No speech | 90 degrees per second or less, hold 1.5 s |
| Habituate | Once a source is judged playback, do not glance at it again soon. A person stops looking at the TV too | 10 minutes |
| Follow the speaker | Between several people, look at the one speaking. Switch after the new speaker has talked for a moment. Stay a minimum time | Switch after 0.8 s, stay 2 s |
| Rest | With nobody speaking, return to the last person who addressed the robot, then to neutral | After 5 s |
| Map while idle | During idle look-arounds, run the screen detector and refresh screen sources | Once per 10 minutes at most |
| Confirm behind | Probe, then turn the body in two steps. Never for a screen or device source | Existing rule |
| On a call, look at the person | Look at the remote person's tile when they speak, not at the loudspeaker. Track it slowly; a tile barely moves | Same switch and stay times |
| On a call, answer toward the screen | Face the top edge of the screen, where a call camera usually sits (an assumption). Keep gestures in place and small: how much the far camera sees is unknown | To measure |
| On a call, the room comes first | When a room person speaks, look at them | Same |

Conference cameras fuse the same two signals, a beam direction and a detected person, and publish almost no hold times (section 10). The switch and stay numbers are ours to measure.

## 5. Memory

### The two classes

This is the center of the design and the answer to the conflict with today's rules.

| Class | How a person enters it | What it allows | What it never allows |
|---|---|---|---|
| Observed | The robot saw or heard them, in the room or on a call. No ceremony | Recognition: a greeting by name, facts they told the robot, turn-taking, "who is speaking" | Access. Observed evidence is capped at `tentative`, so it never opens the content ceiling, sensitive records, settings or actions (`BH/speaker_evidence.py:65-71`) |
| Enrolled | An adult consents, as today | Everything today's `confirmed` allows, while the person is in the room | Nothing changes. Enrolled prints are never updated from a match. On a call even an enrolled person is `tentative` |

A consent record still gates every print that can unlock something. Dynamic registration adds a second class that can only make the robot friendlier. A remote person is an observed person with presence `remote`: the same tiers, aging, caps and commands.

### Tiers

| Tier | Where it lives | Enters when | Leaves when | Cap |
|---|---|---|---|---|
| Trace | RAM on the hub | A person in the room is seen or heard, or a call is confirmed | 8 hours unseen, a restart, "forget me", or pause mode | 32 |
| Candidate | Home's database, encrypted like enrolled prints | A trace is seen on a second day, or was given a name or a fact, or spoke with the robot for 5 minutes in total | The aging table; "forget me"; an adult removes it | 50 |
| Familiar | The same | A candidate reaches five distinct days, or is named and reaches three, or an adult pins it | The same | 150, less the household count |
| Household | Home's print store | Consented enrollment (unchanged) | Revocation or person deletion | Counted in the total of 200 |

The first save to disk triggers the notice in section 8.

### Aging

One table decides how long an observed person is kept after the last time they were seen or heard. Each new day resets the clock and may move the person down a row.

| Distinct days seen or heard | No name | Named, told the robot a fact, or spoke with it for 5 minutes in total |
|---|---|---|
| 1 | 8 hours (a trace, RAM only) | 30 days |
| 2 | 3 days | 60 days |
| 3 to 4 | 14 days | 120 days |
| 5 to 9 | 60 days | 1 year |
| 10 or more | 180 days | 18 months |
| Pinned by an adult | 18 months | 18 months |

The ceiling of 18 months matches Amazon Astro's deletion of an unused Visual ID. The 30 days matches Ring's period for an unnamed face (section 10). A pin lifts a person to the ceiling and protects them from eviction; it is not permanent.

When a cap is full, a newcomer is admitted only if its score beats the weakest member's, and that member is removed. Score is `remaining_share * weight`: the fraction of its kept time still left, times 1.0 unnamed, 2.0 named, 3.0 with facts. A pinned person is never removed this way.

Facts age by Home's existing rule, not by this table: `0.995 ^ hours` since last use, times importance, times a usage boost, archived under 0.1 after 30 days (`HOME/backend/src/lib/memory.ts:1636-1653`). A name is an `identity` fact, which Home treats as durable. A person's facts are deleted with the person.

### Storage

| Item | Size | Basis |
|---|---|---|
| One face exemplar | 512 bytes | 128 values of float32 (`BH/vision/embed.py:28`) |
| One voice exemplar | 768 bytes | 192 values of float32 from TitaNet-small (`HOME/backend/src/lib/biometricPrints.ts:54`) |
| One person, worst case | About 15 KB raw | Computed: 8 face and 6 voice exemplars, 2.5 KB of counters and encounters, a 4 KB thumbnail (owner question 3) |
| The same, as Home stores prints today | About 45 KB | Assumed: Home encrypts the JSON text of each vector (`HOME/backend/src/lib/biometricPrints.ts:154`), roughly three times the raw size. Slice HP9 measures it |
| 200 people | About 3 MB raw, about 10 MB as stored | Computed from the rows above. Facts add about 0.5 KB each; database overhead is not included |
| One match against 200 people | 2,800 dot products over a decrypted gallery held in memory | Assumed under 1 ms; slice HP10 measures it |

Space is not the limit: 200 people fit in roughly 10 MB as stored. The cap exists because a larger gallery raises the chance of a false match, and because a home should not hold more faces than it needs.

### Facts and corrections

- **No inferred facts.** A name or a fact is attached only when the person says it about themself, or a confirmed household adult says it about them ("this is Marlow"). Nothing is guessed from looks, voice, age or company.
- **A stranger becomes a person record when named.** The identity is linked to a `Person` with role `guest` and `guest_expires_at` set from the aging table. The spec already has that role and that field (`SPEC/person.schema.json:40-65`). Today only an admin adds a guest in Home, so this is change C4 in section 8.
- **Facts use the existing record.** A fact is a `MemoryRecord` with person scope, a `created_by`, a `fact_confidence` and its evidence list. No second fact shape is added.
- **A fact told on a call says so.** The fact's `source` names the encounter, and the encounter records `remote` and `call`. Read back, it is "Marlow told me on a video call". Playback leaves source events only, never facts about a person.
- **A correction wins.** "No, my name is Marlow" from the bound speaker supersedes the old name on that speaker's own identity. The old record keeps status `superseded`; the evidence kind is `clarification`.
- **Whose correction counts.** A person may correct facts about themself. A confirmed household adult may correct anyone's. Nobody else's words change another person's record.
- **A name is a label, not an identity.** Saying "I am Sage" names the speaker's own identity and merges nothing. An enrolled print that disagrees makes the claim unknown, as today (`BH/speaker_evidence.py:74-83`).
- **Asking.** After the third distinct day with no name, the robot may ask once, "What should I call you?" (owner question 6).

### Updating templates safely

Enrolled prints are never changed by a match. Observed exemplars follow these gates, drawn from the poisoning research in section 10.

| Gate | Rule | Starting value |
|---|---|---|
| Two thresholds | Matching uses the existing thresholds. Adding an exemplar needs a stricter score | Voice 0.65, face 0.50 |
| Two signals | Add a voice exemplar only when the bound face matched the same identity in the same stretch, and the reverse | Both at the update score |
| Quality | Face 64 pixels wide, turned 30 degrees or less, sharp, detector score 0.8. Voice 3 s of net speech, one talker, no robot playback, no motor motion | Unverified |
| Never from doubt | No exemplar from a stretch judged playback, self, unattributed or call suspected | Fixed |
| Channel | Room and remote exemplars are kept apart: at most half the slots are remote, and a remote stretch never replaces a room anchor | 4 of 8, 3 of 6 |
| Diversity and rate | Skip an exemplar within 0.9 cosine of one already held. At most two new ones per modality per encounter | 0.9; 2 |
| Anchors | The two oldest exemplars of each modality are never replaced | 2 |
| Drift | If three additions in a row move the mean the same way by more than 0.05 each, freeze updates and flag the person for an adult | 3 in a row |
| Rollback | Every exemplar carries its encounter id, so one bad encounter can be removed whole | Fixed |

### Merging and splitting

| Action | Trigger | Rule |
|---|---|---|
| Merge across senses | A voice-only identity and a face-only identity are bound in three stretches on two encounters | Merge. Refuse and flag if either is already bound to a different partner |
| Merge within a sense | Two identities match each other at the update score on three encounters, in the room or across a call and the room | Merge, unless the two were ever present at the same time |
| Never merge | Two faces seen in one frame, or two voices overlapping | A permanent cannot-link pair |
| Merge by word | A confirmed adult says or clicks that two entries are one person | Merge; keep the name the adult chose |
| Split by evidence | Two faces in one frame both match one identity | Split by encounter; mark the pair as look-alikes, which get the two-candidate answer |
| Split by word | The person says "I am not Marlow", or an adult says "that is not Marlow" | Move that encounter's exemplars to a new trace; remove the name from it |

### Forgetting on request

Each command works from the room and from the far side of a call.

| Spoken or clicked | Who may | Effect |
|---|---|---|
| "Forget me" | Anyone bound to an identity | Delete that identity's exemplars, thumbnail, encounters and counters now, and overwrite the freed pages. Mark its facts deleted by the existing forget path and add the identity to the forget ledger. Say "Done. I have forgotten you." The next visit starts a new trace |
| "Who do you remember" | A confirmed household adult | Alone: the count and the names. With anyone else present or on a call: the count only; the names are on the People page |
| "What do you know about me" | Anyone bound to an identity | The name always. Ordinary facts only when voice and face both match at the update score, in the room, in this encounter, with nobody else present. Otherwise the number of facts and an offer to forget. A discretion item is never read aloud: it is in the person's signed-in log ([discretion design](discretion-design.md), decision D18, owner ruling 2026-12-24) |
| "Forget everyone" or the page button | A confirmed admin | Delete every observed identity and trace |
| "Stop remembering people" | A confirmed adult, or the page | Pause mode: traces only, nothing saved, until turned back on |

**Using what it knows.** The robot uses a name at an ordinary match. It brings up a stored fact only at a two-signal match in the room. It never does so on a call, or in front of others unless that person raised the subject. A look-alike or a sound-alike can therefore draw out a name and nothing more.

**Backups.** Observed prints, thumbnails and encounters are never written to a backup, so a restore starts people memory with names and facts only. The forget ledger is backed up and replayed after a restore, so a person forgotten after the backup stays forgotten. Whether Home's backup can leave tables out and replay a ledger today is unknown; slice HP9 checks. Home uses one hub key for prints, so there is no per-person key to destroy: deletion is row removal with page overwrite.

## 6. Where each piece runs

This is a MaiPai Home feature (owner decision, 2026-12-11). Recognition and memory live on the Home hub and its Stack engines. The robot streams and obeys.

| Part | Runs on | Does | Evidence or status |
|---|---|---|---|
| Body agent | The robot (Compute Module 4) | Captures sound and pictures, hears the wake word, runs the tiny guards, moves. Holds no embedding, gallery, name, fact, thumbnail or recognition model. Our parts stay inside 128 MB | `daily-plan.md:195-202` |
| Reachy's host | The hub, as the robot's sidecar | Reads the robot's streams. Does the frame-rate work: face boxes, landmarks, the screen detector, tracks, lip activity, binding, the source map, the source verdict. Computes face embeddings, sends them to Home and keeps none. Carries out looks | Home already runs a robot's host as a sidecar (`HOME/backend/src/lib/robotHost.ts:1-3`), and the plan puts Reachy's host there (`daily-plan.md:144`) |
| Stack, `stt` role | The hub or its paired engine computer | Speech to text, voice activity, a speaker embedding per clip of 1 to 15 s (TitaNet-small through sherpa-onnx), offline diarization | `STACK/docs/integrations.md:1161`; `STACK/docs/dev.md:1222-1224` |
| Stack, `chat`, `judge` and `vision` roles | The same | The transcript vote, the memory judge for names and corrections, a description of one frame where the profile serves a picture model | `STACK/docs/components.md:29-37` |
| Home backend | The hub | Holds every gallery and does all matching. Owns tiers, aging, facts, notices, call mode state, the band and sensitive gates, the answer-or-not decision and the People page | Home matches voices itself today (`HOME/backend/src/lib/voiceMatch.ts:9-24`) |

Observed prints never leave Home's process: the host sends an embedding and gets back a person reference or nothing. On a paired engine computer the Stack calls travel inside the household's own encrypted link (org `PRIVACY.md`).

### What the robot sends

| Stream | Shape | Bandwidth | Status |
|---|---|---|---|
| State with direction | JSON at 10 Hz: angle, speech flag, head and body yaw, a "robot is playing" flag (`client.py:404-407`) | Under 50 kbit/s | Estimate |
| Audio | 16 kHz mono, 16 bit | 256 kbit/s raw, 24 to 32 kbit/s as Opus | Computed |
| Four raw microphones | Needs the 6-channel firmware (row AU02) | About 1.5 Mbit/s raw | Optional, only for our own localization later |
| Video | 1280x720 hardware H.264 from the daemon (row VI02); lips need 15 to 25 frames a second | Plan for 2 to 4 Mbit/s | Unknown; slice HP2 measures it |
| Back to the robot | Look, glance, probe and speak commands through bot-host's body seam | Small | Existing path |

Proposal P2 in section 9 fixes this as one contract in commons `spec`.

### Latency budget

| Step | Budget | Basis |
|---|---|---|
| Angle to a map update | 100 ms | One 10 Hz sample |
| Lip activity decision | 120 to 320 ms after the frame; up to 1.0 s on a call | Streaming active speaker detection needs that much future context (section 10) |
| Speaker embedding and match | Under 200 ms after the end of speech | One Stack call and one Home lookup on the hub; unmeasured |
| Gate verdict, a face in view | 300 ms after the end of speech | The steps above run in parallel |
| Gate verdict, a look needed | 1.5 s | 0.5 s listen, 0.6 s turn, detection |

### Numbers and their status

| Number | Status | Measured by |
|---|---|---|
| The robot's 128 MB for our parts | A limit. Our parts measured about 91 MB on 2026-12-09, without continuous streaming to a hub (`daily-plan.md:195-202`) | HP2 adds the streaming load |
| State feed under 50 kbit/s; Opus at 24 to 32 kbit/s | Assumed | HP2 |
| Audio 256 kbit/s; raw microphones 1.5 Mbit/s | Computed: uncompressed PCM at 16 kHz and 16 bits, one channel and six channels | Not needed |
| Video 2 to 4 Mbit/s | Assumed for H.264 at 1280x720 and 15 to 30 frames a second | HP2 |
| Camera width of 102 degrees; the angle offset | Published for the camera module and assumed for this robot; the offset is unverified | HP2 |
| Host models under 100 MB | Assumed. Known files: YuNet 0.24 MB, YAMNet 4 MB, a detector of 2 to 16 MB. SFace and the landmarker are unknown | HP3 reports resident memory |
| Gate verdict in 0.3 s; lip decision in 120 to 320 ms | Assumed; the second is published for another model | HP3 and HP10 report the 95th percentile |
| Speaker embedding and match under 200 ms | Assumed | HP10 |
| Storage per person and for 200 people; match time | Computed raw, assumed as stored | HP9, HP10 |
| Diarization at real-time factor 0.068 and 2.2 GB | Measured by the Stack on a Mac Studio (`STACK/docs/dev.md:1224`) | Done |
| Every threshold, weight and hold time | Assumed | The slice that uses it |

### Other brains and the capability

Local Mini, Own and Stock get none of this. They answer as today: the wake word, normal conversation and their simple turn rules, with no recognition and no source model.

The feature is one capability, proposed name `people_memory`. Commons registers the name (`BH/capabilities.py`), Reachy's body declares it, and only the Home brain kind provides it. The shared dashboard wraps every people page and switch in `when_supported`, so they do not appear under the other brains. A body or brain without the capability imports nothing and uses no memory.

## 7. Data model

Spec first, then Home, then the robot host. Existing records are reused wherever one fits. Every stored record carries `id`, `created_at`, `updated_at`, `hlc` and `deleted_at` in the shared style, and those five are not repeated below.

| Need | Record | New or existing |
|---|---|---|
| A person with a name | `Person`, role `guest`, with `guest_expires_at` | Existing (`SPEC/person.schema.json`) |
| An observed identity | `ObservedIdentity` | New |
| A face or voice exemplar of an observed identity | `ObservedPrint` | New. It shares the embedding fields of `BiometricPrint` by reference |
| An enrolled print | `BiometricPrint` | Existing, unchanged. Its consent fields stay required |
| A sighting | `Encounter` | New |
| A fact with provenance | `MemoryRecord` | Existing, unchanged |
| A stored screen or device | `SoundSource` | New |
| A source event, the scene sentence | `SceneObservation`, runtime only | Existing, with new kinds |

Keeping `ObservedPrint` apart from `BiometricPrint` means every print that can open access still has a consent record by schema. The alternative, one record with an `origin` field and optional consent, is simpler and weakens that guarantee. The architect rules on it.

### ObservedIdentity

| Field | Type | Meaning |
|---|---|---|
| `tier` | `candidate` or `familiar` | Traces are never records |
| `person_id` | string or null | The linked `Person`, once named or matched to a household member by an adult |
| `label_source` | `self`, `adult` or null | Who gave the name |
| `modalities` | set of `face`, `voice` | What is bound |
| `presence_seen` | set of `in_room`, `remote` | Where this person has been met. `remote` alone means known only from calls |
| `first_seen_at`, `last_seen_at`, `days_seen`, `encounters`, `addressed_s` | times and counters | The inputs of the aging table |
| `pinned_by` | person id or null | The adult who pinned it |
| `expires_at` | time | From the aging table; recomputed on each encounter |
| `cannot_link` | list of ids | Identities seen at the same time |
| `update_frozen` | boolean | Set by the drift gate |
| `notice_given_at` | time or null | When the robot told this person it remembers them |
| `device_id` | string | The robot that observed it. Every record is hub-owned |

### The other new records

| Record | Field | Type | Meaning |
|---|---|---|---|
| `ObservedPrint` | `identity_id`, `modality` | string; `face` or `voice` | The owner; never fused |
| | `model_id`, `model_sha256`, `dim`, `embedding` | as in `BiometricPrint` | Same definitions, by reference |
| | `channel` | `room` or `remote` | Whether it was captured from the room or through a call |
| | `encounter_id`, `quality`, `anchor`, `basis` | string; 0 to 1; boolean; `single` or `cross_modal` | Rollback, the gate's score, one of the two oldest, whether the other sense agreed |
| | `captured_by`, `expires_at` | string; time | The surface, for example `bot:reachy-mini`; never later than the identity's |
| `Encounter` | `identity_id`, `started_at`, `ended_at`, `device_id` | string; times; string | Who, when, which robot |
| | `presence`, `via` | `in_room` or `remote`; `call` or null | Person provenance: a remote encounter says how the person was met |
| | `modalities`, `bound`, `addressed` | set; booleans | Seen, heard or both; a voice and a face were bound; the person spoke to the robot |
| | `expires_at` | time | 30 days, and only the newest 20 per identity are kept. Company is not stored |
| `SoundSource` | `class` | `screen`, `device` or `unknown` | A `person` source is runtime only. The mode is runtime only too |
| | `angle_rad`, `spread_rad`, `anchor`, `confidence` | numbers; `seen` or `inferred`; 0 to 1 | In the base frame; whether the camera saw a screen there; halves every 7 days unseen |
| | `speaker_of` | id or null | The screen whose loudspeaker this source is |
| | `placement_id`, `last_active_at`, `device_id` | string; time; string | Changes when the robot is moved, which voids every source with the old value |

### Runtime additions

| New kind or field | Value | Lifetime |
|---|---|---|
| `speaker_bound` | The face track, the person reference, `B` and `L`, presence | One conversation |
| `screen_source` | Source class, mode, side (left, front, right, behind), the content guess, `M` and `C` | One conversation |
| `unattributed_voice` | Side, seconds of speech | One conversation |
| `personRef.presence` | `in_room` or `remote` | With the reference |
| `source_evidence` on the conversation turn | Class, mode, presence, bound, `M` and `C`, beside `speaker_evidence` | One turn |

An observed person is reported at level `tentative`, which the schema already has.

## 8. Privacy, safety and law

This section is a design proposal and a summary for a non-lawyer. It is not legal advice.

### The policy in nine lines

1. MaiPai sends nothing out. No embedding, picture, recording, name or fact goes to any service, under any setting. What the robot says aloud is heard by whoever is listening, a caller included, so on a call it speaks no stored name or fact except to the person it belongs to.
2. The feature is off by default. An admin turns it on per robot, in Home. Off loads no model and stores nothing.
3. The robot holds no identity data. The Home hub does, encrypted.
4. Observed people get recognition and never access.
5. No name or fact is attached without being told. No age, mood, health or relationship is inferred from a face or a voice.
6. The control is notice and refusal. It is not consent: the person is told at the first save and can make the robot forget at once, by voice. Where a law asks for a written release, notice does not meet it, which is why accepted decision 2 holds every storing release for counsel.
7. Everything observed ages out, a pinned person included, and the total is capped at 200 people.
8. Adults in the home can see, fix and delete everything the robot holds about people.
9. A person on a call is told by voice when the robot joins, before anything about them is saved.

### Notice and control

| Moment | What happens |
|---|---|
| An admin turns the feature on | A plain page says what is kept, for how long and how to delete it. Every adult in the household gets one notification |
| While it is on | The dashboard and the Home People page show the state: remembering, paused or off, and whether the robot is in a call |
| A trace is first saved as a candidate | At the next pause the robot says once, "I am starting to recognize you. Say 'forget me' any time." The time is stored in `notice_given_at` |
| The robot joins a call | It says once, toward the screen: "Hi, I am Reachy, a robot in this room. I can hear this call and may remember your name, face and voice. Say 'forget me' any time." It repeats the line once for each new voice or face that joins later. Nothing about a remote person is saved before the line was spoken after they joined |
| Any time | The spoken commands in section 5, from the room or from the far side |
| A visit to the adults' page | A list with names, counts, last seen, where met, and merge, split, rename, pin and forget controls |
| A gathering | Pause mode, by voice or one switch |

### People on a call, children and visitors

- **Notice is not agreement.** A visitor, a child or a caller is told and can refuse; none of them is asked. A child cannot agree at all, so the adult who turned the feature on answers for it, and the notification to adults says so. An ask-first mode would save a person only after a spoken yes (owner question 23).
- **A remote person did not choose the robot.** The join notice, repeated for late joiners, and the same commands are the control. In `playback` and `call_suspected` nothing about anyone on the screen is saved.
- **A known child stays on the enrolled path.** A face or voice that matches an enrolled child or teen is never given an observed identity.
- **No recording.** Call audio and video are never stored. Words addressed to the robot are handled like any turn; talk between the room and the far side is not kept. Some places require every party's consent to record a call; whether a transcript of a turn counts is a lawyer's question.
- **The call provider hears the robot.** Its replies travel through the household's own call because the room microphone hears them. That is not a MaiPai data path, and the robot says less on a call (section 3).
- **No age guessing.** The robot does not estimate age. An observed person, in the room or remote, is held to the robot's unknown-speaker band, which is the child band unless an admin set the robot's controls (`HOME/docs/design/RULES.md:36-38`). A name does not raise it.
- **Enrolled children are unchanged.** A child's enrolled print still needs a parent's consent, and a teen must agree (`BOT/docs/BACKLOG.md:2262`).
- **Observed children and visitors.** A visiting child may be remembered like any visitor: a face, a voice and a name they said. No sensitive fact is stored for any observed person. An adult can mark an identity "do not remember", which deletes it. Owner question 7 covers a "never remember me" list, which must keep one print to work.
- **Crisis and safety lines are untouched.** Nothing here changes Home's fixed protections.

### What the law says, as far as this research read it

Most rows rest on search snippets and law-firm summaries, not on the statute text. Section 10 marks which sources were read.

| Law | What is known | Open for a lawyer |
|---|---|---|
| Illinois BIPA | A voiceprint and a scan of face geometry are biometric identifiers. "Private entity" includes an individual. It asks for a written release before collection and a retention schedule. No harm is needed to sue. Since August 2024 recovery is one per person | Whether it reaches a person at home whose robot remembers a guest or a caller: the text reads broadly and no case was found |
| The same, for a maker | Courts have held that a maker does not possess data that stays on the user's device: *Barnett v. Apple* and, in the Seventh Circuit, *G.T. v. Samsung*, which requires control over the data. A separate Apple Photos case is reported to have gone the other way where face data syncs to a cloud | Whether that holds for a project that ships software or a kit. Our design keeps the maker out of every data path, which is the fact those rulings turned on. State courts are not bound by the Seventh Circuit |
| Texas, Washington, Colorado, California | Texas bars capture for a commercial purpose without notice and consent, enforced by the state. Washington's law turns on a commercial purpose. Colorado's 2025 rules cover any controller of biometric data. California treats it as sensitive | Whether a household is a controller at all; whether a kit seller is |
| COPPA | The 2025 rule adds voiceprints and face templates to personal information for children under 13 | It binds operators of online services. Whether a local-only device has an operator |
| GDPR | Biometric data used to identify a person is special category data. A purely personal or household activity is exempt, and the *Ryneš* ruling reads that narrowly where a camera covers public space | A robot indoors that remembers visitors is probably household activity. A caller in another country adds that country's law |
| EU AI Act | The bans read cover real-time identification in public for policing and emotion recognition at work and school | High-risk listings for a home device were not confirmed |
| What vendors do | Google's familiar faces, Ring's Familiar Faces and Wyze's feature are not offered in Illinois; Ring also excludes Texas, Portland and Quebec. Ring's launch drew a senator's letter and a class action | See accepted decision 2 |

### What the owner accepted on 2026-12-11

The coordinating session relayed the owner's chat reply of 2026-12-11 to the three decisions the first version of this page raised: "i fine with all 3". This session did not see the chat itself. "As proposed" means the following.

| Decision | As proposed in this document |
|---|---|
| 1. The six rule changes | Slices RC1 to RC6 below: people a robot meets may be remembered with no enrollment step, for recognition only, off by default, capped and aged out. Every rule for enrolled prints and for access stays |
| 2. The legal stance | Local only. Off by default in every household and every region. An admin turns it on per robot. Notice at the first save and "forget me" by voice. No region lock, because the product collects no location. No release that stores an observed identity ships until counsel has reviewed Illinois, Texas and the GDPR household exemption. Whether flagged regions then get a warning or a restriction waits for that review |
| 3. A wake word from an unseen unknown voice | The behavior in cases 5 and 18: the robot stays silent and glances once. No wake word exception |

The first version put decisions 2 and 3 as questions, so the readings above are the behavior the page already described. A per-region default was not proposed. The call mode in section 3 was added in the same revision and is not part of the three; its defaults are open questions in section 13. On the same day the owner limited the feature to MaiPai Home. That narrows the changes: Home creates observed prints too, so the hub-owned rule stands.

### Rule changes with exact text

No rule file is edited by this session. Each row is a slice for the session that owns the file: the Home session runs RC1 and RC3 and hands the others to the commons, org and bot sessions. Each commit carries the trailer `Owner-approved: 2026-12-11`. The owner's reply covered the one-line descriptions; this wording was drafted after it, so the committing session shows him the final text first. Old log entries are amended by an added paragraph, never rewritten.

| Slice | File and line | Old text | New text |
|---|---|---|---|
| RC1 | Home `docs/design/RULES.md:656-657` | `Audio from a device is never used to identify a person it is not enrolled to recognize.` | `Audio from a device is never used to identify a person it is not enrolled to recognize, with one exception: where an admin has turned on people memory for a robot, Home may keep observed voice and face prints of people that robot meets, for recognition only. Observed prints never give confirmed evidence, age out, are capped at 200 people a household, and are deleted when the person says "forget me" (Owner-approved 2026-12-11; record: reachy-mini docs/design/reachy-experience/people-and-sources-design.md).` The rule's `device.ambient` switch (`:649-652`) stays as it is and is required |
| RC2a | Commons `bot-host/src/maipai_bot_host/vision/watch.py:11-12` | `Rules (OWNER-ANSWERS 4: enrolled only, a child needs a parent's enrolment, a teen must agree, visitors are never recognized):` | `Rules for enrolled prints, the only kind this module reads (OWNER-ANSWERS 4: a child needs a parent's enrolment, a teen must agree). People met with no enrollment are handled by Home's observed store under the 2026-12-11 amendment, never here:` |
| RC2b | Bot `docs/BACKLOG.md`, a new line under `:2262` | (none; FACE-WATCH-01 stays as written) | `Amended 2026-12-11 (Owner-approved): "enrolled only" and "visitors never recognized" now govern enrolled prints and access. Observed recognition of visitors and callers is allowed, off by default, under reachy-mini people-and-sources-design.md.` |
| RC3 | Home `docs/dev.md`, a new paragraph after `:32334` | (none; the invariant at `:32328-32329` stays: `enrollment is always hub-owned, bot or no bot`) | `**Amended 2026-12-11 (Owner-approved).** An observed print is not enrollment. It is a second hub-owned class: Home creates it from embeddings a paired robot's host sends, under reachy-mini people-and-sources-design.md. An observed print never gives confirmed, never enters biometric_prints and never syncs to a robot. Enrollment stays hub-owned.` |
| RC4 | Commons `spec/schemas/biometric-print.schema.json:5`, the description | `... a matching device (a robot, a browser) holds only prints synced down from here, never creates its own.` | The same sentence, then: `An observed print (observed-print.schema.json) is a separate hub-owned record, is not enrollment, carries no consent fields and never gives confirmed.` The `consent_at` text at `:64-67` is unchanged. The new schema file ships in slice HP9 |
| RC5 | Commons `bot-host/src/maipai_bot_host/speech/voiceprint.py:10-13` | `Enrollment needs a consent record for that exact person and is never silent for a guest. ... Nothing here updates a template from a match: there is no such method.` | The same text, then: `Voices of people met with no enrollment are never stored by this module. Home keeps them as observed prints under the 2026-12-11 amendment: recognition only, never confirmed.` |
| RC6 | Org `.github/docs/PRIVACY.md`, a new bullet after `:25`; `SAFETY.md`, a new bullet under "The defaults, as built" | (none; neither file has a biometric clause today) | `- **Faces and voices stay in the home, in two classes (owner's ruling, 2026-12-11).** An enrolled print needs an adult's consent and is the only kind that can open access. An observed print is made by Home when a robot with people memory turned on meets someone, in the room or on a call; it gives recognition only, ages out, is capped, and is deleted on "forget me". Neither kind, nor any picture or recording behind it, leaves the home.` And in `SAFETY.md`: `- **Recognition is not access.** Evidence from an observed print or from a call is never confirmed.` |

Other changes need no owner rule.

| # | Place | Change | Approver |
|---|---|---|---|
| C1 | Home `backend/src/lib/turnContext.ts:47`, `:63-75`; mirrored in commons `BH/speaker_evidence.py:65-71` | Evidence that rests on an observed print or on a remote person is capped at `tentative`, whatever agrees | Risky surface: full gate, code review, architect |
| C2 | Commons `BH/speaker_fusion.py:15-19` | Attach the bound face when the binding rule of section 2 holds | Architect; ordinary code |
| C3 | Bot `docs/BACKLOG.md:2381` (SOUND-EVENTS-01, owner answer 5) | The sound tagger runs on the hub, not on the robot. Ask for the architect ruling that item requires | Architect |
| C4 | Home `backend/src/lib/personLifecycle.ts`, `routes/people.ts` | People memory may create a guest person when a visitor or caller gives a name: no sign-in, no credentials, held to the robot's unknown-speaker band, expiring by the aging table. Today only an admin adds a guest | Architect; the owner if it touches a rule (owner question 22) |
| C5 | Home `backend/src/lib/biometricPrints.ts:52-55` | No change. The allow-list's `nemo-titanet-small-v1` is the voice model for observed prints too (owner question 9) | None |
| C6 | This repository, `docs/design/decisions.md`; `experience-map.md` rows C06, L06, MR10 | A decision record now that the owner has ruled; row updates when slices land | Ordinary docs |

### Threats

| Threat | Defense | What remains |
|---|---|---|
| Voice replay: a recording of a household member is played to the robot | Speech from a screen or device, or with no moving lips, is never an in-room person. Observed and remote evidence never opens access | An enrolled voice alone can reach `confirmed` today at 0.55 (`BH/speech/voiceprint.py:44`, `BH/speaker_fusion.py:9-12`). A replay from a hidden phone near a live face is not caught (owner question 12) |
| A recording posing as a person: a video is shown to the camera | A face on a screen is `on_screen`. In playback it is never bound or saved | A display that fills the view with no visible edge |
| A fake call: a video with scripted pauses, or a stranger on a real call, draws the robot in | Words from a screen never start call mode. Only a person in the room starts a call. Remote evidence is `tentative`, and a call is never "alone" | The robot may chat with a recording at the unknown-speaker band until someone ends it |
| Template poisoning: a look-alike shifts a saved person's exemplars over several visits | Two thresholds, two signals, anchors, the drift gate, rollback by encounter, no updates to enrolled prints | A patient attacker with access to the home. The harm is a wrong greeting, or a name spoken to the wrong person. Facts need two signals and privacy (section 5). Never access |
| Name games: a visitor says "I am Sage" | A name labels the speaker's own identity and merges nothing. An enrolled print that disagrees voids the claim | The robot may call a visitor by a household member's name until corrected |
| Theft of the store | Home's encryption at rest (`lib/secrets.ts`), no copy on the robot or in its host, no cloud | An attacker with the unlocked hub. Face embeddings can be turned back into rough likenesses, so they are treated as pictures |
| Watching the guests: a household member uses the list to track who visits | Encounters store no company and expire in 30 days. Every adult is told when the feature turns on | An admin can still read names and visit counts, as with a doorbell camera |
| Forgetting as an attack: a replayed "forget me" | Deleting is safe by design. The person is remembered again on the next visit | Loss of that person's notes |
| The robot hears itself | The chip's echo cancellation, the playing flag, the 450 ms drain, and the far-echo guard on calls | Echo from a second room speaker playing the robot's audio |

## 9. Build and proof plan

The build is in Home, with a people module in Reachy's host and record shapes in commons `spec`. Each slice is at most a day and ends in one proof line. Phase 1 is the gate, explicit calls and core recognition. Phase 2 is deferred: the call suggestion, the picture-model cue, the bake-off and other model benchmarks. Slices HP1 to HP8 keep no embedding of an unenrolled person and need no rule change. Slices HP9 to HP15 wait for the rule-change slices RC1 to RC6 in section 8. The "Uses" column names the prebuilt component from section 11; "ours" marks the parts with no prebuilt answer.

### Fixtures and the harness

Proofs replay recorded scenes into Reachy's host attached to a Home dev hub (`bun run dev`, never the live hub), so they run with no person and no robot. A fixture is a folder with 720p video, 16 kHz audio and the state log (angle, speech flag, head and body yaw), all on one clock. Home's own `bun test` covers each route and rule beside it.

| Fixture | Content |
|---|---|
| `tv-only`, `tv-face` | A laptop plays a talk show clip 45 degrees to the left, out of view and then in view with a face on it; nobody in the room |
| `movie-clip`, `youtube-review`, `news-anchor` | A film dialog scene with a score; one reviewer talking without a pause; an anchor facing the camera. Nobody in the room |
| `one-person`, `two-speakers`, `three-people` | One adult from the front and the right; two adults alternating 1 m apart; two unknown adults and one enrolled adult |
| `person-and-tv`, `phone-call` | An adult sits silent while the laptop plays, then speaks; an adult holds a phone on speaker |
| `video-call`, `gallery-call` | A laptop shows a recorded two-way call with one remote adult, then two in tiles; a room adult takes six turns with it |
| `call-high-media`, `call-screen-share`, `call-listener` | An explicit call with nobody in the room in view; a call that switches to a shared document and back; a call where the remote adult listens in silence for 3 minutes |
| `person-beside-tv`, `recorded-call` | An adult speaks while standing beside a laptop that is playing; a recording of a two-way call with chimes, a call layout and the robot's name spoken, which nobody in the room starts |
| `correction`, `behind` | "My name is Mopey." "No, my name is Marlow."; a voice from behind the robot, then a probe turn |
| `visits` | Synthetic: a script replays `one-person` on a fake clock across 12 days |

The playback fixtures need no person. The rest need one recording session with consenting adults (owner question 10), listed in `proofs-needing-owner.md`. Fixtures with real faces and voices stay in the git-ignored `data-scratch/`; the committed set holds state logs, synthetic voices and expected results only.

### Proposals for commons and bot-host

We edit no commons file. Each row goes to the session that owns it, lands in commons with a contract test, and is pinned here by tag.

| # | Proposal | Files | Contract test |
|---|---|---|---|
| P1 | The capability `people_memory`: the name in `KNOWN`, declared by Reachy's body, provided only by the Home brain kind. `supports()` is true only when both hold | `BH/capabilities.py`, `BH/brain_setup/modes.py`, the bot identity | A fake body with the name shows the page under the Home kind. Under Mini, Own or Stock it shows nothing and imports no people module |
| P2 | The robot-to-hub stream contract | `spec/body/perception-stream.schema.json` (new): a direction sample (`t_ns`, `angle_rad`, `speech`, `head_yaw`, `body_yaw`, `playing`, `moving`), an audio chunk (16 kHz mono, `t_ns`), a video frame (`t_ns`, size, encoding), one robot clock, skew of 100 ms or less | A recorded fixture validates; a frame without `t_ns` fails |
| P3 | Turn evidence for the source | `spec/schemas/conversation-turn.schema.json`: a `source_evidence` object beside `speaker_evidence`; the `scene-observation` kinds and `personRef.presence` of section 7 | Valid and invalid fixtures; an old turn without the field still validates |
| P4 | Record shapes | `spec/schemas/`: `observed-identity`, `observed-print`, `encounter`, `sound-source` (section 7) | Valid and invalid fixtures |
| P5 | The host's people module: tracks, lips, binding, the source map, the source verdict, looks. It sends embeddings and evidence to Home and stores nothing | `BH/people/` (new), `BH/run_loop.py`, `BH/speaker_fusion.py:15-19` | With the capability off the module is not imported. With it on, the fixtures give the labeled verdicts |
| P6 | The evidence cap, mirrored in the host | `BH/speaker_evidence.py:65-71` | An observed or remote match never returns `confirmed` |

### Home files that change

| Home file | Change | Slice |
|---|---|---|
| `docs/design/RULES.md:656-657`; `docs/dev.md` after `:32334` | The rule text and the amendment paragraph | RC1, RC3 |
| `backend/src/lib/robotHost.ts` | Start Reachy's host sidecar with the capability and its Home address | HP1 |
| `backend/src/routes/turn.ts` | Drop a robot turn whose source is not a person; the addressee check; call mode replies | HP1, HP5a, HP8 |
| `backend/src/lib/turnContext.ts:47`, `:63-75` | Source evidence in the answer decision; observed and remote evidence capped at `tentative` | HP1, HP8 |
| `backend/src/lib/scene.ts:9` | The new kinds and their lifetimes | HP3 |
| `backend/src/db/schema.ts` and a migration | Tables for observed identities, observed prints, encounters and sound sources; embeddings encrypted like `biometricPrints` (`:1638`) | HP9 |
| `backend/src/lib/peopleMemory.ts` and `routes/peopleMemory.ts` (both new) | The store, matching, tiers, aging, caps, merge and split; routes for the host and the People page | HP9 to HP13b |
| `backend/src/lib/voiceMatch.ts` | Reuse its Stack embedding call for session voice tracks | HP10 |
| `backend/src/lib/memory.ts:1648`, `lib/memoryJudge.ts` | The aging job beside memory maintenance; names, facts and corrections for an observed person | HP11, HP12a |
| `backend/src/lib/personLifecycle.ts`, `routes/people.ts` | A guest person made by people memory; erasure of observed data with the person | HP12a, HP12b |
| `backend/src/lib/settings.ts:868`, `settingsRegistry.ts` | A per-robot people memory switch: off by default, admin only, and it requires `device.ambient` at `continual` | HP14 |
| `frontend/src/apps/people` | The list, merge, split, forget, pause and the Call mode switch | HP14 |

### Slices

| Slice | Builds | Where | Uses | Proof line and pass threshold | Failure signal |
|---|---|---|---|---|---|
| HP1 | Gate v0 on the hub. A replay harness feeds a fixture to Reachy's host on a Home dev hub. The host sends `source_evidence` from face boxes and direction; Home's turn route drops a robot turn whose source is not a person. Off behind the capability and one setting. No embeddings, no names | Home, host | YuNet, the chip's angle; proposals P1 to P3; the gate is ours | `people-gate-v0`: `PASS tv_only_replies=0 one_person_replies>=5 align_ms<=100`, plus Home's turn tests | Any reply on `tv-only` |
| HP2 | Calibration on the robot, **owner-attended** (about 20 minutes: the robot and a phone playing speech at three marked spots): the angle offset, the camera width, the stream bitrates, the robot's memory and CPU while streaming. Recorded once as the fixture `calibration`, which later proofs replay | Robot, host | `measure/wake_doa.py`, `xvf_host` | `people-calibrate`: `PASS doa_offset_deg=<n> hfov_deg=<n> bearing_err_deg<=10 video_mbit=<n> robot_rss_mb<=128` | Error over 20 degrees |
| HP3 | Lip activity from mouth landmarks, the screen detector, the face classes, the playback verdict, the new scene kinds | Host, Home | MediaPipe Face Landmarker; MediaPipe Object Detector or D-FINE-N; rules ours | `people-media-v1`: `PASS tv_face_replies=0 tv_face_people=0 two_speakers_attrib>=0.9` | A TV face counted as a person |
| HP4 | The source map, front and back weights, glance, habituation, the probe; on the fake body first | Host | Ours, on `BH/presence/doa.py` | `people-map`: `PASS behind_resolved=1 glances_at_tv<=1 map_sources<=3` | Repeated glances; a spin toward a screen |
| HP5a | Call mode, explicit, first half: Home's switch and the phrases, the gate order of section 3, the join notice and its repeat, the end rules | Home, host | HP3's components; ours | `people-call-explicit`: `PASS call_replies>=3 call_high_media_replies>=3 screen_share_held=1 listener_held=1 movie_replies=0 review_replies=0 anchor_replies=0 recorded_call_replies=0 notice_spoken=1` | A reply to a film, a reviewer, an anchor or a recorded call; a call lost to a shared screen |
| HP5b | Call mode, explicit, second half: binding on a screen, the far-echo guard, call looks, the contested bearing rule | Host, Home | HP3's components; ours | `people-call-binding`: `PASS gallery_attrib>=0.8 self_echo_replies=0 person_beside_tv_replies>=3 tv_replies=0` | A person beside a TV ignored |
| HP6 (phase 2) | The call suggestion: the call score and the one question. It never joins. Where the profile serves a picture model, one frame is read for the call layout | Home, host | YAMNet ringtone class; Stack `vision` (Qwen3-VL); ours | `people-call-suggest`: `PASS asks_on_video_call<=1 asks_on_movie=0 recorded_call_replies=0 joins=0` | Any reply or join without a yes from the room |
| HP7 | The media score with the sound tagger, the many-voices cue and the judge model's transcript vote; fitted weights | Home, host | YAMNet; Stack `judge` | `people-media-v2`: `PASS false_replies_per_hour<=1 missed_live<=0.05` | Either number over |
| HP8 | The addressee check, and the evidence cap in Home and the host | Home (risky surface, full gate), host | Ours; proposal P6 | `people-addressed`: `PASS phone_call_replies=0 wake_word_replies=1 observed_level=tentative ceiling_open=0` | Any `confirmed` from an observed or remote match |
| HP9 | Record shapes in commons `spec`; Home's tables and encryption | Commons, Home | Proposal P4; `lib/secrets.ts` | The spec tests and Home's tests: `plaintext_on_disk=0` | Any plain embedding on disk |
| HP10 | Session voice tracks in Home from the Stack's speaker embedding, incremental clustering, binding counters, traces in RAM | Home | Stack `stt` (TitaNet-small); clustering ours, after diart | `people-who-speaks`: `PASS three_people_attrib>=0.9 voice_tracks=3 saved=0` | Two voices merged |
| HP11 | Tiers, the aging job, caps and eviction | Home | Ours | `people-aging`: `PASS day1_unnamed_gone=1 day3_kept=1 cap_200_held=1` | The `visits` fixture departs from the aging table |
| HP12a | Names, facts, the correction rule, the guest person | Home | Home's memory judge | `people-facts`: `PASS name_after_correction=marlow old_name_superseded=1` | A name on the wrong identity |
| HP12b | The spoken commands, the disclosure rules, the notices, the forget ledger and the backup exclusion | Home | Ours | `people-disclose`: `PASS facts_to_lookalike=0 facts_with_others_present=0 forget_left=0 ledger_replayed=1` | A fact spoken at a one-signal match or in company |
| HP13a | Update gates, anchors, the drift gate, rollback by encounter | Home | Ours | `people-poison`: `PASS impostor_added=0 drift_frozen=1 rollback_ok=1` | Any impostor exemplar accepted in 20 tries |
| HP13b | Merge, split and the cannot-link pairs | Home | Ours | `people-merge`: `PASS wrong_merges=0 lookalike_split=1 adult_merge=1` | Two people merged |
| HP14 | The People page, pause mode, the admin switch, the notification to adults | Home | Home's kit primitives | `people-page`: `PASS list=1 merge=1 split=1 forget_all=1`, plus a judged screenshot on the dev workbench | A control that leaves data behind |
| HP15 | Remote people in memory: presence, channel tags, cross-channel thresholds | Home | HP9 to HP13b | `people-remote`: `PASS remote_level=tentative saved_before_notice=0 gallery_people=2` | Anything saved before the notice |
| HP16a (phase 2) | The bake-off, first day: window labels, the scoring harness, arm A | Home | HP1 and HP3 | `people-bakeoff-a`: a results table for the pipeline | No measured numbers |
| HP16b (phase 2) | The bake-off, second day: the omni arm and the hybrid arm | Home | Qwen3-VL; one omni model through llama.cpp | `people-bakeoff-b`: the full table and the decision by the rule of section 12 | No measured numbers |
| HP17a (phase 2) | Light-ASD offline against the landmark method on the fixtures | Host | Light-ASD or LR-ASD weights | `people-asd-bench`: `asd_f1` and `landmark_f1` per fixture | No gain over landmarks: stop here |
| HP17b, HP17c (phase 2) | A streaming wrapper for Light-ASD, then its latency tuning; only if HP17a shows a gain | Host | Ours | `people-asd`: `PASS asd_f1>=<landmark_f1> p95_ms<=320` | Slower than budget on the hub |

**HP1 build status (2026-12-11).** Built and proven on fixtures, off by default. Home: `lib/peopleGate.ts` (every threshold: 20 degrees, 100 ms, 32 pixels, 1.5 s), the per-robot switch `device.people_gate`, the drop in the turn stream route (an `error` line with code `source_not_person`, which the host reads as a cancel and speaks nothing), tests `peopleGate.test.ts` and `peopleGateReplay.test.ts`. Host: `host/maipai_body/people/` (`source_evidence.py`, `turn_session.py`, `replay.py`), fixtures in `host/tests/fixtures/people/`, proof `bash scripts/verify.sh people-gate`. The `source_evidence` v1 shape (`v`, `t_ns`, `speech`, `voice_bearing_deg`, `align_ms`, `faces[bearing_deg, width_px, age_ms]`) is the draft for proposal P3; it rides the turn through a host-side session wrapper because commons `TurnClient` is not edited here. Not done: the capability name `people_memory` in commons `KNOWN` (P1; the host holds `people_memory_provided("home")` until then), wiring the replay into the live run loop, and the real-robot pass.

After each replay proof passes, the same scene is run once on the real robot against a dev hub before the slice is called working. A live-hub ship needs the owner's word, as always.

## 10. Research notes

**read** means the page was fetched during this research pass, by a helper agent whose page reader summarizes, so a number may be paraphrased. **snippet** means the fact was seen only in a search result. "Unknown" means no source was found. Dated 2026-12-11. Model and library facts are in sections 11 and 12.

| Topic | Finding | Mark | Reuse or avoid |
|---|---|---|---|
| Who is speaking | A streaming variant of Light-ASD loses about 1 mAP at 120 to 320 ms of future context and runs at about 32 ms a frame on a Xeon: [Apple's streaming active speaker detection paper](https://arxiv.org/html/2409.09018v1) | read | Our latency budget |
| | A meeting device that gives each head's position to the audio model reaches 6.0 percent equal error with audio and video, against 42 percent with audio alone: [Microsoft's spatial query paper](https://ar5iv.labs.arxiv.org/html/2309.08295) | read | The main lesson: direction alone is not enough; fuse it with a seen head |
| | A model trained on AVA transfers poorly to other video, per TalkNet's author. No accuracy is published for mouth-landmark change against voice activity | read; unknown | Tune and measure on our own fixtures (HP3, HP17a) |
| Direction | The XVF3800 exposes four beam angles, four per-beam speech energies and a processed angle that is not a number when there is no speech; no accuracy in degrees is published: [XMOS host application guide](https://www.xmos.com/documentation/XM-014888-PC/html/modules/fwk_xvf/doc/user_guide/03_using_the_host_application.html) | read | Use the per-beam energies later to separate two talkers |
| | The SDK call returns an angle and a speech flag: [Reachy Mini media API](https://huggingface.co/docs/reachy_mini/main/API/media) | read | In use |
| | Turning the head toward a source cuts front and back errors: [May, Ma and Brown, 2015](https://eprints.whiterose.ac.uk/id/eprint/90481/1/May_Ma_Brown_ICASSP_2015.pdf). No source gives the degrees needed, or the angle error in a living room | snippet; unknown | Supports the probe; measure in HP2 |
| Conference cameras | Cisco's tracker shows local voice, noise and far-end voice as separate meters and does not track far-end speech: [Cisco SpeakerTrack diagnostics](https://www.cisco.com/c/en/us/support/docs/collaboration-endpoints/telepresence-speakertrack-60/118733-config-speaker-00.html) | read | A conference device plays the far end itself, so it holds the reference signal. Our robot does not play the call, so it must infer. That is the gap the call score fills |
| | Owl Labs states speaker transitions in 3 seconds or less; Logitech, Poly, Zoom and Jabra publish no timing: [Owl Intelligence System overview](https://resources.owllabs.com/blog/owl-intelligence-system) | read, timing from a snippet | Hold times are ours to measure |
| Calls | Zoom uses Opus and SILK; FaceTime uses AAC-ELD; wide band is 50 to 7,000 Hz and full band reaches about 22 kHz: [Zoom codec notes](https://library.zoom.com/admin-corner/network-management/quality-of-service-and-network-best-practices-explainer/how-zoom-audio-and-video-codecs-affect-bandwidth-usage), [Fraunhofer on AAC-ELD](https://iis.fraunhofer.de/en/ff/amm/communication/aaceld.html), [Webex audio fundamentals](https://blog.webex.com/engineering/real-time-media-the-fundamentals-of-audio/) | snippet | Narrow band is not a call cue |
| | Echo cancellers need the far-end signal as a reference and a double-talk detector: [joint echo cancellation and beamforming paper](https://arxiv.org/pdf/2111.04904) | snippet | The chip cancels only what the robot plays; the far-echo guard is ours |
| | Home Assistant's Android phone-state sensor is opt-in and users report missed states; no iPhone ring detection: [Home Assistant companion sensors](https://companion.home-assistant.io/docs/core/sensors) | snippet | A weak local hint at best |
| | Telepresence robots carry the call themselves: the Double 3 has six microphones, an amplified speaker and two 13 megapixel cameras: [IEEE Spectrum on Double 3](https://spectrum.ieee.org/new-double-3-robot-makes-telepresence-easier-than-ever). Nothing was found on Ohmni or Temi | snippet; unknown | No product was found where a robot joins a call that runs on another device. No design to copy |
| Face galleries | Frigate names a face at 0.9, calls it unknown at 0.8 or less, requires agreement over many frames, and has no grouping of unknowns: [Frigate face recognition documentation](https://docs.frigate.video/configuration/face_recognition/) | read | Reuse two thresholds and multi-frame agreement |
| | Double Take keeps unknown images 8 hours and matches 7 days: [Double Take repository](https://github.com/jakowenko/double-take) | read | Our 8 hour trace |
| | Ring deletes an unnamed face not seen for 30 days, caps the library at 50, deletes it all after 180 days idle, and is off in Illinois, Texas, Portland and Quebec: [Ring Familiar Faces help page](https://www.ring.com/support/articles/z3yhg/familiar-faces). It scans everyone who approaches: [EFF on Ring's face recognition](https://www.eff.org/deeplinks/2025/11/legal-case-against-rings-face-recognition-feature) | read | Reuse the decay; avoid silent capture |
| | Nest lets a person merge duplicate profiles and is unavailable in Illinois; Apple analyzes faces on the home hub and lists unidentified people as recent: [the home speaker platform familiar face help](https://support.google.com/googlenest/answer/9281945), [Apple HomeKit face recognition guide](https://support.apple.com/guide/iphone/use-face-recognition-iph04af43727/ios) | read | Reuse merge, move and the recent list |
| Learning without enrollment | diart clusters speakers online with three thresholds (embed, update, new speaker); simultaneous speakers never merge: [diart repository](https://github.com/juanmc2005/diart) | read | Reuse the three gates and cannot-link |
| | A self-updating template with one threshold to match and to update can be poisoned in under 10 injections; a stricter update threshold and a drift check defend it: [Biometric Backdoors paper](https://ar5iv.arxiv.org/html/1905.09162) | read | The update gates in section 5 |
| | One sense can supervise updates of the other: [Roli, Didaci and Marcialis, 2007](https://link.springer.com/chapter/10.1007/978-3-642-02326-2_16). Speaker accuracy falls sharply under 3 s of speech | snippet | The two-signals gate; the 3 s gate |
| Live or playback | ArrayID separates a mouth from a loudspeaker with 99.84 percent accuracy and needs a circular array and enrollment audio: [ArrayID paper](https://arxiv.org/html/2510.24393) | read | Not usable: Reachy's array is a line |
| | The newest ASVspoof round dropped the replay task: [ASVspoof 5 overview](https://arxiv.org/html/2408.08739v1). Smart speakers stop wake words in ads with fingerprints of known media: the voice assistant fingerprinting guidelines | snippet | No benchmark covers a TV in a room; fingerprints need a media database |
| | Apple judges whether speech is meant for the device from the transcript and audio together: [Apple device-directed speech research](https://machinelearning.apple.com/research/device-directed-speech) | snippet | Supports the transcript vote and the addressee check |
| Memory | Generative Agents decays recency by 0.995 an hour; MemoryBank's strength grows by one at each recall; FSRS defines stability as the time for recall to fall to 90 percent: [Generative Agents paper](https://ar5iv.labs.arxiv.org/html/2304.03442), [MemoryBank paper](https://ar5iv.labs.arxiv.org/html/2305.10250), [FSRS algorithm notes](https://github.com/open-spaced-repetition/awesome-fsrs/wiki/The-Algorithm) | read | Home's formula for facts; our aging table |
| | Astro's Visual ID is opt-in, on the device and deleted after 18 months unseen; Nest Hub Max leaves enrollment images after a face model is removed: [Amazon Visual ID help](https://digprjsurvey.amazon.com/csad/help/node/G2HDFAZG923JG4W7), [Google Face Match help](https://support.google.com/googlehome/answer/9320885) | read | Our ceiling; delete exemplars and thumbnails together |
| | Vector, Jibo and aibo all use explicit enrollment; published caps conflict | snippet | No shipped robot was found that learns people with no enrollment |
| Law | The Seventh Circuit held that BIPA needs control over the data and does not reach face templates that stay on a user's device: [Mayer Brown on G.T. v. Samsung](https://www.mayerbrown.com/en/insights/publications/2026/08/seventh-circuit-holds-that-bipa-does-not-reach-biometric-data-that-remains-on-a-users-device) | read (by this session) | Supports local-only storage. Federal courts in that circuit only |
| | An Illinois appeals court held Apple did not possess Face ID data kept on the device: [report on Barnett v. Apple](https://www.biometricupdate.com/202301/apple-wins-us-biometric-privacy-case-on-appeal). GDPR text: [Article 9](https://gdpr-info.eu/art-9-gdpr/) and [Article 2](https://gdpr-info.eu/art-2-gdpr/) | read | Section 8 |
| | The 2025 COPPA rule adds biometric identifiers: [COPPA rule in the Federal Register](https://www.federalregister.gov/documents/2025/04/22/2025-05904/childrens-online-privacy-protection-rule) | snippet | Section 8 |

## 11. Prebuilt components

Most of this design can be assembled. The table lists drop-in models, libraries and whole products. "Unknown" means the page did not say; "from memory" means it was not confirmed in this pass. Marks are as in section 10.

| Component | Gives | Runtime and format | Size | Published speed | License | Maturity | Works as shipped | Verdict |
|---|---|---|---|---|---|---|---|---|
| [OpenCV Zoo YuNet](https://huggingface.co/opencv/face_detection_yunet) (read) | Face boxes and five landmarks | ONNX; OpenCV `FaceDetectorYN` or ONNX Runtime | 244 KB (row VI03) | 1.45 ms at 160x120 on an Intel CPU (snippet) | MIT | Model dated 2023; repository active | Yes | **Use now.** Pollen's stock daemon on the robot runs it for head tracking (row VI03), and our host has its own five-landmark wrapper (`host/maipai_body/vision/detect.py`). For this feature it runs in the host on the hub, not on the robot |
| [OpenCV Zoo SFace](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface) (read) | A 128-value face embedding | ONNX; OpenCV `FaceRecognizerSF` | Unknown (about 37 MB from memory) | 8.65 ms a face on an Intel CPU (snippet) | Apache-2.0; training data unknown | 2021; the oldest of the current models | Yes | **Use now.** Already chosen; compare with AuraFace later |
| [MediaPipe Face Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker) (read) | 478 landmarks and 52 blendshapes, `jawOpen` among them | `.task` bundle; Python, Android, iOS, web | Unknown | Unknown | Framework Apache-2.0 (from memory); model card not on the page | Maintained by Google | Yes. ROS4HRI notes the face mesh works at close range only | **Use now** for lip activity (HP3) |
| [MediaPipe Object Detector](https://developers.google.com/edge/mediapipe/solutions/vision/object_detector) (read) | The 80 COCO classes; `tv`, `laptop` and `cell phone` are among them (from memory) | TFLite; EfficientDet-Lite0 or Lite2 | Unknown | Lite0 int8: 29 ms on a Pixel 6 CPU | Not on the page | Maintained | Yes | **Use now** for screens (HP3), or D-FINE-N |
| [D-FINE](https://github.com/Peterande/D-FINE), [NanoDet](https://github.com/RangiLyu/nanodet), [RF-DETR](https://github.com/roboflow/rf-detr) (read) | COCO boxes, closed set | PyTorch, ONNX | D-FINE-N 4 M parameters; NanoDet-Plus-m 2.3 MB; RF-DETR-N 30.5 M | D-FINE-N 2.1 ms and RF-DETR-N 2.3 ms on a T4; NanoDet 5.25 ms on an i7 | Apache-2.0 | 2024 to 2025 | Yes | **Use now** as the screen detector if MediaPipe's proves weak |
| [MediaPipe Face Detector, Pose, Gesture](https://developers.google.com/edge/mediapipe/solutions/vision/face_detector) (read; pose and gesture not fetched) | Short-range face boxes; body pose; hand gestures | `.task` | Unknown | Face: 2.94 ms on a Pixel 6 CPU | Not on the page | Maintained | Yes | **Avoid** the detector (YuNet reaches farther). Pose and gestures: later, not in this design |
| [MediaPipe Audio Classifier with YAMNet](https://huggingface.co/litert-community/MediaPipe-AudioClassifier-YAMNet) (read) | 521 AudioSet classes: Music, Television, Radio, Telephone, Ringtone, Speech synthesizer | TFLite | 4.13 MB | 12.3 ms a window on a Pixel 6 CPU | Apache-2.0 | Maintained | Yes. Television and Radio are weak tags | **Use now** for the music and ringtone votes (HP7, HP6) |
| TensorFlow Hub and the TFLite Task Library (snippet) | Older wrappers for the same models | TFLite | Not applicable | Not applicable | Apache-2.0 (from memory) | Google steers new work to MediaPipe Tasks | Yes | **Avoid.** Superseded |
| [InsightFace `buffalo` packs](https://github.com/deepinsight/insightface/tree/master/model_zoo) (read) | SCRFD detection, ArcFace embedding, landmarks | ONNX Runtime | 326 MB and 159 MB | Unknown | Code MIT; **models non-commercial research only** | Active | Yes | **Avoid.** License |
| [AuraFace-v1](https://huggingface.co/fal/AuraFace-v1) (read) | An ArcFace-class embedding | ONNX | Unknown | Unknown; 99.65 percent on LFW | Apache-2.0; trained on an unnamed commercial set | 2024 | Yes | **Later.** The only permissive ArcFace-class weights found; bench against SFace |
| [dlib with `face_recognition`](https://github.com/ageitgey/face_recognition) (read) | Detection, 68 landmarks, a 128-value embedding | Python over C++ | About 100 MB (from memory) | Runs on a CPU | MIT wrapper; model files public domain | Stale: no releases listed | Yes | **Avoid.** Stale; a fallback only |
| [DeepFace](https://github.com/serengil/deepface) (read) | A wrapper over ten recognizers and nine detectors, plus a liveness check (MiniFASNet) | Python, TensorFlow | Per model | Runs on a CPU | MIT wrapper; wrapped weights keep their own licenses | Active | Yes | **Avoid** as a dependency (heavy, mixed licenses). Handy on a bench |
| [CompreFace](https://github.com/exadel-inc/CompreFace) (read) | A face recognition service with a REST API | Docker; x86 with AVX | Unknown | CPU and GPU builds | Apache-2.0; uses FaceNet and InsightFace models | Active | Yes | **Avoid.** A second service and non-commercial weights |
| [Frigate](https://docs.frigate.video/configuration/face_recognition/) and [Double Take](https://github.com/jakowenko/double-take) (read; snippet) | A camera recorder with face recognition; glue to Home Assistant | Docker | Not applicable | Not applicable | MIT (from memory); unknown | Frigate active; Double Take last pushed 2023 | Yes, as a recorder | **Avoid** as a component: no memory across visits, not a library. Copy the thresholds. Other Home Assistant face integrations, Viseron and Scrypted were not researched |
| [Silent-Face-Anti-Spoofing](https://github.com/minivision-ai/Silent-Face-Anti-Spoofing) (read) | A score for a printed or on-screen face from one RGB crop | PyTorch; 80x80 input | 0.43 M parameters | About 20 ms on a phone | Apache-2.0; weights license unknown | Stale (2020); its notes warn results depend on the camera | Yes | **Later.** One more vote for "face on a screen"; it cannot replace the screen box |
| [roboflow/trackers](https://github.com/roboflow/trackers) (ByteTrack, OC-SORT, BoT-SORT) and [norfair](https://github.com/tryolabs/norfair) (read) | Box tracking across frames | Python | None | Not applicable | Apache-2.0; BSD-3-Clause | Active | Yes, no training | **Later**, only if the continuity rule in `BH/vision/watch.py` fails with three or more faces. DeepSORT needs an appearance model and was not checked |
| [torchreid with OSNet](https://github.com/KaiyangZhou/deep-person-reid) (read) | Body re-identification embeddings | PyTorch; ONNX export | Unknown | Unknown | MIT (from memory); weights from research datasets | Stale: last release 2021 | Yes | **Avoid.** Body identity is a third biometric this design does not need |
| [Light-ASD](https://github.com/Junhua-Liao/Light-ASD) and [LR-ASD](https://github.com/Junhua-Liao/LR-ASD) (read) | A speaking score per face track | PyTorch only | 1.0 M and 0.84 M parameters | 4.5 ms a frame on an RTX 3090 | MIT; weights license not stated | Research code; LR-ASD is from 2025 | Pretrained on films. Needs a streaming rewrite | **Later** (HP17a, phase 2) |
| [TalkNet-ASD](https://github.com/TaoRuijie/TalkNet-ASD) and [SyncNet](https://github.com/joonson/syncnet_python) (read) | The same; a lip-sync offset and confidence | PyTorch | 15.7 M parameters; unknown | Offline | MIT | Research code | Pretrained; SyncNet has no documented threshold | **Bench only.** SyncNet may measure the lip offset on calls. Packaged who-spoke demos were not researched |
| [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) (read) | Speaker embedding and identification, diarization, voice activity, audio tagging, in one runtime | ONNX Runtime; C++, Python and ten more languages; x64 and arm64 | CAM++ 29.6 MB; TitaNet-small 40.3 MB; ERes2NetV2 71.4 MB; Silero 2.3 MB; CED-tiny tagger 28.5 MB | Unknown | Apache-2.0 code; each model keeps its upstream license | Very active: v2.0.4 on 2026-12-09 | Yes | **Use now.** The Stack's `stt` worker already runs it for speaker embedding, voice activity and diarization |
| [3D-Speaker CAM++](https://github.com/modelscope/3D-Speaker) (read) | A speaker embedding, 0.65 percent equal error on VoxCeleb1-O | PyTorch, ONNX | 7.2 M parameters | Unknown | Apache-2.0; training set license unknown | Active | Yes | **Not for Home.** bot-host keeps it for robots with no hub; Home uses TitaNet-small |
| [SpeechBrain ECAPA](https://huggingface.co/speechbrain/spkrec-ecapa-voxceleb), [WeSpeaker](https://github.com/wenet-e2e/wespeaker), [Resemblyzer](https://github.com/resemble-ai/Resemblyzer) (read) | Speaker embeddings | PyTorch; WeSpeaker has ONNX exports | 26 to 114 MB | Unknown | Apache-2.0; WeSpeaker models follow their dataset's license | SpeechBrain and WeSpeaker active; Resemblyzer stale (2023) | Yes | **Avoid** a second runtime. WeSpeaker models arrive through sherpa-onnx |
| [NVIDIA TitaNet](https://huggingface.co/nvidia/speakerverification_en_titanet_large) (read) | A speaker embedding, 0.66 percent equal error | NeMo; ONNX through sherpa-onnx | 101 MB (large), 40 MB (small) | Unknown | CC-BY-4.0; trained partly on licensed corpora | Active | Yes | **Use now** (the small model). The Stack serves it at `POST /v1/audio/speaker-embedding` and Home's allow-list names it |
| [pyannote.audio](https://github.com/pyannote/pyannote-audio) and [diart](https://github.com/juanmc2005/diart) (read) | Offline diarization; online diarization | PyTorch | Segmentation 7 MB | diart: 11 to 26 ms a step on a CPU | MIT code; **weights gated** behind a login | pyannote 4.2.0 on 2026-12-03; diart stale since 2025-02 | Yes, after a login | **Avoid** adding it. The Stack already ships segmentation 3.0 through sherpa-onnx for offline diarization. Copy diart's algorithm for live tracks |
| The chip's own angle: the SDK call and [XMOS `xvf_host`](https://www.xmos.com/documentation/XM-014888-PC/html/modules/fwk_xvf/doc/user_guide/03_using_the_host_application.html) (read) | Four beam angles and per-beam speech energy | A prebuilt binary; USB | None | Not applicable | Unknown | Maintained | Yes | **Use now.** The chip already localizes |
| [ODAS](https://github.com/introlab/odas) (read) | Localization, tracking and separation for arrays | C | None | 7 percent of a Raspberry Pi 3 core for four tracked sources | MIT | Maintained | Needs the microphone geometry and four raw channels | **Later**, if the chip's angle is too coarse |
| [pyroomacoustics](https://pyroomacoustics.readthedocs.io/en/pypi-release/pyroomacoustics.doa.html) (read) | SRP-PHAT, MUSIC, NormMUSIC, CSSM, WAVES, TOPS, FRIDA | Python | None | Runs on a CPU | MIT (from memory) | v0.10.1 in 2026-05 | Needs microphone positions | **Later**, for offline study of fixtures |
| [HARK](https://hark.jp/) and the ReSpeaker libraries (read) | Robot audition; tuning for the older XVF3000 board | Linux, Windows; Python | None | Unknown | HARK's license is not stated; Apache-2.0 | HARK 3.3 from 2021; the ReSpeaker tools target another chip | No | **Avoid** |
| [AASIST](https://github.com/clovaai/aasist) and other ASVspoof baselines (read) | A score for synthetic or converted speech | PyTorch | 85 K parameters (AASIST-L); 1.2 GB with a wav2vec2 front end | Unknown | MIT | Stale (2022) | Pretrained | **Avoid.** AASIST, RawNet2 and their kin detect synthetic voices, not a loudspeaker, and AASIST-L is reported at 44 percent error on recordings from the wild (snippet) |
| Replay and loudspeaker detectors (snippet) | Research weights for the 2019 replay task; array-liveness papers with no code | PyTorch | Unknown | Unknown | Unknown | 2019 research | No | **No prebuilt answer.** They over-fit simulated rooms |
| The screen route: a detector box for `tv`, `laptop` or `cell phone`, plus our cues ([recapture detection research](https://arxiv.org/pdf/2206.06103), snippet) | Where a display is. Moire is a studied cue for a re-filmed screen; no brightness or refresh-flicker method was found | Any detector above | See the detector rows | See the detector rows | See the detector rows | The cue research is from 2022 and has no released model | The box works as shipped; the cues need our own data | **Use now** (HP3). This is the practical substitute for a loudspeaker detector |
| [PANNs](https://github.com/qiuqiangkong/panns_inference), [EfficientAT](https://github.com/fschmid56/EfficientAT), BEATs, [CLAP](https://github.com/LAION-AI/CLAP) (read) | Stronger sound tagging; tagging by text prompt | PyTorch | 0.98 M parameters (EfficientAT `mn04`) to about 320 MB (CNN14, from memory) | Unknown | MIT; BEATs unknown; CLAP code CC0 | Research code | Yes | **Later**, only if YAMNet is too weak |
| [Silero VAD](https://github.com/snakers4/silero-vad) (read) | Speech probability per chunk | ONNX or TorchScript | 2.2 MB | Under 1 ms a chunk on one CPU thread | MIT | v6.3 on 2026-11-23 | Yes | **Use now.** Avoid `py-webrtcvad` (stale since 2021) and TEN VAD (extra license conditions) |
| [ROS4HRI](https://github.com/ros4hri/hri_face_detect) (read; person manager from a snippet) | One persistent person id fused from faces, bodies and voices; its face detector is YuNet | ROS 2 | Not applicable | Not applicable | Apache-2.0 for the face detector; the rest unchecked | Active | Needs the ROS 2 stack | **Avoid the stack; copy the model.** Its split into face, voice and person ids matches section 2 |
| Home Assistant Assist, Rhasspy, OpenVoiceOS (read) | Voice pipelines; none has speaker identity | Wyoming protocol; Python | Not applicable | Not applicable | Apache-2.0, MIT | Home Assistant active; Rhasspy 3 archived in 2025 | Yes | **Not a fit** |
| Auto-framing camera firmware, Luxonis OAK examples, Furhat, Misty, NAOqi | Not researched; the social robot stacks are closed (from memory) | Unknown | Unknown | Unknown | Unknown | Unknown | Unknown | **Unknown** |

### The shortest path

The first slice needs two prebuilt parts and both are already installed: YuNet for face boxes and the chip's angle through the SDK. Slice HP3 adds two MediaPipe tasks. Slice HP10 adds nothing: the Stack already serves the speaker embedding and voice activity.

These parts have no prebuilt answer, so they are what we build:

- The gate that joins direction, a face and lips into one verdict, and the screen modes with the call score.
- The source map with front and back weights and its looks.
- A detector for "this voice comes from a loudspeaker". None exists that works in a room; our substitute is the screen box plus the media score.
- The addressee check. No open model or data set was found.
- Memory without enrollment: tiers, aging, safe updates, merge and split, the spoken commands.
- A streaming wrapper around Light-ASD, if HP17a shows the landmarks are not enough.

## 12. Modern approaches and which models to run

### Current practice, problem by problem

| Problem | Practice from 2024 to 2026 | Worth running | Not worth it, or unproven |
|---|---|---|---|
| Who spoke when, and what | End-to-end neural diarization. [Streaming Sortformer v2](https://huggingface.co/nvidia/diar_streaming_sortformer_4spk-v2) (read): 117 M parameters, CC-BY-4.0, about 1 s latency, at most four speakers, measured on NVIDIA cards only. [pyannote community-1](https://huggingface.co/pyannote/speaker-diarization-community-1) (read): offline, CC-BY-4.0, gated. Speaker-attributed recognition: [multitalker Parakeet](https://huggingface.co/nvidia/multitalker-parakeet-streaming-0.6b-v1) (read), one model instance per speaker; target-speaker Whisper (DiCoW, snippet) needs an outside diarizer | The Stack's speaker embedding with our incremental clustering, because a robot needs identities that outlive one session and no diarizer gives that. The Stack's offline diarization can re-check a finished conversation | [DiariZen](https://github.com/BUTSpeechFIT/DiariZen) has the best open scores and non-commercial weights. [WhisperX](https://github.com/m-bain/whisperX) is offline. pyannote's best model is a cloud service |
| Lips and sound together | Small supervised models (Light-ASD, LR-ASD, TalkNet). Large audio-visual speech models read lips to transcribe: [Auto-AVSR](https://github.com/mpc001/auto_avsr), [Whisper-Flamingo](https://github.com/roudimit/whisper-flamingo) (read) | Mouth landmarks first, then a streaming Light-ASD | [AV-HuBERT](https://github.com/facebookresearch/av_hubert) and what builds on it is non-commercial and archived. Lip reading alone has about 26 percent word error. Omni models cannot yet say who is speaking (below) |
| Voice embeddings | [ReDimNet2](https://github.com/PalabraAI/redimnet2/wiki) (read) leads at small sizes: 1.1 M parameters for 1.04 percent equal error, 3.6 M for 0.57. ERes2NetV2: 17.8 M, 0.61. CAM++: 7.2 M, 0.65. TitaNet-Large: 23 M, 0.66 | TitaNet-small now, since the Stack serves it. ReDimNet2 B2 once its weight license and an ONNX export are confirmed | [ECAPA2](https://huggingface.co/Jenthe/ECAPA2) is non-commercial. WavLM-based embeddings were not researched |
| Face embeddings | ArcFace-class models trained on web-scale sets lead; nearly all have non-commercial weights (InsightFace, AdaFace, EdgeFace as read) | SFace now. AuraFace on a bench | Models trained only on synthetic faces trail and their data sets bar this use. MagFace was not researched |
| Is that a screen, a phone, a person, a pet | Real-time closed-set detectors: RT-DETR, RF-DETR, D-FINE. Open-vocabulary: [YOLOE](https://github.com/THU-MIG/yoloe) (AGPL-3.0), [YOLO-World](https://github.com/AILab-CVC/YOLO-World) (GPL-3.0), [OWLv2](https://huggingface.co/google/owlv2-base-patch16-ensemble), [Florence-2](https://huggingface.co/microsoft/Florence-2-large) (MIT, 0.23 B and 0.77 B). Tracking by prompt: [SAM 2.1](https://github.com/facebookresearch/sam2) (Apache-2.0, 39 M to 224 M) (all read) | A COCO detector: tv, laptop, cell phone, person, cat and dog are all COCO classes | Open vocabulary is not needed for six known classes. SAM tracks a prompt and is not an identity model. Grounding DINO 1.5 looked hosted-only |
| Loudspeaker or replay detection | Detectors on self-supervised front ends (wav2vec2 with AASIST) aim at synthetic voices: about 8 to 11 percent error on newer sets (snippet). Products do not detect at all: they hold the playback reference or fingerprint known media | Nothing. Use the screen box, the media score and call mode | Any "loudspeaker detector". Error rates near 1 percent on wild recordings are not credible for deployment |

### One model that sees and hears

| Model | Size and memory | Inputs | License | What the evidence says |
|---|---|---|---|---|
| [Qwen2.5-Omni 7B and 3B](https://huggingface.co/Qwen/Qwen2.5-Omni-7B) (read) | 31 GB at full precision for 15 s of video (7B); 18 GB (3B); quantized builds run in llama.cpp with experimental audio (snippet) | Audio, video, images; chunked streaming | Apache-2.0 | MMAU 65.6. A strong "yes" bias, and vision dominates when sound and picture disagree |
| [Qwen3-Omni 30B-A3B](https://huggingface.co/Qwen/Qwen3-Omni-30B-A3B-Instruct) (read) | 79 GB at full precision for 15 s of video; a local runtime is unconfirmed | Audio, video, images | Apache-2.0 | MMAU 77.5. Too large for most homes today |
| [MiniCPM-o 2.6](https://huggingface.co/openbmb/MiniCPM-o-2_6) (read) | 8 B; about 7 GB at 4 bits | A continuous audio and video stream | Apache-2.0 | Built for streaming; no speaker results found |
| [Phi-4-multimodal](https://huggingface.co/microsoft/Phi-4-multimodal-instruct) (read), [Gemma 3n E4B](https://huggingface.co/google/gemma-3n-E4B-it) (read) | 5.6 B; about 4 B footprint | Speech, images | MIT; Gemma terms, gated | Good transcription. Sound-scene questions unmeasured |
| [Voxtral Mini](https://huggingface.co/mistralai/Voxtral-Mini-3B-2507), [Kimi-Audio](https://github.com/MoonshotAI/Kimi-Audio), [Qwen2-Audio](https://huggingface.co/Qwen/Qwen2-Audio-7B-Instruct) (read) | 3 B to 8 B; about 9.5 GB for Voxtral | Audio only | Apache-2.0 | Speech understanding. Speaker counting is unproven. SALMONN and Audio Flamingo 2 were not researched |
| [Audio Flamingo 3](https://huggingface.co/nvidia/audio-flamingo-3), [VideoLLaMA2](https://github.com/DAMO-NLP-SG/VideoLLaMA2) (read) | 7 B | Audio; audio and video | **Non-commercial** | Cannot ship |
| Picture models: [Qwen3-VL](https://github.com/QwenLM/Qwen3-VL) 2 B to 32 B, [SmolVLM2](https://huggingface.co/HuggingFaceTB/SmolVLM2-2.2B-Instruct) 2.2 B, [Moondream 2](https://huggingface.co/vikhyatk/moondream2) (read) | 2 B to 8 B; SmolVLM2 needs 5.2 GB for video | Images, video; no audio | Apache-2.0 | Good at "what is on that screen". They hear nothing |

What is proven and what is not: three benchmarks test omni models on exactly our problem. [AV-SpeakerBench](https://arxiv.org/abs/2512.02231) (read) finds the best open model far behind the best hosted one on who-said-what, and blames weak fusion of sound and picture. [HumanOmni-Speaker](https://arxiv.org/abs/2603.21664) (read) calls current scores an "illusion of competence", because models sample a few frames a second and lips need 25. [AV-ConfuseBench](https://arxiv.org/abs/2511.10059) (read) shows omni models fail to notice a muted source. No source gives tokens per second on a Mac or a consumer card for any of them, and none gives speaker-count accuracy.

What the Stack serves today (`STACK/docs/components.md:29-37`): Qwen3 8B for chat on the three smaller profiles (4.68 GB) and a 35 B Qwen4 on the largest, with Qwen3 4B as the judge. `qwen3-vl-4b` reads pictures on demand, only on the 128 GB profile. Moonshine or Parakeet handles speech in. It serves no omni model, no audio-language model, no speaker embedding and no diarizer.

### Specialists in a pipeline, or one omni model

| Case | Specialist pipeline | One omni model | Pick |
|---|---|---|---|
| TV or YouTube, a real person, or a call | Direction, a screen box, lips and turn timing. Decides in 0.3 s. About 100 MB of models. Each cue can be tested alone. Many parts to tune | One prompt over a few seconds of sound and frames. Seconds per answer, 5 to 30 GB. Weak at sound against picture; cannot use direction; a wrong "yes" makes the robot talk to a TV | Pipeline for the verdict. A language model as one vote on content ("this is a review") |
| Two strangers and a friend: who is speaking | Lips at 15 to 25 frames a second plus direction, then embeddings. Under 0.3 s | Benchmarks show this is where omni models fail, and they keep no gallery of people | Pipeline |
| "No, my name is Marlow" | Speech to text, then the brain's chat model reads the turn; the gate supplies whose turn it was | The same language step, with no better idea of who spoke | Home's chat and judge models, already in memory |
| Describing the scene ("a person on a screen is giving a movie review") | The scene sentence from tracks plus the transcript | A picture model reads one frame of the screen; an audio model names the sound | Hybrid: pipeline facts first, then Qwen3-VL on one frame where the profile serves it |

| Home profile | Run |
|---|---|
| Every profile, 16 GB and up | The pipeline: under 100 MB of small models in the host, plus the `stt` role the hub already runs. The chat or judge model already in memory gives the transcript vote and reads corrections. No added model |
| 128 GB, phase 2 | Add Qwen3-VL 4B on demand for one frame: "what is on that screen" and the call-layout cue. It is served there today (`STACK/docs/components.md:35`) |
| 32 GB and 64 GB, phase 2 | The same picture checks need the `vision` role, which these profiles do not start today. The 8B file is 4.68 GB at 4 bits and the 4B is smaller. A Stack change (owner question 21) |
| 64 GB and 128 GB, after the bake-off | One omni model as a second opinion on the source class: Qwen2.5-Omni 7B or MiniCPM-o 2.6, about 7 GB at 4 bits. Qwen3-Omni 30B needs a confirmed local runtime first |
| Any profile, offline | The Stack's diarization re-checks a finished conversation's voice tracks: real-time factor 0.068 and 2.2 GB peak on a Mac Studio (`STACK/docs/dev.md:1224`). It is not a live gate |
| Not on Home | Streaming Sortformer on a Mac hub (NVIDIA cards only); any non-commercial model |

Every option runs in the home. The pipeline stores embeddings; an omni model would need raw audio and video in its context, which is more to guard.

### The experiment that decides it

Slices HP16a and HP16b, one day each, in phase 2, on fixtures and a Home dev hub with no robot.

1. Cut the fixtures of section 9 into 10 s windows. Label each: source class (person in the room, playback, call), the speaking face (left, middle, right, none), and whether the robot is addressed.
2. Arm A: the pipeline of HP1 and HP3. Arm B: one omni model (Qwen2.5-Omni 7B at 4 bits through llama.cpp, or MiniCPM-o 2.6), given the window's sound and one frame a second, asked the three labels as multiple choice. Arm C: arm A plus the judge model on the transcript and Qwen3-VL on one frame.
3. Score each arm: accuracy per label, false replies per hour of playback, missed live turns, time per decision at the 95th percentile, and peak memory.
4. Decide by rule. An omni model replaces a specialist only if it is within 2 points on every accuracy score, answers in under 1 s, and fits the profile's memory beside the models Home already runs. Otherwise it stays advisory, or out.

## 13. Open questions for the owner

Owner accepted decisions 1 to 3 as proposed in this document, 2026-12-11. They are questions 1, 2 and 8 below, and section 8 says what "as proposed" means for each.

1. **Accepted.** The two classes and the six rule changes (RC1 to RC6).
2. **Accepted, as the flow reads.** A wake word from an unseen unknown voice gets no answer. If you meant the exception, case 18 changes by one line.
3. **Thumbnails.** May the store keep one small face picture per observed person so adults can review the list, or embeddings only?
4. **Decided 2026-12-11.** This is a MaiPai Home feature. Local Mini, Own and Stock get none of it.
5. **The spoken notices.** Are the first-save line and the call join line always on, or may an admin turn them off?
6. **Asking for a name.** May the robot ask a recurring unnamed person once what to call them?
7. **"Never remember me."** Should a person be able to ask for this? It requires keeping one print of that person, used only to delete on sight.
8. **Accepted.** The legal stance in section 8. The counsel review remains to be arranged before any storing release.
9. **One voice model.** Proposed: TitaNet-small through the Stack, which Home already uses. bot-host's CAM++ stays for robots with no hub and is outside this feature.
10. **Fixtures.** One recording session with consenting adults, one of them on a call. Confirm who, and that real faces stay in `data-scratch/`.
11. **Caps and periods.** Are 200 people, 18 months and the aging table the right starting numbers?
12. **Voice-only access.** Separate from this design: an enrolled voice alone reaches `confirmed` at 0.55 today. Should access by voice also require a face in the room?
13. **Joining a call by inference.** Deferred: not in the first release. Only a person in the room starts a call. Revisit with results from the `recorded-call` fixture.
14. **The one question.** May the robot ask "Is that a call I should join?" once per screen per day (proposed: yes)?
15. **Remembering remote people.** Proposed default: the same tiers as anyone, after the join notice. Or only when an adult says so?
16. **Remote speech.** Proposed default: only turns addressed to the robot are kept as turns; nothing else from a call is stored.
17. **Speaking into a call.** Proposed default: the robot speaks to the room only. A direct audio link into call apps is a separate project.
18. **Playback history.** Proposed default: source events last one conversation. Should the robot keep "a film played for 40 minutes" longer?
19. **A call with nobody in the room.** Proposed default: the robot does not join.
20. **An omni model.** Run the bake-off (HP16a, HP16b, phase 2) before any such model is added to the Stack, or skip it and stay with the pipeline?
21. **A picture model on smaller hubs.** May the Stack start Qwen3-VL on demand on the 32 GB and 64 GB profiles for the screen checks?
22. **Guests made by the robot.** May people memory create a guest person when a visitor or caller gives a name (change C4)?
23. **Ask first.** Should there be a mode where the robot asks "May I remember you?" and saves a person only after a yes? Proposed default: off, since you chose no ceremony.
