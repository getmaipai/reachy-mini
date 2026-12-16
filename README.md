<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/site/public/brand/logo-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/site/public/brand/logo-light.png">
  <img src="docs/site/public/brand/logo-light.png" alt="MaiPai" width="160">
</picture>

<h3>Make your Reachy Mini a companion today. Private local AI is on the way.</h3>

[Documentation](docs/user/spark/index.md) · [Compare](docs/user/compare.md) · [Install Spark](docs/user/spark/install.md) · [Releases](#maipai-local-not-available-yet) · [Sponsor](https://github.com/sponsors/JesseWebDotCom)

This repo has two parts. One works today. The other is not ready.

## MaiPai Spark: available now

MaiPai Spark turns a stock Reachy Mini Wireless into a companion. We tested every feature on a real robot.

- **Turns on asleep and silent.** It waits until you say "Hey Reachy" or touch an antenna.
- **Starts chat quietly**, without its usual hello.
- **Sleeps when no one talks** for 10 minutes.
- **Sets the volume to 100%.** Pollen's own setting is 62%.
- **Lights the Reachy Eyes** with a color for each feeling (optional board).
- **Knows when you carry it or it falls.** It turns its motors off, and calls for help after a fall.
- **Works away from home** once you [add a phone hotspot](docs/user/spark/wifi.md).
- **Has a [web dashboard](docs/user/spark/dashboard.md)** for your computer: robot health, moves and settings.

If you run [MaiPai Home](docs/user/spark/settings.md#let-maipai-home-answer-early), it can answer instead (early). The robot then turns toward your voice, tilts its head when it is not sure you mean it, obeys [voice commands](docs/user/spark/commands.md) and can tell you what it sees.

Spark itself is not local AI. Without MaiPai Home, the chat uses Pollen's cloud service. Read the [Spark guide](docs/user/spark/index.md), then [install it](docs/user/spark/install.md).

## MaiPai Local: not available yet

MaiPai Local is our long-term goal: a Reachy Mini that runs on 100% local AI, with the same services as other MaiPai robots. It is a design and early code in `host/`. **None of it is tested on a robot and there is no release.** We will publish it only after the owner has seen it work. The plan is in the [MaiPai Local notes](docs/dev/local-ai/index.md).

![Planned design, not yet tested on a robot: Reachy Mini Wireless connects over SSH to the host on your computer, which connects to a brain you choose: your own services, MaiPai Mini AI or MaiPai Home. The optional Reachy Eyes board plugs into the robot over USB.](docs/images/how-it-fits-together.svg)

## Documentation

- [Spark user guide](docs/user/spark/index.md)
- [Developer guide](docs/dev/index.md): the stock robot, Spark, and MaiPai Local, each in its own section
- [How Spark compares](docs/user/compare.md)
- [Design decisions](docs/decisions/index.md)
- [Contributing](docs/dev/contributing.md)

## Status

Spark is pre-1.0 and works on one tested robot. MaiPai Local is a plan.
The owner directs and reviews the work.

MaiPai for Reachy Mini is an independent project.
It is not affiliated with or endorsed by Pollen Robotics.
Reachy Mini and Pollen Robotics are names of their owners.

[Report a problem](https://github.com/getmaipai/reachy-mini/issues) with what happened and the Spark version. Do not share passwords, access tokens, or private conversation text.

## How it was built

MaiPai for Reachy Mini was built with the help of AI. All code is tested and scanned before release.

## Sponsor

MaiPai is free and open source. Sponsorships pay for the hardware and time it takes to build and test it. [Sponsor on GitHub](https://github.com/sponsors/JesseWebDotCom).

<details>
<summary>Legal notice</summary>

MaiPai is open-source software for personal, self-hosted, non-commercial use by you and your household. It is not affiliated with, endorsed by, or sponsored by any platform it can connect to. All product names and trademarks belong to their respective owners. You are responsible for complying with the terms and laws that apply to you and the services you access.

</details>

Code and documentation are licensed under [AGPL-3.0](LICENSE).
