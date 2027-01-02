---
title: "What MaiPai does on Reachy Mini"
type: reference
audience: user
---
# What MaiPai does on Reachy Mini

MaiPai makes your Reachy Mini Wireless behave like good company. It wakes when you call, pays attention to you, moves gently and notices what happens to it. It works today.

The MaiPai Agent is the software on the robot that does this.

Choosing Stock on the brain page restores Pollen's behavior and turns off MaiPai extras. Choosing MaiPai Agent or MaiPai Home turns them on again. Pollen usage telemetry stays off either way. After a Pollen software or audio firmware update, follow [the update steps for developers](https://github.com/getmaipai/reachy-mini/blob/main/docs/dev/agent/updating.md) to refresh MaiPai and check the robot.

## Wakes when you call

- **Shows it is listening.** Whenever it is listening to you, two things happen together, with no sound: both antennas lift and tip toward each other while its head tilts to one side, and its eyes turn cyan. Both start at the same moment and end at the same moment. When it is thinking or talking, they stop. If you say nothing for about 8 seconds they stop too, and they never last longer than 30 seconds. The robot still hears you after that, and both come back the moment you start speaking again. Nothing else makes this pose or this eye color. After an answer, they start once the robot has finished speaking.
- **Shows it is taking a clip.** When you ask MaiPai Home to listen to something, such as to name a song, both antennas turn out while it takes the few seconds of sound, then settle again. Not yet proven on a robot.
- **Wakes when you say "Hey Reachy".** You can also touch an antenna. With MaiPai Home it hears you well under a second later, so keep talking. If it is already awake and not answering you, say "Hey Reachy" again: it starts the conversation fresh and answers what you say next.
- **Tells you when it is ready.** With MaiPai Home answering, the listening signs above start as soon as it can hear you. The robot makes no chime, and no sound while it listens or thinks; it shows both with its antennas, head and eyes. With Pollen's own chat app, a faint pulse plays and the eyes breathe very dimly while the robot wakes up, and one soft chime plays when it can hear you, about 8 seconds after you say "Hey Reachy".
- **Starts quietly.** It does not say its usual hello. It waits for you to speak.
- **Moves like it is thinking.** While MaiPai Home works out an answer, the robot may glance a little to one side and back. It makes no sound.
- **Plays answers without chops.** With MaiPai Home, the robot holds a little of each answer before it plays it, so a short stall on the network is not heard. MaiPai Home needs a version that sends answers further ahead.
- **Blinks when it finishes talking.** With the LED eyes connected, it blinks once at the end of each answer.
- **Smiles back.** If it answers a smile, it tilts its head, a little more or less each time. This needs a face reading model that is not included yet.

## Pays attention to you

**Status:** following your voice and your face is being reworked. In an owner test on 2026-12-17 the robot did not turn to a voice or hold a face reliably, so treat the list below as what it is built to do.

- **Looks about the room when it is idle.** While it is awake and nothing else needs its head, every 20 to 90 seconds it slowly turns a little to one side, or back to where it last saw someone, holds that for a moment and comes back to where it was looking. A turn goes no further than about 24 degrees from where it was looking, takes a second or two and is never sudden. It does not do this while it speaks, while it listens to you, or while it holds a face. With MaiPai Home answering, a sound that is not speech, such as a bark, a door or a loud bang, makes it glance toward the sound and then back.
- **Hears from MaiPai Home when it has something to say.** With MaiPai Home answering, the robot keeps a line open to Home. When Home has something for you, such as a sound it noticed at home, the robot wakes and listens for you.
- **Gets harder to wake by mistake.** With MaiPai Home, if it wakes three times in a row and nobody says anything, “Hey Reachy” has to be a little clearer for a while. It goes back to normal after an hour without another such wake.
- **Gets used to a noisy spot.** A sudden sound makes its antennas react. When one side has made noise three times in three minutes, it stops reacting to that side for a while.
- **Notices someone walking up.** If you turn on `AGENT_APPROACH`, its antennas perk when the face it sees grows quickly, as when someone comes toward it. It says nothing and does not turn. Off by default, and not yet proven on a robot.
- **Turns toward your voice and stays with you.** With MaiPai Home answering, the robot turns toward where “Hey Reachy” came from and to you while you talk, head first and then its body, and stays there. Nothing on it moves faster than 120 degrees a second, the head, body and antennas included. After it finds your face it keeps looking at you, and a voice from somewhere else, such as a TV, does not pull its head away. If it loses your face for about four seconds, it can turn to the next voice when fresh readings agree. You can also ask MaiPai Home to look at the speaker or seek a direction. When it cannot see you, it searches by glancing toward your voice, then wider and behind, for at most ten seconds. Search is on by default; setting `AGENT_SCAN=0` turns it off. Search moves stay within the speed governor's cap, and waking does not start a search. After 20 quiet seconds with no one in view it slowly faces the front again. It never says that it cannot see you, unless you turn on `AGENT_SAY_CANT_SEE`.

