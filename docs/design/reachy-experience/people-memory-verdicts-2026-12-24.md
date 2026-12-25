---
title: "People memory: what is built, partial or missing (2026-12-24)"
type: reference
audience: developer
---
# People memory: what is built, partial or missing

Home already registered new faces and voices with no enrollment step. On 2026-12-24 it also gained relationships, naming a face from "this is Sam", fixing a stored fact by voice, and the inferred-likes store under new rule I22. Still not built: the vision step that reads a character off a picture. Evidence is Home `origin/main` and commons `origin/main`.

| Piece | Verdict | Evidence |
|---|---|---|
| New face, no enrollment (R1) | Built | Home `backend/src/lib/perception/seenBefore.ts:72` keeps an encrypted unnamed print for 30 days (rule I13) |
| New voice, no enrollment (R1) | Built | Home `perception/meetVoice.ts:133` makes a guest profile and one voice print when someone says "my name is" |
| Hearing a name and binding it | Built (was partial) | A spoken own name binds to the voice and the face. "This is Sam" names the one unnamed face in view through `perception/nameFromSpeech.ts` |
| Voice bound to face (R4) | Built | `linkVoiceFace.ts:38`, `robotFaces.ts:176-222` |
| Facts with provenance | Built | `personMemory.ts:14`, `heardFact.ts:9` |
| Spoken correction of a stored fact | Built (was missing) | `perception/factCorrection.ts` supersedes the heard fact |
| Relationships between people | Built (was missing in speech) | `parseNaming` keeps the relation; `perception/relations.ts` stores it and `perception/relationRecall.ts` says it back to that person only |
| Learned likes from what is seen | Partial | Rule I22 (owner-approved 2026-12-24) and the encrypted store in `perception/inferredLikes.ts` are built. The vision step that calls it is not |
| Learning a TV brand from its logo | Partial | `logoMemory.ts:29` and `logoMark.ts:15` exist; not shown to run unprompted on the robot |
| Robot sends who it sees to Home | Built for speaking frames | `/api/devices/me/vision?purpose=speaking` (`agent/home_body.py:1027`). No robot code is needed for the slices below |

The robot stays a thin client: every missing piece lands in Home, with no Reachy-only code.
