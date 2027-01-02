---
title: "Full-duplex conversation that feels human"
type: reference
audience: developer
---
# Full-duplex conversation that feels human

Full duplex is a MaiPai Home capability. One qualification suite per endpoint (robot, browser, phone, TV) decides whether it may run, and the result is stored per device. Overlap gets a graded, evolving response, never a fixed volume cut.

> **Not available yet.** A design for MaiPai Local with the MaiPai Home brain. Nothing here is built or tested on a robot. This page replaces the old `duplex-conversation-design.md`.

## Decision and evidence

**Recommended path (decided here, proposed to the owner).** Keep the cascade (voice detection, turn detection, streaming speech to text, the brain, speech output) and add one new part: a **floor controller** that owns who holds the floor and moves each overlap through **continuous controls** (pace, effort, trail point, yield, resume, drop) rather than fixed action grades. Use Silero for voice detection, Smart Turn v3.2 for end of turn, streaming text with word times for the first partial words, and a rule-and-score policy with fixtures. No new model decides who wins an overlap.

**Upgrade path.** Put a full-duplex speech model (a Moshi-family model or MiniCPM-o 4.5) behind the same floor controller as an optional voice engine, once one runs in real time on the Stack's hardware and beats the cascade on [Full-Duplex-Bench v1.5](https://arxiv.org/abs/2507.23159) and on our own replays. The models section gives the numbers behind this choice.

"Full duplex" here means both directions are live all the time. It does not require a duplex speech model. Stock is already full duplex at the audio level: it streams the microphone during playback and cancels when the service hears speech (`interrupt_response = true`), with a local duck to 25% ([stock conversation notes](../../dev/stock-robot/conversation.md)). What it lacks is a policy. Any overlap stops the reply, and the app never tells the service how much was heard. **Stock stays as shipped**, duck included. The duck is not part of this design: a Home brain never applies a fixed volume cut in response to overlap, because people do not talk that way (owner, 2026-12-12).

**Evidence from the robot (measured 2026-12-12).** The XVF3800 processed channel removes the robot's own voice well enough that a person about 1 m away was transcribed correctly while the robot talked at volume 60 and 100. One speaker, one sentence, a quiet room, and one word wrong at volume 60 ([MaiPai Agent design lessons](../../dev/agent/design-lessons.md)). Not measured: a television, a second person, a louder person, double talk with the person at 3 m, and the bursts to -41 dBFS at volume 100. The design does not depend on those; it measures them in Slice 7.

**What was read for this page.** Every fact below carries one label: **measured** (on our robot or bench), **opened** (a page or file was fetched and read on 2026-12-12), **not opened** (linked but never fetched, so its cells stay unknown), or **assumed** (from memory or an earlier page, with no fresh read). **Proposed** marks a target to test. Where a source gave no number, the cell says "not stated"; unresolved cells stay unknown rather than being filled in.
- Opened by me: the Smart Turn repository and model card, the MaAI repository and its two weight cards, and the Full-Duplex-Bench v1 and v1.5 papers.
- Opened by a helper and not re-opened here: the rows whose Opened cell reads Helper. Rows reading **Not opened** or Abstracts only were not opened, and grouped rows without individual links cover models nobody opened.
- Assumed: the human gap between turns (Stivers and others 2009), the gaze literature, and the AudioSet class list.
- **Not read this session:** the Home and Stack repositories, and the commons repository itself. A tool permission rule refused access to those three folders. The Home, Stack and commons facts below come from three places: an installed copy of `maipai_bot_host` 0.17.0 (this repo pins 0.24.0 at `host/pyproject.toml:11`, so file names may have moved), earlier design pages in this repo that cite Home and Stack files, and the Home file names quoted in that installed copy. Slice 2 re-reads the three repos, records the revision of each beside its citation, and fixes this page where a citation is wrong.

**Floor states.** The controller tracks seven states: `gap` (nobody talking), `person`, `robot`, `person_over_robot` (the person started while the robot talks), `robot_over_person` (the robot started while the person talks), `collision` (both started within 200 ms of each other, proposed) and `hold` (the robot waits, silent, for a person who may continue).

## When the person talks over the robot

### The floor pressure tick

A **floor controller** runs on a fixed tick of 50 to 100 ms (proposed: every 80 ms) while the robot plays. Each tick it updates one continuous number, **floor pressure** `P` from 0 to 1, which is a leaky integrator over three signals: how long the person has stayed voiced, the trend of their level against the partner's baseline, and word evidence from the first partial words. `P` rises while the person persists and falls when they back off; nothing about the response is latched into a state name. Every number below is **proposed**; Slice 3 tunes them on fixtures and Slice 7 on recordings.

| Signal | Feeds `P` as | Proposed weight |
|---|---|---|
| Voiced time since onset, capped at 2.0 s | Slow rise, decays toward zero after 400 ms of silence | +0.30 |
| Level trend against the running 20 s median of the partner's speech | Rise when louder than baseline, faster the more the gap grows | +0.25 for 6 dB or more over baseline |
| Word evidence from the first partial words | Step up per new content word, biggest step for an answer to the robot's own question | +0.10 per word, +0.25 for a reply to a question just asked |
| Second attempt within 3 s of the first | Extra rise | +0.10 |
| Pitch rise of 3 semitones or more at onset, measured by an input F0 estimator on the processed channel with a voiced flag and a confidence value | Small extra rise, applied only when the estimator reports voiced frames | +0.05 |
| Within the first two words of the sentence | Little is lost by carrying on | +0.10 |
| In the last 25% of the sentence, or 3 words or 1.0 s left | Finish it instead of yielding | -0.15 |
| Temperament: polite, balanced, assertive | Offset applied to the whole curve | +0.08, 0, -0.08 |
| Seeded jitter | `(hash32(session_seed, turn_id, overlap_index) / 2^32 - 0.5) * 0.06` | between -0.03 and +0.03 |

The integrator leaks so that backing off is visible within a few ticks: each tick with no new voiced frame multiplies `P` by 0.94 (proposed), so a person who stops pushing loses the floor without waiting for a threshold to flip. A cough, laughter or music moves `P` down through its sound class score rather than switching the robot to a different behavior.

### Continuous outputs

The tick writes six controls every cycle, each smoothed over the last 3 ticks so the voice does not step:

| Output | Range | What it drives |
|---|---|---|
| Pace | 0.85x to 1.25x of the brain's rate | Rate per chunk on Kokoro; slower as `P` rises |
| Effort | 0.5 to 1.0 | Loudness envelope the TTS can shape per chunk, plus body lean |
| Trail point | A word boundary index | Where the fade starts once `P` crosses the trail threshold |
| Yield | 0 to 1 | How soon the robot hands the floor over and goes quiet |
| Resume | Delay in ms before restarting after a yield | Gap before "as I was saying" |
| Drop | Boolean | Whether the rest of the sentence is discarded outright |

