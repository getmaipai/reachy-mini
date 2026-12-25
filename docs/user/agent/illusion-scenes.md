---
title: "Try ten scenes to see if the robot feels like a person"
type: how-to
audience: user
---
# Try ten scenes to see if the robot feels like a person

Act out ten short scenes in front of the robot. Each takes about a minute and needs no tools. Note the time you start, because the robot's own logs show which behaviors really happened. Your eyes and ears judge the rest.

## Before you start

- The robot is awake, plugged in, and MaiPai Home is on (except in scene 10).
- Write down the time you begin each scene. A phone clock is fine.
- Stand about an arm's length to two arm's lengths from the robot.

## Do the scenes

1. **Walk in and smile.** Stay out of the room for ten minutes. Walk into view, stop in front of the robot, and smile at it. It should turn to face you, greet you, and smile back.
2. **Clap off to one side.** Stand beside the robot, out of its view, and clap once or laugh out loud. Its head should turn toward the sound and then come back.
3. **Look at something.** Look at an object off to one side for three seconds. The robot should glance at the same object.
4. **Say its name twice.** Say its name in a sentence to the robot and wait for the answer. Then say its name to another person as if the robot was not there. It should answer the first and stay quiet for the second.
5. **Cut in.** Ask a question. While it answers, talk over it with a correction. It should stop talking and answer the correction.
6. **Pause in the middle.** Start a sentence, stop for five seconds, then finish it. The robot should wait and not jump in.
7. **Tease it.** Tease the robot, then ask, "Are you a robot?" It should answer in its own voice and tell the truth.
8. **Talk to someone else.** Stand near the robot and talk to another person for a minute without looking at it. It should stay quiet.
9. **Leave it alone.** Leave the room for two minutes. When you come back, it should have moved a little on its own and not frozen.
10. **Turn off Home.** Switch off MaiPai Home. Say the wake word and ask for the time. The robot should say that Home is away and still tell you the time. Switch Home back on and wait a minute. It should reconnect.

## What the check can see

After the scenes, the robot's logs are read for each behavior. Each line gets one answer:

- **FIRED:** the log shows the behavior happened.
- **REFUSED:** the robot tried and held back. The log gives the reason, such as "holding a face".
- **NOT SEEN:** the log has no sign of it.
- **NO LOG LINE YET:** the robot does not record this behavior, so only you can judge it. Scenes 4 to 7 depend on Home's choices, so listen for them.

The check also shows how long the robot takes from the wake word until it is ready to listen. It never shows what anyone said.

## See also

- [Fix common problems](troubleshooting.md)
- For developers: the checker is `scripts/robot/illusion_check.py`, and `bash scripts/verify.sh robot-illusion` tests it.
