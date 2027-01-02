---
title: "Reachy apps alongside MaiPai"
type: explanation
audience: developer
summary: "Preserve Pollen's app system, give robot apps exclusive control, and place household integrations in Home. Suspend MaiPai listening and attention during app sessions, with an explicit return path and enforced network policy."
---

Keep store apps installable and integrations in Home; suspend MaiPai while an app owns the robot.

> **Not available yet.** This MaiPai Local design is unbuilt and untested on a robot. MaiPai Agent remains the working product.


## One classification rule

If the experience needs exclusive robot control, package it as an app; otherwise make it a Home integration. A dance game or teleoperation session is an app. Home Assistant device control belongs in Home, with credentials, automation and permissions there. Reachy supplies the body actions through its existing contract, never imports or calls Home directly. Existing Home Assistant store apps remain installable.

## Evidence and limits

Repo docs say Spaces install with `uv` in shared `/venvs/apps_venv`; Pollen provides launch, stop and status APIs. Apps share media and no sandbox is documented. The kit checks app state at `spark/kit_service.py:679–684`, but does not identify the app. Its auto-sleep behavior applies to any running app (`:760–764`, `:787–790`). The dashboard app endpoint also probes hosted health on Local Mini (`app_endpoint.py:119–139`); this live outbound call is a bug to fix.

The [daily plan](daily-plan.md) defines brain placement; [pure Stock](pure-stock.md) defines restoration. [Attention design](attention-and-local-processing-design.md) proposes one MaiPai motion writer. Cross-app handoff, resource release, private app installation and recovery remain unverified. 

## Ownership and return

Stock leaves Pollen's store, installer, launcher, startup selection and app lifecycle untouched. MaiPai extras stay stopped; analytics remains off by default and controlled by the dashboard privacy switch. Do not remove vendor apps during Local installation.

Mini, Own and Home use the same proposed lifecycle: MaiPai, handing over, external app, returning, or recovery required. Serialize transitions; track app identity and a session generation, not merely `running`. Before launch, cancel MaiPai speech, clear queued attention intents, stop wake/stop spotters and perception workers, release media and motion ownership, and stop Mini's conversation app or disconnect Own/Home's body session. Then request Pollen launch and verify ownership.

While another app owns Reachy, MaiPai wake word, stop word, gaze, idle motion, auto-sleep, cues and volume enforcement are suspended. No second attention writer runs. Keep only lifecycle supervision and daemon safety. This narrows the attention design's offline-reflex promise to MaiPai-owned sessions; third-party apps supply their own voice controls.

The dashboard offers **Stop app and return to MaiPai** through Pollen's stop API and waits for confirmed release before reacquisition. Preserve brain and privacy settings; never fall back to Stock. Crashes or uncertain ownership require recovery. Proposed guaranteed exit: hold the antenna for a qualified long-hold interval, watched by the lifecycle supervisor, to stop the app and return to MaiPai without microphone access. Test this in the first robot slice; until it passes, the launch notice must say the dashboard is required.

## Launching and packaging

Voice requests resolve only installed, permitted app IDs through the selected brain's tool contract. Ambiguous names require clarification; absent brain support hides voice launch. Announce the handoff and return method before releasing audio. Voice never silently installs software.

Dashboard actions list installed/store apps, install, launch, stop and return, showing owner, network needs and transition failures with a retry action. Generic UI and lifecycle contracts belong in commons; Reachy keeps the daemon adapter. Register any new capability in commons first.

Package robot apps as versioned Python projects with Pollen entry points. Document media and network access, handle interrupts and keep Home integrations out of apps.

Privacy: warn before install and launch that third-party apps share an environment and may access media, tokens and network. Closed mode must block outbound probes as well as app traffic. The dashboard brain page currently probes the hosted service on Local Mini (`host/maipai_body/bodies/reachy_mini/app_endpoint.py:119-139`); track this as a bug. The app launch notice must name the guaranteed exit control; no guaranteed physical exit is established yet, so dashboard access remains required.


## Privacy and delivery slices

Third-party apps may access shared media, tokens and the internet. Warn before install and launch. Closed mode blocks outbound traffic, including installer and hosted probes, but is not a sandbox. Proof slices: reject competing launches and stale completions; test crash/stop recovery, body suspension, unauthorized installs, and blocked outbound attempts; then qualify a store app on the robot.
