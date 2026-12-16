---
title: "Proofs that need the owner's window"
type: reference
audience: developer
---
# Proofs that need the owner's window

This page records the 2026-12-11 robot results and the proofs still awaiting an owner window. Each remaining proof lists its steps, duration, and expected robot behavior.

## Results of the 2026-12-11 window

| Slice | Result | What the robot did | Not covered |
|---|---|---|---|
| 13 egress | PASS `posthog_conns=0` over 120 s on Local Mini, 105 drops counted, internet unreachable, LAN and SSH fine | Nothing audible | The first two runs failed: an `nft` syntax error (rolled back by the deploy), then a stale internet socket that the old rules let through. Both fixed. Stock stops working while closed, so the guard is back off. |
| 14 agent | PASS `look_ms=7 clip_ms=7 wake_event_ms=9 agent_rss_mb=27.6` | `POST /clip hello` returned 200 (the robot should have said "Hi there."; not heard by the session) | `look` answered "eyes absent" (409) because the eyes board is not on the USB bus |
| 25 rediscovery | PASS `lost_clip=1 found_s=11 back_clip=1` | Said the lost line, then "I'm back." | The address was the same on the second announce; a changed address is unit-tested only |
| 17 Local Mini talking | PASS `turns=5/5 wait_p50_s=0.6 reconnect_s=0.0 saw_down=1` with the guard closed (silent, volume held low) | Nothing audible | One of four runs got 4/5 turns; 10 idle replies and the emotion table not run. Replies accumulate earlier answers ("Pineapple. Two plus three is five.") |
| 23 Own | Not run on the robot | | The talk loop that sends Own's speech to the robot is not built. Offline: probe and fake stack pass; the real Local Mini model probes as "lacks speech to text, text to speech, picture input" |

Restored afterward: Stock brain, volume 100, `KIT_CLIPS=0`, `KIT_AGENT=0`, `KIT_DISCOVERY=0`, egress hook removed, `robot-drift.sh` says it matches.

## How to read this page

One batch per window. Run the entries in order; stop at the first FAIL. Volume is held and restored by the scripts that touch it.

## Slice 13: egress guard

- **Steps.** Deploy hook `50-egress` (`bash scripts/spark-deploy.sh`), confirm SSH still works within 180 s, then `bash scripts/verify.sh robot-egress` with `--brain mini`.
- **Minutes.** About 6, including the 180 s watch.
- **Robot does.** Nothing audible. Its outbound internet is closed; brain computer, router DNS and NTP stay open. If Stock is selected the guard stays open and prints the hosted service names instead.
- **Undo.** `bash scripts/spark-deploy.sh --undo 50-egress`.

## Slice 14: body agent

- **Steps.** Deploy, then call `look`, `clip`, `wake-events` and `health` from the Mac.
- **Minutes.** About 4.
- **Robot does.** The `clip` call plays one short canned clip; the eyes change once on `look`. Needs the eyes board present or the look call returns "eyes absent".

## Slice 25: rediscovery

- **Steps.** Change the brain computer's address (or stop its announcements for 40 s), watch the robot report lost, then restore.
- **Minutes.** About 3.
- **Robot does.** Plays the "lost" clip, then the "back" clip.

## Slice 23b: Own mode spoken turns

- **Steps.** Point the three addresses at the reference stack on the Mac, run 5 typed and 2 spoken turns, then the floor and barge-in checks.
- **Minutes.** About 10.
- **Robot does.** Speaks replies out loud, including the crisis and minor prompts, and is interrupted three times.

## Slice 17: Local Mini talking

- **Steps.** `reachy-mini app-endpoint local`, 5 typed turns, 10 silent replies, one 20 s stop of the front, 5 timed turns, then `app-endpoint hosted`.
- **Minutes.** About 6.
- **Robot does.** Speaks about 20 replies. The brain endpoint changes to Local Mini and back.
- **Gate.** Slice 13 deployed and Slice 10 healthy.
