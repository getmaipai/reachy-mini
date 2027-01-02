---
title: "Spoken command arbitration: telling a command to the robot from the same word in ordinary speech"
type: reference
audience: developer
---

Command words like stop and sleep also occur in ordinary talk, songs and TV. This page designs one shared mechanism, spoken command arbitration, that every voice command uses. Context arms a command, its consequence sets how much evidence it needs, and three layers decide: a fast keyword guard, a transcript grammar, and a model judge. Nothing is built.

# Spoken command arbitration

> **Not available yet.** This page is a design for MaiPai Local. It is not ready and has not been tested on a robot. What works today is [MaiPai Agent](../../dev/agent/index.md).

Prefixes: `BH/` is the installed `maipai_bot_host` package (the pin in `host/pyproject.toml`), read under `host/.venv`. `HOME/` is `backend/src/lib/` in the Home repository, read on 2026-12-11. Map IDs (C04, C05) point at the [experience map](experience-map.md). Every threshold and weight below is a starting value, unverified until its slice in section 9 measures it. The [quiet mode design](quiet-mode-design.md) was read on 2026-12-11 and this page follows it where the two overlap (section 6 maps its phrase classes and slices onto the registry). The commons proposal in section 6 has not been sent.

## 1. The problem

A command word is a fact about sound. A command is a fact about intent. The robot has to act on the second and ignore the first, fast, for every command at once.

Four kinds of wrong answer, with different costs:

- **False accept on a mention.** The word was said and not meant for the robot ("I need some quiet time").
- **False accept on misdirection.** It was meant, for someone else ("stop it, Sage" to a dog).
- **False accept on mishearing.** It was not said ("step" heard as "stop").
- **False reject.** It was said and meant, and the robot did nothing. The person repeats it, louder, and trust drops.

| Kind | Sentence | Right answer |
|---|---|---|
| True command, robot talking | "Stop." | Stop speaking now |
| True command, addressed | "Reachy, be quiet for an hour." | Start quiet mode, say so, offer undo |
| True command, other language | "Reachy, habla en español." | Switch the reply language for this conversation |
| Mention | "I need some quiet time." | No action. Answer as ordinary talk if it was said to the robot |
| Mention, negated | "Don't stop now, you are winning." | No action |
| Noun use | "Meet me at the bus stop." | No action |
| Mention, someone else's sleep | "The baby will not go to sleep." | No action |
| Quoted | "She told him, switch to Spanish, and he did." | No action |
| Name collision | "Don't forget me when you move." | No action; this is not "forget me" |
| Song lyric | "Don't stop believing." | No action |
| TV | A show says "go to sleep now" | No action; the source is playback |
| Phone on speaker | The caller says "forget it" | No action; the source is a call that was not joined |
| Near miss, hearing | "Step" or "stock" heard as "stop" | Pause at most, then resume |
| Directed elsewhere while robot talks | "Shh, honey" to a baby | Duck for under a second, then resume |
| True command, no wake word | "Quiet." while a reply plays | Stop now. The reply gives the word something to act on |

Three observations drive the rest of the design.

1. **Nothing to act on means nothing to do.** "Stop" when the robot is silent and still has no effect, so it cannot be a false accept. Each command declares when it is armed.
2. **Consequence sets the bar.** A wrong stop costs half a second. A wrong "forget me" costs a person's memory. One threshold for all commands is wrong in both directions.
3. **A word with no context must be rare.** The less addressing evidence a command can ask for, the more unusual its phrase must be. "Listen again" works with no wake word because few sentences contain it. "Stop" works only while the robot is the one talking.

What exists today in this repository and the pinned package:

| Piece | Behavior | Evidence |
|---|---|---|
| Stop phrases | Closed list: stop, stop it, be quiet, quiet, shut up, enough, cancel, never mind, hush | `BH/speech/kws.py` (`STOP_WORD_PHRASES`) |
| Stop in a transcript | At most 4 words and one stop word; a long sentence containing "stop" is not a stop | `BH/speech/barge.py` (`MAX_WORDS`, `is_stop_phrase`) |
| Keyword spotter | Streaming sherpa-onnx model, closed phrase list, stop operating point 0.15, chunk of 320 ms. Its own comment says matching is substring-like and "stopping by the shop" contains "stop". CPU and false accepts on the robot are unverified | `BH/speech/kws.py` |
| Rung 1 commands | Eight fixed commands after the wake word, whole phrase on the list, confidence at least 0.8 | `BH/link/commands.py` (`route_phrase`) |
| Local unmute | While muted, one phrase ("listen again") is heard with no wake word | `BH/speech/kws.py` (`UNMUTE_PHRASE`) |
| Home forget | "Forget that" and "forget what I told you" are a command before routing and before the model, anchored with a lead and a tail; bare "forget it" is "never mind" | `HOME/forgetCommand.ts` |
| Home household commands | "When I say X, do Y": exact whole-utterance match, a minimum role, a floor for security domains | `HOME/commands.ts` |
| Home barge-in | Pause the reply on overlap, resume after 0.4 s if unconfirmed, at most 1.5 s paused, at most 2 unconfirmed pauses per 10 s; outcomes `stopped`, `resumed_noise`, `resumed_reaction`, `resumed_echo` | `HOME/sttSession.ts:91-98`, `HOME/voiceTiming.ts:60` |
| MaiPai Agent (hosted brain, kit on) | The service cancels on `speech_started`; the app ducks to 25% on a stricter local test. The kit reads the daemon journal line `role=user content=...` after the final transcript, so the body can match text late, never earlier | C04, C05; [quiet mode design](quiet-mode-design.md) section 3 |

Each of these is a separate solution to one problem. The design below gives them one shape.

## 2. The signals and what each is worth

A signal is evidence that an utterance is a command meant for the robot. Two kinds: gates, which end the question, and weights, which add up to a score `E` from 0 to 1.

### Gates, in order

