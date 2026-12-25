---
title: "Soft wake word without a name model: the words route"
type: reference
audience: developer
---
# Soft wake word without a name model: the words route

Summary: with no `reachy_name.onnx` installed, the robot wakes quietly on a burst of speech, sends the last seconds to MaiPai Home on the home network, and Home wakes the robot fully only when the words use its name as address. It runs only while Home's `robot.wake.soft_word` is on.

Until a head passes the bar, the soft word runs on the words route (`AGENT_SOFT_WORD_MODE=words`, the default with no model installed). The listener already prints `BURST <seconds>` when a run of speech ends (0.5 s or longer, no audio kept). In `words` mode the service treats each one as a quiet-wake candidate, only while Home's `robot.wake.soft_word` is on: the robot wakes with no sound and no head move, the overheard clip (the last seconds in memory, window from `robot.overheard.window_seconds`) goes to Home over the voice connection on the home network, and Home answers only when the words use the robot's name as address (`robotSoftWord.ts`); anything else is a `relax` drop and the robot sleeps again, with Home keeping no words. Guards on the robot: a 15 s cooldown after each wake, `AGENT_SOFT_WORDS_PER_HOUR` (120) quiet wakes an hour with one log line when it is hit, nothing at all while Home's setting is off. Guards in Home: the name rule, the addressed judge, the loudspeaker rule (a television is dropped), the people gate. What a person sees: nothing for a drop; for an answer the head lifts after Home takes it up, then the reply.

The wake word stays audible: a quiet wake does not stop the wake listener for the 8 s it waits on Home (`SOFT_WINDOW_S`), as in a look-around, because the sound card is shared (dsnoop). "Hey Reachy" said in that window is a real wake: the head lifts and Home, which already has the microphone, hears the words. Home engaging or dropping closes the window.