When it wakes, it looks around and stays with the first person it finds nearby. It looks you in the eyes. It looks up only when its picture shows a person cut off at the top, so their head must be higher. If it still finds nobody after a few seconds, it comes back to level. It does not say it can see you when no face is in its picture.

## Moves like it is alive

When its eyes turn cyan and its antennas tip in, talk right away: the robot tells MaiPai Home you woke it, so your first words are answered without its name (MaiPai Home needs the update of 2026-12-20 or later). While it is awake it never goes completely still, unless its computer is very hot. It breathes: its head rises and falls a little and its antennas drift slowly. Now and then it shifts or glances about. After 3 quiet minutes it starts to look tired: its head sinks, its antennas droop and it breathes more slowly, until you speak or it sees you. After 10 minutes with nobody around it stops glancing about. It does not dance on its own. If its head is up and it stays completely still for 10 seconds, it starts the conversation again by itself, or lies down to sleep if that does not work. If MaiPai Home is slow to answer, the robot shows it is still working: a small tilt of the head after 2 seconds and again after 8 seconds. After 25 seconds with no answer it relaxes its antennas and listens again; an answer that arrives later still plays. It does not say anything on its own. If Home restarts while you are talking, it stays up and reconnects by itself. After 2 minutes without Home, it lies down.

When its computer gets hot, Reachy lowers how often it sends background camera pictures. If it gets hotter, it pauses hand gestures, then stops idle looks. It resumes each job as the computer cools. A warm Reachy also falls asleep after half the usual quiet time. Asked-for pictures and safety moves still happen.

Reachy also watches how warm each motor is. When a motor reaches 60 C, every motor moves at half speed, Reachy stops idle looks and hand gestures, and it lies down with its motors off after 1 quiet minute (not if you turned auto-sleep off). It goes back to normal once every motor is under 55 C. The robot's health panel in MaiPai Home lists each motor's temperature and marks a hot one (MaiPai Home needs a version that shows motor temperatures).

Here is what a person sees and hears as the computer warms up. At about 70 C it says one short line that it is getting warm, and it does not repeat that line while it stays warm; it can say it again after it has cooled. Its eyes stay as they are. At about 85 C, or whenever the computer's own firmware starts slowing the processor for heat, its eyes turn red and pulse, the same look it uses for a stuck motor. With MaiPai Home answering, the robot's card shows the heat level, the temperature and whether it is in that red fault state.

- **Lights the Reachy Eyes.** White when idle, whatever its mood. Blue-green while MaiPai Home is listening to you. A color for each feeling it acts out. As it wakes it blinks until its camera can see (about 15 seconds at most, in a dark room). The eyes dim in a dark room. They are off while it sleeps, and also whenever its motors are off and it is not in a conversation or being held.

## Tells you when something is wrong

- **Answers how it is.** With MaiPai Home answering, you can ask "how's your battery?" or "is everything OK?". It answers from its own readings. Time left is a guess from the voltage, and it has no percentage to give.
- **Says what you should know.** MaiPai Home can have it speak up, for example about a low battery, in your companion's voice. It waits while someone is talking. This needs a MaiPai Home with robot notices.
- **Sounds a home alarm.** When MaiPai Home reports a home alarm, such as smoke, the robot plays a chime and says the alarm line in your companion's voice. It is loud on purpose, it plays even when the robot is asleep, and it repeats until MaiPai Home says the alarm is over. This needs MaiPai Home answering. It is built and tested off the robot, and not yet proven on a robot.
- **Still warns you without Home.** If MaiPai Home cannot be reached, the robot says it itself when its battery has been low for two minutes, and again, more urgently, when it is almost empty. Each is said once until you plug it in. It also calls for help when it falls over.
- **Moves gently on a low battery.** When the battery is low, every motor moves at half speed until you plug it in. While you hold or carry the robot, nothing moves it at all, whichever app asks. It still hears you and answers.

## Notices what happens to it

