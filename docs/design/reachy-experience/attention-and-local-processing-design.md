---
title: "Reachy attention and local processing"
type: explanation
audience: developer
---
Resource limits and behavior timings below are proposals requiring robot measurements.

> **Not available yet.** This MaiPai Local design is unbuilt and untested on a robot. MaiPai Agent remains the working product.

See [evidence, model placement, and tradeoffs](attention-placement.md) for documented platform facts and the proposed inference split.

## One attention arbiter

Extend the pinned host arbitration, attention and gaze modules as described in [placement](attention-placement.md#evidence-and-rule-changes). Keep their existing priority order and constants until measurements justify a change. Home intents carry expiry; daemon tracking remains the offline gaze fallback.

Inputs carry capture time, coordinate frame, confidence and expiry: speech, DoA, anonymous tracks, playback, Home verdicts, commands and motor health. Outputs are target, reason, lease and bounded trajectory; speech permission stays separate.

Priority: motor safety/sleep and “stop looking” inhibit first; explicit target next; bounded novel-sound reflex next; Home-selected speaker next; raised hand, continuity and idle last. A sound reflex never steals an explicit target. “Stop looking” persists until resume. Home resolves pronouns from context or asks; it never guesses from appearance.

**Initial tuning guesses:** evaluate at 20 Hz; reject evidence older than 500 ms. Smooth the current track continuously, with a 3-degree dead zone. Require a challenger to exceed current confidence by 0.2 for 400 ms and hold each subject at least 1.5 seconds. Explicit commands bypass dwell, not safety. Use 0.4 to 0.8 second eased turns with measured velocity/acceleration limits. Hold a lost track for 700 ms, then relax instead of searching wildly. Glance away for 0.5 seconds every 8 to 15 seconds when socially appropriate. Overlap or ties retain the current subject. Home intents expire after 2 seconds unless renewed; stale reconnect traffic cannot regain control.

## Environment and phone behavior

A level rise may trigger a silent startle before classification. Turn only with reliable direction. Home interprets sound evidence; it makes no emergency verdict. Return to the previous subject and ask only when quiet policy allows.

Sound reactions default off. They run only when the per-robot `device.ambient` setting is `continual`; off means no sound stream or classifier. Use cooldowns and suppress known TV and self-playback sources. Quiet hours suppress ambient turns and questions. Bark permits a brief pet search. General object detection is request-only.

For a call, gaze targets the phone region using sound bearing and an on-demand nearby-computer “cell phone” object detection. Screen-face detection is optional refinement. Call mode gates replies only; gaze needs no setup ceremony. Associate phone audio with that region using timing, lip activity and call context; DoA alone cannot distinguish a nearby owner and phone speaker. Gaze at the phone region when the remote caller speaks and at the owner when they speak. “Mom really thinks you're cute” lets Home direct the answer to the established phone participant. Mom talking to someone else produces no reply. Ambiguity holds gaze and stays quiet; call mode is not blanket permission to answer.

## Offline and privacy

Without Home, retain ducking, stop/wake, settings, sleep, volume, cached gestures and anonymous face continuity. Fixed commands use commons fixtures; no semantic “her,” sound naming or unsolicited questions. A nearby Stack without Home supplies no substitute social judgment. Show disconnection once, respecting quiet; never switch automatically to Stock. Camera off removes visual inputs; microphone off disables voice resume. Uncertain clocks keep quiet restrictions until refreshed.

Guests and call participants are ephemeral. Save no recordings, transcripts, embeddings, names or histories without consent. Bound audio buffers, clear tracks at session end and send only enabled-purpose evidence. Diagnostics use aggregate counters. Quiet output does not stop streaming; provide separate hearing and microphone controls.

### First robot qualification slice

Run the daemon/app and a second reader on the processed microphone channel together while the app talks. Record RSS/PSS, CPU, double-talk, missed frames and duck/stop latency. The initial phone fixture is phone-region gaze with no screen face found. Proof format: `processed_channel_second_reader: PASS rss_mb=<n> cpu_pct=<n> dropouts=<n>`. The owner must be present for the robot run.


## Attention proofs

First robot slice: run the daemon/app and a second reader on the processed microphone channel while the app talks. Record RSS/PSS, CPU, double-talk, missed frames and duck/stop latency. Proof: `processed_channel_second_reader: PASS rss_mb=<n> cpu_pct=<n> dropouts=<n>`. The first robot fixture requires the owner. The first phone fixture is phone-region gaze with no screen face found.

Then replay stale, wrong-frame and competing-writer proposals; test offline stop/wake, volume and sleep; test alternating speakers, crossings and lost tracks; and test phone/owner alternation plus sound cooldowns. Robot qualification records thermal and battery results before any budget or parity claim.
