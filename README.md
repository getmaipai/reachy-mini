<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/site/public/brand/logo-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/site/public/brand/logo-light.png">
  <img src="docs/site/public/brand/logo-light.png" alt="MaiPai" width="160">
</picture>

<h3>Your own local AI robot buddy. Software for the Reachy Mini Wireless.</h3>

[Documentation](docs/user/agent/index.md) · [Compare](docs/user/compare.md) · [Install](docs/user/agent/install.md) · [Releases](#status) · [Sponsor](https://github.com/sponsors/JesseWebDotCom)

MaiPai for Reachy Mini aims for a buddy on your desk, not a speaker with a face. It wakes when you call it and notices when you pick it up. Turning to your voice and staying with you is being reworked and is not reliable yet. Pair it with [MaiPai Home](docs/user/agent/settings.md#let-maipai-home-answer) and the AI is completely local: listening, thinking, talking and seeing run on your own computer. [Compare it with the stock robot](docs/user/compare.md).

## What it does that the stock robot does not

- **Wakes when you call.** Say "Hey Reachy". With MaiPai Home it hears you well under a second later, so you can keep talking. Its antennas lift and its head tilts while it listens. A faint pulse and a soft chime replace guesswork when it needs longer.
- **Pays attention to you.** It looks about the room and is built to turn toward your voice and stay with the person talking, not the TV. This is being reworked: in an owner test on 2026-12-17 it did not hold a face reliably. (Needs MaiPai Home.)
- **Knows when you mean it.** Talk about it to someone else and it only glances over. If it is not sure, it tilts its head and waits. (Needs MaiPai Home.)
- **Moves like it is alive.** It breathes, looks about and sways its antennas, never faster than a calm turn of the head.
- **Notices what happens to it.** Pick it up and it says so, and with MaiPai Home it also reacts to being tilted or shaken. Its motors rest while you carry it, and after a fall it calls for help.
- **Tells you how it is.** Ask about its battery or whether everything is OK. It warns you when the battery is low. (The questions need MaiPai Home.)
- **Gets to know your home.** Set it down and it glances around to learn the room. It remembers who you are and what you told it. (Needs MaiPai Home.)
- **Has manners.** It starts asleep and silent, and goes back to sleep when the room is quiet.
- **Shows how it feels** with the optional Reachy Eyes board, takes [spoken commands](docs/user/agent/commands.md) and has a [dashboard](docs/user/agent/dashboard.md) for health, moves and settings.

The MaiPai Agent is the software that goes on the robot to do this. Without MaiPai Home you still get the wake word, the manners and the handling, and chat goes through Pollen's cloud service. [Install it](docs/user/agent/install.md), then [connect MaiPai Home](docs/user/agent/settings.md#let-maipai-home-answer).

## Choose its AI

| AI | Status |
|---|---|
| [MaiPai Home](docs/user/agent/settings.md#let-maipai-home-answer) | Works today. Local AI on your own computer |
| Stock (Pollen) | Works today. Your voice goes to Pollen's cloud service |
| MaiPai Mini AI | Not available yet |
| Your own AI | Not available yet |

![Reachy Mini has the MaiPai Agent and an optional Reachy Eyes board. The Agent connects to MaiPai Home, which works today, or to MaiPai Mini AI or your own AI, which are not available yet. Without the Agent, the stock robot uses cloud AI from Pollen.](docs/images/how-it-fits-together.svg)

The last two are a design and early code in `host/`. None of it is tested on a robot and there is no release. See [the notes](docs/dev/local-ai/index.md).

## Documentation

- [User guide](docs/user/agent/index.md)
- [Developer guide](docs/dev/index.md): the stock robot, today's software and the local AI, each in its own section
- [Compare the choices](docs/user/compare.md)
- [Design decisions](docs/decisions/index.md)
- [Contributing](docs/dev/contributing.md)

## Status

There are no numbered releases yet. You install the newest MaiPai Agent from this page.
Local AI without MaiPai Home is a plan.
The owner directs and reviews the work.

MaiPai for Reachy Mini is an independent project.
It is not affiliated with or endorsed by Pollen Robotics.
Reachy Mini and Pollen Robotics are names of their owners.

[Report a problem](https://github.com/getmaipai/reachy-mini/issues) with what happened and the version. Do not share passwords, access tokens, or private conversation text.

## How it was built

MaiPai for Reachy Mini was built with the help of AI. All code is tested and scanned before release.

## Sponsor

MaiPai is free and open source. Sponsorships pay for the hardware and time it takes to build and test it. [Sponsor on GitHub](https://github.com/sponsors/JesseWebDotCom).

<details>
<summary>Legal notice</summary>

MaiPai is open-source software for personal, self-hosted, non-commercial use by you and your household. It is not affiliated with, endorsed by, or sponsored by any platform it can connect to. All product names and trademarks belong to their respective owners. You are responsible for complying with the terms and laws that apply to you and the services you access.

</details>

Code and documentation are licensed under [AGPL-3.0](LICENSE).
