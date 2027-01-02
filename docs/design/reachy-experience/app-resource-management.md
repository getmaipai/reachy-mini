---
title: "App space and resource management"
type: explanation
audience: developer
summary: "Budget installation peaks, shared dependencies and runtime headroom separately. Show measured app costs and uncertain estimates, require explicit cleanup, and preserve Stock behavior. Suspend MaiPai perception during app ownership and qualify memory, CPU, thermal and battery limits before enabling them."
---

Separate installation peaks, shared dependencies, and runtime headroom. Require measured costs, explicit cleanup, and protected Stock behavior before apps can use robot resources.

> **Not available yet.** This MaiPai Local design is unbuilt and untested on a robot. MaiPai Agent remains the working product.

## Evidence and scope

Owner-supplied robot readings from 2026-12-12, idle with the Stock app running: root filesystem 14 GB, 7.7 GB used, 5.5 GB free; RAM 3795 MB total, 623 MB used, 3171 MB available; 2 GB swap unused; four cores; `/venvs/apps_venv` 341 MB and `/venvs/mini_daemon` 218 MB. These rounded observations do not establish app peaks or sustained performance.

These readings do not establish a safe body budget. See [attention design](attention-and-local-processing-design.md) for the required local voice measurements.

[System software](../../dev/stock-robot/system-software.md) records `uv` installs into one shared app environment. Follow the exclusive ownership rules in [apps and integrations](apps-and-integrations.md). Generic accounting, policy and dashboard work belongs in commons through its pinned package; Reachy supplies filesystem, daemon and hardware adapters.

## Disk admission and visibility

Propose a 2 GB free-space floor for system operation and recovery, with a warning below 3 GB. Neither is measured safe capacity. Before installation, refuse only if free disk is below the proposed 2 GB floor. Measure disk before and after and show actual cost. Unknown peak is disclosed as unknown; install admission uses free disk floor, not an unbounded peak estimate. Measure disk before and after installation and show actual cost.

Use Pollen's installer. Do not promise reservation or transactional rollback that it does not expose.

The dashboard shows per-app disk, memory and CPU costs with measurement date and whether a value is measured or estimated. Shared dependencies count once. Record disk use before and after installation.

## Removal and dependency safety

Preview cleanup and require explicit selection. Stop the app before removing its registration, package and owned files. Keep shared or unknown dependencies.

Show retained files and actual reclaimed bytes afterward. Do not broadly delete vendor environments, caches or home directories.

Use the installer's shared environment and report install errors with the app and next action. Add dependency conflict qualification only if a store app demonstrates that the shared environment fails.

## Runtime admission and pressure

Set one body budget in [daily plan](daily-plan.md) after measurement; do not use the provisional 128 MB cap for local voice, wake and stop processing. Admit an app against its measured peak plus a 25 percent margin, including subprocesses and daemon deltas. CPU averages cannot prove audio deadlines; measure latency and bursts. Swap is not admission headroom. Unknown apps require explicit qualification before supported use.

During app ownership, unload MaiPai perception/spotters and pause attention, speech, auto-sleep and volume enforcement; retain lifecycle supervision and daemon safety. During MaiPai ownership, shed optional perception first under pressure. Below the memory reserve, warn and refuse new launches; sustained pressure stops the managed app through the daemon. Do not resume perception until headroom recovers. Low disk refuses installs/downloads and stops optional writes. Never silently delete files or kill vendor services.

Use hardware-qualified temperature, throttling and battery thresholds, not invented universal temperatures. Reduce optional work first, then stop managed workloads and request safe sleep at critical limits. Missing sensors mean unknown status. Measure sustained audio/motion latency, PSS/RSS, CPU, throttling and matched battery discharge before approving budgets.

Stock leaves Pollen installation, launch, updates, startup selection, environments and resource policy untouched. MaiPai monitoring/enforcement stays stopped; analytics is off by default and controlled by the dashboard privacy switch.

Qualification: `app_install_cost: PASS before_bytes=<n> after_bytes=<n>`; `app_launch_memory_floor: PASS available_mb=<n> refused=<yes|no>`. Uninstall preview must list files and estimated reclaimable bytes before confirmation.


## Resource proofs

Measure app costs and test admission, cleanup, pressure handling, and robot limits before supporting installation.

## Ordered slices, failing first

1. Commons accounting: fixtures fail on double-counted shared bytes and unknown ownership.
2. Admission: tests fail when free disk is below the floor or disk cost reporting is wrong.
3. Removal: tests fail when preview omits owned files or removes a shared dependency.
4. Lifecycle/UI: tests fail on misleading estimates, silent cleanup and perception surviving handoff.
5. Pressure policy: tests fail on memory spikes, missing sensors and any Stock mutation.
6. Later robot qualification: acceptance fails without sustained resource, recovery, thermal and battery evidence. No robot access occurs in this design slice.
