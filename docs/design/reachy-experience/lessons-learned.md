---
title: "Lessons learned for MaiPai Local on Reachy Mini"
type: reference
audience: developer
---
# Lessons learned for MaiPai Local on Reachy Mini

Every lesson from seven prior-art reviews, the Microduck comparison and our own robot notes, merged into one lookup. Section 1 ranks the twenty that cost the most if ignored. The catalog groups the rest by theme, with trusted numbers, contradictions, unmeasured gaps and plan changes after it.

## How to read this page

- **Microduck comparison: merged.** `L-MD-NN` rows come from the [Microduck comparison][md], a different robot (Rockchip RK3566 board, same Dynamixel XL330 servo family). Its numbers are never counted as CM4 numbers.
- **Ids.** `L-01-NN` to `L-07-NN` are rows of the seven files in [prior-art](prior-art/). `DL-n` is an item of [MaiPai Agent design lessons][dl]. `CR-n` is a finding of the [code review][cr]. `WF` is the [Wi-Fi note][wf]. Each id links to its file.
- **Seen in N.** The number of independent efforts that hit the same issue: the seven prior-art files and the Microduck comparison count one each, and our own robot notes count one. A higher N means a recurring problem.
- **Kinds.** PERF, BUG, WORKAROUND, FIX, LESSON, RISK, as in the sources. A dead end is a LESSON.
- **Numbers.** Each figure names its hardware. "Claimed" means the author gave no method. Our own figures say so. The CM4 is the Compute Module 4 in the Wireless robot.
- **Plan ids** point at [the build and prove plan](build-and-prove-plan.md). The Hub is the brain machine (Home or a nearby computer).

## 1. Read these first

Ranked by the weeks lost if ignored. Row keys such as AU2 point at the catalog in section 2.

1. **Turn off telemetry and prove no outbound calls.** The stock daemon posts usage events by default, "offline" stacks made six hidden outside calls, and a read-only GET reached huggingface.co (SP1: [L-01-33][s1], [L-04-08][s4], [L-05-47][s5], [L-07-12][s7], [CR-2][cr]).
2. **Re-pin the host to the daemon on the robot, and mind the onnxruntime pin.** The host pins SDK 1.11.0 while the robot runs 1.16.0, and onnxruntime 1.27.0 makes the wake word score near zero (WK5, SL4: [CR-1][cr], [L-01-32][s1], [L-02-03][s2], [L-02-42][s2]).
3. **Solve echo before anything else in conversation.** The robot hears itself and cuts its own reply, 14 of 14 replies in one build, and muting the VAD loses barge-in (AU2: [L-05-22][s5], [L-04-09][s4], [L-03-22][s3], [L-06-31][s6]).
4. **Add a silent-microphone watchdog.** The mic returns zero PCM with a healthy control plane, in at least three projects, and only a chip reboot or reopen fixes it (AU1: [L-01-21][s1], [L-05-13][s5], [L-06-29][s6]).
5. **Never script Wi-Fi roaming without a persistent journal.** Our own roam script worked twice and then hung the robot until a power cycle, and the cause is unproven (NW1: [DL-10][dl], [WF][wf]).
6. **Do not ship Pollen or openWakeWord wake heads.** The best Reachy heads are CC BY-NC-SA, so train our own head, with a single-word name that the recognizer spells well (WK4, WK6: [L-02-04][s2], [L-06-06][s6], [L-04-13][s4]).
7. **Measure every speech stage on the CM4 before promising it.** No stage is measured on a Raspberry Pi anywhere in the speech server project, and one fork reports a 2-second clip taking over 170 s on the board (ML6: [L-03-39][s3], [L-05-07][s5], [L-03-41][s3]).
8. **Authenticate or firewall everything on the LAN.** The daemon on port 8000 is open with 106 paths, and speech servers bound to all interfaces expose sessions (SP2: [L-07-01][s7], [L-03-06][s3], [L-04-36][s4], [L-01-37][s1]).
9. **Check motor mode before every move.** Commands succeed with torque off and rejected moves return 200, so the robot "ignores" you (MO1: [L-01-13][s1], [L-05-27][s5], [L-07-13][s7]).
10. **Keep one writer for the head.** Tracker, wobble, breathing and scripted moves fight, and the symptoms are jitter, snap-back and head motion after speech (MO3: [L-02-21][s2], [L-05-45][s5], [L-06-25][s6], [L-01-40][s1]).
11. **Budget memory on the 4 GB board.** One daemon grew to 2 GB in 15 minutes, and `MemoryMax` does nothing while the memory cgroup is disabled (MC1, MC2: [L-06-19][s6], [L-06-20][s6]).
12. **Use an onnxruntime build that runs on the CM4.** The Debian build crashes with SIGILL, and the XNNPACK build halves face-detection time (MC3: [L-01-31][s1], [L-06-03][s6], [L-06-01][s6]).
13. **Time every interval with a monotonic clock.** The robot has no clock battery, a 49-minute jump put it back to sleep, and MaiPai Agent still has `time.time()` calls (SL1: [DL-2][dl], [CR-6][cr], [L-01-07][s1]).
14. **Turn thinking mode off.** It adds 1.45 s to four minutes of silence before each reply, and reasoning text must not reach the speaker (LT3: [L-04-07][s4], [L-06-42][s6], [L-05-65][s5]).
15. **Do not shrink the end-of-turn grace to win latency.** The grace is the endpoint, and shrinking it makes the robot cut in (LT1: [L-03-44][s3], [L-04-02][s4], [L-05-04][s5]).
16. **Choose the model by replaying tool calls.** One 35B model called the dance tool 0 of 8 times and another 8 of 8, and small models also sleep on a casual goodbye (ML2, ML3: [L-04-06][s4], [L-05-34][s5], [L-05-32][s5]).
17. **Test wake accuracy in noise, at distance, with more than one speaker.** Reported 93 percent fell to 33 percent in one scenario, and clean validation sets mislead (WK2: [L-02-06][s2], [L-06-07][s6], [L-06-09][s6]).
18. **Keep motor noise out of the microphone path.** Motor noise raised the floor 3.7 times and lowered speech 0.4 times, and servo whine read as speech at 98 percent confidence (AU3: [L-01-20][s1], [L-05-24][s5]).
19. **Never let an update or installer silently change the robot.** Updates wiped local tweaks, undid a swap, corrupted the daemon venv and crash-looped on power loss (SL3, SL4: [L-05-46][s5], [L-04-39][s4], [L-01-34][s1], [L-01-35][s1]).
20. **Log both ends and surface helper errors.** A silent reply, a deaf robot and a stale deploy each took days because logs said success (SL5, SL6: [L-05-21][s5], [L-05-63][s5], [L-05-54][s5], [DL-7][dl]).

## 2. The catalog by theme

### 2.1 Audio capture and echo

