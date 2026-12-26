# Backlog

| ID | Item | Status |
|---|---|---|
| AGENT-TALK-01 | Find and prove the cause of unprompted speech on 2026-12-26 (06:49Z to 06:55Z). Robot-side hold landed in `ec775354`; needs the agent log, Home's turns and a check of follow_up listening. Steps: `docs/dev/agent/design-lessons.md`. | open |
| ROBOT-NET-PROOF-01 | Four proofs that need the robot on and a person in the room: leased-port switch with the four checks, spoken "Hey Reachy" over the leased path, phone-hotspot repeat, dashboard link check. Steps: `docs/dev/agent/robot-window-checklist.md`. Blocked on the owner: the robot's node key expired, so it needs a new auth key and key expiry turned off. | open |
| ROBOT-NET-HELPER-01 | Root helper v4 (`ssh-keys-only`). Blocked on the owner typing the `pollen` password. | open |
| REACHY-URGENT-01 | Robot side of the urgent tier. Declare `urgent_cues`, pin `maipai-bot-host` to the commit of `bot-host-v0.113.0`, write the smoke, fall, child-danger and crying detectors that send only a `Cue` (no words, pictures or sound) through `send_cue`, turn toward the cue, say Home's calm line, and ask "Are you okay?" after a fall through `send_answer`. Blocked by: not built; Home flag `urgent.enabled` is off by default and the proof needs a robot with a person in the room. Built by: this body (detectors), commons bot-host (sender, landed). Done when a test on the runtime path sends all seven kinds to a fake Home and a real unit is proven. | open |

## Bot parity, open rows

Every row below is a row of the bot parity ledger that was not DONE on 2026-12-26. Each names what blocks it and which layer builds it. Exit check for each: the ledger check named in the row id, then `bash scripts/check.sh`.

