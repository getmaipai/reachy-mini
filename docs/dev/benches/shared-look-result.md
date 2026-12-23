# Shared look bench result (HUM-86)

**Type:** bench note. **Summary:** the robot glances where a person keeps looking sideways. Run live on 2026-12-22 with the owner at the robot. The glance fires, but the first builds were too slow and too faint to see, and a later build moved face reading off the motion loop. The last build was not yet judged in person.

## What was run

The owner looked sideways at something and held the look while the robot's log was read.

| Build | What the owner saw | What the log showed |
|---|---|---|
| d2ba4200 | Nothing | Glance cues fired (head about 13 degrees); the picture upload failed, then Home answered 429 |
| 956245f7 (60 degrees a second, at least 0.8 s) | "Turned late twice" | Cues fired about 2 s after the look began, as the policy's hold and pause allow |
| 4f86ccd9 (shorter hold and pause) | Slow wake, delayed reply, no glance seen | Face reading on the full frame took about 0.6 s per read inside the motion loop |
| 9c33b57e (faces read in their own thread) | Not yet judged in person | Deployed 2026-12-22 18:17Z |

## Findings

- The policy works as designed: a look must hold, then the robot waits a human-sized beat, then glances. A refractory ladder (30 s, 2 min, 10 min) keeps it rare on purpose.
- Two faults hid it: Home refused the glance picture as "too fast" (fixed on Home main 2db059bc), and the face detector starved the motion loop (fixed in 9c33b57e).
- Voice wake briefly failed with a 403 because robot sessions were scoped by capability; the backfill migration fixed it and the robot's voice connection now opens.

## Still open

A person-in-the-room retest of 9c33b57e: look sideways from within about 1.2 m and hold it. This note changes when that retest is logged.
