---
title: "System software"
type: reference
audience: developer
---
# System software

Paths are relative to the installed SDK package `reachy_mini/` (version 1.16.0) unless noted.

## Processes

Everything runs as the Linux user `pollen`.

| Process | What it is |
|---|---|
| `reachy-mini-daemon.service` | The daemon. Runs `python -m reachy_mini.daemon.app.main --wireless-version --no-wake-up-on-start` from `/venvs/mini_daemon`. Restarts 3 seconds after a failure |
| `reachy-mini-bluetooth.service` | Bluetooth Low Energy setup service, system Python |
| `gpio-shutdown-daemon.service` | Watches the power pin |
| One app (zero or one) | `/venvs/apps_venv/bin/python -u -m <app module>`, started and stopped by the daemon |

The launcher (`daemon/app/services/wireless/launcher.sh`) sets the GStreamer plugin path (`/opt/gst-plugins-rs/...`), the libcamera plugin paths and `MALLOC_ARENA_MAX=2`, then unblocks Wi-Fi. On every boot it also rewrites the Bluetooth, launcher and shutdown service files so a broken install heals itself (`utils/wireless_version/startup_check.py:666-714`).

Two virtual environments hold all Python code:

- `/venvs/mini_daemon`: the daemon and SDK.
- `/venvs/apps_venv`: every app, shared. Pre-installed there: `reachy_mini`, `reachy_mini_conversation_app`, `reachy_mini_dances_library`, `reachy_talk_data`, `onnxruntime`, `openai`, `huggingface_hub`, `numpy`.

## Inside the daemon

One Python process (FastAPI on uvicorn) holds all of these:

- **HTTP and websocket server** on `0.0.0.0:8000` (loopback only on non-wireless builds).
- **The control loop**, a 50 Hz thread that talks to the motors (`daemon/backend/robot/backend.py:70`).
- **The media server**, a GStreamer engine with its own main-loop thread (`media/media_server.py`).
- **The central relay**, a thread for remote control through Hugging Face (only runs when a Hugging Face token is saved).
- **mDNS** advertising `_reachy-mini._tcp` so `reachy-mini.local` resolves.

Start-up order (`daemon/daemon.py:421-604`): state `starting`, open the motor port and flash motor settings if needed, start the command and websocket servers, start the 1 Hz status thread and the 50 Hz control thread, wait up to 2 seconds for the first motor read, start the media server, install the app lock, start the JSON-RPC relay, start the central relay, optionally wake up, state `running`. Any failure sets state `error`.

Daemon states: `not_initialized`, `starting`, `running`, `stopping`, `stopped`, `error`. Motor modes: `enabled`, `disabled`, `gravity_compensation`.

### Ports

| Port | Use |
|---|---|
| 8000 | REST under `/api/*`, websockets `/ws/sdk`, `/ws/updates`, `/ws/set_target`, `/ws/full`, logs, plus `/wifi/*`, `/update/*` |
| 8443 (loopback) | The WebRTC signalling server inside the media server |
| 5353 UDP | mDNS |
| 7860 | The conversation app's own settings page when it runs (each app can bind its own port) |

### Security of the local API

There is no login. A middleware accepts a request only when the `Host` header is an IP address, `localhost` or a `.local` name, and, for writes and websockets, any `Origin` header is a private or loopback address (`daemon/app/middleware.py:203-276`). In practice anyone on the same Wi-Fi can drive the robot. MaiPai Home pairing is the better fence and should sit in front of it.

## Media sharing

The daemon opens the camera and sound card once and shares them.

