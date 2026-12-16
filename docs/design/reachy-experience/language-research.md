---
title: "Spoken language identification research"
type: reference
audience: developer
summary: "Research notes compare language detection methods and define one bench to choose a candidate for Reachy."
---

No short-clip result settles this choice. The bench compares Whisper `detect_language` with VoxLingua107 ECAPA on the same household fixtures. No lead model is selected before results.

## Product evidence

Products commonly use a small language list, decide per utterance and expose manual override. Google documents limits on mixed-language phrases. Apple Translate offers detection without published accuracy. Reachy's shipped app has an `auto` setting, but the hosted model and its language decision are not observable here. These are product precedents, not performance guarantees.

## Candidate ranking

| Rank | Candidate | Evidence and limits | Decision |
|---|---|---|---|
| 1 | Whisper `detect_language` | Language-token softmax; no “none of these” class, so noise can look confident. Paper reports 64.5% across roughly 100 languages, not short household clips. | Bench against ECAPA. |
| 1 | VoxLingua107 ECAPA | Dedicated utterance LID; model card reports 86.4 MB and Apache-2.0. Short-turn accuracy and calibration are unpublished. | Bench against Whisper. |
| 3 | Qwen3-ASR | Provides ASR and language label, but larger and confidence behavior differs. | Include as a secondary recognizer candidate. |
| Excluded | MMS LID | Non-commercial weights and gigabyte scale. | Do not use. |

Text LID such as Lingua can corroborate a substantial transcript, but it cannot repair a wrong recognizer transcript. VAD, speech duration and a conversational-turn gate must precede any detector. No method should switch on a cough, “ow,” name, or media alone.

## One experiment

Use labeled, licensed clips for supported household languages, 0.5 to 5 seconds, with noise, interjections, names, TV and code-switching. Split by conversation into development and held-out sets. Run Whisper and ECAPA on identical clips; include ASR language output as a secondary comparison. Tune one shared threshold set only on development data. Report per-language accuracy, false switches per 100 noise events, missed-switch turns, decision latency and resident memory. Keep the held-out set untouched until the candidate and thresholds are fixed.

Proof line: `language_id_bench: PASS candidate=<whisper|ecapa> false_switches=<n> missed_turns=<n> p95_ms=<n> rss_mb=<n>`. No measurement is supplied by this design.

## Placement

Stack owns model artifacts and routes. Home owns policy for its brain. Local Mini and Own use their selected brain adapters. The bot displays state and plays audio. Stock keeps its shipped behavior. Understand (what speech is recognized) and Speak (which reply languages are allowed) are separate; a recognized language never grants permission to speak it. See [language switching design](language-switching-design.md).
