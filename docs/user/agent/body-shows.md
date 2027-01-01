---
title: "Moods, gestures, dancing and games"
type: reference
audience: user
---
# Moods, gestures, dancing and games

Your robot can show the mood of a reply, move with its sentences, sway to music, play a head tilt game and copy a move you show it. All of it is off until you turn it on.

None of this has been tried on a real robot yet. It works only when MaiPai Home is answering, and only after you wake the robot.

## Turn one on

On the robot, set its line in `~/maipai-agent/agent.env` to 1, then restart the robot.

| Line | What you get |
|---|---|
| `AGENT_REPLY_MOOD` | The eyes, head and antennas show the mood of a reply: happy, sad, surprised and so on. The robot uses Pollen's own recorded moves, cut to 3 seconds. Without them it makes a small nod, tilt or lift. MaiPai Home sends the mood only when this is on. |
| `AGENT_SENTENCE_GESTURES` | One small head move for each sentence the robot says. |
| `AGENT_MUSIC_DANCE` | The head sways while music plays nearby. It stops when the music does or when the robot talks. |
| `AGENT_BODY_GAMES` | A two-choice quiz you answer with the body. |
| `AGENT_TEACH_MOVES` | The robot learns a head move from your hands. |

## Play the tilt game

Say "let's play the tilt game". The robot asks a question with a left and a right answer. Tilt its head, or push one antenna, toward your answer. Left and right are the robot's own. Say "stop the game" to end it. It also stops after 45 seconds with no answer.

## Teach it a move

1. Say "learn a new move".
2. When the robot says it is watching, hold the head and move it. You have 5 seconds, and the motors are loose during that time, so keep a hand on the head.
3. Say "do my move" to see it again.

The robot keeps one move: head turns, nods and tilts, not the antennas.

## Still need help?

See [Fix a problem](troubleshooting.md).
