---
title: "Settings"
type: reference
audience: user
---
# Settings

The settings are in one file on the robot: `~/maipai-agent/agent.env`. Edit it over SSH. Then restart the robot, or run `pkill -f maipai-agent/agent_service.py`. The robot restarts the service within five minutes.

| Setting | What it does | Default |
|---|---|---|
| `AGENT_BRAIN_MODE` | Who answers: `stock` (Pollen as shipped), `agent` (MaiPai with Pollen's chat) or `home` (MaiPai Home answers, see below). Change it with `~/maipai-agent/brain-mode.sh stock`, `agent` or `home`. | stock |
| `AGENT_HOME_URL` | The address of MaiPai Home on your network, for the `home` choice. Example: `http://192.0.2.20:8787`. | empty |
| `AGENT_HOME_CA` | Home's certificate file, when the address starts with `https`. Download it from `/api/setup/ca` on your Home. | empty |
| `AGENT_HOME_EVIDENCE` | 1 always tells MaiPai Home what the robot sees while someone speaks: where the voice is, where the head points and where a face is. No picture is sent. Empty sends it only when Home asks. | empty |
| `AGENT_BOOT_TO_CHAT` | 1 starts chat when the robot turns on. 0 leaves it asleep. | 0 |
| `AGENT_HANDLING` | 1 turns the motors off while the robot is picked up or lying down, says a line when it is picked up, and calls for help after a fall. 0 does not. | 1 |
| `AGENT_SURVEY` | 1 lets the robot look around the room after you set it down, with the `home` choice. It needs `AGENT_HANDLING` 1. 0 does not. | 1 |
| `AGENT_THINK_AWAY_DEG` | How far it glances aside, in degrees, while MaiPai Home works out an answer. 0 turns the glance off. | 8 |
| `AGENT_AUTO_SLEEP_MIN` | Quiet minutes before it sleeps. 0 turns sleep off. | 10 |
| `AGENT_WAKE_WORD` | 1 listens for "Hey Reachy" while asleep. 0 does not. | 1 |
| `AGENT_WAKE_THRESHOLD` | How sure it must be, from 0 to 1. Raise it if it wakes by mistake. Lower it if it misses you. | 0.7 |
| `AGENT_SOFT_WORD_HEAD` | Leave empty and it hears its name in a sentence when the name model file is installed. Set to 0 to turn that off. Turn the feature itself on in MaiPai Home. | empty |
| `AGENT_SOFT_WORD_MODE` | How it hears its name while asleep: `words` (no model: it wakes quietly on speech and MaiPai Home reads the words), `on` or `shadow` (the name model), `off`. Empty picks `words` without the model. Turn the feature itself on in MaiPai Home. | empty |
| `AGENT_SOFT_WORDS_PER_HOUR` | Most quiet wakes in an hour on the `words` route. A television that talks all evening stops costing Home work after this many. | 120 |
| `AGENT_SILENT_START` | 1 starts without the spoken hello. 0 brings the hello back. Run `~/maipai-agent/silent-start.sh` after you change it. | 1 |
| `AGENT_WAKE_STARE` | Look to wake. After a quiet spell the robot rests with its head up instead of sleeping, and a look held for about half a second makes it start listening with no wake word. A look during a conversation counts like its name, and the antennas go to the listening pose at once. Each person in view is judged alone, so two people glancing in turn do not wake it. It works within about a meter. It uses the camera and keeps no picture. Empty means MaiPai Home decides with its **Look to wake** switch: on to start, but off on a child's, teen's or guest's robot until an admin turns it on. It stays off while Home has the camera off. The installer adds what it needs, about 870 MB. It is not installed later while the robot runs: if it was 0 or the download failed, run the installer again. 0 keeps it off on this robot and skips that. | empty |
| `AGENT_WAKE_STARE_REST_MIN` | With look to wake on, how long the quiet robot rests and watches before it goes to sleep. A sleeping robot cannot see you. | 30 |
| `AGENT_REST_NOTICE` | The robot notices you. While it rests with its head up (look to wake on), a person who comes into view after the room was empty for a minute gets one small head tilt, with no wake, no words and no conversation. It does not repeat while you stay, ignores a face that flickers into view, and does nothing asleep, held, fallen, during quiet hours or while it talks, with at most one tilt in 5 minutes. It uses the face reading look to wake already makes, so it adds no camera use and keeps no picture. A face on a TV can count. 0 turns it off; `log` decides and writes the line in the log but never moves. | 1 |
| `AGENT_WAKE_STARE_SENSITIVITY` | How long the look must be: `low` 1.5 seconds, `medium` 1 second, `high` 0.7 seconds. | medium |
| `AGENT_APPROACH` | 1 makes the antennas perk when someone walks up: the face the camera sees gets about a third wider within 3 seconds. It reads one picture a second while awake, notes in the log when someone came close or left, pauses when the computer is warm, and keeps no picture. It adds computer load that is not yet measured. | 0 |
| `AGENT_MOTION_ORDER` | 1 gives head moves one priority order. A move keeps the head for 2 seconds or its own length, and a lesser move is refused until then. Recorded moves the robot plays on its own are not part of it. Not yet tried on a robot. | 0 |
| `AGENT_LEARNED_UP` | 1 makes the robot learn which way is up as it sits, and hold still when it is pulled away from that. It does not turn motors off by itself. Needs `AGENT_HANDLING` 1. Not yet tried on a robot. | 0 |
| `AGENT_STALL_RELEASE` | 1 lets the head go limp when it stays 25 degrees or more from where it was told to be for 5 seconds. The head can drop. The motors come back only when it reads close to that place again, so you may need to lift it back or restart. Antennas are not covered. Needs `AGENT_HANDLING` 1. Not yet tried on a robot. | 0 |
| `AGENT_CHIRPS` | 1 makes a short wordless purr when you touch an antenna. None during quiet hours, or when the camera last saw a dark room. Each sound plays at most once a minute and 20 times a day. Not yet tried on a robot. | 0 |
| `AGENT_ANTENNA_GESTURES` | With the `home` choice, 1 notices a push, double push, hold or both antennas while the robot is awake, even while it moves them. Each counts as a pat. It reads the antennas ten times a second, and that load is not measured. Not yet tried on a robot. | 0 |
| `AGENT_HEAD_PAT` | With the `home` choice, 1 counts a stroke on the head as a pat while the robot is awake and at rest. Stroke at least twice. Nothing counts while it moves, talks or is in a conversation. It reads the head ten times a second, and that load is not measured. Not yet tried on a robot. | 0 |
| `AGENT_EYE_RHYTHM` | 1 makes the robot glance aside for a moment every few seconds while it talks to a face it is watching, then look back. Not yet tried on a robot. | 0 |
| `AGENT_IDLE_TIMING` | 1 uses speech-aware timing: no blinks while it talks, one as it stops, and short glances that get more likely the longer it talks. These glances replace the slow looks about. Not yet tried on a robot. | 0 |
| `AGENT_FIND_PHONE` | With the `home` choice and the wake word on, 1 writes a line in the log when a phone rings on a steady beat for three rings, with the sound direction when known. It does not move or speak, and you cannot ask it to find your phone yet. Not yet tried on a robot. | 0 |
| `AGENT_SURROUNDINGS_MOOD` | 1 lets a dark room, a loud noise or a low battery change the robot's own mood, which fades over a few hours. When it is sleepy, the resting eyes are dimmer. Light is read only while the camera is on. Not yet tried on a robot. | 0 |
| `AGENT_VOLUME` | Speaker volume from 0 to 100. | 90 |
| `AGENT_SOFT_WAKE` | 1 plays the soft beeps while the robot listens to you and the thinking tone (with MaiPai Home answering), and the faint pulse and ready chime of Pollen's chat app. 0 keeps all of them silent; the antennas and cyan eyes still show it is listening. Pollen's wake tone always plays as shipped. | 1 |
| `AGENT_CLIPS` | 1 says a short recorded line when the robot loses Local Mini, and again when it is back (at most once every 5 minutes, never during a conversation). The lines come with the kit in one fixed voice until MaiPai Home sends its own (see below). | 0 |
| `AGENT_SAY_CANT_SEE` | 1 makes the robot say "I can't see you. Step in front of me." after it looks all the way round and finds no one (at most once a minute). Off by default: the robot stays quiet and faces the front. | 0 |
| `AGENT_SCAN` | When you speak to it and it cannot see you, it looks for you: a glance toward your voice, then wider and behind, for at most ten seconds. Explicit Home requests to find something can start a search without waiting for the usual gap. 0 turns search off. Set it to 1 to also look round each time it wakes. | empty (search on; no search on waking) |
| `AGENT_SLEEP_SOUND_VOLUME` | How loud the robot's going-to-sleep sound is while MaiPai Home is answering, as a share of the speaker volume. 0.5 is half. 1 leaves it as it is. Stock mode and every other sound are unchanged. | 0.5 |

## The voice of the recorded lines

The robot keeps a few short lines on board: what it says when you pick it up, its call for help after a fall, and the lines for when it loses its brain. Home also gives it a set of lines for being carried, tilted and put down, and writes new ones about once a day. All of these play with MaiPai Home off. When Home answers within a second, the robot says a brand new line instead. The line it says the moment you pick it up always comes from the robot itself, so there is no wait.

With the `home` choice, Home records these lines in your robot's companion voice and the robot fetches them. It checks for a new set when it starts and about once a minute after that. When you change the voice or the companion in Home, the robot has the new set a few minutes later. If it was off, it gets the set the next time it turns on.

The robot checks every line before it uses the set. If one is missing or damaged, it keeps the set it had. A robot that has never reached Home says the lines that came with the kit, in the kit's own voice. There is nothing to set.

## Tune the wake word

If "Hey Reachy" needs several tries, the robot logs each near miss with its score. Read them on the robot with `grep "near miss" ~/maipai-agent/wake.log`. If your tries score a little under 0.7, lower the threshold to 0.5.

## Let MaiPai Home answer

With `home`, the robot does not start Pollen's chat app. It listens for "Hey Reachy", sends what it hears to your MaiPai Home and plays the answer. The robot hears you well under a second after the wake word, instead of about 8 seconds.

1. In Home, choose **Add a robot** and copy the address, the control port and the one-time code it shows. The code is shown once.
2. On the robot, run `~/maipai-agent/.venv/bin/python ~/maipai-agent/home_pair.py --address <address> --control-port <port> --code -`, then paste the code and press Return. The robot pairs with no approval, saves its token and writes `AGENT_HOME_URL` into `agent.env`. Restart the Agent afterward.
   Without Add a robot, put your Home address in `AGENT_HOME_URL` (for example `http://192.0.2.20:8787`), run `home_pair.py` with no options and approve the code it prints in Home.
3. Run `~/maipai-agent/brain-mode.sh home`.

You'll know it worked when `~/maipai-agent/agent.log` shows "ready to talk (Home hears you ...)" after you say "Hey Reachy". If Home is off or the robot is not paired, the log says why and the robot goes back to sleep.

What is different in this mode:

- The robot turns toward your voice and looks for you.
- It sends a picture when you ask about what it sees, if Home's camera setting allows it.
- While one person is talking to it, it may send a few quick pictures. If you let MaiPai Home learn people at home, Home uses them to see whose mouth is moving, so it can put a name to that face. Home keeps none of these pictures.
- When Home's setting "Answer only when spoken to" is on for this robot, the robot also tells Home where a voice comes from and whether it sees a face there. Home uses that to stay quiet for a TV or a phone. It is facts only: no picture, no name, nothing is stored on the robot.
- A touch on an antenna wakes MaiPai Home, not Pollen's chat.
- After you set the robot down, it waits for quiet, glances around the room the way a person does, and lies down. It stops early once it knows the room. If someone speaks, it stops looking and listens. It also listens for "Hey Reachy" the whole time, and stops looking as soon as it hears it. Home uses the pictures to remember the room, then drops them. It does not move while you hold it. It can also look around before it goes to sleep, at most once every six hours. It says nothing about the room, the way a person would not. Ask it which room it is in, or tell it the name, after you wake it. Turning off robot vision in Home stops this.
- Feelings and dances are not available.

Say goodbye, or use Home's sleep command, and the robot finishes its answer and goes to sleep. To go back, run `~/maipai-agent/brain-mode.sh agent` or `stock`.