There is no fixed volume cut anywhere in this path. Level changes come from prosody (pace and effort the way a person's voice does) and from where the robot chooses to stop, never a step change in speaker gain. The first partial words need 0.3 to 0.7 s. Home schedules its first four partials every 0.5 s and describes about 0.6 s arrival as a code comment (`H/backend/src/lib/sttSession.ts:43` to `:46`; partials re-transcribe a growing WAV at `:13`), which is not a measurement and not a word-timed streaming guarantee. So the robot acts on onset evidence first and chooses its action afterward.

Three layers decide what the voice can do live, and they are not the same thing:
- **Engine.** Upstream Kokoro derives timestamps from predicted durations: `join_timestamps` at [pipeline.py:295](https://github.com/hexgrad/kokoro/blob/main/kokoro/pipeline.py), called with `output.pred_dur` on supported token paths. Native live pitch or loudness control is not established upstream, and the supported token paths do not cover every language.
- **Wrapper.** The pinned bot-host adapter synthesizes whole sentence segments at `speed=1.0` (`speech/kokoro_tts.py:113`, speed set at `:118`) and returns only text, samples and sample rate (`:119`). It exposes no live pitch control, no loudness curve and no word marks, and it drops the upstream duration timestamps. Slice 4 chooses and tests an adapter that keeps them.
- **Endpoint DSP.** `speech/pitch.py:1` and `:37` are post-synthesis output transformations: pitch shifting and time stretching. They shape audio on its way out of the speaker. They are not a live TTS capability and not microphone analysis.

Effort shaping therefore falls back to word-boundary timing and fades between chunks until the chosen adapter is proven. A constant +2 dB ramp is not by itself evidence of natural vocal effort, so Slice 4 measures and qualifies whichever controls the chosen engine actually permits, including first-chunk and later-chunk control latency, before this page promises a 400 ms prosody change. Stock keeps its own 25% duck at the app level (assumed from [stock notes](../../dev/stock-robot/conversation.md), not re-read this session); that is shipped behavior, not part of this design.

### Boundaries, pending trails and stop words

Boundaries are real, and boundary choice is separate from pressure. Three horizons exist: a word edge, a clause edge and the end of the sentence. The tick aims at the next boundary of the kind it needs and commits to the first one that arrives after the decision, with no fixed minimum wait that could skip the next genuine word boundary. A ceiling bounds each horizon: 1.2 s for a word edge, 2.0 s for a clause edge, 4.0 s for a sentence end. When the ceiling passes, the trail fades anyway.

**A pending trail is revoked if the person stops before the boundary.** While the robot waits for the next word or clause edge, `P` keeps moving. If the person goes quiet before the boundary arrives, the pending trail is canceled and the robot carries on at the current pace and effort, because there is nothing to trail into. Only audio already played and a completed stop are irreversible; everything before that reverses.

**A stop word cuts at once.** "Stop", "wait", "hang on" and "quiet" flush the speaker queue within one tick of the spotter or first partial firing. An explicit stop is a hard override: it bypasses boundary waits, history adaptation, critical-sentence protection and media classification, so it fires even inside a critical sentence and even when `P` says finish the clause. The alarm handler keeps its own stop path ([spoken commands](spoken-commands-design.md)).

**No early reply and no new model.** The robot does not pre-answer before the person finishes: it keeps playing its own reply and lets `P` shape how it plays. Nothing here needs a trained model beyond what the cascade already ships (Silero for voice activity, Smart Turn for end of turn, the sound tagger, streaming speech to text); the policy is arithmetic over their outputs.

**Promotion.** Voiced overlap from the partner past 1.2 s takes the floor even when the sound class said cough or music. Promotion commits at that mark and ends any pending boundary wait, so the 1.2 s promotion clock and the longer horizon ceilings never disagree: the ceiling bounds a wait, promotion ends it. 1.2 s is proposed and tunable. LiveKit specifies something different and narrower: its `backchannel_boundary=(1.0,1.0)` sets windows around the **agent's** turn edges, suppressing adaptive filtering at the start of the agent's turn and retaining late transcripts at the end (opened by helper, [adaptive interruption docs](https://docs.livekit.io/agents/logic/turns/adaptive-interruption-handling.md)). It is not a maximum overlap duration and not a ban on vocal backchannels near the user's turn edge, so the 1.2 s persistence rule and the vocal cooldown below stand as independent hypotheses of this design.

### Overlap degrees

The person talks over to degrees too, and each degree has its own handling and test clip:
- **A syllable** ("mm", "yeah", a breath): judged by persistence alone, so the integrator leans on voiced time and level trend until words arrive; clip `syllable.wav`.
- **A phrase** (three to eight words, no full sentence): word evidence carries most of the rise, so pace and effort move with each new word; clip `phrase.wav`.
- **A whole sentence** (subject and verb, complete thought): the most persistent push, so the trail point sits at the end of the sentence and yield stays low until it lands. Persistence is not urgency: a sentence overlap raises `P` for longer than a phrase overlap, but the response is still a graded fade at a boundary, never a faster or louder cut; clip `sentence.wav`.

Degree comes from the first partial against the sentence structure and from how long the person stays voiced. Slice 3 fixtures carry one row per degree; Slice 7 records the three clips per language.

**Weight of a sentence.** The brain marks each sentence with a reply tag (`critical`, `steps`, `chat`, `aside`; a new tag kind, so commons first). The pinned parser already handles semantic tags (`speech/reply_stream.py:19` imports `reply_tags`, `:319` parses them, `:336` to `:353` dispatches supported cue kinds), so a new weight kind needs vocabulary, parser and consumer changes, not just the generic bracket stripper, and unknown-tag handling stays safe. With no tag, Home guesses by rule: alarms, timers, warnings and safety words are `critical`; sentences with numbers, times or addresses are `steps`; the rest are `chat`. Sentence weight caps non-lexical overlap at 0.44 for `critical`, so a cough cannot cost a warning its ending, and applies -0.10 for `steps` and +0.10 for `aside`. The cap is a ceiling on `P`, not a mapping to a fixed response: at 0.44 the tick still reads the horizons and the ceilings above, and a lower score does not imply any particular trail point.

### Humanlike variation that can be tested

Variation comes from three deterministic inputs, never from `random`:
- **Temperament** is a per-persona offset (polite, balanced, assertive), set once.
- **Jitter** is the seeded term above on `P`, and the same hash scaled to plus or minus 60 ms on boundary waits. A test fixes the seed and gets the same answer every time; "variation off" sets both to zero.
- **Recent history.** After two hard cuts in a row for the same class, the next overlap of that class gets -0.05 (it has learned this person cuts in); after two overlaps that ran to the end, +0.05. The pattern then does not read as a switch.

Every decision logs its inputs, so a replay reproduces it: `overlap class=question P=0.62 trail=word_boundary seed=17 turn=41 played_ms=2310 words_left=6`.

### Evidence the controller needs

| Evidence | Where it comes from | When it is ready |
|---|---|---|
| Voiced onset, level, level over the partner's baseline | Processed channel of the XVF3800 plus a running 20 s median of the partner's speech level | 0 to 160 ms |
| Direction of the voice | `doa_deg` at 10 Hz (`presence/doa.py` in bot-host) against the partner's bearing | 0 to 200 ms |
| Sound class (cough, laughter, music, speech) | A small audio tagger in the Stack | 200 to 500 ms |
| First partial words | Streaming speech to text | 300 to 700 ms |
| Pitch rise | An input F0 estimator on the processed channel with a voiced flag and confidence. `speech/pitch.py` in bot-host is output DSP (pitch shift, time stretch), not input tracking, so Slice 7 adds the estimator | 300 ms |
| Played position, words left, sentence weight | The playback ledger on the body (`speech/playback.py:28` records pushed chunks, `:64` provides generations, `:82` flushes queued output, `:120` reports total pushed duration; pushed duration is not a measured acoustic playback cursor) and Home's reply | Always |
| Speaker match, facing | Speaker id and face yaw, when enabled | 0.5 to 1 s |

## After an overlap

### What the model is told

The model must know what the person actually heard. Today it does not: the stock app never sends `conversation.item.truncate`, so the service keeps the whole reply in its history ([stock notes](../../dev/stock-robot/conversation.md)). The design:

1. The body reports played position every 100 ms as **sample-domain marks**. Each report carries the reply id, a generation id, a monotonic sequence number, rendered milliseconds measured from the first rendered sample of the clip, and the calibrated output latency (queue plus sound card; measured in Slice 8 or a dedicated acoustic calibration slice). A speaker cannot report how much someone heard; it reports rendered samples with calibrated latency and an uncertainty bound.
2. Home maps position to words through the sentence's **word marks** (start and end per word, in samples, each carrying its provenance and error bound). Only audio confirmed played enters the heard history: a word counts as heard once its end mark sits below the acknowledged played position. When two reports disagree, or a mark is uncertain, truncation is conservative and takes the earlier position. Stale and out-of-order reports are dropped by sequence number; queued-but-unplayed data does not count; late deltas after cancellation are rejected; a changed playback rate transforms the marks along with the audio. Silence and resampling are covered by the same error bound. "Word complete" does not by itself prevent a grammatically incomplete prefix such as "I'm" or "The capital of", because those contain complete words; that is a separate question from accurate heard history, and the brain decides whether to repeat or complete a fragment. The fragment replies found as BH-F8 in [bot-host findings](bot-host-findings.md) are the symptom this accounting removes.
3. Home extends its existing reconciliation rather than adding a second one: `H/backend/src/routes/turn.ts:311` accepts `heard_chars`, `:320` cuts at a word, `:352` reconciles persisted history, and `:1006` handles interruption while generation finishes. For any OpenAI-style front it also sends `conversation.item.truncate` at that position (the adapter-specific message the [spoken commands design](spoken-commands-design.md) section 5 uses), and tells the brain in a short system note:
   `Your last reply was cut off after "the capital of France is Paris". The person did not hear: "and it has about two million people." The person was talking during: "Paris".`
4. Words played while the person talked are marked **overlapped**. They were spoken but may not have been heard, and the brain may repeat them.

A yield that faded early holds in history exactly what was played up to the real stop, so a finished sentence counts as heard. Approximate marks (energy gaps, text-proportional times) feed only explicitly approximate cues, never the claim of exact heard history.

### Resume or drop

After the person's turn ends (end of turn from Smart Turn and Silero, never before), Home decides with rules, and asks the judge model only when the rules cannot.

| Situation | Result |
|---|---|
| Overlap was a backchannel, cough, laughter, other talker, or television | Continue at the next clause start. Under 1.5 s of gap: no lead-in, and repeat the last 2 or 3 words if the cut was mid-clause |
| Gap of 1.5 to 6 s after a yield or a stop word with no new turn | Restart the clause with "as I was saying" (wording from the brain) |
| The person took the floor and asked something | Answer first. Offer the unheard remainder only when it adds information they have not got, it is 2 sentences or fewer, and under 30 s have passed |
| Stop word, "enough", "never mind" | Drop. Never resume |
| Correction | Drop the remainder; it was probably wrong |
| The person's answer covers what the remainder would say | Drop |
| Cut off again within 20 s | Drop for good. No nagging |
| Topic changed | Drop |

Precedence is explicit. Hard overrides come first: an explicit stop word always drops and never resumes, and it outranks the gap rows above. Provisional evidence is reversible: until end of turn fires, a rising `P` can still turn a candidate backchannel into a real turn, and the decision follows the final evidence, not the first guess. Resume is conditional on an actual cut: each cut carries one unique interruption id, resume happens at most once per id, and a yield that changed nothing (no audio was removed) creates no second resumed clause. The remainder store is the existing one: `H/backend/src/lib/interruptedReply.ts:21` keeps the remainder in memory, `:32` returns it for one next turn, `:8` expires it at ten minutes, and `:50` excludes crisis and repair contexts. This design proposes the 30-second offer window and the drop rules above on top of that mechanism, keeping its eligibility rules.

Resume is **once per cut**. It never speaks into a person who is still talking. The settings table can switch it to "ask" or "off".

## When the robot overlaps the person

**Rule zero: the person wins.** The robot starts speaking only when voice detection has been silent for the **endpoint hold** and end of turn says complete. The hold is short after a complete-sounding turn and longer after "and...", "um" or a trailing clause. Four distinct clocks matter here and must not be conflated: the VAD frame (32 ms chunks, `H/backend/src/lib/sttSession.ts:74`), the edge marker (0.2 s of silence at `sttSession.ts:42`), the endpoint hold (`H/backend/src/routes/stt.ts:34` defaults to 0.75 s of silence; `:88` uses 0.4 s with an endpointer hold of 0.8 s), and the speculative timeout (`H/backend/src/lib/speculation.ts:11` sets a 20 s hold). Smart Turn runs only when Silero reports silence and takes up to 8 s of the turn's audio ([Smart Turn](https://github.com/pipecat-ai/smart-turn), opened by me).

**1. Backchannels.** Short "mm-hm", "yeah", "I see" clips (pre-rendered like the canned clips in `spark/clips/`) and visual nods.
- Opportunity: a pause of 250 to 400 ms inside a turn, after at least 4 s of the person speaking. Proposed first rule; the later model is a VAP-style backchannel predictor (see the models section).
- Limits: no more than one vocal backchannel per 8 s, never two of the same clip in a row, clip 600 ms or shorter and 6 dB below the robot's speech level, no vocal backchannel within 1 s of a turn edge (proposed cooldown of this design, independent of LiveKit), none while the person is giving numbers or instructions, none when addressee detection says the person is talking to someone else.
- MaAI reports backchannels are about 4% of frames and median 0.25 s (opened by me), which keeps the rate honest.

**2. Early response.** Under the current Home contract a robot turn is **non-speculative by default**: the robot waits for the full endpoint hold. The existing speculative path is restricted to adult chat and phone surfaces: `H/backend/src/lib/speculation.ts:51` explicitly excludes robot speakers, lines 58 and 59 enforce surface and age, and the hold expires after 20 seconds (`:11`). Those gates are preserved, not bypassed. One level exists today, set by `early_start`:
- `off` (default): wait for the full endpoint hold, then release audio when end of turn says complete. Target 400 ms median after the person stops (proposed).

An early mode is an explicit exception, permitted only by a separately approved contract change, and it ships with its own acceptance tests, eligibility conditions and suppression conditions. It must not bypass the gate through the dev front or by relabeling a robot as chat. If that change lands, the exception allows the first 300 ms of the reply to overlap the last word of a short, obviously complete turn such as a greeting or a yes-or-no question. Humans leave about 200 ms between turns in many languages (assumed, Stivers and others 2009; not opened here).

The robot never starts early on a question that has not ended, and never when the person's pitch is level or rising at the last word (cue for "more coming", proposed).

**3. Both start at once.** The robot yields. If both start within 200 ms and the person's onset is voiced, the robot fades in 60 ms, enters `hold`, turns toward the person and waits 600 ms.
- The person speaks: they have the floor.
- Silence for 600 ms: the robot restarts with a shortened first clause. A critical reply instead carries on at low effort.
Hedge for the next start: the first clause of a reply is short (under 2 s), so being cut off costs little.

**4. Never rude.** The robot does not talk over a question, does not repeat a lead-in it was just cut from, does not backchannel during an emotional or long instruction, and does not make an overlapping sound at the moment the person yields the floor.

## Body cues, timing targets and settings

### Body cues

Cues start within 150 ms of the decision, the same as the audio. Antenna and head moves stay small, because motor noise reaches the microphone array (proposed limit: no head move above 5 degrees during `person` or `person_over_robot`; unverified).

| State | Gaze | Head | Antennas |
|---|---|---|---|
| Listening (`person`) | On the person (bearing first, face when enabled) | Slight tilt toward them, still | Forward, still |
| Backchannel | Stay on the person | Small nod on the phrase boundary | Tiny twitch |
| Yielding (any fade or cut) | Snap to the person | Lift 3 to 5 degrees | Settle upright; speech sway decays in 100 ms |
| Holding the floor (high `P`, low yield) | Look slightly away while finishing | Keep the speech sway | Steady |
| Handing over (sentence ends) | A glance back to the person | Settle | Relax |
| Collision | Hold on the person | Back 1 cm, tilt | Out, then still ("after you") |

The glance back is the signal that the floor is open. Gaze cues for turn-taking are common in the human-robot literature (assumed, not opened). All of this is proposed and judged on the robot in Slice 12.

### Timing targets

| Target | Number | Mark |
|---|---|---|
| Echo: person at 1 m transcribed while the robot talks, volume 60 and 100 | Correct sentence, one word off at 60 | measured |
| Stock first audio after the final transcript | Median 57 ms (8 to 945 ms, 13 turns) | measured |
| Stock voice detector: start, hold, chunk | 160 ms, 400 ms, 32 ms; about 2 ms per chunk | opened (code read) |
| Prosody shift after onset (firmer, slower) | Level plus 2 dB and rate minus 10%, spread over 400 ms | proposed |
| Trail-off fade after a trail decision | Natural fade in 80 ms or less | proposed |
| Gain to zero after an explicit stop | 100 ms or less, queue flushed in 300 ms | proposed |
| Stop word to action (spotter) | 400 ms or less from the word's start | proposed |
| Confirm window, resume after an unconfirmed pause | 600 ms; Home's value 0.4 s, 1.5 s maximum pause | assumed (HF02, [Home platform features](home-platform-features.md)) |
| First partial words | About 0.6 s after onset (`sttSession.ts:43` to `:46`, a code comment) | opened (code read) |
| Class decision | 700 ms or less after onset | proposed |
| Promotion to the person's turn | Voiced 1.2 s | proposed |
| Smart Turn inference | 12.6 ms (c7a.2xlarge), 59.8 ms (c8g.medium), 94.8 ms (t3.medium); these are upstream Python/native numbers, and the Stack integration uses ONNX Runtime Web/WASM because the native addon segfaults under Bun (`S/backend/src/smartTurn.ts:4`, about 60 ms feature extraction and a 250 ms budget at `:62`), so Slice 9 benchmarks preprocessing plus inference plus route overhead on this Mac | opened (helper) |
| Silence after a complete turn before the robot speaks | Endpoint hold defaults to 0.75 s of silence (`routes/stt.ts:34`); median 400 ms to first audio after end of turn | per code read; proposed |
| Collision: yield, then hold | 60 ms fade, 600 ms hold | proposed |
| Vocal backchannel spacing | 8 s or more; none within 1 s of a turn edge | proposed |
| Human gap between turns | About 200 ms | assumed |
| Moshi: theoretical, practical latency | 160 ms, about 200 ms on an L4 GPU; theoretical stream delay, not measured stop latency | opened (helper) |
| Moshi in Full-Duplex-Bench v1.5, interruption | Responds 0.50; stop latency 1.16 s (average) | opened (me) |
| GPT-4o Realtime in the same test | Responds 0.78; stop latency 0.23 s (average) | opened (me) |

**Latency clocks.** Every stop-latency number above names its start and end. Word onset is the first voiced sample of the stop word; recognition is when the spotter or first partial fires; decision is when the controller commits; last audible sample is the end of the final rendered sample that reached the speaker; acknowledgment is when the endpoint confirms the flush. Stop word to action runs from word onset to decision (400 ms bar). Qualification stop latency runs from word onset to last audible sample (median 300 ms bar below). The 100 ms gain ramp and the up-to-300 ms queue flush sit inside that span, so the bars are consistent only if the flush completes within the same 300 ms window; Slice 11 measures the whole span on the robot and reports p95 against the same word-onset start.

### Settings

Names are proposed. Defaults favor the safe side until Slices 11 and 12 prove each feature. Every one can be turned off, and an off feature costs no memory and is not imported.

| Setting | Values | Default |
|---|---|---|
| `duplex.mode` | `off` (today's behavior), `full` | `off` |
| `duplex.talk_over.temperament` | `polite`, `balanced`, `assertive` | `balanced` |
| `duplex.talk_over.finish_sentence` | `on`, `off` (off ends the horizon search at the clause edge, so every yield fades at the nearest clause boundary) | `on` |
| `duplex.variation` | `on`, `off` (no jitter, no history shift) | `on` |
| `duplex.resume` | `auto`, `ask`, `off` | `ask` |
| `duplex.backchannel.vocal` | `off`, `sparse`, `normal` | `off` |
| `duplex.backchannel.visual` | `on`, `off` | `on` |
| `duplex.early_start` | `off` (non-speculative default), `exception` (explicit early mode, only after a separately approved contract change) | `off` |
| `duplex.stop_words` | List per language, closed | Built-in list |

## Models and libraries

Researched 2026-12-12. The tables below are a source ledger: each row separates code license, checkpoint license, artifact size, runtime, measured or claimed timings, and actual control support. The Opened cell says **Opened (me)**, **Opened (helper)** or **Not opened**; where a fact was never verified the cell stays unknown instead of being filled in. A paper landing page proves the paper exists, not the license of its code or weights.

### Turn and voice-activity models

| Model | License | Size | Runtime and where | Opened | Verdict |
|---|---|---|---|---|---|
| [Silero VAD](https://github.com/snakers4/silero-vad) | MIT (badge and link present in the repository) | Small; about 2 ms per 32 ms chunk is local stock evidence, not the upstream advertised sub-ms timing; installed model revision and size unspecified | ONNX, robot CPU | Opened (helper) | Keep |
| [Smart Turn v3.2](https://github.com/pipecat-ai/smart-turn) | BSD-2-Clause | About 8M parameters, roughly 8 MB quantized and 32 MB unquantized artifacts, 23 languages, 16 kHz audio up to 8 s; the exact 8.68 MB figure is not established by the pages read | ONNX on CPU; has an aarch64 requirements file | Opened (me) | **Use** |
| Smart Turn v2 | Not established for this version; the current v3 page was opened but no versioned v2 source was | 94.8M parameters, 360 MB (unverified) | PyTorch; 410 ms on 16 cores (unverified) | Not opened | Superseded |
| [LiveKit turn detector](https://huggingface.co/livekit/turn-detector) | LiveKit model license: LiveKit Agents only | Text model; the card describes multilingual memory below 500 MB; the exact 396 MB figure is not pinned | ONNX | Opened (helper) | **Cannot use**: standalone use is barred |
| [TEN Turn Detection](https://github.com/TEN-framework/ten-turn-detection) | Apache-2.0 plus a clause barring hosting on end-user devices | Parameter count not established by the read evidence; name a checkpoint before quoting one | PyTorch, CUDA | Opened (helper) | Avoid (license and size) |
| [Namo Turn Detector v1](https://huggingface.co/videosdk-live/Namo-Turn-Detector-v1-Multilingual) | Apache-2.0 | About 295 MB, text, 23 languages (publisher claims); no local latency test | ONNX | Opened (helper) | Watch; text only |
| [Vogent-Turn-80M](https://huggingface.co/vogent/Vogent-Turn-80M) | Modified Apache-2.0; the restriction concerns default selection by horizontal voice platforms and explicit user selection | 79.2M metadata, audio plus text, English; about 7 ms on a T4 GPU is a publisher claim | PyTorch | Opened (helper, public card; gated raw files returned 401) | Watch |
| Krisp turn model, Deepgram Flux | Proprietary; hosted | 6.1M (Krisp); Flux is an API | Krisp SDK; cloud | Opened (helper) | Not local |
| Ultravox turn model | Not stated | 1.37 GB (second-hand) | Not stated | **Not opened** | Unverified |

**Voice activity projection (VAP).** A VAP model predicts, every frame, who will speak next from two audio channels, one per speaker. The robot has both natively: its own played audio and the processed microphone.
- [VAP repository](https://github.com/ErikEkstedt/VAP) and [the 2022 paper](https://arxiv.org/abs/2205.09812): MIT code; checkpoint license not stated; PyTorch (opened by helper).
- [Real-time VAP paper](https://arxiv.org/abs/2401.04868): 14.61 ms per frame (real-time factor 0.73) at 1 s of context on a Xeon Gold 6128 CPU, 50 frames a second; 273.84 ms at 20 s of context (opened by helper). Two synchronized speaker channels are a data requirement; having playback and a microphone does not guarantee isolation.
- [MaAI](https://github.com/MaAI-Kyoto/MaAI) (opened by me): MIT code, `pip install maai`, English, Chinese and Japanese, CPU, with turn-taking, voice detection, **backchannel timing**, **backchannel detection** and nodding models. Its Hugging Face weights `vap_en` and `vap_jp` carry **cc-by-nc-nd-4.0** (opened by helper): non-commercial and no derivatives, and those two cards do not establish the license of every task or language checkpoint. So MaAI is a bench tool only, never shipped. Training our own on VAP's MIT code is the route if the bench shows a gain.

### Full-duplex speech models

| Model | License | Size and runtime | Hardware | Opened | Verdict |
|---|---|---|---|---|---|
| [Moshi](https://github.com/kyutai-labs/moshi) | Code MIT and Apache; weights CC-BY 4.0 | 7B (card shows 8B); PyTorch, MLX q4 and q8, Rust Metal | 24 GB GPU for PyTorch is a deployment claim, not established here; MLX tested on an M3 MacBook Pro, speed not stated | Opened (helper) | Upgrade candidate |
| [PersonaPlex 7B](https://huggingface.co/nvidia/personaplex-7b-v1) | NVIDIA Open Model License, CC-BY-4.0 noted; code MIT | Moshi fine-tune, 7B | A100 tested. A community MLX port at 4.9 GB running slower than real time by its own numbers (158 ms against an 80 ms frame) was **not opened or verified**; link the port and benchmark setup or drop the claim | Opened (helper, public card; gated raw README refused) | Watch; best FDB v1 numbers |
| [MoshiRAG](https://huggingface.co/kyutai/moshika-rag-pytorch-bf16) | CC-BY 4.0 | Moshi plus asynchronous retrieval | 24 GB GPU requirement not established in the read | Opened (helper) | Watch |
| [MiniCPM-o 4.5](https://huggingface.co/openbmb/MiniCPM-o-4_5) | Apache-2.0 | About 9B per the card narrative; the 9.4B figure needs artifact-count attribution | Full duplex needs an M4 Max with 24 GB or more, or an NVIDIA GPU with 12 GB or more (publisher guidance); speed not measured here | Opened (helper) | Upgrade candidate |
| [Unmute](https://github.com/kyutai-labs/unmute) | MIT | Cascade of STT, LLM and TTS; component sizes not established by the reviewed excerpt, so identify checkpoint and runtime before quoting 6.1 + 2.5 + 5.3 GB | CUDA, 16 GB; "not running on Mac" | Opened (helper) | Prior art |
| [FireRedChat](https://arxiv.org/abs/2509.06502) | Not established: the paper landing page was opened but no code or license source was | Cascade with its own pVAD and turn detector | Not read | Opened (helper, abstract only) | Prior art |
| Freeze-Omni, Qwen3-Omni, Qwen2.5-Omni, Step-Audio 2 | Unknown per model; no individual primary pages were opened | Unknown | GPUs | Not opened | Not duplex, or too big |
| GLM-4-Voice, LLaMA-Omni2 | Unknown; no individual primary pages were opened | 9B, 0.5B to 14B | GPU | Not opened | Excluded |
| SALMONN-omni, OmniFlatten, DuplexMamba, DuplexSLA | Unknown | Unknown | Unknown | Abstracts only | Weights unknown; reading abstracts cannot establish availability |
| Kyutai PersonaPlex reinforcement-learning variant (Hugging Face card) | CC BY-NC 4.0 and NVIDIA (metadata) | 8.4B | Not read | **Not opened** (gated) | Unverified |

Why this is the upgrade and not the path: Moshi-family models run at 160 to 200 ms on a GPU class we do not have free, and Moshi stops late (1.16 s average) and responds to 50% of interruptions in Full-Duplex-Bench v1.5. They also give the policy less handle: the model decides internally, so only its controller contract can be unit-tested, not its internal choices. The gate for an upgrade: real time on the Stack's hardware, stop latency under 300 ms and a backchannel "unknown" rate under 20% on v1.5, and a pass on our own replays (Slices 9 and 15).

### Overlap, backchannel and sound classifiers

- **LiveKit adaptive interruption** (opened by helper): classifies backchannel against barge-in from audio after voice detection; it runs on LiveKit's cloud inference with their keys, so it is not usable here. What the documentation actually specifies: overlap-only filtering after voice activity, `backchannel_boundary=(1.0,1.0)` as windows around the **agent's** turn edges (suppress adaptive filtering at the start of the agent's turn, retain late transcripts at the end), and a fall-back to plain voice detection. This design copies the overlap-only-after-VAD shape and the fall-back; the 1.2 s persistence rule and the vocal cooldown are independent hypotheses of this page, not LiveKit precedent.
- **Pipecat** (not opened: no specific strategy page, source version or Krisp terms were linked, so keep unverified until direct implementation citations are supplied): reportedly a minimum-words start strategy that applies only while the bot speaks (default 3 words), and TTS text frames synced to playback so history keeps only the spoken text. The Krisp strategy would need their SDK and a key.
- **MaAI backchannel detection** (opened by me): detects whether the current utterance is a backchannel, 16 kHz in, English, Chinese and Japanese; same non-commercial weights as above.
- **Easy Turn** ([repository](https://github.com/ASLP-lab/Easy-Turn), opened by helper): four states (complete, incomplete, backchannel, wait); the source's table lists 850 under "Params (MB)", 263 ms on an RTX 4090, 2559 MB GPU memory and 91% backchannel accuracy; license not verified. Watch.
- **Sound tagging**: [Whisper-AT](https://github.com/YuanGongND/whisper-at) (BSD code and weights; 527 AudioSet classes, tagging head 3.8M to 40M parameters, exact totals not independently counted), [YAMNet](https://github.com/tensorflow/models/tree/master/research/audioset/yamnet) (3.7M weights, 521 outputs, at least 975 ms of input per initial patch, so it cannot be assumed to classify a fresh onset in 200 ms without an explicit rolling-context design; the root TensorFlow models LICENSE is Apache-2.0), [AST](https://huggingface.co/MIT/ast-finetuned-audioset-10-10-0.4593) (BSD-3-Clause per its card) and PANNs (not opened). The AudioSet class CSV includes cough and laughter (opened by helper). Slice 7 picks one by false cuts on our recordings.
- **Closed lists** for stop words, corrections and backchannels per language need no model; fixtures hold them.

### Streaming speech to text and to speech

| Engine | License | Size, runtime | Word times | Opened | Note |
|---|---|---|---|---|---|
| [Kyutai STT](https://github.com/kyutai-labs/delayed-streams-modeling) `stt-1b-en_fr` | CC-BY 4.0 weights | About 1B; PyTorch, Rust, MLX; an iPhone 16 Pro demonstration was claimed but not traced to a checkpoint or demo source | Yes | Opened (helper) | 0.5 s delay, semantic VAD, English and French |
| [Voxtral Mini 4B Realtime](https://huggingface.co/mistralai/Voxtral-Mini-4B-Realtime-2602) | Apache-2.0 | About 4.4B; vLLM on a 16 GB GPU is deployment guidance, not tested here; Mac ports untested | Not stated | Opened (helper) | 13 languages, 480 ms delay recommended |
| [Nemotron streaming 0.6B](https://huggingface.co/nvidia/nemotron-speech-streaming-en-0.6b) | NVIDIA Open Model License | 0.6B, runs locally on NeMo with NVIDIA GPUs | Not established for this local implementation; the README states no timestamp behavior | Opened (helper) | English, 80 ms to 1.12 s chunks |
| [Qwen3-ASR](https://github.com/QwenLM/Qwen3-ASR) | Apache-2.0 code; checkpoint license to be confirmed separately | 0.6B and 1.7B; streaming documented on vLLM, which does not prove other runtimes impossible | Needs the separate 11-language forced aligner | Opened (helper) | 52 languages and dialects |
| [Moonshine](https://github.com/moonshine-ai/moonshine) | MIT (exceptions for legacy non-English) | From 1 MB; Mac, Raspberry Pi | Not stated | Opened (helper) | Small, local |
| [WhisperKit](https://github.com/argmaxinc/WhisperKit) and [WhisperLiveKit](https://github.com/QuentinFuxa/WhisperLiveKit) | MIT; Apache-2.0 badge | Core ML and MLX on Apple silicon; self-hosted streaming path | Yes (local server); the two projects have separate schemas, so do not merge them into one word-timing guarantee | Opened (helper) | Mac path |
| whisper.cpp, Parakeet TDT card, WebRTC AEC3 | Not read | Not read | Not read | **Not opened** | Unverified |
| [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) (TTS) | Apache-2.0 | 82M, 24 kHz, 8 languages | Upstream has duration-derived timestamps on supported token paths (`join_timestamps`, called with `output.pred_dur`); the pinned bot-host adapter discards them | Opened (helper) | Already in bot-host (`speech/kokoro_tts.py`) |
| [Kyutai TTS](https://github.com/kyutai-labs/delayed-streams-modeling) | CC-BY 4.0 weights | About 1.8B, MLX; exact weight size and license not separately traced | Not stated | Opened (helper) | English and French |
| [Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS) | Apache-2.0 code; checkpoint license to be confirmed separately | 0.6B and 1.7B; "as low as 97 ms" is a publisher best-case claim, not this Mac's latency | Not stated | Opened (helper) | 10 languages |
| Orpheus, Chatterbox, F5-TTS, Piper | Unknown; primary pages and licenses were not opened | Various | Not stated | Not opened | Not preferred. Chatterbox Turbo is still live Stack speech: `S/docs/integrations.md:1157` says recorded Fish speech does not replace it, so do not call it retired without its own source |

**Word marks.** None of the opened TTS pages establishes native live pitch or loudness control, and the pinned Kokoro wrapper returns no marks. The design therefore makes its own **word marks**, in three tiers. First, recognizer word spans where the engine has them: upstream Kokoro derives timestamps from predicted durations on supported token paths, and the Stack exposes a word timing route (`S/backend/src/routes/mouthTimings.ts:10` to `:14` defines the output and refusals; `:30` says supplied text is only validated, not aligned; `S/backend/src/app.ts:192` mounts it; `S/docs/integrations.md:1165` documents busy, no-timestamps and not-ready behavior). Slice 4 specifies the fallback on 409, 501 and 503 and does not promise availability during live speech. Second, a forced alignment of each sentence's audio right after synthesis. Third, approximate cues only: energy gaps of 40 ms or more for clause boundaries and text-proportional word times, used for explicitly approximate cues, never for the exact heard-history claim. Text-proportional timing and energy gaps do not locate actual word ends, and pace changes require the marks to be transformed along with the audio. Slice 4 tests all three tiers on this Mac. Echo and noise libraries seen: [aec-rs](https://github.com/thewh1teagle/aec-rs) (MIT, SpeexDSP based; the repository redirects to aec) and [DeepFilterNet](https://github.com/Rikorose/DeepFilterNet) (MIT or Apache-2.0 for code and weights). Noise suppression alone is not acoustic echo cancellation, so define the reference signal and pipeline placement. The chip already cancels echo, so these are the Home-side fallback only.

### Benchmarks

| Benchmark | What it measures | Result worth knowing | Opened |
|---|---|---|---|
| [Full-Duplex-Bench v1](https://arxiv.org/abs/2503.04721) | Pause handling, backchannel, smooth turn-taking, interruption | Moshi: smooth-turn latency 0.265 s, interruption latency 0.257 s; v1 and v1.5 are different protocols, so do not compare them directly | Opened (me, full paper) |
| [Full-Duplex-Bench v1.5](https://arxiv.org/abs/2507.23159) | Four overlaps: interruption, backchannel, talking to others, background speech; stop and response latency | Two strategies: responsive, or floor-holding; Table 2 confirms the Moshi and GPT-4o numbers above | Opened (me, full paper) |
| [Full-Duplex-Bench v2](https://arxiv.org/abs/2510.07838) and [v3](https://arxiv.org/abs/2604.04847) | Multi-turn tasks; tool use with disfluent audio | v3 reports a cascaded baseline too; "closed or API systems only" overstates the abstract | Opened (helper, abstracts only) |
| [Talking Turns](https://arxiv.org/abs/2503.01174) | Turn-taking with a judge model | Systems "rarely backchannel"; Moshi sometimes fails to speak up | Opened (helper, abstract only) |
| [FD-Bench](https://arxiv.org/abs/2507.19040) | 1,200 interruptions | Every tested model misses some | Opened (helper, abstract only) |

Several 2026 benchmarks (multilingual duplex, an agreement-score benchmark, a Chinese over-yield benchmark) were seen as abstracts only and are not cited. Our own bench follows the v1.5 classes and adds the action set of this page: Slices 7 and 11.

## Qualification suite and endpoint interface

Full duplex is a MaiPai Home capability, and every audio endpoint is a client of it. One **qualification suite** decides whether full duplex may run on an endpoint, and one runner drives every endpoint through it, so no endpoint keeps a copy of the tests. The suite is an implementation slice (Slice 6): it owns the runner, the stored-result schema, invalidation, the enablement gate and the failure UI. Today's measured robot run ([MaiPai Agent design lessons](../../dev/agent/design-lessons.md)) is imported as incomplete historical evidence, not a passing qualification: it predates the suite definition and lacks most metrics.

### What the suite measures

| Test | Pass bar | Mark |
|---|---|---|
| Echo residual: the endpoint's own voice leaking into capture | Under -35 dBFS on the processed channel while talking at max volume, measured together with word recognition at calibrated levels, so a muted or low-gain microphone cannot pass on echo alone | proposed |
| Words heard from a person while it talks | At least 90% of a spoken sentence transcribed correctly at 1 m, and at least 80% across five sentences from two speakers | proposed |
| False stops from its own voice | No more than 1 per 10 minutes of its own speech | proposed |
| False stops from television noise | No more than 2 per hour of background television | proposed |
| Stop latency | Median 300 ms or less from stop word to silence | proposed |
| Response latency after an overlap | First audio within 700 ms of the decision | proposed |
| Graded response latency | First changed chunk of the reply within 400 ms of overlap onset | proposed |

Every pass bar is **proposed** until measured on that endpoint. The suite stores its numbers, not just a verdict.

### The endpoint interface

An endpoint adapter implements four calls; the suite drives them, so there is no per-endpoint copy of the tests. Audio is 16 kHz mono float32 everywhere. Every timestamp is milliseconds on one monotonic clock per process (`performance.now()` semantics); capture stamps use the same clock.

```ts
type AudioClip = { replyId: string; pcm: Float32Array; sampleRateHz: 16000 };

interface DuplexEndpoint {
  // Queue a clip for the speaker. Resolves when the clip is fully rendered.
  playClip(clip: AudioClip): Promise<{ renderedMs: number }>;
  // Yield processed microphone chunks as they arrive. capturedAtMs is stamped
  // at capture, not at delivery.
  captureProcessed(): AsyncIterable<{ pcm: Float32Array; capturedAtMs: number }>;
  // Played-position accounting for one reply. Position origin is the first
  // rendered sample of the clip, which is 0. renderedMs counts samples the
  // speaker has rendered and never goes backwards within a reply.
  playedPosition(replyId: string): {
    renderedMs: number;
    estimatedAudibleMs: number; // rendered minus calibrated output latency
    queueDepthMs: number;
    uncertaintyMs: number;      // bound on overlap between the two figures
  };
  // Flush what is playing and go silent. Resolves with an acknowledgment.
  stop(): Promise<{ flushedMs: number; acknowledgedAtMs: number }>;
}
```

**Rendered vs estimated audible.** A speaker reports rendered samples; estimated audible subtracts the calibrated output latency (queue plus sound card). Words under simultaneous speech are marked uncertain, not definitely heard.

**Test stimulus.** The suite uses a controlled external stimulus (a person or a television at a defined position) or labeled acoustic fixtures with synchronized ground truth, not only clips played by the endpoint itself. Adapters are tested against deliberately delayed queues and capture drift. Setup metadata (speaker identity, volume range, browser, AEC configuration) lives outside the four audio operations.

Robot, browser, phone and TV clients differ only in these four implementations.

### Stored result and levels

The result is stored **per device and audio setup** as JSON keyed by device and audio-path identity:

- Suite id and version, run timestamp.
- Device identity: model, firmware version, browser version.
- Audio path: speaker identity, microphone, AEC configuration, volume range, language.
- Per-test measurements with exposure durations, per-test pass flags, failure reasons, and the earned level.

**Level rules.** Full duplex when every test passes. Limited duplex when the echo residual and false-stop bars pass but word recognition falls short: overlap handling runs with graded responses, starting at overlap onset, instead of a fixed-volume duck. Half duplex otherwise: no overlap handling at all. Stock's 25% duck is measured only in Stock tests; Home never uses a fixed-volume duck, including when Home is unreachable.

**Fail closed.** A missing, stale or failed stored result means half duplex until the suite re-runs. The result is stale when the device identity, audio path, firmware, browser version, AEC configuration, volume range or language changed since the run; any of those triggers a re-run. When full duplex is off, show the person why and what to do next: which test failed and how to fix it (move the robot away from the speaker, raise the microphone permission, update the browser).

## Placement, first robot test and build slices

### Who does what

**One policy owner.** MaiPai Home owns the floor policy, and exactly one implementation of it runs at a time. The controller replaces these existing Home behaviors so two never compete:
- The soft end, grace and speculative start in `H/backend/src/lib/sttSession.ts` (edge marking at `:42`, partial scheduling at `:43` to `:46`, Smart Turn call at `:52`) and the speculative eligibility gates in `H/backend/src/lib/speculation.ts:51` to `:62`.
- The barge pause behavior: resume after 0.4 s, 1.5 s maximum pause, 0.1 s hangover, two pauses per 10 s and 700 ms playback freshness (`sttSession.ts:91` to `:97`). These do not mean the browser pauses immediately on every server event: `H/frontend/src/apps/chat/liveVoiceSession.tsx:534` handles `reply_pause` by tracing, not pausing, `:107` sets the 700 ms confirmation, and `:105` documents removal of the first-sound fade. That existing no-duck browser behavior migrates into the common policy rather than being replaced by stock behavior.
- History reconciliation: `H/backend/src/routes/turn.ts:311` accepts `heard_chars`, `:320` cuts at a word, `:352` reconciles persisted history, `:1006` handles interruption while generation finishes, and `H/backend/src/routes/stt.ts:121` passes played position to `session.notePlayback`.

The endpoints are executors only: they render, capture, report position and flush. The body keeps a strictly bounded local stop reflex (flush on a stop word even when Home is unreachable); everything else waits for the Home policy. Capability negotiation happens at connect: the endpoint declares what it can execute, Home adapts. Legacy clients keep working through the existing protocol fields (`C/spec/voice/ts/sttTypes.ts:30` defines `{t:"played_ms", reply_id, ms}`, `:22` and `:25` define `reply_pause`, `:28` defines `reply_resume`), extended rather than replaced. On disconnect, control hands back to the body reflex alone until Home returns; there is no second full policy.

| Part | Where | Does |
|---|---|---|
| Body | This repo: `host/maipai_body/bodies/reachy_mini/` (queue cancellation through the pinned playback seam, `C/bot-host/src/maipai_bot_host/speech/playback.py:82`; a dedicated `stock_gate.py` is proposed, not existing) | Capture, chip echo cancellation, local voice detection, onset response, stop-word spotter, playback ledger, body cues |
| Bot-neutral pieces | Commons `bot-host` (`speech/barge.py`, `speech/kws.py`, `speech/reply_stream.py`, `speech/playback.py`, `presence/doa.py`; taken from the installed 0.17.0 copy, verified against the 0.24.0 pin at `host/pyproject.toml:11`) | Overlap evidence, graded overlap response, played-position ledger, floor states, a new `full_duplex` capability and `spec/voice` events for playback position and overlap, all commons first. `capabilities.py:16` has no `full_duplex` today and `:31` rejects unknown names, so the capability needs its own registry, tag and pin work, and support declaration stays distinct from per-setup measured qualification |
| Models and serving | MaiPai Stack: `WS /v1/realtime` (SM17, planned; see [model backlog](stack-model-backlog.md)) | Smart Turn route (the existing `/audio/endpoint` route at `S/backend/src/routes/v1.ts:305`, handled at `:378`, scoring Smart Turn v3.2 per `S/backend/src/speech/endpoint.ts:1` and `:15`), sound tagger (the existing raw PCM classification route at `v1.ts:292`, implemented at `:360`, closed-list result and four-second input limit documented at `S/docs/integrations.md:157`), streaming speech to text with word times, speech output with word marks |
| Turn-taking logic | MaiPai Home: next to `HOME/lib/sttSession.ts`, `HOME/lib/speculation.ts`, `HOME/routes/stt.ts`, `HOME/routes/turn.ts` (assumed from earlier pages; not read now) | The floor policy, resume rules, history truncation, settings |
| Stock | Untouched | The shipped app keeps its server voice detection and 25% duck. `duplex.mode = off` is today's behavior |

**What already exists** (assumed from earlier pages; Slice 2 verifies): `speech/stt_stream.py` (streams to Home's speech session, using `/api/stt/stream` at `:87`), `speech/turn_client.py` (NDJSON `/api/turn/stream` documented at `:3`, native cancellation at `:128`), `speech/tts_playback.py` and the local voice server `speech/voice_server.py:9` (`WS /api/stt/stream`: 16 kHz float32 in; `ready`, `vad`, `final`, `no_speech`, `error` out). **Gaps:** the voice contract has `played_ms`, `reply_pause` and `reply_resume` but no overlap-evidence event, the Kokoro wrapper has no word marks, and there is no `/v1/realtime` in the Stack. The open-source [speech-to-speech server](prior-art/03-speech-to-speech-server.md) already has `CancelScope`, `min_interruption_words` and `conversation.item.truncate`, and is the conformance reference.

**When Home is unreachable.** The robot keeps the local layer: the stop-word reflex always survives hub failure, and a three-rule local policy takes over (stop word: flush and go silent; voiced past 1.2 s: finish the clause and yield; anything else: carry on). The fallback declares which capabilities it can actually execute with buffered audio: rate shaping only if the chosen synthesizer or an output transform is available, since `speech/pitch.py` gives pitch shift and time stretch as post-synthesis DSP. It does not promise "firmer" prosody without such a transform. It is tested against the same fixture rows marked `local`. No vocal backchannel, no early start, no resume, no sound tagging. With the local Mini brain, the same local policy applies. A reply already buffered plays to the end of its clause and fades. Microphone off closes capture, camera off removes gaze evidence, and no audio leaves for Home unless the permission is on.

### First test on the real robot, without the live hub

The stock conversation app can point at any realtime WebSocket (`HF_REALTIME_CONNECTION_MODE=local`, `HF_REALTIME_WS_URL=ws://<host>:8765/v1/realtime`; see [Conversation](../../dev/stock-robot/conversation.md) and [Rebuild guide](../../dev/stock-robot/rebuild-guide.md)). The Local Mini path already runs a reverse tunnel from the robot to a front on a computer (`spark/route-a/serve.sh`; warm start 1.4 s, [MaiPai Agent design lessons](../../dev/agent/design-lessons.md) section 12). So:
1. Run a **duplex front** on this Mac. It speaks the realtime subset the app uses, runs the floor controller, and uses a **scripted brain** (long replies with known sentences and word marks). No Home, no model.
2. Tunnel it to the robot as Local Mini does, and set the app to local mode. Reverting to Stock is one setting.
3. Talk over it, and read the log lines the controller writes.

What the front controls: it sends `speech_started` to make the app flush; it stops sending audio deltas at a boundary; it shapes rate and level per chunk as `P` moves. The front runs the same Home policy module, not a second implementation, so the scripted harness and production share one code path. **Limits to expect:** the app ducks to 25% on its own and cannot be told otherwise; there are no body cues beyond the listening pose; and the played position is the front's estimate (audio sent minus about 100 ms of pacing queue), which Slice 11 compares with the robot. Replay fixture traces stay separate from production logs: `H/docs/design/RULES.md:182` restricts production logs to non-identifying typed events and counts, and `H/backend/src/lib/interruptedReply.ts:3` keeps the remainder memory-only and unlogged. The first test proves the policy and the truncation. It cannot prove the body cues or a pass where nothing changes.

### Build slices

Each slice starts with a failing test. Nothing ships to the live hub in any slice. Model-free contract tests are split from optional measured benches: a slice whose data or model is missing reports incomplete, not PASS. Expected behavior is frozen in fixtures before tuning, held-out recordings stay out of the tuning set, and each row names its dependency. Slices 1 to 6, 8, 12 (fake-body part), 13 and 14 start on this Mac today with no robot and no live hub; bot-host tests need Python 3.12 or newer (`host/pyproject.toml:9`). These cannot start on this Mac today: Slice 7 (needs new human recordings with a second speaker and a television), Slices 9 and 10 (need model-backed measurements), Slice 11 (needs the physical robot), Slice 15 (needs the Stack's hardware and weights). Proof lines are proposed.

| ID | Repo and files | Depends on | Failing test first | Proof |
|---|---|---|---|---|
| 1 | This repo `scripts/duplex/`: `policy.ts` (pure floor policy), `demo.ts` (scripted run over recorded traces), trace fixtures | None | 60 fixture rows (class, position, weight, insistence, expected trajectory); same seed gives the same result; 1,000 seeds stay on the ladder; the ladder moves both ways (persist escalates, back-off relaxes); stop, graded response and comparison-only fixed duck each produce their expected trace events. No early reply for robots (non-speculative default per the surface and age gates in `speculation.ts`) and no new trained model | `duplex-policy: PASS cases=60 seeds=1000` |
| 2 | This repo docs: a citation list and `scripts/duplex/check-cites.ts` comparing it with the three repos | None | A citation list that a script compares with the three repos | `duplex-cites: PASS checked=N fixed=M` |
| 3 | Commons `spec/duplex/overlap-cases.json`; Home floor policy next to `sttSession.ts`, as one pure module with an injected clock | Slice 1 | 60 fixture rows (class, position, weight, insistence, expected trajectory); same seed gives the same result; 1,000 seeds stay on the ladder; the ladder moves both ways (persist escalates, back-off relaxes); start with a failing back-off test | `duplex-policy: PASS cases=60 seeds=1000` |
| 4 | Commons `bot-host` `speech/played_ledger.py` and tests, extending the pinned playback seam (`speech/playback.py:28`, `:64`, `:82`, `:120`) and Home's existing history cancellation | Slice 3 | Fake playback and word-mark sources: generation-aware ledger with monotonic sequence numbers, stale and out-of-order reports, queued-but-unplayed data, late deltas after cancellation, changed playback rate, silence, resampling and reconnects; conservative truncation when uncertain; overlapped words marked; all three word-mark tiers | `duplex-ledger: PASS cases=24` |
| 5 | Home resume rules, extending `interruptedReply` tests with a fake clock; fixtures in commons | Slices 3, 4 | 20 situations from the resume table give the table's result and reason code; stop/correction/no-cut/once-per-cut precedence; timeout and error behavior for the optional judge | `duplex-resume: PASS cases=20` |
| 6 | Home qualification runner: `HOME/lib/duplexQualification.ts`, two fake adapters in tests, stored-result JSON, enablement gate, failure UI copy | Slices 3, 4 | The runner drives two fake adapters through the whole suite with no copied test logic; the stored result round-trips; missing, stale and failed results fail closed; the level matrix picks full, limited or half duplex from the measurements | `duplex-qual: PASS adapters=2 levels=3` |
| 7 | Commons `speech/overlap.py` evidence; the `.runs/echo` talk-over takes plus synthetic mixes; manifests, annotations and held-out sets | Slice 1 | Onset, level over baseline and persistence on the takes; sound tagger and stop-word accuracy per fixture class (50 or more clips each: interruption, backchannel, other talker, background); input F0 estimator with voiced flag and confidence | `duplex-evidence: PASS onset_err_ms<=60 false_cuts_per_100_bc>=90` |
| 8 | Stack dev front (Stack `/v1/realtime` prototype), scripted brain, replay of a recorded event log; policy stays in the Home module, Stack is engine and transport only | Slices 1, 4 | Scripted realtime protocol adapter plus a fake buffered endpoint: event ordering, late-delta rejection, truncation position and flush time. Replay does not claim physical flush or acoustic latency; those come from Slice 11 or a dedicated acoustic calibration slice | `duplex-front: PASS events>=20 flush_ms<=300` |
| 9 | Stack Smart Turn route (the existing `/audio/endpoint` route, benchmarked and improved, not a new route); Mac bench | Slice 8 | Model-free feature and contract regressions first, using the existing `S/backend/tests/endpoint.test.ts` seams; then latency and accuracy against 30 recorded turns with a pinned installed model, preprocessing plus inference plus route overhead timed on this Mac | `turn-bench: PASS p95_ms<=100 acc>=0.85` (bar set after the first run; incomplete if the corpus is skipped) |
| 10 | Bench only: MaAI backchannel timing against the backchannel rule above; opt-in with explicit local paths and network disabled | Slice 1 | Hits and false backchannels on recorded dialogues with the chosen task's weights | A table in `.runs`, no ship (license) |
| 11 | This repo script plus the front on the robot; the owner at the robot | Slices 6, 8 | 20 stops at 1 m, 10 talk-overs per action, 10 backchannels, 30 minutes of television | `duplex-robot: PASS stop_ms_p95<=300 played_pos_err_ms<=150 tv_cuts<=1` |
| 12 | This repo `host/maipai_body/bodies/reachy_mini/duplex_cues.py` | Slice 3 | Fake body: each cue fires within 150 ms of its decision; no head move over 5 degrees while listening; then on the robot | `duplex-cues: PASS` |
| 13 | Commons and this repo: the local three-rule policy | Slices 1, 5 | Same fixtures marked `local`; disconnect and stale-controller tests with a fake body; the shared local-reflex contract; explicit stop survives hub failure; no fixed-volume duck anywhere in the local path | `duplex-local: PASS cases>=20` |
| 14 | Settings page and defaults; backchannel clips | Slice 6 | Each optional feature setting off removes its module from the import list (scalar settings such as temperament and the stop-word list are scoped to value checks, not import removal); qualification gating, storage, invalidation and failure copy covered here too; the mandatory local stop remains | `duplex-settings: PASS` |
| 15 | Bench: Moshi-family or MiniCPM-o 4.5 on the Stack's hardware against v1.5 and our replays | Slices 8, 9 | The upgrade gate from the models section | A decision record |

**Needs a human:** Slice 7 recordings with a second speaker and a television, Slice 11 at the robot, Slice 12 judged by eye and ear. **Open decisions for the owner:** the default for vocal backchannels (proposed `off` until Slice 11), temperament names, and when to approve the contract change that unlocks the `exception` early mode.
