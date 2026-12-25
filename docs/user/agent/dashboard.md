---
title: "Use the dashboard"
type: how-to
audience: user
---
# Use the dashboard

The dashboard is a web page on your computer for your robot. It shows whether the robot is healthy and you can use it to move the robot and change MaiPai's settings. Setting it up takes a terminal and about 10 minutes.

## Before you start

- [The MaiPai Agent is installed](install.md) on the robot.
- Your computer is a Mac or Linux computer with `uv`, and it can sign in to the robot with SSH.
- You have the MaiPai folder you downloaded during the install.

## Start it

1. In the MaiPai folder, run `bash scripts/host-deploy.sh host`.
2. Run `bash scripts/dashboard-run.sh start`. It prints a web address.
3. Open that address on the same computer.

You will see the robot's card with its mode and volume.

## Home finds the dashboard by itself

When you start the dashboard, the script also tells the robot its address. If the robot is paired with MaiPai Home, Home shows an Open dashboard link on the robot's card within about 10 seconds. You type nothing. `bash scripts/dashboard-run.sh stop` removes the address from the robot. Home keeps the last address it heard until an admin clears it on the robot's card, so clear it there after you stop the dashboard for good.

## What each page does

| Page | What you can do |
|---|---|
| Home | See if the robot is online, its mode and its volume |
| Control | See how the head, body and antennas are placed, and press move buttons |
| Robot | Choose Stock, MaiPai Agent or Home, and change MaiPai's settings |
| Health | See temperature, power, space, memory and recent errors |

Some other pages are about MaiPai Mini AI and your own AI, which are not available yet.

## See also

- [Settings](settings.md)
- [Fix a problem](troubleshooting.md)
