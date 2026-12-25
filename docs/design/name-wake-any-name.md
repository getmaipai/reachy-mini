# Waking to a companion's own name

Summary: today the robot wakes only to "Hey Reachy" (`hey_reachy.onnx`); a name said alone, or any other companion's name, gets nothing. A trained head covers the fixed word "Reachy" fast and cheaply. A renamed companion needs the words route: a voice-activity gate sends short bursts to Home, which reads the words. Recommendation: both.

## What wakes the robot today

- The phrase "Hey Reachy", by `models/hey_reachy.onnx` on the shared melspectrogram and embedding models, threshold 0.6.
- An antenna touch, a held look, and Home's own commands.
- The name alone does nothing: `models/reachy_name.onnx` is not installed and `AGENT_SOFT_WORD_HEAD` is unset on the robot (`heard its name` appears 0 times in `agent.log`).

## The two routes

| | Trained head per name | Words route (any name) |
|---|---|---|
| Name it answers to | the fixed word "Reachy" only; every other name needs a new trained model, not designed | whatever the companion is called now, with no training |
| Where it runs | the robot, on embeddings already computed | the robot gates; Home's speech-to-text and `robotSoftWord.ts` judge |
| Delay | none beyond the 80 ms block; the wake path measured 409 to 456 ms word to ready | adds the burst length (about 1 to 3 s of speech before text exists) plus the transfer and transcription time; not measured |
| Cost while asleep | one small head per block; CPU not yet measured on the robot | a voice-activity gate (RMS, already in `overheard_keeper.Voiced`), then Wi-Fi and hub load per burst |
| Works with the hub away | yes | no: with Home away it hears nothing |
| Misses and false wakes | unmeasured: no household, TV or 3 m test set exists | the words are read, so a false wake costs one transcription, not a wake |

## Numbers we have and do not have

- Speech bursts per hour in a living room: **no count exists.** The listener now logs `speech bursts N (S s)` once an hour from the same loudness rule the overheard keeper uses (0.5 s or longer, no audio kept). A day of hourly lines gives the hub's real load. Do not guess it.
- Hub speech-to-text load: follows from that count times the burst length. Not computed.
- Battery: the robot runs plugged in (7.4 V at the motors in the log); radio cost per burst is not measured.
- Delay to first word: the head matches the wake path; the words route is slower by the burst length plus one round trip.

## Rules

- Nothing leaves the home (`docs/PRIVACY.md` in the org standards): the hub is inside the house, so a burst sent to Home does not break that rule. Keeping it would: the words route must keep nothing when the words were not addressed.
- Precedent: the overheard keeper holds 12 s in memory on the robot and sends it to Home only after a wake. The words route sends before a wake, so it needs its own decision and a setting `robot.wake.soft_word` default, not a quiet extension of that path. Whether the "follow reactions while media plays, words 60 s, never stored" path is a precedent is for the owner and the Home side to rule on; this repo has no such rule text.

## Recommendation

Hybrid. Keep the trained head as the fast path for the default name (no hub, no delay). Add the words route for any other companion name, behind `robot.wake.soft_word`, gated on the hourly burst count being small enough for the hub. Decide after one day of `speech bursts` lines and the head's first measured scores. Build neither now: the head is owned by the name-head session, and the words route needs the burst count first.

## The question for the owner (words route)

Before a wake, the robot would send short bursts of speech from its own microphone to Home, your hub in the house, so Home can read the words and decide whether the companion's name was said. Nothing goes beyond the hub; Home keeps the words for at most about 60 seconds only when it needs them to judge, and stores nothing when the burst was not addressed to the companion. You gain waking to any name you give a companion, not only "Reachy", at the cost of the robot sending unaddressed room speech to the hub whenever it is asleep. May the robot do that, with a setting you can turn off (`robot.wake.soft_word`)?
