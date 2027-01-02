---
title: "Robot heat and microphone baseline"
type: reference
audience: developer
---
# Robot heat and microphone baseline

Measured on one Reachy Mini Wireless with MaiPai Agent on 2027-01-01, plugged in. Three 30 minute heat runs (a sample every 30 s) and one read of the microphone board's settings. The temperature stayed at 56.4 C or below and no throttle flag was set.

## Heat and CPU

CPU is percent of one core (the CM4 has four), averaged over the 30 minutes.

| Measure | Asleep | Awake, idle | Awake, conversation open |
|---|---|---|---|
| CM4 temperature, C | 51.6 to 56.4 | 52.1 to 56.0 | 52.1 to 56.0 |
| Throttle flags | 0x0 | 0x0 | 0x0 |
| Motor mode | disabled | enabled | enabled |
| Fan, rpm (median, highest) | 0, 9,980 | 7,072, 12,288 | 6,970, 10,004 |
| Fan samples reading 0 rpm | 39 of 60 | 8 of 60 | 10 of 60 |
| Load average | 1.7 | 7.1 | 7.5 |
| Robot daemon | 41% | 141% | 139% |
| `home_body.py` | not running | 80% | 72% |
| `home_client.py` | 5% | 26% | 26% |
| `agent_service.py` | 4% | 7% | 7% |
| Highest motor temperature, C | 35 | 36 | 35 |

Limits of these runs:

- "Conversation open" means the session was open. Nobody talked, and the robot did not speak.
- The wake listener's figure is left out: it restarted during the runs, which makes its average wrong.
- Motor current was not measured. The daemon's API does not report it, and reading the motor bus directly would compete with the daemon.
- The fan cycles on and off, so read its median together with the number of 0 rpm samples.

## Microphone board (XVF3800) settings

Read with `GET /api/audio/config/parameter/{name}` on the robot. Nothing was written. Firmware `VERSION` is 2.1.4.

| Setting | Value |
|---|---|
| `AUDIO_MGR_MIC_GAIN`, `AUDIO_MGR_REF_GAIN` | 90, 8 |
| `AEC_HPFONOFF`, `AEC_AECEMPHASISONOFF`, `AEC_FAR_EXTGAIN` | 2, 1, -6 |
| `AEC_ASROUTONOFF`, `AEC_ASROUTGAIN` | 1, 1.0 |
| `SHF_BYPASS`, `AEC_FIXEDBEAMSONOFF` | 0, 0 |
| `PP_AGCONOFF`, `PP_AGCMAXGAIN`, `PP_AGCDESIREDLEVEL`, `PP_AGCTIME` | 1, 64, 0.0045, 0.9 |
| `PP_AGCGAIN` (moves with the room) | 11.66 |
| `PP_MIN_NS`, `PP_MIN_NN` | 0.15, 0.51 |
| `PP_ECHOONOFF`, `PP_DTSENSITIVE`, `PP_NLATTENONOFF` | 1, 1, 1 |
| `PP_ATTNS_MODE`, `PP_ATTNS_NOMINAL`, `PP_ATTNS_SLOPE`, `PP_GAMMA_E` | 0, 1, 1, 1 |
| ALSA volume: microphone, speaker | 100, 90 |

These values are the starting point for tuning. Whether a different value helps speech recognition is not known: that needs recordings of a person speaking before and after.
