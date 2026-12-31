---
title: "Voice commands in Home mode"
type: reference
audience: user
---
# Voice commands in Home mode

When MaiPai Home is answering, you can say a few movement and volume phrases and the robot does them. Home says the confirmation; the robot adds no sound of its own.

| Say (after the name, or as a follow-up) | The robot |
|---|---|
| "Turn up the volume", "turn it down", "set the volume to 60" | Changes the speaker in steps of 10 and never below 20. The new level is saved in `AGENT_VOLUME`, so it stays after a wake or a restart. |
| "Turn around" | Turns about 180 degrees, at a limited speed (120 degrees a second at most), the way that stays inside its limits. |
| "Look left", "look right", "look up", "look down" | Moves the head a small way, slowly, holds the look about 10 seconds, then goes back. |
| Ask MaiPai Home to look at a thing or turn to a direction | The robot turns to face it and stays there until you speak again. |
| "Face front" | Returns the body and head to the front, slowly. |
| "Hold still" | Stops idle moves, tracking and turning toward voices for up to 2 minutes, or until your next movement command. |

Nothing here is faster than 120 degrees a second (the antennas, 60), and every move passes the robot's motion limits. A phrase the robot does not know is ignored. Sleep has its own phrase.

## While you are still talking

If you pause in the middle of a thought, the robot gives one small, silent nod to show it is still with you. This needs a version of MaiPai Home that asks for it. An older Home sends nothing, and the robot does not nod.

## Muting the robot

Turn **Muted** on in the robot's settings in MaiPai Home, or say "mute yourself". The robot ends the conversation, lies down with its head lowered, and stops listening and looking: no wake word, no antenna touch and no look wakes it. Alarms and timers still sound, and a line you send it is spoken while it stays down.

There is no spoken way back, because a muted robot hears nothing. Turn **Muted** off in MaiPai Home. The mute survives a restart, even with Home off. If the robot cannot read its saved state, it stays muted until you turn **Muted** off in MaiPai Home.

## Asking for quiet

Say "be quiet for 20 minutes". Until that time the robot does not speak first: it skips ordinary announcements and does not say that Home is back. You can still talk to it. Alarms, timers, safety alerts and urgent announcements still sound. "You can talk again" ends it early. The quiet time survives a restart. It needs a version of MaiPai Home that offers it.

## How much the robot moves

Choose **How much the robot moves** on the robot's page in MaiPai Home. **Calm** is the default and is how the robot moves without the setting. **Still** stops the small glances and the antenna sway; it still breathes, and it still turns to you when you speak. **Lively** makes the small moves wider and twice as frequent. The choice survives a restart.