| Key | Kind | What | Numbers | Workaround or fix | N | Sources | Plan |
|---|---|---|---|---|---|---|---|
| AU1 | BUG | Mic returns zero or empty PCM, robot deaf, control plane healthy | -180 dBFS (Lite, firmware 2.1.2); RMS under 5e-4 (docs); 6 incidents in 2 days (Lite, firmware 2.1.4) | XVF3800 `REBOOT`, firmware 2.1.4 or later, reseat the mic ribbon; silent-capture watchdog that reopens then exits for restart; the mono fallback after USB re-enumeration also returns empty | 3 | [L-01-21][s1] [L-05-13][s5] [L-05-14][s5] [L-06-29][s6] | P03 P25 |
| AU2 | RISK | Robot hears itself, cuts its own reply or answers itself | 14 of 14 replies cut (Lite); user level -39.9 dBFS during playback vs -35.1 quiet (XVF3800 on Lite); echo tail 1.5 s in code vs 3 s in README; our drain 450 ms | Chip AEC or WebRTC AEC3 with matching rates; else close mic during playback plus a tail (loses barge-in); count the follow-up window from the playback clock; muting only the VAD is a dead end; keep wake gate and echo cancel on the body | 5 | [L-02-08][s2] [L-03-22][s3] [L-03-40][s3] [L-03-45][s3] [L-04-09][s4] [L-04-10][s4] [L-04-11][s4] [L-05-22][s5] [L-05-23][s5] [L-06-31][s6] | P25 PC1 P04 P03 |
| AU3 | RISK | Motor noise corrupts capture and fools the VAD | Noise floor 3.7x, speech 0.4x, recovery 1 to 2 min (reporter, Pi 5 listed); whine -18 dBFS at 98 percent confidence, 13 false visitors (Lite); speech leads head target only after 400 ms steady direction (Wireless) | Test STT with the head moving; close mic during moves; require sustained speech over a move; quiet-motion mode while listening | 3 | [L-01-20][s1] [L-05-24][s5] [L-06-04][s6] | P03 P05 P25 PC7 P09 |
| AU4 | BUG | Capture stack dies or stalls: PipeWire, PortAudio, wrong default source, fuzzy device match, input overflow | Stall about every 10 s (PipeWire, 16 kHz USB card); 6 overflows per 75 s fell to 0 | Capture from ALSA at native 16 kHz with no resample; resolve device by exact name; self-healing stream with an 8 s watchdog; one broker per device when two readers need it | 3 | [L-03-21][s3] [L-05-17][s5] [L-05-18][s5] [L-05-19][s5] [L-05-44][s5] [L-06-28][s6] | P03 P20 |
| AU5 | BUG | Audio device missing at boot or first plug | Hub and card dropped 12 s after boot (one CM4, kernel 6.12.62); Errno 13 without a udev rule | udev rule and replug; log device list at boot; hardware service | 2 | [L-01-22][s1] [L-05-15][s5] [L-05-16][s5] | P17 P03 P15 |
| AU6 | BUG | Volume resets: 62 percent after a wake, 20 dB low after a USB event | Reset at unpredictable times (Wireless, our test) | Own the setting, apply after every audio start, hold two minutes checking every 3 s, leave voice changes alone | 2 | [DL-1][dl] [CR-10][cr] [L-05-20][s5] | P02 |
| AU7 | BUG | Shared sound card and `play_sound` faults | `aplay` busy; call blocks 1.1 s sometimes vs 40 to 130 ms (WebRTC backend); freezes daemon with no card (4 of 4, sim); idle playbin replays a sound every 12,198 s (fixed 1.15.0); uploaded cue lost, 404 | Play through the daemon (`POST /api/media/play_sound`, absolute path); local backend; off the motion thread; re-upload on 404; never call without a card | 3 | [DL-4][dl] [L-01-24][s1] [L-01-25][s1] [L-01-27][s1] [L-05-29][s5] | P01 P26 |
| AU8 | WORKAROUND | Playback drains late or stutters | End pad raised 0.3 s to 1.2 s; 44.1 kHz resample took over 1 s per 100 ms audio; 100 ms buffers with 300 ms pre-roll; barge-in left queue playing (fixed 1.14.0); 44.1 kHz cues on a 48 kHz clock about 9% off pitch (claimed, Microduck) | Pad 1.2 s; native card rate; 16 kHz TTS output; never feed silence; flush the mixer | 3 | [L-01-26][s1] [L-03-33][s3] [L-05-12][s5] [L-06-22][s6] [L-MD-46][md] | P01 P06 P26 |
| AU9 | LESSON | Direction of arrival: read on one background thread under one USB lock; one project never passed it, so the robot turned about 90 degrees on every wake; config writes need verify | Poll 0.1 s, idle stop 60 s; default 0.0 rad | Cache and lock pattern; wire the XVF3800 value; verified writes | 2 | [L-01-28][s1] [L-01-29][s1] [L-06-10][s6] | P25 |

### 2.2 Latency and turn-taking

| Key | Kind | What | Numbers | Workaround or fix | N | Sources | Plan |
|---|---|---|---|---|---|---|---|
| LT1 | PERF | End-of-turn wait is the largest block of delay | Hosted P50 1.13 s = grace 1.00 s + TTS 0.13 s (hosted GPU); 1.8 s of 4 s (Mac mini M4); fixed 1 s chunks plus 3 silent chunks add 3 s (claimed, CM4 body); endpoint adds about 300 ms with Smart Turn (M3 Max) | Tune against 20 real pauses; do not shrink the grace; semantic end-of-turn model with a short silence window; read `hold_s` in metadata | 4 | [L-03-01][s3] [L-03-36][s3] [L-03-44][s3] [L-04-02][s4] [L-04-29][s4] [L-04-32][s4] [L-05-04][s5] | P05 PC1 |
| LT2 | PERF | Warm and cold runs differ many times over | 275 ms cold vs 53 ms warm (E4B); brain cold start 29 s (Strix Halo), vLLM 5 min (claimed, Thor); vision 8 s cold vs 0.7 s warm (M4); 218 ms Jetson vs 3254 ms Mac M1, one run | Measure inside a conversation; keep-alive pings; warm up after boot | 3 | [L-04-23][s4] [L-04-33][s4] [L-05-05][s5] [L-06-32][s6] | P05 P17 P20 |
| LT3 | PERF | Thinking mode adds silence | 1.45 s vs 0.29 s (Ollama); four minutes (27B, Mac); 40 s (claimed, Qwen3 on Ollama) | `reasoning_effort=none`, `enable_thinking=false`; strip think text before TTS | 3 | [L-04-07][s4] [L-05-65][s5] [L-06-42][s6] | P07 |
| LT4 | PERF | What first audio can reach with local parts | 0.86 s warm with a 26B (2 x RTX 3090: STT 25 ms, LLM 0.68 to 0.78 s); 1.07 s on Orin Nano 8 GB (VAD 26, STT 444, LLM 206, TTS 595 ms); chat start while routing cut 1.08 s to 0.41 s (DGX Spark) | One-sentence TTS batch (`stream_batch_sentences 1`); start chat while routing | 3 | [L-04-03][s4] [L-04-04][s4] [L-05-01][s5] [L-05-06][s5] | P05 P06 P07 |
| LT5 | PERF | Tool, picture and slow-engine turns add seconds with no sign of life | Web search 2.7 to 3.9 s; image turn 3.9 to 4.4 s vs 0.86 s text; VLM first token 1.8 s (Orin Nano); per-request TTS 3.5 to 4.4 s; NPU 10.5 tok/s, first sound about 4.4 s | Acknowledge first (sound or nod); send a picture only when a tool asks; resident TTS worker; short cue on `speech_stopped` | 3 | [L-03-34][s3] [L-04-24][s4] [L-04-42][s4] [L-04-43][s4] [L-05-02][s5] [L-05-08][s5] | P07 P14 P06 PC7 |
| LT6 | PERF | Mic buffers arrive late | 170 to 200 ms before, 20 to 40 ms after (Wireless 1.15.1, author) | `sync=false` on the record appsink | 1 | [L-01-23][s1] | P03 PC1 |
| LT7 | BUG | Barge-in fires falsely or late | Cut-off lag at least 384 ms (default); knock ducks at stock thresholds 0.6 and 0.45; a cough cancels a reply and nothing follows | Duck on onset, confirm after; start 0.75, hold 0.6, min 160 ms; `min_interruption_words 1`; do not send `response.cancel` on every `speech_started`; side talk needs a turn gate; lowering `min_speech_ms` is a dead end | 4 | [L-02-23][s2] [L-02-24][s2] [L-03-23][s3] [L-03-24][s3] [L-03-43][s3] [L-04-30][s4] | PC1 |
| LT8 | BUG | VAD tuning swallows speech or never ends a segment | Threshold 0.15 or lower never ends; 9 of 16 segments dropped (64 to 352 ms voiced vs 384 ms minimum); Silero state never reset; fixed RMS 300 breaks with volume | Server threshold 0.3 or higher; 0.45 and 256 ms for this robot's mic (costs TV pickup); reset VAD state per utterance; use a VAD, not fixed RMS | 4 | [L-03-11][s3] [L-03-12][s3] [L-03-18][s3] [L-04-05][s4] [L-06-41][s6] | P05 |
| LT9 | BUG | Silent or empty reply after a tool call or cancel | About half of replies (llama3.1 8B); 2 of 2 recovered by a follow-up `say`; create right after cancel can complete empty | Hold the follow-up until the turn settles; wait for `response.done`; retry once on empty; stronger model | 3 | [L-02-19][s2] [L-03-26][s3] [L-03-27][s3] [L-05-33][s5] | P07 PC5 PC2 P20 |
| LT10 | LESSON | History must hold only what was heard | 12 characters per second until measured | `conversation.item.truncate` with samples played | 1 | [L-03-25][s3] | P07 |
| LT11 | BUG | Greeting at wake: stray words, plays while muted | "nama" and "stone-faced and silent" spoken (Wireless, our test) | Send no greeting, or name the idle tool; retest after any app or model update | 2 | [DL-9][dl] [L-02-20][s2] | P17 |

### 2.3 Wake word

