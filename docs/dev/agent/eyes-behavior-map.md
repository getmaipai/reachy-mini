---
title: "Reachy Eyes behavior map"
type: reference
audience: developer
---
# Reachy Eyes behavior map

What the Reachy Eyes LED board does in each robot state. This is the behavior of the [interim companion kit](https://github.com/getmaipai/reachy-mini/blob/main/agent/README.md), decided on 2026-12-09. The MaiPai host's own eyes client should match it when the local brain replaces the kit.

## Base looks by robot state

Everything else plays on top of these and returns to them.

| State | When | Eyes |
|---|---|---|
| Asleep | Head down in the sleep pose | Off |
| Getting sleepy | Sleep move or sleep tool started | Amber, fading down |
| Waking | Head leaves the sleep pose | White fading up, two blinks |
| Idle | Awake, nothing happening, care mood plain | White, gentle breathing |
| Idle, cared for | Awake and idle, the care mood is happy (a pat or a conversation today) | Amber, a little dimmer, gentle breathing |
| Idle, neglected | Awake and idle, no care for as many days as Home's rule says (7 by default) | Blue, dim, gentle breathing |
| Listening | Home is listening for you (the antennas are up), for up to 10 s | Cyan, steady |
| Thinking | The person finished, before the reply | White, uneven eyes, shimmer |
| Speaking | The robot is talking | White, slightly deeper breathing |
| Error | The robot's daemon is not answering | Red, slow pulse |

## Emotions by family

Pollen's conversation app plays emotions from its recorded library. Each family gets one color and one light movement, so the eyes read clearly without a design per emotion. All 87 library moves are covered. When the app names a plain intent ("sad", "happy") instead of a move, the kit maps it to the closest move.

| Family | Eyes | Emotions |
|---|---|---|
| happy | Amber, bright, lively breathing, a pulse and a double blink | cheerful1, enthusiastic1, enthusiastic2, proud1, proud2, proud3, success1, success2, grateful1, welcoming1, welcoming2 |
| laugh | Amber, bright, two quick double blinks | laughing1, laughing2 |
| love | Magenta, deep breathing, one long blink | loving1 |
| calm | Cyan, soft breathing | serenity1, calming1, relief1, relief2, understanding1, understanding2, helpful1, helpful2 |
| curious | White, bright, one small pulse | curious1, attentive1, attentive2, inquiring1, inquiring2, inquiring3, come1, waiting |
| thinking | White, uneven eyes, shimmer | thoughtful1, thoughtful2 |
| surprised | White, full brightness, starts with a flash | amazed1, surprised1, surprised2, oops1, oops2 |
| scared | Cyan, dim, uneven, shimmer, starts with a flash | scared1, fear1, anxiety1 |
| sad | Blue, dim, two long blinks | sad1, sad2, downcast1, lonely1, resigned1, exhausted1, tired1, boredom1, boredom2 |
| dying | White, stuttering blinks, fades out, then back on | dying1 |
| rage | Red, strong pulsing | furious1, rage1, frustrated1, reprimand1, reprimand2, reprimand3, go_away1, displeased1, displeased2 |
| annoyed | Red, mild pulsing, two double blinks | irritated1, irritated2, impatient1, impatient2 |
| disgust | Green, dim, uneven eyes | disgusted1, contempt1 |
| unsure | White, dim, uneven eyes | confused1, uncertain1, lost1, incomprehensible2, indifferent1, uncomfortable1 |
| shy | White, dim, uneven eyes | shy1 |
| yes | White, two small pulses | yes1 |
| no | White, two dips | no1, no_excited1 |
| sadyesno | Blue, dim, two long blinks | yes_sad1, no_sad1 |
| sleep | Amber, fading down | sleep1, mini-deep-sleep |
| wake | White, gentle breathing | wake-mini-up |
| party | Party mode: color per beat | dance1, dance2, dance3 |
| electric | Party mode, cyan base with shimmer | electric1 |
| knock | White, three blinks | toc-toc-toc |
| sweep | Party mode | switch-personality |
| tag | Blue, strong pulsing | write-tag |

## Dances and routines

- **Dances:** party mode. The color steps to a new one on each beat, blinks on the sharp hits, and goes back to white at the end.
- **Blinking:** random gaps of 1 to 12 seconds, sometimes a double blink. Paused while listening.
- **Breathing:** a gentle brightness swell while idle, deeper when calm.
- **Two eyes, slightly different:** a small difference between the eyes so they look alive.
- **Keep-alive:** every 5 seconds the kit checks that the board answers. After 3 misses it stops sending and retries every 30 seconds.

## Room brightness

The robot has no light sensor, but its camera reports how hard it works to see. Every 10 seconds, while the camera runs, the kit reads the sensor's exposure and gain. A dark room means long exposure, so the eyes dim. Changes glide over about 30 seconds and never happen mid-sentence. Picture brightness would not work, because auto-exposure makes every room look equally bright.

| Room | Eye level |
|---|---|
| Dark | 0.15 |
| Dim, one lamp | 0.35 |
| Normal | 0.60 |
| Bright daylight | full |

## Not possible yet

- Brightness that follows the robot's voice while it talks: the app's log carries no voice level, so speaking uses breathing instead.
- Custom colors: the firmware has an RGB command, but it is untested.
