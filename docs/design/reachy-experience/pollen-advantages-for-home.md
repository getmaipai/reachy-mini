---
title: "Pollen's speed and quality techniques, and what Home takes from each"
type: explanation
audience: developer
---
# Pollen's speed and quality techniques, and what Home takes from each

Of 12 Pollen techniques, Home adopts 5, adapts 5 and keeps its own way on 2, because Home must never be slower or poorer than stock. No Home latency is measured yet.

> **Not available yet.** A design for MaiPai Local with the MaiPai Home brain. Untested on a robot.

Sources: [stock conversation](../../dev/stock-robot/conversation.md), [Pollen guidance](pollen-local-blog-guidance.md), [Stack backlog](stack-model-backlog.md). The Home repository was unreadable, so Home facts are second hand.

## Verdict for each technique

Owners: Stack (models, API), Home (logic), Bot (thin body half).

| Technique | Pollen: where, measured | Home today, gap, owner, one-day proof |
|---|---|---|
| 1 Protocol. **ADAPT** | OpenAI Realtime subset at `/v1/realtime`, 18 events plus `truncate` | No realtime route. Stack builds SM17; extra fields go in commons `spec`. Proof: replayed event log passes session, barge-in, tool call |
| 2 Stage timing. **ADOPT** | `response.done` metadata: `vad_decision_s`, `stt_s`, `llm_s`, `tts_ttfa_s`, `e2e_s`, `hold_s`, `smart_status` (values unread) | Body-only stamps. Stack emits the same names, Home logs them. Proof: all fields present; P50, P95 `e2e_s` over 20 turns |
| 3 Hold, smart status. **ADOPT** | Soft end at 32 ms; STT and LLM start at once; reply held 1,000 ms; speech inside reopens. Smart Turn holds up to 2,000 ms. Hosted P50 1.13 s = 1.00 hold + 0.13 TTS | `speculation.ts` early start, `sttSession.ts` endpointing; robot values unmeasured. Home sets 32 and 1,000 ms. Proof: `replay_endpoint.py --gaps 0.3,0.5,0.7`, no cut at 0.5 s, median `hold_s` at most 1.0 |
| 4 Paced chunks. **ADOPT** | 20 ms chunks, 0.1 s ahead, epoch number drops stale audio | Host gets whole reply text first. Bot paces and flushes; Home stamps chunks. Proof: `robot-tts`, no gap over 150 ms, flush within 200 ms |
| 5 Local Silero, duck. **ADAPT** | Listening 0.5; speaking start 0.6, hold 0.45, duck to 25%, server confirms. Server alone needs 384 ms | Hub Silero in `sttSession.ts`. Bot ducks, Home confirms. Ours: 0.75 and 0.6, since knocks duck at stock values. Proof: `conduct-turns`, duck within 100 ms, 0 on 10 knocks |
| 6 `min_interruption_words`. **KEEP OURS** | Server option, off; 2 or more dismisses "stop" | Pause, confirm, resume (`interruptedReply.ts`) covers coughs and one-word stops. Add `truncate`. Proof: `commands-barge`, TV flush 0 |
| 7 Streaming TTS. **ADOPT** | First audio 130 ms P50 hosted. A 3-sentence batch delayed it; 1 gave 0.86 s (third-party) | Per-sentence route, no first-audio figure. Stack streams, Home starts at first sentence end. Proof: `tts_ttfa_s` P50 over 20 sentences |
| 8 Prompt, tools, LLM. **ADAPT** | Prompt 4,397 tokens, tools 3,262 (`dance` 633). Thinking costs 1.45 s against 0.29 s (third-party) | `prefixPrewarm.ts`; no reasoning-off setting found. Home: stable prefix, `dance` as a name list, reasoning off, silent warm request. Proof: second turn at least 90% cached (proposed) |
| 9 Tools, gestures. **ADAPT** | 17 local plus 4 cloud tools. MiniLM gesture 62 and 97 ms on the CM4, 118 MB | No tool registry. Adopt 17, drop 4 cloud tools, run the classifier on the host. Proof: `conduct-tools` 11 of 12, `gesture-latency` p95 100 ms |
| 10 Warm-up. **ADOPT** | 1.6 s imports overlap connect; wake to talk 10 to 17 s | Warm-up code, no engine status (SM01). Stack adds a warm route. Proof: engines loaded before turn one; cold 275 against warm 53 ms (third-party) |
| 11 Language auto. **KEEP OURS** | Service picks; ten offered; a switch restarts the session; "Speak only X" line | Home policy, no restart. Take only the line and a capability list. Proof: `conduct-language --brain home` |
| 12 Voice binding. **ADAPT** | 16 personalities, nine fixed voices bound to personality | `voiceLibrary.ts`. Stack serves nine voices on GPU or Apple Silicon (license unread). Proof: audio hash differs per voice |

## Five biggest wins, ranked

1. **End-of-turn wait (row 3).** Largest block: 1.00 of 1.13 s hosted, 1.8 of 4 s on a Mac mini.
2. **First sentence, streamed (rows 4, 7).** Batching delayed first audio.
3. **Reasoning off, warm cached prefix (rows 8, 10).** Thinking tokens are silence.
4. **Duck on the body, truncate on flush (rows 5, 6).** Cutoff otherwise lags 384 ms.
5. **Per-turn stage record (row 2).** Without it no other win is provable.

## Latency, measured only

| Measure | Stock | Local Mini | Home |
|---|---|---|---|
| Last speech to first audio, P50; P95 | 1.13 s; 1.19 s (hosted fleet, authors' logs) | Unknown; 0.86 s on a third-party GPU build | Unknown |
| After final transcript, median | 57 ms (13 turns, our robot) | Unknown | Unknown |

The 1.5 s Home median is a plan, not a measurement.