| ID | Item | Status |
|---|---|---|
| BP-RM-expression-primitives | One shared expression vocabulary rendered per body (now not-yet). Blocked by: not built. Built by: commons bot-host. | open |
| BP-RM-cue-to-primitive | Home cue mapped to one expression primitive (now not-yet). Blocked by: not built. Built by: companion in Home. | open |
| BP-RM-expression-suppression | Expression withheld by a reason (hand near, dock, child) (now not-yet). Blocked by: not built. Built by: companion in Home. | open |
| BP-RM-motion-arbitration | Motion priority: reflex above tracking above idle (now not-yet). Blocked by: not built. Built by: commons bot-host. | open |
| BP-RM-gaze-object-feed | Objects from Look become gaze candidates (now not-yet). Blocked by: not built. Built by: companion in Home. | open |
| BP-RM-mutual-gaze-acknowledge | Look back and nod once when a person faces the bot (now not-yet). Blocked by: not built. Built by: companion in Home. | open |
| BP-RM-knock-detect | Double knock on the body wakes the bot (now partial). Blocked by: not built (proof also needs Reachy powered off). Built by: this body. | open |
| BP-RM-battery-ladder | Battery warns, degrades, docks and sleeps by level (now partial). Blocked by: not built (proof also needs Reachy powered off). Built by: commons bot-host. | open |
| BP-RM-power-panel | Dashboard shows plugged in, on battery or low (now partial). Blocked by: not built (proof also needs Reachy powered off). Built by: commons bot-host. | open |
| BP-RM-thermal-load-shed | Heat drops vision rate, then gestures, then voice (now partial). Blocked by: not built (proof also needs Reachy powered off). Built by: commons bot-host. | open |
| BP-RM-sleep-auto | Sleep when dark and quiet, wake on arrival (now partial). Blocked by: not built (proof also needs Reachy powered off). Built by: this body. | open |
| BP-RM-stop-word | Saying stop ends the turn (now not-yet). Blocked by: not built. Built by: commons bot-host. | open |
| BP-RM-follow-up-window | Mic reopens after a reply for a follow-up (now not-yet). Blocked by: not built. Built by: commons bot-host. | open |
| BP-RM-reply-tags | Mood and overlay tags in a reply parsed once, never spoken (now not-yet). Blocked by: not built. Built by: companion in Home. | open |
| BP-RM-reply-variants | Canned lines come from pools and never repeat (now not-yet). Blocked by: not built. Built by: companion in Home. | open |
| BP-RM-voice-pitch-shift | Voice pitch offset applied the same on every bot (now not-yet). Blocked by: not built. Built by: commons bot-host. | open |
| BP-RM-noise-gate | Steady noise and unvoiced audio dropped before speech to text (now not-yet). Blocked by: not built. Built by: commons bot-host. | open |
| BP-RM-music-detect | Detect playing music from beat and tone (now not-yet). Blocked by: not built. Built by: commons bot-host. | open |
| BP-RM-voiceprint-speaker-id | Match a voice to an enrolled person (now not-yet). Blocked by: owner (enrollment or setup decision first). Built by: companion in Home. | open |
| BP-RM-fallback-lines | Spoken fallback WAV lines when speech engines are down (now not-yet). Blocked by: not built. Built by: commons bot-host. | open |
| BP-RM-local-speech-no-home | Speak and listen through local servers with no Home (now not-yet). Blocked by: not built. Built by: commons bot-host. | open |
| BP-RM-own-llm-brain | Answer from an owner-configured model over HTTP (now not-yet). Blocked by: owner (enrollment or setup decision first). Built by: commons bot-host. | open |
| BP-RM-local-tools | Built-in model: clock, math, units, timers, personality, gated search and notes (now not-yet). Blocked by: not built. Built by: companion in Home. | open |
| BP-RM-child-present-hold | Hold consequential commands while a child is near (now not-yet). Blocked by: not built. Built by: companion in Home. | open |
| BP-RM-safety-alarm | Hub alarm command plays a deterministic alarm (now not-yet). Blocked by: not built. Built by: commons bot-host. | open |
| BP-RM-live-capture-cue | Visible cue whenever mic or camera is live (now not-yet). Blocked by: not built. Built by: commons bot-host. | open |
| BP-RM-face-gallery | Local gallery of enrolled faces (now not-yet). Blocked by: owner (enrollment or setup decision first). Built by: companion in Home. | open |
| BP-RM-wifi-setup | Hotspot, captive portal, QR and serial Wi-Fi setup (now partial). Blocked by: not built (proof also needs Reachy powered off). Built by: commons bot-host. | open |
| BP-RM-wifi-roam-and-saved | Roam to a stronger access point, keep saved networks (now not-yet). Blocked by: not built. Built by: commons bot-host. | open |
| BP-RM-unit-logs-and-capture | Dev: read logs, screen and camera from the robot (now partial). Blocked by: not built (proof also needs Reachy powered off). Built by: commons bot-host. | open |
| BP-RM-bench-measures | Dev: bench battery, wake, wifi and keyword speed (now not-yet). Blocked by: not built. Built by: commons bot-host. | open |
| BP-RM-virtual-unit-playground | Dev: simulated robot in the browser (now not-yet). Blocked by: not built. Built by: commons bot-host. | open |
| BP-RM-idle-face-greeting | Greet on arrival while idle (now not-yet). Blocked by: not built. Built by: companion in Home. | open |
| BP-RM-ambient-vision-note | Silent text note of the room kept for Home (now not-yet). Blocked by: not built. Built by: companion in Home. | open |
| BP-RM-what-are-you-looking-at | Honest answer for why the head points where it does (now not-yet). Blocked by: not built. Built by: companion in Home. | open |
| BP-RM-look-fast-things | Fast local pass names household things (now not-yet). Blocked by: not built. Built by: companion in Home. | open |
| BP-RM-touch-reactions | Touch, tap, pet and shake reactions (now partial). Blocked by: not built (proof also needs Reachy powered off). Built by: this body. | open |
| BP-RM-praise-reaction | Being praised triggers an expression (now not-yet). Blocked by: not built. Built by: companion in Home. | open |
| BP-RM-dance | Short dance on request (now partial). Blocked by: not built (proof also needs Reachy powered off). Built by: this body. | open |
| BP-RM-music-dance | Clear music triggers a liking face and dance (now not-yet). Blocked by: not built. Built by: companion in Home. | open |
| BP-RM-auto-dance-policy | Policy decides when to start and stop dancing (now not-yet). Blocked by: not built. Built by: companion in Home. | open |
| BP-RM-timers | On-unit timers with presets and countdown (now partial). Blocked by: not built (proof also needs Reachy powered off). Built by: this body. | open |
| BP-RM-alarms | Voice alarms at a set time (now not-yet). Blocked by: not built. Built by: companion in Home. | open |
| BP-RM-voice-games | Start a game by voice: play a game, I'm bored (now not-yet). Blocked by: not built. Built by: companion in Home. | open |
| BP-RM-privacy-mute | Mute, vision off and full quiet switches (now not-yet). Blocked by: not built. Built by: commons bot-host. | open |
| BP-RM-character-packs | Signed packs of persona, face, voice, sounds, games (now not-yet). Blocked by: owner (enrollment or setup decision first). Built by: companion in Home. | open |
| BP-RM-thinking-cue-fillers | Thinking cue and filler while the AI thinks (now partial). Blocked by: not built (proof also needs Reachy powered off). Built by: this body. | open |
| BP-RM-listening-cues | Cues show the unit is listening (now partial). Blocked by: not built (proof also needs Reachy powered off). Built by: this body. | open |
| BP-RM-sounds-and-earcons | Own sounds and earcons with a sound set (now partial). Blocked by: not built (proof also needs Reachy powered off). Built by: this body. | open |
| BP-RM-repeat-and-missed | Repeat that and what did I miss (now not-yet). Blocked by: not built. Built by: companion in Home. | open |
| BP-RM-dashboard-remote-control | Dashboard sends live actions to the robot (now not-yet). Blocked by: not built. Built by: commons bot-host. | open |
| BP-RM-wake-word-maker | Record clips in the browser to build a wake word (now not-yet). Blocked by: not built. Built by: commons bot-host. | open |
| BP-RM-avatar-channel | Stream camera frames and receive avatar commands (now not-yet). Blocked by: not built. Built by: commons bot-host. | open |
| BP-RM-diagnostics-bundle | Support bundle and crash notes kept until acknowledged (now not-yet). Blocked by: not built. Built by: commons bot-host. | open |
| BP-RM-self-test | Seven part checks from one self-test (now not-yet). Blocked by: not built. Built by: commons bot-host. | open |
| BP-RM-link-encryption | Robot link uses TLS-PSK key exchange (now not-yet). Blocked by: not built. Built by: commons bot-host. | open |
| BPC-RM-unit-logs | Declare `unit-logs` implemented in commons `bot-host/behaviors` for this bot, with the body half here. Blocked by: not built (commons bot-host, then this body; proof needs Reachy powered off). | open |
| BPC-RM-unit-camera-capture | Declare `unit-camera-capture` implemented in commons `bot-host/behaviors` for this bot, with the body half here. Blocked by: not built (commons bot-host, then this body). | open |
