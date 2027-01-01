---
title: "Troubleshooting on the robot"
type: reference
audience: user
---
# Troubleshooting on the robot

Fix the common MaiPai problems: frozen eyes, wrong volume, an unwanted hello, a missed wake word, no sleep, and a blurry camera.

## It did not answer me

MaiPai Home can keep a short timeline of each turn. It shows where the turn stopped: heard, decided, answered or played. For adults it also shows what was heard and what was said back. For children and teens it keeps no words.

1. In Home, turn on **Record robot turns for troubleshooting** in the advanced AI settings.
2. Ask the robot again.
3. Open the timeline on the hub computer: `/usr/local/maipai-home/diagnostics/robot-turns.txt`.
4. Turn the setting off when you are done. Home deletes the timeline.

This needs a MaiPai Home release that has the setting.

## The eyes do not light up

The eyes board can freeze. Its software has no way to restart itself. Only power fixes it.

1. Turn the robot off.
2. Wait at least 2 minutes. Twenty seconds is not enough.
3. Turn it on.

If it freezes again, report it. It has been reported to the eyes' maker: [reachy-eyes issue 3](https://github.com/brainwavecollective/reachy-eyes/issues/3).

## The robot stopped reacting

The service ends itself when it stops responding for 3 minutes or uses too much memory. It starts again within 5 minutes. Wait, then try again. If it keeps happening, read `~/maipai-agent/agent.log` on the robot and look for "Timeout" or "hang guard". The limits are `AGENT_HANG_S` and `AGENT_MEM_MAX_MB` in `~/maipai-agent/agent.env`.

## The volume is wrong

The volume is 90% unless you changed `AGENT_VOLUME` in `~/maipai-agent/agent.env`. The service sets the volume before chat starts and again 20 seconds after each wake. If it is wrong, read `~/maipai-agent/agent.log` on the robot. Look for "volume set". A message that says it could not means the robot's service was not ready yet. Wake the robot again.

## The robot says hello when it wakes

Check `AGENT_SILENT_START` in `~/maipai-agent/agent.env`. It should be 1. Run `~/maipai-agent/silent-start.sh` on the robot.

## "Hey Reachy" does not wake it

1. Make sure the robot is asleep. The wake word only works while it sleeps.
2. Speak clearly about one meter away.
3. Try the threshold change in [settings](settings.md).

## The robot does not go to sleep

It sleeps after 10 quiet minutes. Any speech or a loud room restarts the clock. Check `AGENT_AUTO_SLEEP_MIN`.

## It moves more slowly than it used to

That is on purpose. The head and body are held to 120 degrees a second, whichever app is moving them, so wake, sleep and dance moves take longer. The antennas are held to 60 degrees a second, half as fast, because your fingers are on them when you turn one to wake the robot. The motors also carry their own cap, 90 degrees a second for the antennas, in case anything skips the software limit. Pollen's own apps are slowed too. When a move is made slower than it asked for, the daemon log says so ("stretched right_antenna").

If you hold an antenna while the robot is awake, it does not fight you and does not jump when you let go: it stays where your hand left it, then eases back at the same limit.

If it will not move at all and `~/maipai-agent/agent.log` says the motion governor is not running in the daemon, run the MaiPai install again. The robot sends no move without that check, on purpose.

## It plays three falling notes and stops moving

A motor is stuck, often an antenna. The robot turns that motor off and asks for help. It still hears and answers you.

1. Turn the robot off.
2. Check that nothing is catching the antennas or the head.
3. Turn it on again.

## The camera looks blurry

MaiPai puts the camera in continuous autofocus mode, so the robot refocuses by itself. If pictures are still blurry, clean the lens or check that nothing blocks it.

## The camera colors look wrong

Red clothing can look magenta. MaiPai sets the camera white balance to daylight, and the robot applies it at every start. Set `AGENT_CAMERA_AWB=auto` in `~/maipai-agent/agent.env` if you want Pollen's own setting back.

## Where are the logs

On the robot: `~/maipai-agent/agent.log` and `~/maipai-agent/wake.log`.

When MaiPai Home sends the robot to sleep, `agent.log` says which words Home heard, for example `Home requested sleep (Home heard: "Good night.")`. If the robot falls asleep when you did not ask, look for that line.

## The robot never speaks over itself

Only one sound plays at a time. If Home is talking, a cue waits or is dropped. The line it says when you pick it up cuts in on Home and on a cue. A call for help (a fall, a stuck motor) is the one sound that may cut in. When the robot is held or lying down it does not move its head or body, and it will not switch its motors on or start the wake move more than once every 10 seconds. Fast head turns are slowed to a gentle speed on purpose.