| Key | Kind | What | Numbers | Workaround or fix | N | Sources | Plan |
|---|---|---|---|---|---|---|---|
| WK1 | PERF | Embedding dominates idle cost | 15 ms per 80 ms frame (CM4, author); 15.7 ms on Pi 5 vs 0.03 ms gated (claimed); transcript-text wake keeps ASR always on | Gate by the sound-card speech flag with energy fallback; 24-frame (1.92 s) pre-roll replayed in about 450 ms; use a keyword model | 4 | [L-01-42][s1] [L-02-01][s2] [L-02-02][s2] [L-06-05][s6] [L-06-34][s6] | P04 |
| WK2 | LESSON | Accuracy claims are narrow and collapse in noise | 93% caught, 2 false in 25 min (one speaker); 91% recall, 0 false in 75 min (custom model); 82, 60, 33, 74, 49% by scenario (72 TTS clips); 18 of 21 clean, 17 of 21 at 10 dB (desktop CPU) | 20 phrases, 2 distances, 30 min of television; validate on noisy real-mic clips (noise augmentation lowered clean validation 5 to 15%) | 4 | [L-02-06][s2] [L-04-12][s4] [L-06-07][s6] [L-06-09][s6] | P04 |
| WK3 | BUG | Clicks, typing and one frame above threshold fire the wake | Lite head 0.91 on typing; threshold 0.5 single frame | Full head, threshold 0.85, consecutive hits plus cooldown, log near misses | 2 | [L-02-05][s2] [L-06-11][s6] | P04 |
| WK4 | RISK | Wake model licenses block shipping | CC BY-NC-SA heads; feature file license unclear | Train our own head and features (20k clips, `max_negative_weight` 400) | 2 | [L-02-04][s2] [L-06-06][s6] | P04 |
| WK5 | BUG | onnxruntime 1.27.0 pin mis-scores the wake word | 0.94 vs near zero (our measurement); strict pin also broke another framework's install | Require 1.28 or later or a range; `--no-deps` install on the ONNX path (no tflite wheels on Python 3.12) | 3 | [L-01-32][s1] [L-02-03][s2] [L-02-07][s2] [L-02-42][s2] | P04 P27 |
| WK6 | LESSON | Recognizers misspell names; a single word beats several | "Lee Chi", "Linksy", "Minnie"; "reachy" not in the Vosk lexicon; 98.15% vs 88.95%; users rename the robot | Pick a single-word name the recognizer spells reliably; keep a spelling list | 3 | [L-04-13][s4] [L-04-48][s4] [L-05-38][s5] [L-06-08][s6] | P04 P21 |
| WK7 | LESSON | Wake belongs on the body, and re-arms when an app exits | Server-side wake cost 43 commits in four days | Keep wake gate and echo cancel on the body | 2 | [L-02-09][s2] [L-03-40][s3] | P04 P12 |

### 2.4 Speech and language models

| Key | Kind | What | Numbers | Workaround or fix | N | Sources | Plan |
|---|---|---|---|---|---|---|---|
| ML1 | RISK | STT invents words on non-speech and covers few languages | 53 of 120 noise clips and 11 of 28 silence clips gave words (Nemotron); 12 of 239 Russian clips ran away; Parakeet v3 covers 25 European languages; Kannada came out as English words | Runaway check; no-speech gate; capabilities probe; auto-language fallback; English-only line in every profile | 3 | [L-03-16][s3] [L-03-17][s3] [L-04-14][s4] [L-05-36][s5] | P05 P21 P25 |
| ML2 | BUG | Tool calling fails by model or server | `dance` 0 of 8 on one 35B model vs 8 of 8 on gemma4:26b; all 17 tools lost on `session.update`; regex stall on unterminated strings; calls written as text; a vision model looped when given tools | Replay one captured request 6 to 8 times per variant; assert tool count in `session.updated`; native tool-call backend; tools to the text model only | 3 | [L-03-29][s3] [L-03-30][s3] [L-03-31][s3] [L-04-06][s4] [L-04-25][s4] [L-05-32][s5] | P07 |
| ML3 | BUG | Small models misbehave: sleep on sign-off, constant emoting, invented camera views, runaway loops | Cap of 12 model calls; invented room on a cold "what do you see" | Remove or gate `go_to_sleep`; trigger words and a follow-up cap; call budget; tell the model to call the camera first | 3 | [L-04-21][s4] [L-04-44][s4] [L-05-34][s5] [L-05-39][s5] | P07 P12 PC3 PC5 |
| ML4 | LESSON | Prompt shape for small models | 6,000 tokens of tools; persona about 2,200 tokens; 3,500 input tokens per visitor with a 90 s idle reset | Examples, not prohibitions; stable prefix and a short tool list; one sentence, no markdown; mid-conversation `system` items get hoisted, so use marked user messages | 5 | [L-03-28][s3] [L-04-27][s4] [L-04-28][s4] [L-05-64][s5] [L-06-35][s6] | PC2 PC4 PC6 P07 |
| ML5 | BUG | TTS engine and voice faults | Unknown voice ignored while `session.updated` echoes it; Kokoro crash; chatterbox q4 near silence; Orpheus-3B real-time factor 2.23; mlx 0.32.0 silent tails; Qwen3-TTS unusable on ROCm and Blackwell; "..." spoken as "asterisk" | Prove the voice by audio hash, not by echo; pin mlx 0.32.1 or later; own server maps voices; filter no-reply at protocol level | 3 | [L-03-14][s3] [L-03-15][s3] [L-03-35][s3] [L-04-17][s4] [L-04-26][s4] [L-04-34][s4] [L-05-35][s5] [L-05-61][s5] | P06 PC3 |
| ML6 | LESSON | No CM4 numbers exist for any default speech stage | Only Apple M3 Pro in the speech server docs; "Pi5" board: distil-whisper over 170 s for a 2 s clip, Kokoro "8x real time" (claimed) | Measure Silero, Smart Turn, Phonon 31M and Kitten on the CM4; run the brain off the robot | 3 | [L-03-05][s3] [L-03-39][s3] [L-03-41][s3] [L-05-07][s5] | M-R6 P06 Route A |
| ML7 | BUG | Gesture and emotion names do not match | 8 wrong clip names returned 404; "happy" vs `cheerful1`; classifier under p 0.05 chose fear on 30% of neutral sentences | Validate names against the daemon list at start; alias table with suffix match; calm fill-ins | 3 | [L-02-16][s2] [L-05-37][s5] [L-06-27][s6] | P10 |
| ML8 | PERF | Gesture classifier cost and model load | 62 ms user turn, 97 ms robot sentence (CM4); load 1.3 s to 0.4 s memory-mapped; audio fell 1.55 s behind for 3.4 s; 118 MB int8, partial downloads up to 96 MB | Load at start off the event loop; remove `.incomplete` files | 1 | [L-02-13][s2] [L-02-14][s2] [L-02-15][s2] | P10 P03 P27 |
| ML9 | LESSON | Safety alerts and memory must not depend on the model | Small model dropped the third chained call; Mem0 needs an LLM extractor (about 400 MB, estimate); embedded store is single-writer | Direct handler for alerts; embeddings-only store with one writer; keep session history on the hub | 2 | [L-04-20][s4] [L-06-14][s6] [L-06-36][s6] [L-06-40][s6] | NEW-B P29 |
| ML10 | BUG | Server hand-off faults | A non-JSON frame or `"audio": null` ends the session; canceled HTTP stream blocks the next turn; TTS failed to load after another process took both GPUs | JSON text only; `exclude_none`; load the LLM first; pin a fixed commit | 2 | [L-03-09][s3] [L-03-10][s3] [L-03-32][s3] [L-04-40][s4] | P20 P08 |

### 2.5 Motion and the control loop

