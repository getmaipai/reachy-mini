---
title: "Robot snapshot: what is on the robot and not in any repo"
type: reference
audience: developer
---
# Robot snapshot

What one stock Reachy Mini Wireless looks like inside, read on 2026-12-09. These are the facts that are not in Pollen's public repos: the installed image, boot settings, services, device map and audio setup. For code and data, see [where the stock robot's code and data are published](sources.md). Network addresses, serial numbers and keys are left out.

## The image

| | |
|---|---|
| Image | ReachyMiniOS v0.2.7, created 2026-06-17 (`~/VERSION.txt`) |
| Base | Debian 13 "trixie" (13.5), 64-bit, kernel 6.18.33 (Raspberry Pi build) |
| Board | Raspberry Pi Compute Module 4 Rev 1.1, firmware built 2026-05-21 |
| CPU | 4 x Cortex-A72, 600 to 1500 MHz |
| Memory | 3.7 GiB RAM, 2 GiB swap |
| Storage | 14 GB root (57% used, 7.5 GB) and a 505 MB boot partition (15% used) |
| Python | Two virtual environments: `/venvs/mini_daemon` (daemon) and `/venvs/apps_venv` (apps), both Python 3.12 |
| Other | `/opt/uv` (the uv package manager), `/opt/gst-plugins-rs` (GStreamer Rust plugins), `/bluetooth` (the Bluetooth service) |

Packages that matter: `reachy_mini` 1.16.0, `reachy_mini_motor_controller` 1.6.0, `reachy_mini_rust_kinematics` 1.0.3, `pollen_bmi088_imu_library` 1.1.0 (the IMU), `reachy_mini_conversation_app` 1.3.1, `reachy_mini_dances_library` 0.2.1.

## Boot settings that are specific to Reachy Mini

From `/boot/firmware/config.txt`. Everything above the `[all]` section is Raspberry Pi's default. This is the robot's own block:

```ini
[cm4]
otg_mode=1            # USB host mode on the built-in controller

[all]
# Reachy mini specifics
dtoverlay=uart3       # motors are on UART3 (/dev/ttyAMA3)
enable_uart=1
dtparam=ant2          # external Wi-Fi antenna
dtparam=i2c_vc=on     # fan bus
dtoverlay=i2c-fan,emc2301,i2c_csi_dsi,midtemp=55000,maxtemp=65000
dtoverlay=imx708,rotation=0,cam1
dtoverlay=imx708,rotation=0,cam0
dtoverlay=i2c4,pins_8_9=1   # the IMU
```

Also set in the same file: `dtparam=i2c_arm=on`, 64-bit mode, `arm_boost=1`, the VC4 graphics driver. The kernel command line sets the serial console to 115200 baud and the Wi-Fi region.

## Services

Nineteen systemd services are running. The ones that are Reachy's own:

| Service | Job |
|---|---|
| `reachy-mini-daemon` | Runs the daemon: `launcher.sh` in the SDK's `wireless` service folder, as user `pollen`, restart on failure after 3 s, `MALLOC_ARENA_MAX=2` (caps memory growth on the 4 GB Pi) |
| `gpio-shutdown-daemon` | Watches a GPIO input to shut the robot down cleanly (source in the SDK repo under `daemon/app/services/gpio_shutdown`) |
| `reachy-mini-bluetooth` | A Bluetooth GATT service (Pollen's `BLE_WIFI_PROVISIONING.md` describes it) for Wi-Fi setup (Bluetooth is unblocked with `rfkill`, then `/bluetooth/bluetooth_service.py` runs) |

The rest are standard Debian and Raspberry Pi services: `NetworkManager`, `wpa_supplicant`, `avahi-daemon` (the `reachy-mini.local` name), `bluetooth`, `ssh`, `cron`, `systemd-timesyncd`, `udisks2` and the usual system ones.

`launcher.sh` sets the GStreamer and libcamera paths, caps malloc arenas, unblocks Wi-Fi, then runs `python -u -m reachy_mini.daemon.app.main --wireless-version --no-wake-up-on-start`.

## Device map

| Device | Where | Notes |
|---|---|---|
| Motors | `/dev/ttyAMA3` (UART3) | Nine motors on one serial bus, not USB |
| USB | One hub (Terminus 1a40:0101, 4 ports) on the Pi's single USB controller | Port 1: Reachy Mini Audio (38fb:1001). Port 2: the Reachy Eyes board, if fitted (2e8a:10fc, `/dev/ttyACM0`). Ports 3 and 4 are free |
| Sound | ALSA card 0 "Reachy Mini Audio" (USB) | The only real sound card. Cards 1 and 2 are the Pi's HDMI audio, unused |
| Camera | Sony IMX708 on the camera port (`unicam`, `/dev/video0`, `/dev/media1`) | Two IMX708 overlays are loaded (cam0 and cam1). libcamera registered one camera on this robot. The ISP and codec devices are `/dev/video10` to `/dev/video31` |
| IMU | I2C bus 4 | BMI088 accelerometer and gyroscope, read through `/api/state/imu` at about 114 Hz |
| Fan | I2C, EMC2301 controller | Settings in the boot file: mid speed at 55 C, maximum at 65 C |
| Autofocus lens | I2C, `dw9807` | Logs "I2C write fail" on every boot on the robot we read. The camera works |

## Audio setup

`~/.asoundrc` makes card 0 the default and defines two shared devices so several programs can use the sound card at once:

- `reachymini_audio_sink`: a `dmix` (mixing) playback device on `hw:0,0`, 2 channels, 16 kHz, period 256, buffer 1024.
- `reachymini_audio_src`: a `dsnoop` (shared) capture device on `hw:0,0`, 2 channels, 16 kHz, period 256, buffer 1024.

Everything on the robot, including the microphone array's processing, runs at 16 kHz.

## Settings files in `~/.config/reachy_mini`

- `daemon_config.json`: `startup_app` (`reachy_mini_conversation_app`), `first_wake_up_completed`, `telemetry_enabled` (true by default) and the last booted version.
- `conversation_app/settings.json`: `language` (`auto`) and per-personality languages.
- `conversation_app/user_personalities/`: personalities you create. MaiPai Agent adds `silent_start` here.
- `running_apps/`: one file per app running now.
- `robot_name.json`, `telemetry_state.json`: private to the robot.

## What a cold boot does

The measured boot takes 18.7 s (kernel 3.95 s, userspace 14.8 s). The daemon starts without waking the robot (`--no-wake-up-on-start`), then starts the startup app, the conversation app. See [Resources](resources.md) and [System software](system-software.md).
