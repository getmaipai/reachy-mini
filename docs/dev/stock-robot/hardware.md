---
title: "Hardware"
type: reference
audience: developer
---
# Hardware

Facts from the code (Pollen SDK 1.16.0, `reachy_mini/`) and from commands run on one robot.

## The computer

| Part | What it is |
|---|---|
| Board | Raspberry Pi Compute Module 4 Rev 1.1 |
| CPU | 4 cores, Cortex-A72, 1.5 GHz |
| Memory | 3.8 GB (swap: 2 GB) |
| Storage | 14 GB root partition on the eMMC/SD (`mmcblk0p2`), 7.5 GB used |
| OS | Debian 13 (trixie), kernel 6.18 Raspberry Pi build, ReachyMiniOS 0.2.7 |
| Python | System Python 3.13. The daemon and apps use Python 3.12 virtual environments under `/venvs` |
| Network | Wi-Fi (`wlan0`). Ethernet exists but is normally down. Bluetooth Low Energy for setup |

The daemon sets `MALLOC_ARENA_MAX=2` because 4 GB is tight (`reachy-mini-daemon.service`).

## USB devices on the robot

| Device | USB ID | Role |
|---|---|---|
| Reachy Mini Audio | `38fb:1001` | Microphone array and speaker amplifier |
| Reachy Mini Eyes (optional) | `2e8a:10fc` | LED eyes board (RP2350 chip) |
| Terminus hub | `1a40:0101` | Splits the one USB port among the two above |

Both the audio and eyes boards sit behind one hub on the Pi's single USB bus. The motors are not on USB: they use a Pi serial port.

## Motors and the body

Nine motors in total, all Robotis Dynamixel XL330, on one shared serial bus at 1,000,000 baud on the Pi port `/dev/ttyAMA3` (`SDK/utils/daemon.py:147-178`, `hardware_config.yaml:3-4`). The Lite model uses a USB serial chip instead.

| Motor IDs | Job |
|---|---|
| 10 | Body yaw. The whole upper body turns on a vertical axis |
| 11 to 16 | The six Stewart platform motors that hold and tilt the head |
| 17, 18 | The two antennas |

- **The head has six degrees of freedom** (x, y, z, roll, pitch, yaw) through a Stewart platform: six rods from six motors to the head plate. Motor arm 40 mm, rod 85 mm, head z offset 177 mm (`assets/kinematics_data.json`).
- **Control mode** is position control with P gain 300 on the head motors and 200 on yaw and antennas, no I or D term (`hardware_config.yaml`).
- **Safety.** Each motor has a measured travel range written to its own memory. The motor firmware shuts a motor down on its own for input-voltage, overheating, electrical-shock or overload errors. The daemon reads these error registers once a second and ignores a voltage error when the reading is at or below 7.8 V.
- **Software limits** (`kinematics/analytical_kinematics.py:85-90`): body yaw at most 160 degrees, head yaw relative to the body at most 65 degrees. The solver turns the body by itself to keep inside them.

The positions the robot returns to:

- **Neutral:** head level and centered, antennas at -0.1745 and +0.1745 rad (about 10 degrees).
- **Sleep:** head tipped forward about 24 degrees, 21 mm back and 44 mm down, antennas folded flat at -3.05 and +3.05 rad, motors switched off so the head rests limp (`daemon/backend/abstract.py:1102-1125`).

## Sound

The sound card is an XMOS XVF3800 USB microphone array (the same family as the ReSpeaker). It does echo cancellation, noise suppression and automatic gain in hardware, so the Pi does none of that work (`media/audio_control_utils.py`).

- **Format:** 16,000 Hz, 2 channels. The conversation app uses channel 0 only.
- **Sharing:** the daemon and apps share one card through ALSA mixing (`dmix` for the speaker, `dsnoop` for the microphone), set up in `~/.asoundrc` (`media/audio_utils.py:190-255`).
- **Tuning:** the SDK sets no default values. The conversation app writes seven parameters at start (maximum gain 10, noise suppression floors 0.8, echo gammas 0.5 and others, `audio/startup_config.py:12-20`).
- **Sound direction:** the chip can report the angle of the person talking (0 is left, pi/2 front, pi right). The daemon reads it 10 times a second while something asks for it. The stock conversation app never uses it to turn the head.
- **Speaker equalizer:** a 10-band equalizer with a limiter sits before the speaker (`media/audio_utils.py`, `audio_base.py:35-91`).
- **Volume:** set through PulseAudio when present, otherwise ALSA mixer controls. The default is 62%.

## Camera

A Raspberry Pi Camera Module 3 wide (Sony IMX708) on the Pi's camera connector, driven through libcamera (`media/device_detection.py`, `media/camera_constants.py:245-260`).

- Default stream 1280x720 at 30 frames per second. Other modes run from 1920x1080 at 30 up to 3840x2592 at 10.
- The daemon owns the camera. It splits the picture two ways: a hardware H.264 encoder for remote viewing, and a shared-memory stream capped at **10 frames a second** for the apps and the face tracker.
- Camera sits 43.7 mm forward and 51.2 mm up from the head origin (`vision/look_at.py:9-18`).

## Other sensors and buttons

- **Motion sensor:** a BMI088 IMU on the Pi's fourth I2C bus (tilt and rotation rate).
- **Power button:** a Pi pin (GPIO 23) is watched by a small service. When it goes low and stays low the Pi shuts down (`daemon/app/services/gpio_shutdown/shutdown_monitor.py`).
- **Battery:** nothing in the software reads the battery. There is no charge reporting in the daemon or the Bluetooth service.
- **NFC reader (optional accessory):** read through the daemon.

## The eyes board (optional)

A separate LED board by a third party, not Pollen. It carries an RP2350 chip and shows as a serial port (`/dev/ttyACM0`). It has no Pollen driver. The MaiPai wire protocol for it is in [the eyes wire protocol](../agent/eyes-wire-protocol.md) and the behavior map is in [the eye behavior map](../agent/eyes-behavior-map.md).

Known weakness: its firmware has no watchdog, and it can stop answering. After a freeze only a power-off of at least 2 minutes recovers it. See the [interim kit README](https://github.com/getmaipai/reachy-mini/blob/main/agent/README.md#known-problem-the-eyes-freeze).

## Not determined

- Battery and charging behavior, and what exactly GPIO 23 connects to.
- The motors' torque and current limits (none are set in the Python code).
- XMOS firmware default values for echo, noise and gain.
- The Rust motor controller and kinematics source (only their call signatures are visible).
