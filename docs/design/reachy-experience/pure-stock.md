---
title: "Pure Stock behavior"
type: reference
audience: developer
summary: "Inventory of MaiPai behavior changes on the Reachy Mini and their Stock restoration paths."
---
# Pure Stock behavior

Stock means the robot behaves as Pollen ships it. Select `stock` with `~/maipai-kit/brain-mode.sh stock`; select `spark` to reapply MaiPai behavior. The dashboard brain switch invokes this command on the robot after changing the app endpoint. Analytics is off by default and controlled by a dashboard privacy switch. A mode change must never reset the choice.

| Behavior change (source and lines) | Persistence | Undo in Stock mode |
|---|---|---|
| Boot/start/restart jobs and forced boot volume (`spark/install.sh:72-75`; `spark/run.sh:1-15`; `spark/default-volume.sh:1-14`) | Crontab plus runtime | Restore saved crontab; stop kit and wake listener. |
| Wake word, microphone borrowing, idle sleep, boot behavior, volume hold (`spark/kit_service.py:39-51, 580-740`) | Runtime | Stop kit/listener; runtime guard prevents restart actions. |
| Eyes, pulses, ready chime, emotion cues (`spark/kit_service.py:37-38, 354-370, 519-540, 848-`) | Runtime; generated cue files persist in `~/maipai-kit/sounds` | Stop kit; cue files are inert. |
| Quiet startup personality (`spark/silent-start.sh:8-27`) | Profile and `startup_settings.json` | Restore saved startup settings. The copied `silent_start` profile can remain unused. |
| Wake tone restoration after an earlier silent kit (`spark/kit_service.py:397-429`) | Pollen asset, saved copy in kit | Restore the package-record-verified original; if absent or invalid, reinstall Pollen's package. |
| Analytics preference (`host dashboard`) | User setting | Off by default; dashboard switch; never reset by a mode change. |
| Root helper and sudoers grant (`spark/system/90-root-helper.sh`) | Persistent privilege | Remove helper and narrow/restore sudoers grant; earlier installs may not preserve prior file. |
| Daemon offline environment (`spark/system/reachy-daemon-offline.conf`) | `HF_HUB_OFFLINE=1` | Remove override in Stock; this also affects store app installs. |
| Root helper and sudoers grant (`spark/system/90-root-helper.sh`) | Persistent privilege | Remove helper and grant; existing installs may lack a recoverable prior sudoers file. |
| Daemon offline environment (`spark/system/reachy-daemon-offline.conf`) | `HF_HUB_OFFLINE=1` | Remove override in Stock; it affects store app installs. |
| User PipeWire units masked (`spark/system/15-user-audio-off.sh:1-20`; `spark/system/maipai-system:50-56`) | Global systemd masks | Hook undo unmasks; exact prior mask state was not captured by earlier installs. |
| Persistent capped journal (`spark/system/30-journal.sh:1-19`; `spark/system/maipai-system:38-50`) | Journald drop-in | Hook undo removes drop-in; any earlier drop-in at the same path was not captured. |
| Wi-Fi power save disabled (`spark/system/40-wifi-powersave.sh:1-28`; `spark/system/maipai-system:58-75`) | NetworkManager drop-in and saved profiles | Hook undo restores NetworkManager default, but earlier per-profile values were not captured by earlier installs. |
| Inbound firewall rules and reboot reload (`spark/system/20-ports.sh:1-70`) | nftables state and crontab | Hook undo removes table, cron entry and confirmation. |
| Closed outbound firewall mode (`spark/system/50-egress.sh:1-88`) | nftables state and crontab | Hook undo removes table and cron entry. Stock default itself creates no drop rule. |
| Link watchdog reconnect/fallback (`spark/link_watchdog.py`; `spark/kit_service.py:848-`) | Runtime and optional `kit.env` settings | Stop kit; unset `KIT_LINK_WATCHDOG` and fallback settings if desired. |
| Local Mini front/tunnel (`spark/route-a/serve.sh:1-`) | Runtime processes and app endpoint | Select Stock, then stop `serve.sh`; brain-mode selection only governs MaiPai Agent body extras. |

The mode switch can restore files only when the pre-kit originals were saved. Existing robots whose original profile, crontab, or NetworkManager profile values were not captured may need a Pollen reinstall or manual restoration. The robot-side effect of this change has not been verified; deployment and SSH writes are intentionally excluded from this task.

## Which mode runs the kit

| Mode | Kit runs? |
|---|---|
| Stock | No |
| MaiPai Agent with hosted brain | Yes, while this selectable mode exists |
| Local Mini | Yes |
| Own | Yes |
| Home | Yes |

Owner decision needed: should hosted brain with the kit on remain selectable? If yes, expose it as a fifth named mode; if no, remove MaiPai Agent-specific hosted-brain slices such as Q1 and SC8.
