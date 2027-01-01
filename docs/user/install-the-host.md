---
title: "Install the host and robot software"
type: how-to
audience: user
---
# Install the host and robot software

The host runs on your computer. The installer sends the Reachy body app and its locked dependencies to Reachy Mini Wireless over SSH.

> **Not available yet.** This page is about MaiPai Mini AI and your own AI, which work without MaiPai Home. It is not ready and has not been tested on a robot. For local AI today, use MaiPai Home. What works today is [the MaiPai Agent](agent/index.md).

## What you need

- A Reachy Mini Wireless reachable over SSH with the `pollen` account, or set `MAIPAI_REACHY_SSH_USER` to another account.
- A built `maipai_reachy_mini-*.whl` wheel and its `.sha256` file.
- An aarch64 Python 3.12 wheelhouse archive and its `.sha256` file, in the same folder.
- The hub address, router address, and robot subnet for the installer firewall rules.

## Install

1. Build or obtain the release files from the project release process. The script checks both checksum files and confirms the wheelhouse has the required aarch64 runtime wheels.
2. Set `MAIPAI_REACHY_HUB_ADDRESS`, `MAIPAI_REACHY_ROUTER_ADDRESS`, and `MAIPAI_REACHY_SUBNET` in your shell. Set `MAIPAI_TAILNET_ENABLED=1` only if you have configured tailnet access.
3. Run `scripts/install-reachy.sh <host> <wheel-path>`, replacing the placeholders with the robot host name or address and local wheel path.
4. Wait for the script to finish. It checks the daemon version. It installs the app and its locked requirements. It makes the app the startup app and leaves other installed apps alone. It sets the firewall and USB access rule. Last, it restarts the daemon.
5. Start the host on your computer with `reachy-mini run` and choose an AI in the dashboard.

To inspect the planned SSH commands without running the install, add `--dry-run` before the host and wheel path. It still requires the three network settings.

## Still need help?

If the installer says a wheel, checksum, or wheelhouse is missing, put the complete release files together and try again. For a daemon version error, use a release built for Reachy daemon version 1.11.0. See [Troubleshooting](troubleshooting.md).
