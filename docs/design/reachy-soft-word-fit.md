---
title: "Soft wake word on Reachy: hardware fit"
type: reference
audience: developer
---
# Soft wake word on Reachy: hardware fit

Summary: Reachy can spot its name while asleep by adding a second small head to the openWakeWord pipeline the wake listener already runs. No such head exists yet, and nothing here is measured on the robot. Decision for the commons seam: `NameSpotter.feed(block)` (`maipai_bot_host.presence.soft_word`).

## What runs today

| Part | Where | Cost |
|---|---|---|
| `wake_listener.py`: mel spectrogram, embedding, "Hey Reachy" head, 80 ms blocks | robot, while asleep | already running; CPU on the CM4 not recorded in the repo |
| `overheard_keeper.py`: 12 s ring in memory, voiced flag | robot, same listener | RMS per block, negligible |
| `local_commands.py` keyword spotter | robot, off by default | 8 s load, about 0.2 s CPU per wake, 163 MB while loaded (measured 2026-12-17) |

## Options for the name spotter

1. **Second openWakeWord head on the same embeddings (recommended).** The mel and embedding steps are shared, so the extra cost is one small head per 80 ms block. Needs a head trained on the name alone (the current head is "Hey Reachy" and licensed to ours only if we train it, see `reachy-experience/wake-word-license.md`). Not measured.
2. **Keyword pass on the kept clip.** Reuse the shared keyword spotter on the 12 s ring after a loud stretch. Costs the 8 s load and 163 MB: too heavy to keep loaded while asleep, so it fits only when `AGENT_LOCAL_COMMANDS` is on.
3. **Host computer.** For a bot whose unit cannot run a model (StackChan), the same seam is fed by a stream the bot provides. Reachy does not need it.

## To measure before turning it on

CPU of the listener with and without the second head (`host/scripts/measure_kws.py cpu` style, one minute asleep), false wakes an hour in a quiet room and with a television, and hits at 1 m. No number above is a promise until then.
