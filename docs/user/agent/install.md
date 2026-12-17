---
title: "Install the MaiPai Agent"
type: reference
audience: user
---
# Install the MaiPai Agent

You run one command on your computer. It sets up the robot over SSH. It changes one Pollen file, to fix the camera's color and focus, and keeps the original beside it. Switching to Stock puts the original back. Pollen's own wake-up tone plays as shipped.

## Before you start

1. Turn the robot on and wait about a minute.
2. Check that your computer can reach it. Run `ping reachy-mini.local`.
3. Set up an SSH key once, so no password is needed. See the next section.

## Set up the SSH key

Do this once on your computer. The robot's user name is `pollen`.

1. Make a key. Run `ssh-keygen -t ed25519 -f ~/.ssh/id_reachy_mini -N ""`.
2. Copy it to the robot. Run `ssh-copy-id -i ~/.ssh/id_reachy_mini.pub pollen@reachy-mini.local`. Type the robot's password from Pollen's setup guide once.
3. Add these lines to `~/.ssh/config`.

```text
Host reachy-mini reachy-mini.local
    HostName reachy-mini.local
    User pollen
    IdentityFile ~/.ssh/id_reachy_mini
    IdentitiesOnly yes
```

4. Test it. Run `ssh reachy-mini echo ok`. It prints `ok` with no password prompt.

## Install

1. Get the files. Run `git clone https://github.com/getmaipai/reachy-mini.git`.
2. Go into the folder. Run `cd reachy-mini`.
3. Run the installer.

```bash
bash agent/install.sh reachy-mini.local
```

The installer uses `~/.ssh/id_reachy_mini` on its own. To use another key, set `AGENT_SSH_KEY` to its path.

The installer has four steps. It checks SSH, copies the files, sets up the robot, and checks the service started. It ends with "Done."

## How you know it worked

- The robot's eyes turn on and the service starts.
- Say "Hey Reachy" when the robot is asleep. It wakes and starts chat.
- Restart the robot. It stays asleep and silent until you say "Hey Reachy".

## Update it

Run the same command again. It keeps your settings.

After a Pollen software update or audio firmware change, also run `ssh pollen@reachy-mini.local 'bash ~/maipai-agent/check.sh'`. The [update guide for developers](https://github.com/getmaipai/reachy-mini/blob/main/docs/dev/agent/updating.md) explains the results and how to repair audio setup.

## Remove it

Do these steps on the robot, in order.

1. Run `~/maipai-agent/brain-mode.sh stock`. This puts Pollen's files back and stops the kit.
2. Check `crontab -l`. If any `maipai-agent` lines are left, remove them with `crontab -e`.
3. Delete the `maipai-agent` folder.
