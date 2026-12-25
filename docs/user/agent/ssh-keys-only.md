---
title: "Turn off password login on the robot"
type: how-to
audience: user
---
# Turn off password login on the robot

This makes the robot's SSH accept only your key, never a password. Anyone who learns the password still cannot sign in over the network. It takes about 5 minutes. It is off by default: only the owner turns it on, by setting one line, and unsetting that line and deploying again puts passwords back.

## Before you start

1. Make sure two computers or two keys can sign in. Check from each one: `ssh pollen@reachy-mini.local echo ok`. One working key is enough to turn this on, but a second one is your safety net.
2. Keep one terminal signed in to the robot while you work. The change never closes it.
3. Know what to do if every key is lost (last section).

## Turn it off

1. On your computer, set the switch for the deploy: `export AGENT_SSH_KEYS_ONLY=1`.
2. Run the deploy from the repo: `bash scripts/agent-deploy.sh`.
3. The robot adds the setting, then signs in to itself a second time with a one-time key to prove a key still works. It also checks that a password is refused. If either check fails, it removes the setting and puts things back. You will see which check failed.
4. From your computer, run `bash scripts/verify-robot-ssh.sh`. It should say `key login: works` and `password login: refused`.

## What the password is still for

The robot password stays. It no longer works over SSH. It still works for two things: `sudo` after you sign in with a key, and a screen and keyboard plugged into the robot. Home's "Robot password" page keeps showing the new password once, so you can save it for those two uses. It replaces the published default, so nobody can use that default either.

## If a key stops working

Sign in with your other key and run `bash scripts/agent-deploy.sh --undo 58-ssh-keys-only`. Passwords work again until you turn it back on. Unsetting `AGENT_SSH_KEYS_ONLY` and deploying again does the same.

## If every key is lost

The robot's storage is a chip soldered to the board, not a card you can pull out. Two ways back in exist, and only the first has been checked against how the robot is built:

1. **Open the robot and mount its storage from a computer** (the Raspberry Pi USB boot method for the Compute Module). Then add a key to `/home/pollen/.ssh/authorized_keys`, or delete `/etc/ssh/sshd_config.d/00-maipai-keys-only.conf`. This needs the robot opened and its boot jumper set. Follow Pollen's service guide for access to the board.
2. **A screen and keyboard on the robot** and the robot password. The robot's own console is set up, but nobody has tried signing in this way yet, so do not rely on it until you have.

The robot's own Wi-Fi hotspot (`reachy-mini-ap`) does not help. It only brings the network up; it gives no sign-in.

Which keys can sign in today? Run `ssh pollen@reachy-mini.local 'ssh-keygen -lf ~/.ssh/authorized_keys'`. It lists each key's name and fingerprint and never shows the key itself. Add a second key now with `ssh-copy-id`, from another computer, before you switch password login off.