| Key | Kind | What | Numbers | Workaround or fix | N | Sources | Plan |
|---|---|---|---|---|---|---|---|
| MO1 | BUG | Commands succeed with torque off | Loop 49.5 Hz with 0 errors while limp; rejected move returns 200; no motion on first launch; wedged bus after rapid restarts | Check `motor_control_mode` before every move; `EnsureMotorMode`; read `/api/move/running`; stop and start cycle; reboot a wedged bus | 3 | [L-01-13][s1] [L-05-25][s5] [L-05-26][s5] [L-05-27][s5] [L-07-13][s7] | P09 P12 P20 |
| MO2 | BUG | Control loop and daemon survival | 50 Hz target, pass at 48 Hz or more; one motor read failure over 1 s stops the daemon; our tick thread has no error guard; 100 Hz breathing target buzzes the head | Survive a daemon restart and re-enable without a snap; guard the tick; skip-if-unchanged send threshold (0.25 degree in one fork) | 3 | [L-01-01][s1] [L-01-02][s1] [L-02-22][s2] [L-05-11][s5] [CR-3][cr] | P09 P20 |
| MO3 | BUG | Two writers fight for the head | Tracker overrides moves; wobble plus tracking leaves the head moving 3 s after speech; "look left" snaps back after a 2 s hold; `set_target` ignored during a move | Single writer; pause tracking during gestures; quiesce wobble, offsets and tracking before scripted moves | 4 | [L-01-06][s1] [L-01-40][s1] [L-02-21][s2] [L-05-45][s5] [L-06-25][s6] | P09 PC7 |
| MO4 | BUG | Head snaps | Oversized first target after `enable_motors` killed the daemon (4 retries); `wake_up()` roll 20 degrees; recenter from 25 degrees startled | One `goto_target` to neutral over 1 s before streaming (5 s in one fork); timed goto; clamp 1.5 degrees per frame | 3 | [L-01-05][s1] [L-05-28][s5] [L-06-26][s6] | P09 P12 |
| MO5 | BUG | Servo oscillation and settling | Body yaw plus or minus 0.4 degree at 3 Hz (P gain 200); 1.7 to 1.9 mm drop at torque cut | P 120 removes it (unconfirmed); test with margin | 1 | [L-01-10][s1] [L-01-11][s1] | P09 P12 |
| MO6 | LESSON | Face control law | Targets 50.8 Hz; 1 s pose history | Pair each face position with the pose at capture time | 2 | [L-06-02][s6] [L-06-30][s6] | P09 |
| MO7 | LESSON | Sleep and wake semantics differ by release and path | Goodbye sleep began 11.5 s after `response.done` after the fix; wake predicate on commanded targets; app-stop behavior flipped 1.11 and 1.14; standby vs deep stop | Same predicate; wait for audio end, mute mic, 30 s cap; own wake and sleep; flip `create_response` and `interrupt_response` while asleep | 4 | [L-01-08][s1] [L-01-09][s1] [L-01-12][s1] [L-02-10][s2] [L-02-11][s2] [L-02-27][s2] [L-02-31][s2] [L-04-31][s4] | P12 |
| MO8 | LESSON | Knock-to-sleep fails | IMU about 114 Hz; the robot's own moves read as knocks | Revisit only with a filter that knows commanded motion | 2 | [DL-5][dl] [CR-4][cr] | P16 |
| MO9 | BUG | Stray and idle motion | Background dance loop for weeks (PID file purged from temp); idle choice 60/16/16/8 percent | State in a persistent path; adopt and kill strays | 2 | [L-02-28][s2] [L-05-55][s5] | P13 |
| MO10 | LESSON | Speech wobble runs inside the daemon from playback audio; Placo and NN kinematics are dead ends | 50 ms hop, six outputs | Call `/api/media/wobbling/enable` or reproduce; analytical engine | 1 | [L-01-39][s1] [L-01-44][s1] | PC7 P09 |
| MO11 | BUG | Servo bus and policy faults | One dropped bus read stopped the policy, about 8 twitches a minute; NaN look target held joints until restart; two state rules fought (61 naps and 59 braces in under a minute, simulator); a stop never finished because the EMA tail stayed at 7.4e-14; gears lost 2 teeth in about 17 impacts (cap 1000 mA from 1750) | Coast 3 ticks and reset after 200 ms; refuse non-finite targets at the seam and add a 500 ms deadman; minimum dwell between states; compare against exact zero never; check the current limit first (Reachy firmware unknown) | 1 | [L-MD-08][md] [L-MD-12][md] [L-MD-13][md] [L-MD-14][md] [L-MD-22][md] [L-MD-23][md] [L-MD-24][md] | P09 P13 P24 |
| MO12 | BUG | Torque transitions drop or topple the robot | Torque cut sagged forward; torque on pulled a seated robot over; fall trigger looped at about 58 degrees; idle head moved an untrained model input (collapse about 3 s after release); pickup v1 missed head lifts | Ramp to rest 1 s then hold 1 s; hold where it is at torque on; arm triggers after 200 ms upright; idle off when a model owns the inputs | 2 | [L-MD-18][md] [L-MD-19][md] [L-MD-20][md] [L-MD-21][md] [L-MD-39][md] | P12 P13 P16 |
| MO13 | BUG | Servo census and repair | Unplugged servo read as a bad release; replacement servo at factory id 1 and 57,600 baud was invisible; a flashed servo keeps a hardware alert until reboot | Census at start; auto-adopt; reboot servo after flash | 1 | [L-MD-15][md] [L-MD-16][md] [L-MD-17][md] | P19 P24 |

### 2.6 Camera and vision

| Key | Kind | What | Numbers | Workaround or fix | N | Sources | Plan |
|---|---|---|---|---|---|---|---|
| CV1 | PERF | Idle camera and encoders burn CPU | 40% of a core at 1280x720 and 30 fps (Wireless); first WebRTC frame about 2 s, 2 of 60 captures gave none in 15 s; YUYV about 5 fps vs MJPG 30 or more (claimed, Thor) | IPC feed capped at 10 fps; release the camera when unused; one audio session; force MJPG; retry with a 15 s timeout; idle test pattern cost 29.4% at 720p30 and 0.7% at 256x144 and 5 fps (RK3566); one remote viewer costs a third of a core (claimed) | 4 | [L-01-17][s1] [L-05-10][s5] [L-07-14][s7] [L-MD-04][md] [L-MD-51][md] | P14 |
| CV2 | PERF | Face detection and recognition cost on the CM4 | YuNet 35.7 ms CPU vs 19.1 ms XNNPACK, 2 threads (Wireless); 53 to 59% (Rust) and 88% (Python) at 10 fps; pipeline about 0.5 core; SFace disabled for CPU contention (claimed); objects about 0.6 s per frame on 2 of 4 cores (claimed) | Fixed-input model plus XNNPACK build; recognition and objects on the hub; poll every 2 s; confirm 3 of 5 frames | 4 | [L-01-16][s1] [L-05-48][s5] [L-06-01][s6] [L-06-17][s6] [L-06-18][s6] | P14 P23 |
| CV3 | BUG | Aim errors | Tracking 20 to 35% too large off-center (open); Wireless shipped the Lite's intrinsics (f about 828 px) | Check our pin; PR 1629 matches faces by direction | 1 | [L-01-18][s1] [L-01-19][s1] | P14 P23 |
| CV4 | LESSON | Camera answers need care | "I can't see" was no fault: frames returned in 0.05 s at about 21 KB (Wireless, our test); cold model invented a room; photo taken before a head turn ended | Log every camera request; wait for the move, then capture; tell the model to call the tool | 3 | [DL-7][dl] [L-04-21][s4] [L-04-22][s4] | P14 P07 |
| CV5 | RISK | Vision memory traps (hub) | Second model copy on MLX; weights offloaded to CPU in unified memory | Separate small vision model; pin to the GPU in fp16 | 2 | [L-04-35][s4] [L-05-51][s5] | P14 |
| CV6 | BUG | Hand-landmark leak | About 30 MB per min on aarch64 (Pi-class, measured) | Delete the hands model; recreate pose every 300 s | 1 | [L-06-23][s6] [L-06-24][s6] | P23 P27 |
| CV7 | PERF | Video pipeline costs hide in transforms, inference and restarts (RK3566 numbers, same lesson on any small board) | Rotating in GStreamer left 7 to 8 fps with 5,522 RGA failures and SoC 97 C; 60 ms blocking inference stalls the stream (claimed); a service restart under the camera froze the stream; auto-exposure converged once and stopped; one INT8 scale zeroed scores under 0.9 (27 of 30 kept after fix); an unreadable encoder device made a day of silent failure | Transform while resizing; inference on a thread; restart the media daemon after a dependent restart; software exposure loop at 2 Hz; boxes as fractions if we quantize; log media failures | 1 | [L-MD-03][md] [L-MD-32][md] [L-MD-33][md] [L-MD-34][md] [L-MD-35][md] [L-MD-44][md] | P14 P23 |

### 2.7 Power and thermal