- **Knows when you pick it up or it falls.** While you hold or carry it, it turns its motors off, then wakes again when you put it down upright. It stops moving and says a short line the moment you pick it up. With MaiPai Home it can also say something while you keep carrying it, when you tilt or shake it, and when you put it down. If it falls over it calls for help every minute until you stand it up. It waits between lines and does not repeat one until it has used the others. With MaiPai Home, these lines are in your companion's voice ([settings](settings.md#the-voice-of-the-recorded-lines)).


- **Listens after it asks you something.** With MaiPai Home, when the robot asks a question it keeps listening for about 15 seconds after it stops talking. Answer without saying its name. This has not been tried with a person yet.

- **Answers a wave.** A wave gets a greeting and an open palm holds it still. This is off until you turn on **Respond to hand gestures** in MaiPai Home, and it has not been tried with a person yet.

## Has manners

- **Turns on asleep and silent.** Configurable.
- **Goes to sleep when it is quiet.** After 10 minutes with no one talking, it lowers its head.
- **Keeps the volume at 90%.** Pollen's own setting is 62%. To pick another level, change `AGENT_VOLUME` in [the settings](settings.md).

## When using MaiPai Home

During a Home conversation, say “that's the TV” while the TV is talking to make Reachy ignore that direction. Say “stop ignoring” to undo it. This feature needs MaiPai Home.

Reachy does not answer everything it hears. When it is not sure you are talking to it, it shows you with its head and says nothing:

- **A quick look.** If you talk about Reachy to someone else, it looks your way for about a second and then looks back. It does not answer.
- **A head tilt.** If you might be talking to it, it turns to you and tilts its head for about two seconds. Keep talking and it answers what you said. Stay quiet and it looks away again.

It tilts its head at most three times in ten minutes. After two tilts in a row that nobody answers from the same place, it stops tilting toward that place for five minutes. These moves need MaiPai Home.

Turn on the robot setting for time-sensitive notices and Reachy wakes up and says a notice out loud when one arrives. It says only notices that are not private. For a private notice it stays quiet, and the notice waits in the app. This needs MaiPai Home.

If the robot cannot reach MaiPai Home, it says nothing on its own. It keeps its head up and gently waves its antennas, one then the other, while it tries again for two minutes. It only says it cannot connect if you try to talk to it. It never says anything when the connection comes back. While it cannot connect, its eyes swap between amber and blue and its antennas wave, one then the other, every few seconds. Until then it cannot tell the time or set a timer, unless you turn on `AGENT_LOCAL_COMMANDS` (tested on a robot with recorded audio only): then say “Hey Reachy”, and after that “what time is it”, “timer”, “louder”, “quieter” or “stop”. Set `AGENT_TIMEZONE` (for example `America/New_York`) so it tells your local time.

You can ask Home to look into what is on the TV. While it works on that, Reachy sends Home a few seconds of what it hears, up to six times. Home turns the sound into words to find names and clues, then drops it. Reachy does this only when an adult asks. It needs MaiPai Home.

With MaiPai Home, the robot keeps the last 100 things it heard you say and answered, so a missed reply can be checked. They stay on the robot and are erased when it restarts.

## What you need

- A Reachy Mini Wireless that is set up and on your Wi-Fi.
- A computer on the same network with SSH. Any Mac or Linux computer works.
- The Reachy Eyes board is optional. MaiPai works without it.

## Be clear about what it is

- **Local AI comes from MaiPai Home.** When [MaiPai Home answers](settings.md#let-maipai-home-answer), the AI runs on your computer. Without it, the chat uses Pollen's cloud service, so your voice leaves your home. The wake word runs on the robot. A version that needs no Home, [the `host/` code](local.md), is not available yet.
- **Privacy while asleep.** Stock keeps an outbound connection to Pollen's hosted service even while asleep. Usage telemetry is off and MaiPai does not contact PostHog; closed mode blocks outside connections when using Mini, Own or Home.
- **The wake word model is for non-commercial use only.** It is licensed CC BY-NC-SA 4.0.
- **MaiPai is an independent project.** Pollen Robotics did not make it and does not endorse it.

## Next

- [Install it](install.md)
- [Change the settings](settings.md)
- [Use the dashboard](dashboard.md)
- [Say a command](commands.md)
- [Moods, gestures, dancing and games](body-shows.md)
- [Add a phone hotspot as a second network](wifi.md)
- [Turn off password login on the robot](ssh-keys-only.md)
- [Fix a problem](troubleshooting.md)
- [Try ten scenes to see if the robot feels like a person](illusion-scenes.md)
