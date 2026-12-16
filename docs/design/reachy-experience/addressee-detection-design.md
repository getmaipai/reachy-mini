---
title: "Addressee detection: how Reachy decides that speech is meant for it"
type: explanation
audience: developer
---
Home scores utterances and uses a model only for ambiguous cases. Nothing is built.

> **Not available yet.** A design for MaiPai Local with the MaiPai Home brain. Untested on a robot.

## Who owns what

- **Stack:** serves the `judge` model and a face-pose route that returns face yaw from camera frames ([backlog](stack-model-backlog.md): schema output, pinned cache, SM03; face pose is new).
- **Home:** signals, score, decision and log, as a turn hook after the [source gate](people-and-sources-design.md). It matches faces to the speaker by bearing.
- **Robot:** runs local voice detection and stop spotting, sends bearing and enabled face boxes only; plays the ask gesture. No continuous frame stream.

Face yaw differs from sound bearing. Without enabled visual evidence, signal 3 is absent. This replaces HF05 and feeds the [command arbiter](spoken-commands-design.md).

## Signals and the score

Weights are unverified. The largest of signals 1 to 3 counts in full, each other 0.05.

1. Name, +0.80: wake word or nickname in the first three words; mid-sentence +0.35.
2. Follow-up window, +0.65: the robot spoke within 8 s, same speaker.
3. Facing, +0.30: face yaw 30 degrees or less. Over 60 is -0.20.
4. Question or imperative to "you", +0.20: grammar.
5. Topical link, +0.15: embedding match to recent turns or memory; a known voice adds 0.10.
6. Humans talking, -0.35: two other voices alternate within 2 s, or another household name.
7. Media doubt, -0.25: media score `M` of 0.3 to 0.7; above is dropped upstream.

Each decision logs: `addr S=0.50 mode=default decision=answer reasons=name+0.80,facing+0.05,humans-0.35 judge=yes`.

Default mode: `S` of 0.85 or more answers, 0.15 or less stays quiet, between goes to the judge:
- `yes` with `S` of 0.40 or more: answer. `yes` below 0.40: ask.
- `unsure`, bad JSON, timeout, or no `judge` role (p16): ask.
- `no`: stay quiet.

[Quiet mode](quiet-mode-design.md) answers at 0.80 by nod or caption; call mode at 0.70, with the name or window. Both skip the judge and ask by tilt only.

## Eight situations

| Situation | `S` | Decision (signals) |
|---|---|---|
| "Reachy, what's the weather?" facing it | 1.00 | Answer (1, 3, 4) |
| "And tomorrow?" 3 s after a reply | 0.85 | Answer (2, 3, 5) |
| Two people chat, "did you call Mom?" | 0 | Quiet (4, 6) |
| "Dad, where are the keys?" | 0 | Quiet (6) |
| News anchor, no face in the room | none | Quiet (gate) |
| TV line "Reachy, run" | none | Quiet (gate) |
| Alone, face not visible, "what time is it?" | 0.20 | Judge yes, under 0.40: ask (4) |
| Quiet mode, "Reachy, are you there?" | 0.80 | Nod only (1) |

The ask is a head tilt, then "Talking to me?"

## One model call or signals

Signals alone cannot resolve every indirect address. A model on every turn adds a call each time.

**Recommendation: hybrid.** Signals settle clear cases; the `judge` role (Qwen3 4B, p32 and up, thinking off; fit unverified) rules on the middle. Prompt: cached rules, then JSON facts (transcript, last three turns, memory line, facing, time since the robot spoke, `S`). Output: `{"addressed":"yes|no|unsure","cue":"name|question|topic|humans|media|other","reason":"12 words or fewer"}`. Complete-JSON latency is unmeasured; AD5a sets the budget, inside the 1 s turn-end grace.

## Offline behavior, Stock and privacy

When Home is unreachable, local duck and stop remain available. Addressing falls back to wake word and the follow-up window; the middle band produces a silent tilt because Stack judge availability has not been verified. Stock has no MaiPai behavior. Camera off removes face boxes; microphone off disables voice resume. The design sends enabled face boxes and utterance evidence to paired Home, keeps no raw audio, and retains only decision metadata under the cited Home retention policy.

## Build slices

Fixtures: `news`, `two-people`, `name-call`, `tv-drama`.

- AD1, Home: scoring, log line. Proof: the table as a test.
- AD2, Home: hook, modes. Proof: `news=0 tv_drama=0 two_people=0 name_call=1`.
- AD3, Home: alternation rule, topical link. Proof: scripted timings, canned turns.
- AD4, Home: judge call. Proof: bad JSON and timeout both produce a silent tilt until the Stack role and model are verified.
- AD5a, Stack, Home: 40 scripted utterances. Proof: p50 and p95 latency report.
- AD5b, Home: same 40, judge against signals alone. Proof: accuracy report.
- AD6a, Robot: the flags and frames, ask gesture. Proof: fake body, silent in quiet.
- AD6b, Stack: face-pose route. Proof: yaw within 10 degrees on three photos.
- AD6c, Home: yaw to signal 3. Proof: canned yaw.

**Needs a human:** recording real `two-people` and `name-call` audio; AD6a on a physical robot (a fake body does not prove the tilt); setting bars after AD5.