1. **Self.** The robot was playing sound, or the words are its own reply returning (drop speech that overlaps the robot's last reply by 0.8 or more within 5 s, the same guard as the quiet design and the people design). The local guard runs on the echo-canceled channel; whether the chip leaves it deaf to the robot's own voice is the bench row M-R3 and is unverified here.
2. **Source class.** From the [people and sources design](people-and-sources-design.md): room person, call, playback, unattributed. Playback and unattributed speech never run a command above tier 0, and never cancel a reply (section 5). A call voice may run a command only if its registry row lists `call`.
3. **Armed.** The command's precondition holds: something to stop, a mode to leave, a language that differs. If not, the word is ordinary speech.
4. **Addressed**, per tier (section 3). Tier 0 skips it while armed.

### Weights

| Signal | What it says | Worth | Where it is known | Trap |
|---|---|---|---|---|
| Form: the command is the whole utterance | "Quiet." with at most a lead ("okay", "please", the robot's name) and a tail ("now", "thanks") | Strong, +0.35 | Transcript | Short does not mean directed; a person can say "quiet" to a child |
| Form: command at the head with a slot | "Quiet for an hour", "speak Spanish" | Medium, +0.25 | Transcript | The slot must parse (a duration, a language in the allowed list) |
| Form: embedded | "I need some quiet time" | Negative, -0.3, and never acts without the judge | Transcript | Substring matching ("stopping by") |
| Negation, quotation, third person | "don't stop", "she said stop", "he will stop" | Negative, -0.4 | Transcript | Needs per-language lists |
| Noun or compound use | "bus stop", "quiet time", "my sleep" | Negative, -0.4 | Transcript | Grammar of one language is not another's: Spanish "para" is a verb and a preposition |
| Question frame | "Why are you so quiet?" is a question about the word; "Can you be quiet?" is a request | Negative, -0.4, for a wh-word question; none for can, could or would you | Transcript | The quiet design rejects questions; indirect requests must still pass |
| Imperative with no hedge | "Stop." against "Can you stop?" | Small, +0.1 | Transcript | A polite question is still a request |
| Utterance length | Four words or fewer | Small, +0.1 | Transcript | A long sentence can end in a true command; that case is the judge's |
| Wake word or the robot's name | In this utterance or within the last 3 s with nothing between | Strong, +0.4 | Body, always available | A TV can say it; the source gate runs first |
| Open conversation and facing | The same speaker, head yaw within 30 degrees, inside the follow-up window (default 8 s, `BH/speech/follow_up.py`; the people design's addressee check) | Medium, +0.3 | Hub with face evidence; body with a face box | Gaze is unavailable on a call, in the dark and for a person turned away |
| Talking over the robot | The robot is speaking or spoke within the last 6 s and a room person speaks (the quiet design calls this the strongest sign of intent) | Medium, +0.30 | Body | A reply to one person invites an answer from another |
| Known adult speaker | Voice or face above the confirmed level | Small, +0.1; also a gate for tiers 2 and 3 | Home only | Observed identity is capped at `tentative` (people design) |
| Repetition | The same command again within 3 s ("stop, stop") | Medium, +0.2 | Transcript | Echoes from a call return the words |
| Direction of arrival | Tells where, never to whom | Source evidence only | Chip angle at 10 Hz | The robot is always the nearest listener, so bearing says nothing about the addressee |
| Prosody | Raised level or pitch rise against the speaker's baseline | Weak, +0.1 for tier 0 only | Audio | Unmeasured on this robot; cannot lower a tier |
| Pause after the word | A command often ends the utterance; a noun use continues | Folded into form | Endpointer | A pause can also be a hesitation |
| ASR word confidence | Below 0.8 | Negative, -0.2 (the 0.8 floor is in `BH/link/commands.py`) | STT | Not every engine reports it |
| Face turned away | Head yaw over 60 degrees from the robot | Negative, -0.2 | Body or hub | Same limits as facing |
| A long run with no pause | The word sits mid-stream in a 10 s monologue | Negative, -0.2 | Endpointer | A TV also does this |

Addressing signals do not stack. Take the largest of the wake word, the open conversation with facing, and talking over the robot, then add 0.05 for each other one that holds.

Published detectors show why a text-only vote is not enough. the voice assistant's device-directed work reports 20.1% equal error rate (EER) from the transcript alone, 10.9% from acoustics and 5.2% combined. Apple's multimodal model with an LLM reaches about 7.5% to 8% EER. Even large models sit near 5% to 9% (section 10). So the design does not try to classify directedness well. It limits what a wrong answer can cost and uses addressing, arming and source class to avoid the question.

### Decision from the score

| Tier | Act at | Ask band | Below the ask band |
|---|---|---|---|
| 0, while armed | `E` of 0.30 | none | Resume |
| 1 | 0.60 | 0.40 to 0.60 | Pass to the conversation |
| 2 | 0.75 | 0.50 to 0.75 | Pass to the conversation |
| 3 | never alone | 0.75 and up asks the confirmation question | Pass to the conversation |

Worked examples. "Reachy, quiet for an hour": head form 0.25, wake word 0.40, four words 0.10, total 0.75, tier 2 acts. "Quiet for an hour" with an open conversation and facing but no wake word: 0.25 + 0.30 + 0.10 = 0.65, tier 2 asks. "I need some quiet time", robot idle: embedded, not armed, ordinary speech. The same sentence after "Reachy": -0.3 + 0.4 = 0.1, below every band, so it goes to the model as conversation.

## 3. Command tiers by consequence

Tiers follow reversibility first and exposure second. A command that widens what the robot hears, says or keeps moves up one tier. A command that narrows it stays where its reversibility puts it, except deletion, which is irreversible.

| Tier | What it is | Examples | Policy | Wake word | Adult |
|---|---|---|---|---|---|
| 0, instant and reversible | Ends or lowers output, undone by the robot resuming | stop, wait, hold on, cancel, never mind, pause. The first words of "shh", "hush" and "be quiet" also cut speech here, before the state change below | Act immediately when armed. Auto-resume if the transcript layer does not confirm within 600 ms | No | No |
| 1, light | Changes a setting for this conversation or a short span, undone by one phrase | be quiet (first stage, 10 minutes), quieter, louder, turn it down, switch to Spanish (this conversation), back to English, look at me, end the call | Act when addressed and the form is whole or head. Brief cue, no speech. Undo phrase works for 30 s | Or open conversation with facing | No |
| 2, durable | Changes the robot's state for a long time or deafens it | quiet for an hour or more, stop listening, go to sleep, change the default language, join the call, delete this conversation | Act and announce with undo when `E` clears the bar. In the ask band, ask one short question | Or the combination of open conversation, facing and a known adult | Known or adult for sleep and mute; adult for default language and call join |
| 3, sensitive | Irreversible, private or changes who may reach the robot | forget me, forget everyone, stop remembering people, unlock the child gate, pair a device | Wake word in the same utterance, then a confirmation question that names the effect. Never acts on `E` alone | Yes, same utterance | Yes, or the person the record belongs to |
| Page only | A voice command may open the page; the page finishes it | switch brain, factory settings, update, Wi-Fi | The robot says where to go and does nothing else | n/a | n/a |

Rules that cut across tiers:

- **Confirmation is a short question with a spoken answer.** "Quiet for an hour?" The answer must come from the same speaker, a room source, within 6 s (8 s for tier 3). "Yes" or the command repeated counts. Silence or anything else cancels. A confirmation never counts as evidence for a second command.
- **The question never contains the effect as an instruction.** "Forget everything about you?" is a question. A TV cannot make it execute, because the answer must pass the source gate too.
- **Exit commands use rare phrases.** While quiet or asleep the robot hears only the wake word and one closed exit phrase, as `UNMUTE_PHRASE` does today. The phrase is two or more words and uncommon in ordinary talk.
- **Children and guests.** Hushing is always safe: tier 0 works for anyone, and a guest or child may start quiet. As in the quiet design, a quiet started by a child is capped at one hour, and a child or guest cannot end a quiet an adult started. Other tier 2 commands (sleep, stop listening, default language) and all tier 3 commands need an adult. Open question 4.
- **Calls.** A remote person may run only the rows that list `call`. Tier 3 is never from a call, except "forget me" for the person's own record, as the people design allows.
- **Forget me.** The people design acts at once and writes a ledger entry. This page raises it to a confirmation question, because a mention is cheap to say and deletion cannot be undone. A repeat ("forget me" again within 8 s) counts as yes, so the right to be forgotten stays one sentence. Open question 2.
- **Safety class.** A distress phrase ("help", "I'm hurt") sits outside the tiers. A miss costs more than a false accept, so it acts at `E` of 0.20 from any room source, needs no wake word, and always passes the turn to the brain. Its list comes from Home's safety work, which neither this page nor the quiet design could read.
- **The value can change the tier.** `quiet for 10 minutes` is tier 1; `quiet for the rest of the day` is tier 2. A registry row may set the tier from a slot (`tier_by_slot`).
- **Repetition can escalate.** Two interrupts within 5 minutes count as a quiet command, as the quiet design specifies (`escalate`).
- **Brain can raise a tier.** On Stock, `language.set` restarts the session and loses history (language switching design), so "switch language" is tier 2 there and tier 1 elsewhere. The registry row carries a per-brain override.

## 4. The arbitration pipeline

One pipeline, three layers. Layers are cheap first and slow last. A layer may stop the pipeline, never skip a gate.

### The five outcomes

| Outcome | Meaning | What follows |
|---|---|---|
| `act` | Run the handler | Cue, log, undo timer |
| `act_undo` | Run the handler and offer a way back | Spoken or shown notice with the undo phrase |
| `ask` | One short question | Wait up to 6 s for a yes from the same speaker |
| `pass` | Not a command, but meant for the robot | The sentence goes to the normal turn, command word included; the model may answer it ("Quiet time sounds good. Want me to be quiet?") |
| `drop` | Not for the robot | Nothing; at most a log row of reason codes |

Ignoring a mention is not the same as ignoring the person. A mention said to the robot gets an ordinary reply.

### Steps

1. **Capture and echo (body).** Audio at 16 kHz from the daemon on the chip's echo-canceled channel. The body reports `robot_speaking`, `robot_moving`, `alarm_ringing`, `muted`, `asleep` and the wake-word hits.
2. **Local guard, layer 0 (body or nearby computer).** Runs only for the closed tier 0 phrase list, and only while armed.
   - On onset of speech (local voice detector, 160 ms minimum, the stock value in C03), duck the playback to 25% (stock ducks the same way, C05). This needs no keyword and no network.
   - On a spotter hit, hold the duck, mark `pending_stop`, and start a 600 ms confirm window.
3. **Turn text (brain side).** Partial transcripts every 0.5 s from the speech engine (Home sends the first partial about 0.6 s after onset, `HOME/sttSession.ts` `FIRST_PARTIAL_S`). Layer 1 reads partials, not only the final text, so a one-word command is judged at the first partial and does not wait for the end-of-turn grace (about 1 s on the hosted service, per the Pollen deep dive).
4. **Evidence (brain side, with what the body supplied).** Source class and speaker from the people design where Home is the brain. Everywhere else: wake word, robot-speaking flag, one face box with head yaw, the chip's speech flag.
5. **Transcript layer, layer 1 (host).** Normalize the text, match the registry grammar for every enabled language, and set `form`, `negation`, `quotation`, `noun_use`, `repeat` and `word_count`. Output a `CommandCandidate` with the features. An `embedded` form goes to layer 2 or is dropped.
6. **Policy (host).** Look up the registry row. Apply gates 2 to 4, compute `E`, compare with the tier bars, and pick an outcome.
7. **Judge, layer 2 (brain).** Only for ambiguous cases: an embedded match, or a score in the ask band when the speaker is addressing the robot anyway. The judge is the normal turn, not a second call: the registry commands are offered to the model as one tool, `run_command(id, slots)`, with the transcript, the last two turns and the evidence flags. The handler applies the registry policy after the model's call, so a model never runs a tier 2 or tier 3 command by itself. A model that calls `run_command` below the bar gets a refusal result and the confirmation question is asked instead.
8. **Handler and report (host).** Run the handler, play the cue, write the decision row (section 7), start the undo timer.

Tier 0 never waits for step 7 or for the end of turn. Tiers 1 to 3 wait for the normal end of turn, since a durable command can afford the 1 s.

### Latency, stated honestly

The spotter's encoder chunk is 320 ms (`BH/speech/kws.py`), and "stop" lasts about 300 to 400 ms. So the keyword hit arrives roughly 600 to 800 ms after the onset of the word. Two numbers follow:

- **Audible reduction.** The duck on voice onset: about 200 ms (160 ms minimum speech plus one 32 ms block plus gain ramp). Command-agnostic. This is the "about 300 ms" target.
- **Full stop.** The playback flush on the confirmed hit: target 700 ms at p95 from the onset of the word. Open question 1.

### Where each layer runs, by brain option

| Layer | MaiPai Agent (hosted brain, kit on) | Local Mini | Own | Home |
|---|---|---|---|---|
| Gates 1 to 3 | Self and armed on the body. No source class, no speaker | Body, plus face box and chip flag | Same as Mini | Source class and speaker from Home |
| Layer 0 guard | Only if the host can read microphone audio next to the app (unknown; slice SC8). If not, none | Spotter on the body if the CM4 cost passes (unverified), else on the nearby computer's stream | Same as Mini | Same; the hub stream is the fallback |
| Layer 1 grammar | The kit, on the journal line `role=user content=...` (Pollen's hosted transcript, after the final text, so it arrives about when the reply starts) | Host, on the speech engine's partials | Host, on the user's engine | Host or Home's turn route, same registry and fixtures |
| Layer 2 judge | None. The grammar must be conservative: whole form only | The local model, as a tool | The user's model, as a tool | Home's chat or `judge` role, as a tool |
| Handlers | Body only: `interrupt` on the settings page (port 7860), `stop_sound`, volume held at 0, the kit's sleep path, `language.set` (restarts the session) | Host handlers | Host handlers | Host and Home handlers (memory, calls, forget) |
| Tiers allowed | Commands whose handler is on the body: stop, quiet, volume, sleep, language. Not forget, calls or anything needing a speaker. The rest stay with the app's own model (C23, C31) | All | All | All |

**Stock without a modifiable app.** The body cannot change the app's prompt or tools. It can read the transcript from the journal after the service finishes it, and it can do three things: gate the output (volume held at 0 and `stop_sound` through the daemon), ask the app to stop talking (`interrupt` over the settings RPC on port 7860), and set the volume. So Stock gets a layer 1 grammar with no judge and no layer 0 guard, and its tier 0 and quiet actions arrive late: first audio can follow the final transcript within 8 to 945 ms after final transcript on 13 turns (S05; median 57 ms) (unmeasured, the quiet design's "leak window"). Stock's own barge-in still stops the voice when a person talks over it (C04), which covers a spoken "stop" mid-reply.

The first robot slice, shared with attention and duplex, measures a second audio reader on the processed channel while the app talks, including CPU and memory. A layer 0 guard in MaiPai Agent with hosted brain and kit needs this reader. MaiPai Agent's wake listener holds the sound card before the app starts and the card is shared (MaiPai Agent design lessons, item 4), so whether a second reader works while the app runs is the first thing slice SC8 measures. Stock has no MaiPai behavior. If the second reader fails, MaiPai Agent with hosted brain and kit keeps the journal path and the dashboard warns that commands act after reply audio starts.

Stock has no MaiPai command behavior. Pollen may handle its own prompts and tools; those remain outside the MaiPai command registry. The registry marks them `owner: brain` and the dashboard shows them as observed, not controlled.

## 5. Barge-in: stopping mid-sentence

Barge-in is the tier 0 path with the harder inputs: a robot talking, a person talking over it, and a room full of other sound.

### The three stages

1. **Duck on onset.** Voice detector hit (threshold 0.75 to start, 0.6 to hold, 160 ms minimum, the lessons-learned values for this robot, LT7). Playback to 25%. Cheap, reversible, command-agnostic.
2. **Confirm.** Within 600 ms a spotter hit plus a transcript match on the closed list, or at least one addressed word group (the speaker facing the robot, or the wake word). Confirmed: flush the speaker queue, raise the epoch, report `stopped`, and tell a realtime server to truncate at the played sample.
3. **Resume.** No confirmation by 600 ms: restore the gain over 200 ms and report `resumed_noise`, `resumed_reaction` or `resumed_echo`. Same as Home's 0.4 s resume and 1.5 s maximum pause.

Each unconfirmed duck uses a budget: two per 10 s, as Home's reply pause does. After that the robot stops ducking for 30 s. A TV or a noisy room can then not mute the robot, and a spoken "stop" still works, because stage 2 can flush on its own evidence without a prior duck.

### Cases

| Case | What the robot hears | Result |
|---|---|---|
| "Stop." from the person it was talking to | Onset, spotter hit, one-word transcript | Duck, confirm, flush |
| "Stop" with a cough first | Cough: below 160 ms of voiced speech, or no word | No duck, or duck and resume |
| A knock on the head or table | Impulse, no speech | Nothing; knocks never duck (C05 and the 160 ms floor) |
| The person turns and talks to someone else, a full sentence | Onset, no spotter hit, no wake word, no facing | Duck, then resume at 600 ms; the reply continues |
| "Stop" said to a child, robot talking | Spotter hit, same room | Flush. The cost is one lost reply; the child can say "go on" |
| A TV says "stop" while the robot speaks | Hit, source class playback | Duck allowed, flush refused, resume |
| A TV says "Reachy, stop" (wake word on the TV) | Wake word from playback | Dropped by the source gate (people design, case 10) |
| Echo of the robot's own "stop" in its reply | Gate 1 | Dropped |
| Alarm or timer ringing | Armed by the alarm | The stop word goes to the alarm handler (already tested in `host/tests/test_alarm_wiring.py`) |
| "Stop, stop, stop" | Repeat | Strong evidence; flush at the first confirmed hit |

### The minimum-words problem

Pollen's realtime server has a server option, `min_interruption_words`, which keeps a cough from interrupting a reply (code read in the [local blog guidance](pollen-local-blog-guidance.md), row R19; default off). Lessons LT7 advise setting it to 1. Other stacks have the same idea: LiveKit's `min_words` (default 0, with `min_duration` 0.5 s and a 2 s false-interruption timeout that resumes the reply) and Pipecat's minimum-words start strategy, which applies only while the bot speaks (section 10). At two words or more every one of them dismisses a one-word "stop". At one word a cough that the recognizer renders as "uh" passes.

The design decision: **the body owns one-word interruption; the server option stays where it protects against noise.** Specifically:

- The body's guard cancels and truncates by itself when stage 2 confirms: it sends `response.cancel` and `conversation.item.truncate` with the played sample count, as the OpenAI WebSocket flow requires (section 10). It does not wait for the server to decide.
- The server's own interruption stays on a conservative setting (two or more words, or its default). If the server dismisses the one-word interruption, nothing is lost: the body already cut the audio and stopped the response.
- The body does not send `response.cancel` on every server `speech_started`. That is what lets a cough or a TV swallow a reply (LT7).
- Smart Turn or a semantic end-of-turn model may judge "quiet" an incomplete turn and wait. Tier 0 does not use end-of-turn at all, so it does not suffer the wait.

## 6. The shared command registry

One table, defined once in commons `spec` and read by every feature on every brain. Quiet mode, language switching, sleep, forget, call mode and brain-level commands add rows; none adds its own matcher.

### Record shape (proposal)

```json
{
  "id": "quiet.start",
  "feature": "quiet_mode",
  "tier": 1,
  "tier_by_slot": { "duration": { "over": "10m", "tier": 2 } },
  "armed_when": ["mode != quiet"],
  "phrases": {
    "en": {
      "whole": ["be quiet", "quiet please"],
      "head": ["be quiet for {duration}", "quiet for {duration}"],
      "guards": ["quiet time", "quiet down there", "the quiet"]
    },
    "es": { "whole": ["silencio"], "head": ["silencio por {duration}"], "guards": [] }
  },
  "slots": { "duration": { "type": "duration", "default": "ladder", "max": "12h" } },
  "sources": ["room"],
  "policy": { "addressed_by": ["wake", "window", "active"], "adult": "none", "confirm": "when_unsure" },
  "undo": { "phrases": ["not you", "keep going"], "seconds": 20 },
  "escalate": { "from": "stop.speech", "count": 2, "within_s": 300 },
  "handler": "body:quiet.start",
  "brain": { "stock": "unsupported", "mini": "ok", "own": "ok", "home": "ok" },
  "owner": { "phrases": "add_remove", "tier": "raise_only", "enabled": true }
}
```

Fields:

| Field | Meaning |
|---|---|
| `id`, `feature` | Dotted id and the feature that owns the handler |
| `tier` | 0 to 3, or `page` for the page-only class. A brain may override it (`tier_by_brain`) |
| `armed_when` | Preconditions the body and host can read: `robot_speaking`, `robot_active_within_s:6`, `alarm_ringing`, `mode != X`, `language != X` |
| `phrases.<lang>.whole` | The command as the whole utterance |
| `phrases.<lang>.head` | The command at the head with named slots |
| `phrases.<lang>.guards` | Known noun and idiom uses that veto a match ("bus stop", "quiet time") |
| `slots` | Typed values with a default and a maximum |
| `sources` | `room`, `call`, or both. Never `playback` above tier 0 |
| `tier_by_slot` | A slot value that raises the tier |
| `policy` | Rungs that count as addressing (`addressed_by`: any of `wake`, `window`, `active`; empty for tier 0), adult rule, confirmation rule (`never`, `when_unsure`, `always`) |
| `escalate` | A repeat of another command that counts as this one |
| `undo` | Phrases and seconds (20 s for a hush, as in the quiet design) |
| `handler` | `body:`, `host:`, `home:` or `brain:`; the arbiter calls it and nothing else does |
| `brain` | `ok`, `observe`, `unsupported` per brain option |
| `owner` | What the household may edit |

### Starting rows

| Id | Tier | Armed when | English phrases | Handler | Undo |
|---|---|---|---|---|---|
| `stop.speech` | 0 | robot speaking or moving, alarm, offer | stop, stop it, wait, hold on, okay okay, cancel, never mind | body | The reply resumes if unconfirmed |
| `quiet.start` | 1, or 2 by duration | mode is not quiet; robot active within 6 s, or addressed | be quiet, quiet please, shh, hush, enough, stop talking, be quiet for {duration} | body | not you, keep going (20 s) |
| `quiet.end` | 1 | mode is quiet | you can talk now, talk to me, go ahead and talk | body | Back to quiet |
| `safety.distress` | safety | any | help, I'm hurt, call for help | body, then brain | None |
| `volume.step` | 1 | volume change possible | quieter, louder, turn it down, turn it up | body | The opposite phrase |
| `language.switch` | 1 (2 on Stock, which has no MaiPai registry) | language differs | speak {language}, switch to {language}, let's use {language} | host | "back to {language}" |
| `language.default` | 2 | auto mode off, or default differs | use {language} from now on | host | Previous default, 30 s |
| `listen.stop` | 2 | listening | stop listening | body | listen again (local, no wake word) |
| `sleep.start` | 2 | awake | go to sleep, good night | body | Wake word |
| `call.join` | 2 | a screen is in `call_suspected` or playback | join the call | host and Home | end the call |
| `call.end` | 1 | call on | the call is over, leave the call | host and Home | join the call |
| `forget.last` | 2 | a prior turn exists | forget that | Home | None after the ledger entry; ask first when unsure |
| `forget.me` | 3 | a bound identity | forget me | Home | None. Confirm by question |
| `forget.all` | 3 | admin | forget everyone | Home | None. Confirm by question and adult |
| `brain.switch`, `reset.factory` | page | any | change your brain, factory reset | page | None |

Spanish rows show why phrase lists need a per-language owner. "Para" is the command for stop and also the preposition "for", so it is whole-utterance only and needs a native review. "Basta" and "silencio" are safer. The same applies to English "enough" and "cancel". The registry lists them, and the fixtures decide whether they stay.

A phrase that cuts speech does two things in order. The layer 0 guard cuts the reply at once (tier 0), then layer 1 reads the whole utterance and decides the state change (tier 1 or 2). A mention such as "shh, honey" to a baby therefore costs a duck and a resume, and starts no quiet.

### How quiet mode uses the registry

The quiet design builds its own grammar and context gate in MaiPai Agent (slices Q1 and Q3) and proposes lifting the core into commons. This page asks that the two meet in one format. The mapping:

| Quiet design | Registry |
|---|---|
| Class A command and class B request with detail | `quiet.start`, whole and head forms; B's duration is the `duration` slot |
| Class C interrupt only | `stop.speech`, with `escalate` to `quiet.start` |
| Class D hint ("I need some quiet time") | No row. It is a guard on `quiet.start`; result `pass`, and the brain may offer quiet through its tool |
| Class E resume | `quiet.end` |
| Class F undo | The `undo` field of `quiet.start` (20 s) |
| Class G distress | `safety.distress` |
| Context gate (robot active within 6 s, wake word, follow-up window, brain tool call) | Gate 3 plus the addressing rungs `active`, `wake`, `window`; the tool call is layer 2 |
| Whole utterance after filler, at most 8 words | `whole` and `head` forms, with `max_words` 8 for head forms and 4 for tier 0 |
| Negative cases table | The `guards` lists and the question frame, as fixtures |
| Log with no transcript | Section 7 |

Q1 does not wait for SC1. It writes its phrases in the record shape above, so the data moves to commons unchanged and only the loader differs.

### How languages plug in

The [language switching design](language-switching-design.md) owns which languages exist, their voices and their automatic switching. It supplies `language.switch` and `language.default` as rows, with `{language}` taken from its allowed list. The registry owns matching and policy. Three consequences:

- The matcher checks phrases from every enabled language, not only the current one. "Habla en inglés" must work while the engine listens in Spanish, and "switch to Spanish" while it listens in English.
- The speech engine may mis-hear a command from another language. A confirmed language command lowers the engine's language bias for the next 10 s so the slot parses.
- Each enabled language adds its spotter list and guards. A language that is off loads nothing, as the repository rules require for an optional feature.

### What the household may edit

| Edit | Allowed | Check before saving |
|---|---|---|
| Add a phrase | Yes, tiers 0 to 2 | Run the phrase over the bundled everyday-speech corpus and show the hits per hour of conversation; refuse above a limit |
| Remove a phrase | Yes | None |
| Turn a command off | Yes, except `stop.speech` and the exit phrases | A warning |
| Raise a tier | Yes | None |
| Lower a tier or remove a policy | No | n/a |
| Household "when I say X, do Y" | Yes, as registry rows at tier 1, whole form only, with Home's existing role floor | Same corpus check |

## 7. Controls and visibility

A page the household can read in a minute, in the shared dashboard (commons, behind `when_supported`), so every bot can show it.

**Commands list.** One row per command: what it does, the phrases, the tier in plain words (instant, light, lasting, sensitive), who may use it, a switch. A "Try it" line shows what the robot heard and what it decided, without running the handler.

**Recent decisions.** The last 50 decisions:

| Column | Example |
|---|---|
| Time | 10:42 |
| Command | `quiet.start` |
| Decision | acted, acted with undo, asked, answered as talk, ignored |
| Why | acted: said "Reachy" and the whole phrase. Ignored: part of a longer sentence. Ignored: heard from a speaker, not a person. Asked: no wake word |
| Latency | 640 ms to full stop |
| Feedback | "This was a command" and "This was not a command" buttons |

A spoken correction ("no, I did not mean that", "undo") calls the undo handler and records a false accept.

**Cues.** An accepted tier 1 to 3 command gets a short cue or an eye pattern. An ask gets a rising cue and the question. A decision to ignore makes no sound, so the robot does not announce every mention.

### Privacy of the log

The log holds speech from people who never agreed to be recorded: guests, children, the TV, callers on speaker. The org privacy rules and the [local blog guidance](pollen-local-blog-guidance.md) (row R27, content-free logs) apply.

- **Default: no words.** A row stores the command id, the decision, the reason codes, the evidence flags (wake word, form, source class, facing, armed), the timing and the language. No transcript, no audio.
- **Tuning capture.** An adult can turn on capture for a bounded time (default 1 hour, then it turns itself off, a banner shows while on). It keeps at most the six words around the command word, on the host only, for 7 days, then deletes. It is never sent out, never in a backup, never from a source classed as a child, a call or playback unless an adult chose it.
- **Delete.** One button deletes every row and every capture. Switching a person's recognition off removes rows tied to that person.
- **Labels without text.** The feedback buttons store a label against the row id. A label alone helps threshold tuning, because the evidence flags are already there.

## 8. Metrics and fixtures

### Metrics

| Metric | Definition | Starting target |
|---|---|---|
| False accepts per hour, TV and talk | Executed commands per hour of audio with no true command in it, split by tier | Tier 0: at most 2 an hour while armed. Tier 1: 0.2. Tier 2: 0.05. Tier 3: 0 executed without confirmation |
| Unconfirmed ducks per hour | Ducks that resume | At most 6 an hour |
| False rejects | True commands not acted on, by tier | Tier 0: 5% or less. Tier 1: 15%. Tier 2: 25% (an ask counts as acted on if one yes completes it) |
| Mention acted | Mention sentences that ran a command | 0 in the fixtures |
| Latency to stop | Onset of the word to gain below 25% (p95), and to flush (p95) | 300 ms and 700 ms |
| Ask rate | Asks per 100 tier 2 and 3 commands | Reported; lower is better once the false accept bar holds |
| Undo rate in the field | Acts undone within 30 s | Reported; a proxy for false accepts when no audio is kept |

The tier 0 bar matches the one false wake in 30 minutes the plan allows the wake word (`build-and-prove-plan.md`, robot-wake proof). Published references for scale: openWakeWord aims at under 0.5 false accepts an hour and under 5% false rejects, Porcupine's benchmark fixes one false alarm per 10 hours, and microWakeWord publishes no hourly figure (section 10). Those are for one wake word on one noise condition. A command set is several words with a looser context, so these bars are targets to measure, not claims.

### Fixture sets

Three sets, all stored in commons `spec` so Python and Home's TypeScript pass the same file.

1. **Transcript set (text).** JSON lines. Each row: text, language, context flags (`robot_speaking`, `mode`, `addressed`, `facing`, `source`, `speaker_adult`), the expected command id or `none`, and the expected outcome. Seeds: every row of section 1; per command, 20 true forms, 40 mentions, 20 negations and quotations, 10 noun uses. Languages: English, Spanish, French and German first; each reviewed by a native speaker before it ships. Mention sentences come from templates and a hand-written list, not from any person's real speech.
2. **Audio set (synthesized plus owned recordings).** Each true command spoken by several synthetic voices at 3 speeds, mixed over speech, music and room noise at 20, 10 and 5 dB. Mentions in the same voices. The household's consented recordings, if an adult adds them, stay on the host.
3. **Ambient set.** Hours of television speech, conversation, a podcast and music, labeled "no command". Used only for false accepts per hour. Sources and licenses recorded beside the files, as for the wake word (`wake-word-license.md`).

### Tuning

- Fit the weights of section 2 by logistic regression on the transcript set, then lock them in the registry version. A weight change needs a new fixture run.
- Sweep the spotter threshold (0.05 to 0.40 around the 0.15 stop point) against the ambient set; choose the lowest false rejects at the hourly target.
- Report per command, not only overall, because a command like "enough" can fail alone.
- Re-run the ambient set on every spotter or phrase change. A phrase edit by the household runs the phrase check of section 6.

## 9. Build and proof plan

Crawl before walk. Slices are at most a day each, proven offline first. Naming follows the people design: a proof line starts with the check name, then `PASS` and key values.

### Where the code lives

| Half | Files |
|---|---|
| Commons proposal | `spec/schemas/spoken-command.schema.json` (the record), `spec/fixtures/spoken-commands/*.jsonl` (transcript set), capability name `spoken_commands` in `capabilities.KNOWN`, shared page in `bot-host/docs` |
| Commons code | `bot-host/src/maipai_bot_host/commands/registry.py`, `evidence.py`, `arbiter.py`, `policy.py`, `decision_log.py`; tests with a fake body |
| Body (here) | `host/maipai_body/bodies/reachy_mini/command_handlers.py` (volume through the daemon, sleep move, duck at the audio sink), `stock_gate.py` (interrupt through the settings RPC, output gating), a `[commands]` section in `host/robot.example.toml`, `scripts/verify-commands.sh` |
| Brain, Home | `HOME/forgetCommand.ts` and `HOME/commands.ts` move behind the registry; the turn route calls the shared arbiter and shares the fixtures |
| Brain, Mini and Own | The host's arbiter and the model tool |

### Slices

| Slice | Builds | Half | Proof line | Failure signal |
|---|---|---|---|---|
| SC1 | The registry loader and a transcript-layer arbiter with the tier policy on a fake body. No audio, no model. Rows for stop, quiet, volume, language, sleep, forget me | Commons | `commands-arbiter: PASS true_acted>=0.95 mention_acted=0 tier3_without_confirm=0 not_armed_acted=0` on the seed fixtures | A mention runs a handler |
| SC2 | The transcript fixture set at full size, four languages, and the phrase-check tool. Weights fitted; the fit and the fixture version recorded | Commons | `commands-fixtures: PASS rows>=1500 languages=4 mention_acted_per_1000<=1 true_missed<=0.05` | Mentions acted above the bar |
| SC3 | The body path on the fake body: the arbiter replaces `is_stop_phrase`, the ask flow with a scripted yes, the undo timer, the decision log without words | Here, commons | `commands-run-loop: PASS stop_flushed=1 ask_declined_no_effect=1 log_has_text=0` | The log holds text |
| SC4 | Layer 0 offline: spotter plus onset duck on synthesized audio and the ambient set, measured in audio time. CPU on the bench machine now; the CM4 figure waits for the robot | Here | `commands-guard: PASS fa_per_hour<=2 fr<=0.10 duck_p95_ms<=300 flush_p95_ms<=700` | Over a bar; the bar moves only with an owner decision |
| SC5 | The duck, confirm, resume controller with the budget, driven by a recorded realtime server event log; cancel and truncate on confirm only | Here | `commands-barge: PASS confirmed_flush=1 noise_resumes=1 tv_flush=0 budget_held=1` | A flush from playback |
| SC6 | The judge as a tool: `run_command` offered to a fake model, then a real small model on the fixture set; the handler refuses tiers 2 and 3 below the bar | Commons, Home | `commands-judge: PASS embedded_acted=0 refused_below_bar=1 extra_calls=0` | A model call runs a tier 3 command |
| SC7 | The dashboard page, decision log view, feedback buttons, tuning capture with auto-off and delete | Commons, here | `commands-page: PASS list=1 rows=50 capture_off_after=3600 delete_all=1` plus a judged screenshot | Text stored with capture off |
| SC8 | MaiPai Agent hosted-brain kit gate, owner-attended: qualify a second reader and journal fallback | Here | `commands-hosted-kit: PASS second_reader=1 journal_to_silence_ms<=900` or `second_reader=0` with the late-action label | An app crash or an eyes board freeze |
| SC9 | On-robot proof: 20 stops at 1 m, 10 knocks, 30 minutes of television; the CM4 CPU and memory of the guard | Here | `commands-robot: PASS stops>=18 knock_ducks=0 tv_false_stops<=1 cpu<=25%` | Over the bar; a robot run is needed before any claim |

SC1 and SC2 run in commons first because the arbiter is bot-neutral. Home's TypeScript implementation is a later slice in the Home repository and must pass the SC2 fixtures unchanged.

### Open questions for the owner

1. **Is the stop target acceptable?** Audible reduction in about 300 ms, full stop at about 700 ms (p95), given the 320 ms spotter chunk. A faster flush means flushing on duck alone and accepting more false stops.
2. **Forget me: confirm by question, or act and write the ledger?** This page recommends the question, with a repeat of the phrase counting as yes.
3. **Wake-word-free commands beyond tier 0.** This page allows them only inside an open conversation with facing, and for tier 1. Allow that, or require the wake word for all tier 1 and up?
4. **Children and other tier 2 commands.** Quiet follows the quiet design (a child may start it, capped at one hour). Should a child also be able to put the robot to sleep or stop its listening, or only an adult?
5. **Tuning capture.** Is one hour, six words, seven days, host only acceptable?
6. **Stock.** If a second audio reader does not work, accept that Stock commands act only after the reply starts, and say so on the dashboard?
7. **Asking.** An ask is a spoken question that a TV can interrupt and a guest can hear. Ask by voice, or show the question on the page and the eyes and stay silent?

## 10. Research notes

Read on 2026-12-11. **read** means a helper agent fetched the page and its reader summarizes, so a number may be paraphrased. **snippet** means a search result only. **not found** means a search failed to find a source. Nothing was run. Home code in section 1 was read directly.

| Topic | Finding | Mark | Use here |
|---|---|---|---|
| Device-directed speech, Apple | A multimodal model on audio, the recognizer's first guess and decoder signals reaches 7.45% EER (CLAP encoder) and 7.95% (Whisper encoder), and 6.53% with a 1.5B language model; decoder signals alone give 28.1%: [Wagner et al. 2024](https://arxiv.org/abs/2403.14438) | read | Even large models stay near 5% to 9%: lower the cost of an error instead |
| | A resource-light variant gets 8.23% EER: [arXiv 2312.03632](https://arxiv.org/abs/2312.03632). Prosody features cut false accepts by up to 8.5%: [arXiv 2310.15261](https://arxiv.org/abs/2310.15261) | read | Prosody is a weak, optional signal |
| | A follow-up model that sees the first query cuts false alarms 20% to 40% at a fixed 10% false reject: [Apple research page](https://machinelearning.apple.com/research/device-directed) | read | Context from the last turn is worth more than the utterance alone |
| Device-directed speech, the voice assistant | EER of 20.1% from text alone, 10.9% from acoustics, 9.3% from decoder features, 5.2% combined, built to allow follow-up without the wake word: [Mallidi et al. 2018](https://arxiv.org/abs/1808.02504) | read, abstract | A text-only arbiter needs addressing and arming around it |
| | Implicit echo cancellation cut false rejects 56% for device-directed detection during playback: [Cornell et al. 2022](https://arxiv.org/abs/2111.10639) | read, abstract | Speech over the robot's own playback is the hard case and worth testing separately |
| Google | Look and Talk fuses face match, proximity, gaze, lip-audio matching, then voice match and intent filters; it publishes no false accept or reject rate: [Google Research blog](https://research.google/blog/look-and-talk-natural-conversations-with-google-assistant/). Quick phrases skip "Hey Google" for chosen commands, opt-in per phrase and gated by Voice Match: [Google I/O 2022 post](https://blog.google/products/assistant/assistant-io-2022/) | read | Wake-word-free commands are opt-in and per phrase in shipping products |
| Bare "stop" in shipping products | Google's "Simple Stop" ends a ringing timer, alarm or music without "Hey Google" on some speakers: [Google Assistant community thread](https://support.google.com/assistant/thread/5822719/just-say-“stop”-to-turn-off-your-timer-or-alarm?hl=en). Users report it stopped working after an update: [Nest community thread](https://www.googlenestcommunity.com/t5/Home-Automation/Direct-quot-Stop-quot-Command-without-quot-Ok-Hey-Google-quot-do-not-work/m-p/239805). Both found by the quiet mode design. the voice assistant and Siri: not found | snippet; not found | Bare stop works only while something plays or rings, and is fragile: arming plus a fixture that catches regressions |
| Interruption by intent | An interruption handler that sorts interruptions by intent handled 104 of 111 (93.69%) in a study of 21 people: [Cao et al.](https://arxiv.org/abs/2501.01568) | read, abstract (via the quiet mode design) | Directed yielding is judged by intent, not by the word |
| Realtime servers | OpenAI `server_vad` has `threshold`, `prefix_padding_ms`, `silence_duration_ms`; `semantic_vad` has `eagerness`; `interrupt_response` and `create_response` can be turned off for manual control: [OpenAI realtime VAD guide](https://platform.openai.com/docs/guides/realtime-vad). Over WebSocket the client stops playback on `speech_started` and sends `conversation.item.truncate` with `audio_end_ms`: [OpenAI realtime conversations guide](https://developers.openai.com/api/docs/guides/realtime-conversations) | read | Body owns stop and truncate |
| | LiveKit: `interruption.min_duration` 0.5 s, `min_words` 0, `false_interruption_timeout` 2.0 s, `resume_false_interruption` true; an adaptive mode filters backchannel such as "uh-huh", no accuracy published: [LiveKit turns](https://docs.livekit.io/agents/logic/turns.md), [adaptive interruption](https://docs.livekit.io/agents/logic/turns/adaptive-interruption-handling.md) | read | Pause and resume is the industry pattern |
| | Pipecat replaced its minimum-words strategy with one that applies only while the bot speaks: [Pipecat user turn strategies](https://docs.pipecat.ai/api-reference/server/utilities/turn-management/user-turn-strategies). Smart Turn v3: 8 MB, 12.6 ms on a server CPU, 94.31% English accuracy: [Daily announcement](https://www.daily.co/blog/announcing-smart-turn-v3-with-cpu-inference-in-just-12ms/) | read | Minimum words is a start rule; a one-word command needs its own path |
| | Pollen's server: `min_interruption_words` default off; 384 ms of speech before barge-in; duck at 25%: [local blog guidance](pollen-local-blog-guidance.md) | code read, earlier session | The minimum-words problem |
| Keyword spotting | sherpa-onnx spotting is a small recognizer restricted to a keyword list, with a per-keyword boost and trigger threshold (defaults 1.0 and 0.25): [sherpa-onnx keyword spotting](https://k2-fsa.github.io/sherpa/onnx/kws/index.html). No false-accept figure published | read | Layer 0 engine already in the pin |
| | Porcupine benchmark fixes one false alarm per 10 hours at 10 dB SNR with background speech; miss rates only in charts: [Picovoice benchmark](https://picovoice.ai/docs/benchmark/wake-word/). openWakeWord targets under 0.5 false accepts an hour and under 5% false rejects, default threshold 0.5: [openWakeWord](https://github.com/dscripka/openWakeWord). microWakeWord publishes no hourly rate: [microWakeWord](https://github.com/kahrendt/microWakeWord) | read | Scale for the target table, for one wake word |
| | Rhino takes a context grammar and returns "not understood" for out-of-grammar speech; the vendor claims over 99% clean and 97% at 9 dB SNR, no false-accept figure: [Rhino FAQ](https://picovoice.ai/docs/faq/rhino/). Vosk grammar mode may return `[unk]` for other speech: [Vosk API](https://github.com/alphacep/vosk-api). whisper.cpp guided mode classifies into a command list, no accuracy published: [whisper.cpp command example](https://github.com/ggml-org/whisper.cpp/tree/master/examples/command) | read | Grammar rejection of everything else is the property layer 1 needs; none gives a mention-versus-command answer |
| | Speech Commands has "stop" and "no" among 10 target words; baseline 88.2% top-one, no per-class figure found: [Warden 2018](https://arxiv.org/abs/1804.03209) | read | Confusable pairs exist: put the sound-alikes in the ambient and near-miss sets |
| Addressee in robots | Gaze and body pose for addressee estimation on a robot reach F1 of about 75%: [iCub study](https://arxiv.org/abs/2311.05334). Audio only 0.86 and with a camera 0.95 on a private set: [arXiv 2604.08412](https://arxiv.org/abs/2604.08412). A general vision model is barely above chance: [arXiv 2501.16643](https://arxiv.org/abs/2501.16643). Head pose beats acoustic cues in an older study: [Katzenmaier et al. 2004](https://doi.org/10.1145/1027933.1027959) | read; the last snippet | Facing helps and is imperfect: a weight, not a gate |
| Confirmation by risk | OpenAI's realtime prompting guide: no confirmation for lookups, confirm account changes, confirm irreversible actions explicitly: [OpenAI realtime prompting](https://developers.openai.com/api/docs/guides/realtime-models-prompting.md). Google warns shared devices can expose linked services to other voices: [Voice Match help](https://support.google.com/googlenest/answer/7342711) | read | The tier policy |
| Repo | Stop list, closed spotter, unmute phrase, Home pause and resume, Home forget grammar | read in code | Section 1 |

What the research does not give: a published false accept rate for a command word inside ordinary speech, on any platform. The fixtures in section 8 are how we get ours.