- **Camera to apps:** a Unix socket at `/tmp/reachymini_camera_socket`, 10 frames a second, passed as shared memory so no pixels are copied (`media/media_server.py:1229-1327`).
- **Sound to apps:** the ALSA devices `reachymini_audio_src` and `reachymini_audio_sink` (see [Hardware](hardware.md#sound)). An app opens them through the SDK, which picks `LOCAL` mode when it runs on the robot and `WEBRTC` when it runs on another computer (`reachy_mini.py`, `media/media_manager.py`).
- **Remote apps and phones:** a WebRTC stream (hardware H.264 video, Opus audio). Default video latency buffer 300 ms.
- **Direct access:** `POST /api/media/release` stops the daemon's media pipeline and frees the camera and sound card for another program. `POST /api/media/acquire` takes them back. The daemon gives up restarting its pipeline after 3 failures in 60 seconds. The interim kit uses this to listen for the wake word while the robot sleeps.

## Apps

- **Install:** apps are Hugging Face Spaces. The daemon downloads the Space and installs it into `/venvs/apps_venv` with `uv`. Each app registers under the Python entry-point group `reachy_mini_apps` (`apps/sources/local_common_venv.py`).
- **Start:** `POST /api/apps/start-app/<name>`. Only one app runs at a time. The daemon first takes a robot lock, so a local app evicts a remote phone session and a remote session is refused while an app runs (`daemon/robot_app_lock.py`).
- **Stop:** the daemon sends an interrupt, waits 20 seconds, then kills the process tree. Afterward, if the head is near the sleep pose the motors are switched off there. Otherwise the robot returns to its neutral pose (`apps/manager.py:424-507`).
- **App states:** `starting`, `running`, `done`, `stopping`, `error`.
- **Startup app:** `~/.config/reachy_mini/daemon_config.json` key `startup_app` names an app to launch after the first wake-up of a daemon run. The default is the conversation app. An antenna touch (pushing one antenna 0.25 rad) also wakes the robot and starts it (`daemon/app/startup_app.py:140-318`).
- **Wake and sleep:** `POST /api/move/play/wake_up` and `/api/move/play/goto_sleep` (details in [Movement](movement-and-vision.md#poses-wake-up-and-sleep)). The daemon runs with `--no-wake-up-on-start`, so after boot the robot stays asleep until something wakes it.

The apps API: list, install, remove, `start-app/{name}`, `stop-current-app`, `restart-current-app`, `current-app-status`, `startup-app`, `check-updates`. A matching `apps.*` JSON-RPC set exists. Any other JSON-RPC namespace is relayed to the running app's own `/rpc` socket.

## Network and setup

- **Wi-Fi:** NetworkManager through `nmcli`. If the robot cannot join a network it falls back to a hotspot named `reachy-mini-ap` (`daemon/app/routers/wifi_config.py`).
- **Bluetooth:** a BlueZ GATT service for first-time setup. A phone connects, enters a PIN, and sends the Wi-Fi password sealed with x25519 key exchange, HKDF-SHA256 and AES-GCM. The password never crosses the air in the clear (`daemon/app/services/bluetooth/`).
- **Name:** the robot's name is stored in `~/.config/reachy_mini/robot_name.json` and advertised over Bluetooth and mDNS.
- **Updates:** a user or app triggers them. The daemon upgrades its own environment from PyPI or GitHub, then the apps environment, then restarts. Nothing updates itself without a request (`utils/wireless_version/update.py`).

## Every outbound connection

This matters for MaiPai's promise. The robot makes these connections by default:

| To | When | What is sent |
|---|---|---|
| The conversation app's speech service (a Hugging Face Space allocator, then a hosted realtime server) | Whenever the chat app runs | All microphone audio, the system prompt with remembered facts, tool results, camera images the model asks for |
| PostHog (`eu.i.posthog.com`) | Every 60 seconds, on by default | Usage events: version, form factor, OS version, app start/stop, a random install ID. No IP lookups, no media, no names |
| Hugging Face central relay and TURN service | Only while a Hugging Face token is saved | The token, a heartbeat, and WebRTC negotiation for remote control |
| Hugging Face Hub | App store, installs, update checks, recorded-move datasets every 24 hours | Dataset and Space names |
| PyPI and GitHub | When an update is started | Package names |
| `ipwho.is` | When the `get_time` tool runs with no time zone set | The robot's public IP |
| GitHub (raw) | First run of the conversation app | Downloads the Silero voice detector, checked against a pinned SHA-256 |

Telemetry is switched off with `telemetry_enabled=false` in `daemon_config.json`, or the environment variables `REACHY_MINI_TELEMETRY=false`, `DO_NOT_TRACK=1` or `HF_HUB_DISABLE_TELEMETRY=1` (`daemon/telemetry.py`). On a fresh robot it is **on**.

A fully local MaiPai robot must switch telemetry off, stop saving a Hugging Face token, and replace the speech service (see [Rebuild guide](rebuild-guide.md)).

## Not determined

- What the central relay and TURN services log on their servers.
- How the OS image is built (`/restore/venvs`, the sudoers file, `VERSION.txt` contents).
- The NFC reader code, `fork_conversation.py` and `assistant.py` were not read line by line.
- Whether the OS uses PulseAudio or PipeWire (the volume code supports both and plain ALSA).
