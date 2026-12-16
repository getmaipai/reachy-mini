<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/site/public/brand/logo-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/site/public/brand/logo-light.png">
  <img src="docs/site/public/brand/logo-light.png" alt="MaiPai" width="160">
</picture>

<h3>A desk robot that keeps what you say at home. Software for the Reachy Mini Wireless.</h3>

[Documentation](docs/user/spark/index.md) · [Compare](docs/user/compare.md) · [Install](docs/user/spark/install.md) · [Releases](#not-available-yet-local-ai-without-maipai-home) · [Sponsor](https://github.com/sponsors/JesseWebDotCom)

Pair your Reachy Mini with [MaiPai Home](docs/user/spark/settings.md#let-maipai-home-answer) and its AI is completely local: listening, thinking, talking and seeing run on your own computer. [Compare it with the stock robot](docs/user/compare.md).

## What you get

The MaiPai Agent is the software that goes on the robot so MaiPai can control it.

- **Completely local AI** with MaiPai Home.
- **Wake word and gentle wake.** Say "Hey Reachy". A faint pulse and a soft chime tell you it can hear you.
- **Looks at the right person.** It turns to your voice, finds your face and stays on you. It can also look around for you.
- **Protects itself when moved.** Motors off while you carry it, and a call for help after a fall.
- **Remembers people and places**, with MaiPai Home.
- **Quiet by default.** Starts asleep and silent, and sleeps when no one talks. Configurable.
- **A [dashboard](docs/user/spark/dashboard.md)** with robot health, moves and settings.
- **Spoken commands**, such as "turn around" ([list](docs/user/spark/commands.md)).
- **Eyes that show feelings**, with the optional Reachy Eyes board.

Without MaiPai Home you still get the everyday features, and chat goes through Pollen's cloud service. [Install it](docs/user/spark/install.md), then [connect MaiPai Home](docs/user/spark/settings.md#let-maipai-home-answer).

## Not available yet: local AI without MaiPai Home

We are also building MaiPai Local, for people who do not run Home: a Reachy Mini that runs on 100% local AI, with the same services as other MaiPai robots. It is a design and early code in `host/`. **None of it is tested on a robot and there is no release.** We will publish it only after the owner has seen it work. The plan is in the [MaiPai Local notes](docs/dev/local-ai/index.md).

![Planned design, not yet tested on a robot: Reachy Mini Wireless connects over SSH to the host on your computer, which connects to a brain you choose: your own services, MaiPai Mini AI or MaiPai Home. The optional Reachy Eyes board plugs into the robot over USB.](docs/images/how-it-fits-together.svg)

## Documentation

- [User guide](docs/user/spark/index.md)
- [Developer guide](docs/dev/index.md): the stock robot, today's software and the local AI, each in its own section
- [Compare the choices](docs/user/compare.md)
- [Design decisions](docs/decisions/index.md)
- [Contributing](docs/dev/contributing.md)

## Status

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
