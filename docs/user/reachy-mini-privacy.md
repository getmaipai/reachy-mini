---
title: "What leaves Reachy Mini"
type: explanation
audience: user
---
# What leaves Reachy Mini

The installer lets the robot talk to the host and to your local network. What happens to your questions depends on the AI you choose.

> **Not available yet.** This page is about MaiPai Mini AI and your own AI, which work without MaiPai Home. It is not ready and has not been tested on a robot. For local AI today, use MaiPai Home. What works today is [the MaiPai Agent](agent/index.md).

## Installer network controls

The current installer pins the Reachy daemon version. It disables Hugging Face downloads and saved Hugging Face tokens. It turns off the vendor TURN relay and removes other installed apps. It also sets a firewall. The default firewall allows the hub and local network services. Tailnet access is optional.

The installer runs over SSH and uses the SSH access already set up for your account. It does not ask for, save, or print an SSH password. The release wheel, dependency archive, and checksum files are copied to the robot during installation.

## AI traffic

The dashboard has an **Allow usage analytics** switch. It shows the daemon setting for every AI choice, including Stock. Change it there. It starts with the robot's current setting. Analytics may send software, hardware, and operating system versions, app start and stop events, and a random install ID. Robot settings can override the switch. The dashboard shows when they do.

- **MaiPai Mini AI:** The host downloads the listed model and speech files. After setup, model and speech processing runs on the host computer.
- **Your own model:** The host sends the request to the model and speech addresses you enter.
- **MaiPai Home AI:** The host sends the request to the MaiPai Home address you enter.

## Room readings for MaiPai Home

When your MaiPai Home asks for them, the MaiPai Agent works out four numbers about talk in the room: how much of the time someone was talking, whether talk ran into the wake word, where talk came from, and how loud the room is between words. This robot leaves the direction empty. The numbers carry no audio and no words. The copy sent with a conversation is dropped when it ends. The robot's dashboard also shows the latest numbers and whether hearing help is on, kept in the robot's memory, never on its disk. They are removed when your MaiPai Home stops asking or the MaiPai Agent stops. The robot works out none of them until your MaiPai Home asks.

## Web search

Web search belongs to the built-in local brain and is on unless you turn it off. When you ask about a recent fact, the words of your question go to one or more of these: Wikipedia, Google News, Bing News, Yahoo, Brave, Startpage or DuckDuckGo. Each sees the question and your internet address. The installer's firewall has not been changed to let these through, so on a robot set up by the installer a search may find nothing.

A service you choose may keep data under its own rules. Check those rules before sending private information. Read [host privacy details](shared/privacy.md) for more.

## What is not verified here

This page describes installer settings and the AI routes you set up. It has no packet capture from a real Reachy Mini Wireless. So it cannot prove every connection that the robot's system or daemon makes. The installer code is in `scripts/install-reachy.sh` and `scripts/robot-conf/`.

## Still need help?

See [Troubleshooting](troubleshooting.md). Do not share passwords, access tokens, or private conversation text.