| Key | Kind | What | Numbers | Workaround or fix | N | Sources | Plan |
|---|---|---|---|---|---|---|---|
| PT1 | RISK | Servo faults hide: input-voltage latch on battery, errors only logged, no battery reading | 6.4 to 6.5 V read vs 7.0 V limit (1.10.0 Wireless, reporter) | `reboot()` per servo; daemon 1.15.0 adds a 6 V cap; read errors from the log; probe I2C ourselves; Microduck read 0 percent at 4.99 V on a regulated bench, so servo voltage is not a battery level; whether Reachy's bus voltage follows the battery is unknown (G18) | 2 | [L-01-03][s1] [L-01-04][s1] [L-01-45][s1] [L-MD-42][md] [L-MD-43][md] | P24 |
| PT2 | RISK | CM4 reboots on GPIO23 noise under motor activity | Every 5 to 15 min at 10 to 12 Hz targets (1.7.1) | 200 ms debounce not enough; disable the service; check our image | 1 | [L-01-14][s1] | P17 P24 |
| PT3 | PERF | CPU and heat budget | Python daemon 34.8% vs 19.0% idle (CM4); queue polling about 100 wakeups per s per pipeline | Budget for the Python daemon; avoid polling; mains power for the brain; Microduck: unused IMU stream 4.5% of a core, pad polling cut from 50 to 100 down to 10 messages per s | 3 | [L-01-15][s1] [L-03-20][s3] [L-MD-05][md] [L-MD-07][md] | P24 P27 |
| PT4 | BUG | Board freezes and silence after long uptime | Eyes board freeze needs a 2 min power-off ([reachy-eyes#3](https://github.com/brainwavecollective/reachy-eyes/issues/3)); a watchdog setting suspected on another board; audio silent after long uptime | Restart the daemon; one data point only, cause unproven | 3 | [DL-6][dl] [L-05-31][s5] [L-06-21][s6] | P15 P24 P20 |
| PT5 | PERF | A detector at full rate cooked the board; health showed temperature but not its cost | 95 C with CPU held at 408 of 1800 MHz (RK3566, measured); now paced at 2 Hz; unused depth ranging gating would save 0.5% (dead end) | Pace vision by heat; show the clock ceiling in health; measure before gating | 1 | [L-MD-01][md] [L-MD-02][md] [L-MD-06][md] | P14 P24 |

### 2.8 Memory and CPU on the Compute Module 4

| Key | Kind | What | Numbers | Workaround or fix | N | Sources | Plan |
|---|---|---|---|---|---|---|---|
| MC1 | BUG | Daemon memory growth on a 4 GB Pi | 1791 to 2007 MB, then 178 MB after the fix (measured); Python 187 vs Rust 82 MB (CM4); about 2.4 GB and 2.5 cores free while the chat app runs (our plan) | Reconnect storm plus 32 glibc arenas: `MALLOC_ARENA_MAX=2`, move the token | 2 | [L-01-15][s1] [L-06-19][s6] | P17 P24 |
| MC2 | BUG | `MemoryMax` ignored: memory cgroup disabled in the device tree | `cgroup_disable=memory` | Patch boot args; check `/proc/cgroups` | 1 | [L-06-20][s6] | P24 |
| MC3 | BUG | ONNX Runtime crashes with SIGILL on the CM4 | Debian build | Pollen's `onnxruntime-cm4-xnnpack` or the shim | 2 | [L-01-31][s1] [L-06-03][s6] | P27 P23 |
| MC4 | PERF | Python start delay, model loads and thread caps block or slow | Start 6.5 s vs 0.5 s Rust (CM4); loading Silero set torch to 1 thread, CPU STT 2 to 3 times slower | No heavy imports at boot; `--torch_num_threads` | 3 | [L-01-30][s1] [L-02-14][s2] [L-03-19][s3] | P17 |
| MC5 | RISK | Hub-side memory budgets | 16 GB VRAM or 24 GB unified; 8 to 9 GB of 24 GB (Mac); Qwen3-TTS stack 4.8 GB (peak 5.3) froze a 16 GB Mac; 223 MB free on 8 GB Jetson; about 30 GB host overhead, OOM at fraction 0.65 (MaiPai Agent) | Keep 3 percent free; measure after a ten-minute talk; load the LLM first; swap; budget the boot storm | 3 | [L-03-05][s3] [L-04-15][s4] [L-04-16][s4] [L-05-49][s5] [L-05-50][s5] | Route A P24 |
| MC6 | WORKAROUND | GPU wheel and CUDA traps (hub only) | CPU-only pip wheel; CUDA 13 vs 12.9; build needs 8 GB swap | Build from source, pinned wheels, swap during build | 1 | [L-05-52][s5] [L-05-53][s5] [L-05-60][s5] | none |
| MC7 | RISK | Rust daemon is not shippable yet | Not a systemd unit | Watch only | 1 | [L-01-43][s1] | none |

### 2.9 Network and Wi-Fi

| Key | Kind | What | Numbers | Workaround or fix | N | Sources | Plan |
|---|---|---|---|---|---|---|---|
| NW1 | BUG | Wi-Fi chip sticks to one AP, and a scripted roam hung the robot | Forced scan listed about 10 APs, several 20 to 40 dB stronger; roamed -69 to -31 and -85 to -31 dBm, then unresponsive until power cycle (Wireless, our test); power save off did not cure stalls (3% loss to router, 10% to hub, one robot) | No roam scripts without a persistent journal and a link recorder; fix at the APs (BSS transition, minimum RSSI, 802.11r off); `roamoff=1` is forum-only | 2 | [DL-10][dl] [WF][wf] [L-02-18][s2] [L-02-37][s2] | P18 |
| NW2 | BUG | Half-open links and silent drops | Host never notices a half-open hub link; hub replays unacked commands at reconnect; one 2-day hunt "server says connected" | Last-message deadline; count audio frames at the hub; acknowledge failures | 2 | [CR-11][cr] [CR-12][cr] [L-05-63][s5] | P18 P20 |
| NW3 | RISK | Address and isolation assumptions | AP client isolation at one venue; stale IP broke a demo; `/etc/environment` not seen by daemon subprocess; older daemons lack an mDNS record; phone probe 5 s, tick 10 s, join wait 45 s | Print config at start; resolve by name; the HTTP probe is the real test; hotspot fallback; manual IP | 2 | [L-02-32][s2] [L-02-33][s2] [L-05-41][s5] [L-05-42][s5] [L-05-43][s5] | P18 P17 |
| NW4 | BUG | BLE provisioning pitfalls | iOS 0.11.3 and earlier froze or dropped; `WIFI_STATUS` after key exchange can return the last reply (retry 3); wizard success needs a Hugging Face account | Read again until mode or SSID present; robot-reported join as success; seal the password with X25519, HKDF salted by the PIN, AES-GCM | 2 | [L-02-34][s2] [L-02-35][s2] [L-02-36][s2] [L-07-15][s7] | P18 P17 |
| NW5 | WORKAROUND | Saved names and fallback | Phone hotspot name has U+2019; hotspot fallback joined and pinged at about 110 ms (our test) | Match exact bytes; priority 10 vs 100 | 1 | [DL-10][dl] [WF][wf] | P18 |
| NW6 | LESSON | Phone and channel limits | WebRTC data channel drops messages over 64 KiB; phone cannot open HTTP UI (mixed content); apps that release media drop the phone session | Chunk or avoid; system browser plus LAN address; coalesce progress notices over BLE (20-byte notifications looked hung, Microduck) | 3 | [L-01-38][s1] [L-02-39][s2] [L-02-40][s2] [L-MD-47][md] | P17 P20 |

### 2.10 Startup and lifecycle

| Key | Kind | What | Numbers | Workaround or fix | N | Sources | Plan |
|---|---|---|---|---|---|---|---|
| SL1 | BUG | Clock jumps at boot | No RTC; a 49 min jump read as 10 quiet minutes and auto-sleep fired; first HF sign-in failed | Monotonic clock for every interval; wall time only for display; MaiPai Agent still has `time.time()` timers | 3 | [DL-2][dl] [CR-6][cr] [L-01-07][s1] [L-01-36][s1] | P17 |
| SL2 | LESSON | Wake takes 10 to 17 s and the stock tone lies | Head up at 2 s, session about 10 s, mic live at 14 to 17 s (Wireless, our test); "toudoum" plays at head lift | Show a connecting state; ready cue from a real signal; silencing `wake_up.wav` has hard links in the uv cache | 2 | [DL-3][dl] [CR-5][cr] | P12 P17 |
| SL3 | BUG | Crash loops and failed starts | First OTA can corrupt the daemon venv (open); power loss during install crash-loops; app fails after reboot on daemon 1.9.0; silent crash at import | Atomic installs; never run the stock updater on our install; run the import by hand; log config at start | 3 | [L-01-34][s1] [L-01-35][s1] [L-02-25][s2] [L-05-40][s5] | P19 P20 P17 |
| SL4 | RISK | Updates change or undo behavior | SDK update 1.11 to 1.15.1 wiped tweaks; updater reverts a swap; v1.1 dropped installed tools; Realtime events renamed; `--mode` deprecated, 40 open PRs; some stand-in servers lack `response.cancel` | Own the loop in our host; back up, verify, roll back; pin a commit; recorded-event conformance test | 4 | [L-01-12][s1] [L-02-26][s2] [L-02-30][s2] [L-03-38][s3] [L-04-18][s4] [L-04-19][s4] [L-04-39][s4] [L-05-46][s5] | P19 RA1 |
| SL5 | BUG | Stale deploys and self-killing scripts | `rsync --relative` left a stale file, 3 tests invalid; `pgrep -f` matched its own shell; editing a running launcher broke cleanup; kit log has binary bytes after power loss | Hash-verify every deploy; anchored patterns; `grep -a`; `nohup setsid` from `ssh -f` | 3 | [DL-8][dl] [L-04-41][s4] [L-05-54][s5] | P17 |
| SL6 | BUG | Failures hide | Helper stderr hidden, every log "success"; camera tool writes no log; audio silent after long uptime | Surface helper errors; end-to-end loopback test; log both ends | 3 | [DL-7][dl] [L-05-21][s5] [L-05-63][s5] | P20 |
| SL7 | PERF | Brain-side stalls | Session deaf 35 to 105 s every 1 to 3 min (hosted, Wireless); NPU stall 18 in 2,800 | Slot poll every 2 s, 12 s no-token rule, restart the model only | 2 | [L-02-18][s2] [L-05-30][s5] | P20 |
| SL8 | LESSON | The AI worked first try; the body took days | Days vs one try (claimed) | Spend effort on body tests | 1 | [L-05-62][s5] | Route A |
| SL9 | BUG | Updater and install path faults | 4 install bugs passed 418 tests (`systemctl restart a b` fails whole); boot recovery reverted a good release while the policy still loaded; postinstall restarted the updater mid-apply; exact API version match refused the recovery client; a new required health field broke older readers; "first start" keyed on boot only left a robot limp; copied defaults froze a fleet's gains at kP 120; update refuses a clock before 2025-01-01; release key readable by anyone with push access | Per-unit restart and an artifact-install test; ask health at the end of the budget; log and serve on a version mismatch; default every new field; key on boot id plus start second; write only changed keys; guard our release key; auto-rollback off by default | 2 | [L-MD-26][md] [L-MD-27][md] [L-MD-28][md] [L-MD-29][md] [L-MD-30][md] [L-MD-31][md] [L-MD-38][md] [L-MD-41][md] [L-MD-48][md] [L-MD-50][md] | P17 P19 P02 |
| SL10 | BUG | Logs and identity | Log dedup never fired (40-line logs, 200 MB journal cap); an unplugged IMU logged 3,600 lines an hour; IMU reopened in a tight loop on the bus the codec shares; recent logs lost at power cut (zram); Bluetooth address changed across 16 boots | One line a minute; backoff; small durable log; SoC serial as identity (CM4 serial for us) | 2 | [L-MD-09][md] [L-MD-10][md] [L-MD-11][md] [L-MD-45][md] [L-MD-49][md] | P20 P03 P18 |

### 2.11 Security and privacy (telemetry, outbound calls)

| Key | Kind | What | Numbers | Workaround or fix | N | Sources | Plan |
|---|---|---|---|---|---|---|---|
| SP1 | RISK | Telemetry and outbound calls on by default | PostHog EU since 1.13.0, events every 60 s on our robot; six outside paths found by `strace` in "offline" software; a read-only GET calls huggingface.co `whoami-v2`; Silero fetched from GitHub with `trust_repo=True`; runtime model downloads; hosted keys in default setups | `REACHY_MINI_TELEMETRY=0` or `PUT /api/telemetry`; `ORT_DISABLE_TELEMETRY=1`, `HF_HUB_OFFLINE=1`, dataset refresh 0, bind 127.0.0.1; pre-bake caches; no HF login; egress drop rules | 8 | [CR-2][cr] [L-01-33][s1] [L-02-41][s2] [L-03-07][s3] [L-04-08][s4] [L-05-47][s5] [L-05-59][s5] [L-06-16][s6] [L-07-12][s7] | N06 P19 P20 P27 |
| SP2 | RISK | Unauthenticated daemon and servers on the LAN | Port 8000, 106 paths; DNS rebinding and cross-site writes fixed in 1.12.0; speech server `0.0.0.0` exposes sessions and LLM proxy; `--localhost-only` never changed the bind; model server `ws://` with no token | nft input rule limited to the hub; host and origin checks; token or loopback tunnel; prove with a connect from a second host | 4 | [L-01-37][s1] [L-03-06][s3] [L-04-36][s4] [L-04-37][s4] [L-07-01][s7] [L-07-16][s7] | P18 P20 P27 |
| SP3 | RISK | Credentials left on the robot | Default `pollen` and `root` SSH in helper scripts; our `NOPASSWD:ALL` grant dated 2026-12-09; HF token mode 644 | Remove the sudoers file when the work ends; `chmod 600`; installer must not rely on defaults | 2 | [L-04-38][s4] [L-07-02][s7] [L-07-08][s7] | P19 P27 |
| SP4 | FIX | Daemon and BLE hardening to keep | CORS wildcard replaced; upload suffix allow-list (8); BLE name limited; BLE advert always on, PIN is last 5 digits of an 18-digit serial; hardware id hashes the same serial; launcher rewrites service files each boot | Pin 1.16.0 or later; disable BLE after setup; prove with a reboot test | 1 | [L-07-03][s7] [L-07-04][s7] [L-07-05][s7] [L-07-06][s7] [L-07-07][s7] [L-07-17][s7] | P18 P19 P27 |
| SP5 | RISK | Untrusted code and input | App install of an HF Space runs code as `pollen`; apps share one unsandboxed venv; server fetches any `http` image URL; camera text can inject prompts; MCP URLs now allowed | `busy` refusal; refuse URL images; fence scene text as untrusted; token from environment | 4 | [L-02-38][s2] [L-02-43][s2] [L-02-44][s2] [L-03-08][s3] [L-06-38][s6] [L-07-11][s7] | P22 P14 P07 P27 |
| SP6 | LESSON | Privacy cut belongs in the audio chip and camera sensor | Mic mute pin plus routing; sensor test pattern | Copy the design; never persist across restart | 1 | [L-01-41][s1] | New (privacy) |
| SP7 | RISK | Stored personal data and consent | Camera frames kept in a demo store; a public figure's voice cloned; clips with no license note | Embeddings only; written consent | 2 | [L-04-47][s4] [L-06-37][s6] | P23 P29 P06 |
| SP8 | LESSON | Advisory fields and vendor statements disagree | Vendor says 1.11.0 safe, GitHub says fixed in 1.12.0 | Verify in installed code | 1 | [L-07-09][s7] [L-07-10][s7] | P19 |

### 2.12 Licensing

| Key | Kind | What | Numbers | Workaround or fix | N | Sources | Plan |
|---|---|---|---|---|---|---|---|
| LI1 | RISK | Wake heads are non-commercial | CC BY-NC-SA | See WK4 | 2 | [L-02-04][s2] [L-06-06][s6] | P04 |
| LI2 | RISK | Model and voice terms oblige or restrict | Gemma Terms not OSI; Pocket TTS CC-BY-4.0 needs credit; Qwen3-TTS terms unread; cloned and unlicensed voice data | Read terms before packaging; credit in docs; written consent | 3 | [L-03-42][s3] [L-04-47][s4] [L-05-57][s5] [L-05-58][s5] | P06 P07 |

### 2.13 Claims versus measured reality

| Key | Kind | What | Numbers | Workaround or fix | N | Sources | Plan |
|---|---|---|---|---|---|---|---|
| CL1 | LESSON | Hosted figures are stale or do not transfer | Space said "30 ms" Parakeet, production runs a 30B Nemotron STT (20.6 GiB, 271 ms P50 at 0.25 s on DGX Spark); talk and Space disagree on interval and LLM | Set our own baseline on the brain machine; cite code and PRs, not articles | 1 | [L-03-01][s3] [L-03-02][s3] [L-03-03][s3] [L-03-04][s3] | P05 P07 |
| CL2 | LESSON | A claim covers only a slice | "Sub-200 ms" is about 110 ms of 1 s; README lists tools that never run, "offline" with cloud TTS, "3 s" omitting a 2 s wait; stop under 500 ms proven on a mock; barge-in assumed to work; cry detection has no recall figure | Read each claim against the stage list; read the code | 3 | [L-04-10][s4] [L-04-46][s4] [L-06-15][s6] [L-06-33][s6] [L-06-39][s6] | P05 P06 PC1 |
| CL3 | LESSON | Closed issues and advisory text are not proof | 7 plan-only issues closed with no code in 9 days; advisory ranges disagree with code | Check linked PRs and the installed code | 2 | [L-02-45][s2] [L-07-09][s7] | none |
| CL4 | LESSON | Dead ends, do not retry without new facts | Speech-to-speech on 16 GB; Orpheus-3B; chatterbox q4; in-app local backend (reapplied each update); Speaches for interruption; lowering `min_speech_ms`; shrinking grace; muting the VAD; noise augmentation; recreating the hand model; Placo; knock-to-sleep; scripted roaming | Per row elsewhere | 5 | [L-01-44][s1] [L-03-43][s3] [L-03-44][s3] [L-03-45][s3] [L-04-45][s4] [L-05-61][s5] [L-06-09][s6] [L-06-24][s6] [DL-5][dl] [DL-10][dl] | none |
| CL5 | LESSON | Swapping only the Realtime server keeps every stock tool, camera and gesture | 17 tools worked on gemma4:26b (2 x RTX 3090) | `HF_REALTIME_CONNECTION_MODE=local`, `HF_REALTIME_WS_URL` | 1 | [L-04-01][s4] | Route A |
| CL7 | LESSON | Behavior judgment from a shipped companion | Cooing at every scratch annoyed people (petting off by default); held, startle and preen were cut as unreliable (claimed); a mode inferred from background frames flapped; README showed remote control as autonomy and buyers expected an AI pet; walking depth lesson does not apply | Rate-limit cues; ship fewer behaviors; explicit modes beat inferred; keep "Not available yet" | 1 | [L-MD-25][md] [L-MD-36][md] [L-MD-37][md] [L-MD-40][md] [L-MD-52][md] | PC4 P13 |
| CL6 | LESSON | Small items, low risk, kept for completeness | Phone view stuck live after sleep; HA polls every 30 s; NVIDIA path needs 65 GB and 28 GB disk; manual-commit turns not honored; latency metadata v2; audio-native first token 1.19 s vs 794 ms text (Orin Nano Super); wired Lite lacks USB speaker; timers need ids and storage; alarm dismiss without wake word; expired HF token on public downloads | Each in its source row | 1 | [L-02-12][s2] [L-02-17][s2] [L-02-29][s2] [L-02-46][s2] [L-03-13][s3] [L-03-37][s3] [L-05-09][s5] [L-05-56][s5] [L-06-12][s6] [L-06-13][s6] | P12 P24 S05 NEW-A |

## 3. Numbers we can trust

### 3.1 Measured on the Compute Module 4 or Pi-class hardware

"Trust" here means a named person measured it on the named board. Single-speaker or single-unit figures say so. Re-measure on our robot before relying on a row.

| Figure | Hardware | Who and how | Source |
|---|---|---|---|
| Face tracking pipeline 50.8 Hz targets, about 0.5 core, 56 ms | Wireless CM4 | Pollen, measured in `reachy_mini_gst` | [L-06-02][s6] |
| YuNet 35.7 ms CPU vs 19.1 ms XNNPACK at 2 threads | Wireless CM4 | Pollen, ort-xnnpack README | [L-06-01][s6] |
| Face tracking 53 to 59% (Rust), 88% (Python), 10 fps | CM4 | Daemon author | [L-01-16][s1] |
| Daemon idle 34.8% (Python) vs 19.0% (Rust); 187 vs 82 MB | CM4 | Daemon author | [L-01-15][s1] |
| Start to ready 6.5 s (Python) vs 0.5 s (Rust) | CM4 | Daemon author | [L-01-30][s1] |
| Mic buffer delay 170 to 200 ms before, 20 to 40 ms after `sync=false` | Wireless 1.15.1 | PR 1638 author | [L-01-23][s1] |
| Wake embedding 15 ms per 80 ms frame; 93% caught, 2 false in 25 min | CM4 | PR 1626 author, one speaker | [L-01-42][s1] |
| Gesture classifier 62 ms and 97 ms; load 1.3 s to 0.4 s; first audio median 141 ms over 87 turns | CM4 | PR 614 and 630 author, live session | [L-02-13][s2] [L-02-14][s2] |
| Idle camera capture 40% of a core at 1280x720, 30 fps | Wireless | Issue reporter | [L-01-17][s1] |
| Daemon memory 1791 to 2007 MB then 178 MB | 4 GB Pi | Project ADR measurement | [L-06-19][s6] |
| Hand-landmark leak about 30 MB per min | aarch64 Pi | Same project | [L-06-23][s6] |
| Servo input voltage 6.4 to 6.5 V vs 7.0 V limit | 1.10.0 Wireless | Issue reporter | [L-01-04][s1] |
| Mic noise floor 3.7x, speech 0.4x, recovery 1 to 2 min | Pi 5 listed | Issue reporter | [L-01-20][s1] |
| Body yaw plus or minus 0.4 degree at 3 Hz; 1.7 to 1.9 mm sleep drop | 1.12.0 Wireless | Issue reporters | [L-01-10][s1] [L-01-11][s1] |
| `play_sound` blocks 1.1 s sometimes vs 40 to 130 ms | Wireless, WebRTC backend | Issue reporter | [L-01-24][s1] |
| Wake takes 10 to 17 s to a live mic; head up at 2 s | Our Wireless robot | Us, journal times | [DL-3][dl] |
| Camera frame about 21 KB in 0.05 s | Our Wireless robot | Us | [DL-7][dl] |
| Hotspot fallback ping about 110 ms; roams -69 to -31 and -85 to -31 dBm | Our Wireless robot | Us | [WF][wf] |
| Reset to volume 62 seen after wake and boot | Our Wireless robot | Us | [DL-1][dl] |
| About 2.4 GB and 2.5 cores free with the chat app running | Our Wireless robot | Us, per the plan | [plan][plan] |

### 3.2 Claimed, or measured on other hardware

| Figure | Hardware | Status | Source |
|---|---|---|---|
| End of speech to full audio 3.3 to 3.5 s; first LLM chunk 1.2 to 1.3 s | CM4 over Wi-Fi to a GPU cluster | Claimed by the author | [L-05-03][s5] |
| Fixed 1 s chunks add 3 s per turn | CM4 | Claimed in a blog | [L-05-04][s5] |
| Distil-whisper over 170 s for a 2 s clip; Kokoro "8x real time" | Board labeled Pi 5 | Claimed | [L-05-07][s5] |
| Object detection about 0.6 s per frame on 2 of 4 cores | CM4 | Claimed | [L-06-18][s6] |
| Wake 15.7 ms per frame, 0.03 ms gated | Pi 5 | Claimed on a model card | [L-06-05][s6] |
| Wake accuracy 82, 60, 33, 74, 49% by scenario; 98.15% vs 88.95% | None (TTS clips) | Measured by the author, no robot | [L-06-07][s6] [L-06-08][s6] |
| Keyword spotter 18 of 21, 1.4% of one core | Desktop CPU | Measured, synthetic clips | [L-04-12][s4] |
| Hosted first audio 1.13 s P50, 1.19 s P95 | Hosted GPU | Production logs | [L-03-01][s3] |
| Warm first audio 0.86 s; image turn 3.9 to 4.4 s | 2 x RTX 3090 | Measured | [L-04-03][s4] [L-04-24][s4] |
| First audio 1.07 s stage by stage | Orin Nano 8 GB | Measured | [L-05-01][s5] |
| End-of-turn 4 s to 590 ms | M3 Max | Measured | [L-04-32][s4] |
| Gemma 4 E4B 10.5 tok/s on NPU | VENTUNO Q | Measured | [L-05-08][s5] |
| Sub-200 ms for speech in and out | Jetson | Claimed | [L-06-33][s6] |
| Qwen3 thinking added 40 s | Ollama | Claimed | [L-06-42][s6] |
| Mem0 about 400 MB | None | Estimate | [L-06-36][s6] |
| YUYV 5 fps vs MJPG 30 fps | Thor | Claimed | [L-05-10][s5] |
| Stop latency under 500 ms | Mock | Not measured on hardware | [L-06-39][s6] |
| SoC 95 C, clock held at 408 of 1800 MHz; idle test pattern 29.4% then 0.7%; unused IMU 4.5% of a core | Rockchip RK3566 (Microduck) | Measured, different board | [L-MD-01][md] [L-MD-04][md] [L-MD-05][md] |
| Gears lost 2 teeth in about 17 impacts | XL330-class servo (Microduck) | Measured, same servo family | [L-MD-13][md] |

## 4. Contradictions

| Topic | Source A | Source B | What decides it |
|---|---|---|---|
| Wake cost on the CM4 | 15 ms per 80 ms frame, author-measured, CM4 ([L-01-42][s1]) and a code docstring claim ([L-02-01][s2]) | 15.7 ms per frame on a Pi 5 ([L-06-05][s6]) | Same figure on two chips is a warning. Measure on our CM4 (gap G1). |
| Echo tail after playback | 1.5 s in code, 3 s in README ([L-06-31][s6]) | Our drain 450 ms ([L-02-08][s2]) | Replay test with the robot's own voice at 1 m (gap G3). |
| Does barge-in work on this robot | "Just works", untested ([L-04-10][s4]); stock robot cancels on board ([L-03-22][s3]) | User level fell to -39.9 dBFS during playback ([L-04-09][s4]); 14 of 14 self-cuts ([L-05-22][s5]) | Different boards and firmware. Test on ours (G3, G8). |
| Space STT speed | "30 ms P50" Parakeet ([L-03-03][s3]) | Production Nemotron 30B at 271 ms ([L-03-02][s3]); talk numbers differ again ([L-03-04][s3]) | Code and PR 970 over articles. |
| Which release fixed the daemon web bugs | Vendor: 1.11.0 not vulnerable ([L-07-10][s7]) | GitHub: fixed in 1.12.0 ([L-07-09][s7]) | Pin 1.16.0 or later, grep the installed code. |
| MCP tool URLs | Blog: no arbitrary URLs ([L-02-44][s2]) | App now allows them (PR 622) | Code wins. |
| Wake accuracy | 93% caught ([L-02-06][s2]); 91% recall, 0 false in 75 min (custom model) | 33% in a noisy far scenario ([L-06-07][s6]) | Scenarios, not one clean set (G12). |
| Wi-Fi roaming | Forced roam improved signal by 38 to 54 dB ([WF][wf]) | Same script preceded a hang needing a power cycle ([DL-10][dl]) | Unproven cause. No retry without journal and recorder (G6). |
| Power save as cause of stalls | 3% and 10% loss before the fix ([L-02-37][s2]) | Turning it off did not cure the stalls ([L-02-18][s2]) | Not the cause on that robot. |
| Greeting | Silent greeting wording fixes the stray word ([DL-9][dl]) | Greeting plays while muted ([L-02-20][s2]) | Send no greeting in Local. |
| App stop behavior | Sleep 1.5 s later in 1.11 | Zero pose, motors on in 1.14 ([L-01-12][s1]) | Own wake and sleep in our host. |
| Face CPU cost | 53 to 59% for tracking ([L-01-16][s1]) | Whole pipeline about 0.5 core ([L-06-02][s6]); recognition disabled for contention ([L-05-48][s5]) | Different loops; measure the pipeline we build (G13). |
| Servo bus voltage as battery level | Charger lifts it above 7.0 V on Reachy (`motors.py:47`, per the Microduck comparison) | Microduck read 0 percent at 4.99 V on a regulated bench ([L-MD-42][md]) | Unknown for Reachy. Read it on our robot (G18). |
| Where speech models run | CM4 can host nothing speech-sized ([L-05-07][s5]) | Gesture and wake models run on the CM4 ([L-02-13][s2]) | Small models fit; speech and LLM go to the hub. |

## 5. Gaps nobody measured

None of the `verify.sh` modes below exist yet. Writing each is the first step of its plan entry. A threshold marked "first run" has no base: run once on the stock robot, record it, then fix it.

| Key | Gap | Proof test | Threshold |
|---|---|---|---|
| G1 | Wake word CPU on our CM4, gated and ungated | `bash scripts/verify.sh robot-wake-cpu` (samples the wake process for 5 min idle with the TV off) | Gated at most 5% of one core; ungated reported; median inference at most 15 ms per 80 ms frame |
| G2 | VAD, Smart Turn, TTS and STT real-time factor on the CM4 | `bash scripts/verify.sh robot-speech-bench` (same 5 sentences, 3 repeats) | Silero at most 8 ms per 32 ms frame; any stage with real-time factor above 1.0 stays on the hub |
| G3 | Self-hearing with the board's own echo cancellation | `bash scripts/verify.sh robot-echo` (20 replies at 60 dB, listener at 1 m, count self-cuts and self-wakes) | 0 self-cuts, 0 self-wakes; user level during playback within 6 dB of quiet |
| G4 | STT accuracy with the head moving | `bash scripts/verify.sh robot-motor-noise` (same 20 phrases moving and still) | Word error rate moving at most 1.5 times still; no VAD trigger from motion alone in 10 min |
| G5 | Eight-hour memory and CPU on the CM4 | `bash scripts/verify.sh robot-soak` (reads RSS of every service each minute) | Growth at most 50 MB per hour per service; `grep memory /proc/cgroups` shows enabled 1 |
| G6 | Wi-Fi hang evidence | `ssh robot journalctl --list-boots` after a power cycle, then a 20 min walk with a link recorder (no radio changes, decision 0006) | At least 2 boots listed; no silent gap over 30 s in the recorder |
| G7 | End-to-end first audio on route A over our Wi-Fi | `bash scripts/verify.sh robot-first-audio` (20 spoken turns, `turn_latency` metadata) | P50 and P95 recorded on the first run; later P95 at most 1.25 times the first run |
| G8 | Barge-in on the robot | `bash scripts/verify.sh robot-barge-in` (20 interruptions at 1 m) | Duck within 300 ms in at least 18 of 20; 0 ducks from 10 knocks |
| G9 | Thermal and throttling in a 30 min conversation | `ssh robot 'vcgencmd measure_temp; vcgencmd get_throttled'` every 10 s | Temperature at most 80 C; `get_throttled` stays `0x0` |
| G10 | Supply voltage under motion on battery | `bash scripts/verify.sh robot-power` (30 min motion, read the servo voltage) | No reading under 7.0 V; no servo error latched |
| G11 | Outbound traffic from the robot | `ssh robot sudo tcpdump -ni any not net 192.0.2.0/24 -c 1` over 1 h with a conversation | 0 packets to non-LAN addresses except NTP |
| G12 | Wake accuracy on our head | `bash scripts/verify.sh robot-wake-room` (20 phrases, 2 distances, 3 speakers, then 30 min of television) | At least 90% caught at 1 m; at most 1 false wake per 30 min |
| G13 | Vision and tracking budget during a conversation | `bash scripts/verify.sh robot-vision-cpu` (tracker plus chat for 10 min) | Whole-board CPU at most 70%; camera at least 10 fps |
| G14 | Daemon restart recovery | `ssh robot sudo systemctl kill -s KILL reachy-mini-daemon`, then read pose | Host re-enables within 10 s; head speed under 30 degrees per second; no snap |
| G15 | Eyes board freeze trigger | 20 wake and sleep cycles with the board logged | Count freezes; goal 0 in 20; any freeze is reported with the journal |
| G16 | Boot to ready | `bash scripts/verify.sh robot-boot` (10 boots, monotonic clock) | Median set by the first run; no auto-sleep within 5 min of boot |
| G18 | Servo bus voltage vs battery on our robot | `bash scripts/verify.sh robot-bus-voltage` (read at full charge, 50%, charging, on a bench supply) | Table of four readings; no battery percent shown until the mapping is proven |
| G17 | Realtime server conformance | `bash scripts/verify.sh server-conformance` against a recorded event log | Every event the app uses present, including `response.cancel` and `conversation.item.truncate` |

## 6. Changes to the build and prove plan

| Plan entry | Change | Lessons |
|---|---|---|
| Blocker 1 (SDK pin) | Also pin `onnxruntime` at 1.28 or later or a range; re-record fixtures at 1.16.0; grep installed code for advisory fixes | [CR-1][cr] [L-01-32][s1] [L-02-03][s2] [L-07-10][s7] |
| Blocker 2 (telemetry) | Widen to an egress audit: telemetry, `whoami`, Silero fetch, NLTK, model downloads, `HF_HUB_OFFLINE=1`, loopback binds; proof is G11 | SP1 |
| New blocker | Add a nft rule limiting port 8000 to the hub, and remove the temporary sudo grant at the end of the work | [L-07-01][s7] [L-07-02][s7] |
| Route A | Add a conformance test (G17); pin a server commit; no auth means firewall to the robot; no CM4 claims for any speech stage until G2 | [L-04-18][s4] [L-04-19][s4] [L-03-06][s3] [L-03-39][s3] |
| P01 | Cue through the daemon; re-upload on 404; end pad 1.2 s; never call `play_sound` without a card | AU7 AU8 |
| P02 | Apply volume after every audio start and USB event, not once | AU6 |
| P03 | Silent-capture watchdog with reopen then exit; resolve device by exact name; ALSA at native 16 kHz; log device list at boot | AU1 AU4 AU5 |
| P04 | Train our own single-word head; gate by speech flag; consecutive hits; threshold 0.85; test in scenarios (G12); reset VAD per utterance | WK1 to WK7 |
| P05 | Never shrink grace to cut delay; VAD threshold floor 0.3 server, 0.45 robot mic; no-speech gate; measure before promising (G2) | LT1 LT8 ML1 ML6 |
| P06 | 16 kHz TTS output; one-sentence batch; prove voice by audio hash, not echo; licenses | ML5 AU8 LI2 |
| P07 | Thinking off; replay tool calls per model; call budget; strip reasoning text; keep tool list short | LT3 ML2 ML3 ML4 |
| P09 | Check motor mode first; one writer; neutral `goto` before streaming; guard the tick; refuse non-finite targets and add a deadman | MO1 MO2 MO3 MO4 MO11 |
| P10 | Validate emotion names at start; alias table | ML7 |
| P12 | Ramp to rest and hold before torque off; goodbye waits for audio end; one sleep predicate; flip response flags while asleep; own wake and sleep | MO7 |
| P13 | Persistent state path; adopt and kill strays; minimum dwell between states | MO9 MO11 MO12 |
| P14 | Pace vision by heat; transforms during resize; inference off the loop; wait for the move before capture; log every camera request; fence scene text; release the camera when idle | CV1 CV4 CV7 PT5 SP5 |
| P15 | Count eyes board freezes (G15); record journal | PT4 |
| P16 | Keep knock detection out until a motion-aware filter exists; arm tip triggers after 200 ms upright | MO8 MO12 |
| P17 | Boot id plus start second for first-start marks; monotonic clock; hash-verify deploys; print config at start; no greeting; warm-up after boot | SL1 SL5 LT2 LT11 |
| P18 | Half-open link deadline; no roam script (journal first); HTTP probe as join test; AP isolation check; BLE seal; disable BLE after setup | NW1 to NW4 SP4 |
| P19 | Atomic installs; never run the stock updater; roll back on failure; verify advisories in code; per-unit restart; artifact-install test; health asked at the end of the budget | SL3 SL4 SP8 SL9 |
| P20 | Survive daemon restart (G14); surface helper errors; log both ends; brain stall watchdog | MO2 SL6 SL7 NW2 |
| P23 | Offload recognition and objects to the hub; XNNPACK build; restart pose model on a timer if MediaPipe is used | CV2 CV6 |
| P24 | Show the clock ceiling with temperature; servo census; read voltage and servo errors (G10, G18); throttling (G9); memory cgroup and `MALLOC_ARENA_MAX=2`; probe I2C for battery | PT1 to PT5 MC1 MC2 MO13 |
| P25 | Wire DoA; test AEC (G3); XVF3800 reboot on silence; read DoA off-thread | AU1 AU2 AU9 |
| P27 | Pollen's XNNPACK onnxruntime or shim; pin Silero; no `trust_repo`; ship models in the wheelhouse | MC3 SP1 SP5 |
| PC4 | Rate-limit nonverbal cues; explicit modes | CL7 |
| PC1 | Duck on onset, confirm after; never cancel on every `speech_started`; echo tail from playback clock | LT7 AU2 WK2 |
| PC7 | Close mic during moves; quiesce wobble before scripted moves | AU3 MO3 MO10 |
| P29 | One writer for the store; history on the hub; embeddings only, no stored frames | ML9 SP7 |
| P26 | Play cues at the card's native rate | AU8 |
| New: privacy cut | Hardware mute and sensor pattern, never persisted | SP6 |
| New: RA1 | Realtime conformance test and event contract | SL4 |

[s1]: prior-art/01-pollen-platform.md
[s2]: prior-art/02-pollen-apps-and-wake.md
[s3]: prior-art/03-speech-to-speech-server.md
[s4]: prior-art/04-desktop-local-forks.md
[s5]: prior-art/05-jetson-and-gpu-builds.md
[s6]: prior-art/06-feature-builds.md
[s7]: prior-art/07-security-and-reverse-engineering.md
[dl]: ../../dev/spark/design-lessons.md
[wf]: ../../dev/spark/wifi.md
[cr]: code-review.md
[plan]: build-and-prove-plan.md
[md]: microduck-comparison.md
