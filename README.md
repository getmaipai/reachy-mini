<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/site/public/brand/logo-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/site/public/brand/logo-light.png">
  <img src="docs/site/public/brand/logo-light.png" alt="MaiPai" width="160">
</picture>

<h3>Private, local AI for your Reachy Mini desk robot, with MaiPai Home.</h3>

[Documentation](docs/user/spark/index.md) · [Compare](docs/user/compare.md) · [Install](docs/user/spark/install.md) · [Releases](#not-available-yet-local-ai-without-maipai-home) · [Sponsor](https://github.com/sponsors/JesseWebDotCom)

With [MaiPai Home](docs/user/spark/settings.md#let-maipai-home-answer-early) on your own computer, Home does the listening, thinking, talking and seeing. Your voice goes to your computer, not to a cloud service. This works today and is early: we run it on one robot.

## What you get

MaiPai runs on a stock Reachy Mini Wireless. Without Home you still get the everyday features below, but the chat uses Pollen's cloud service.

- **Turns on asleep and silent.** It waits until you say "Hey Reachy" or touch an antenna.
- **Starts chat quietly**, without its usual hello.
- **Sleeps when no one talks** for 10 minutes.
- **Sets the volume to 100%.** Pollen's own setting is 62%.
- **Lights the Reachy Eyes** with a color for each feeling (optional board).
- **Knows when you carry it or it falls.** It turns its motors off, and calls for help after a fall.
- **Works away from home** once you [add a phone hotspot](docs/user/spark/wifi.md).
- **Has a [web dashboard](docs/user/spark/dashboard.md)** for your computer: robot health, moves and settings.

With MaiPai Home the robot also turns toward your voice, tilts its head when it is not sure you mean it, obeys [voice commands](docs/user/spark/commands.md) and can tell you what it sees. Read the [guide](docs/user/spark/index.md), [install it](docs/user/spark/install.md), then [connect MaiPai Home](docs/user/spark/settings.md#let-maipai-home-answer-early).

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

MaiPai for Reachy Mini is pre-1.0 and works on one tested robot. Local AI without Home is a plan.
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
