# Scripts index (generated, do not edit)

The purpose of every script is in `scripts/INDEX.md` (generated from each script's `# Intent:` line). Files below `scripts/` folders: Regenerate: `python3 scripts/repo-map.py`.

- [scripts/INDEX.md](../../../scripts/INDEX.md)
- `scripts/bench/` (4 files, .py): PERCEPT-42: does the head go to what is interesting? Run ON the robot with a person doing each step; `--check  (first: `robot_attention_story.py`)
- `scripts/duplex/` (8 files, .md, .py, .sh, .swift, .txt): Duplex overlap bench on the robot (first: `README.md`)
- `scripts/duplex/live/` (4 files, .py): Thin Reachy client for Home duplex voice: robot audio over ssh, one websocket to Home, played position reporte (first: `bridge.py`)
- `scripts/lib/` (1 files, .sh): the one SSH setup for the scripts that talk to a robot. Sourced, never run. (first: `ssh.sh`)
- `scripts/place-proof/` (5 files, .py, .sh): Record a sweep of head positions and save one picture per view. (first: `record.py`)
- `scripts/robot-conf/` (2 files, .nft, .sh): configure.sh render <same arguments> prints the firewall files it would write and changes nothing. (first: `configure.sh`)
- `scripts/robot/` (17 files, .py, .sh): List the outside-the-home connections of the model processes on this computer (macOS and Linux, through lsof). (first: `brain_egress.py`)
- `scripts/robot/tests/fixtures/` (3 files, .log, .txt): data files (first: `illusion-agent.log`)
- `scripts/robot/tests/` (2 files, .py): Tests for illusion_check.py with log excerpts recorded from the robot on 2026-12-25 (spoken words never appear (first: `test_illusion_check.py`)
- `scripts/tests/` (13 files, .py): cut-release.sh refuses a missing changelog section before it builds or signs anything. (first: `test_cut_release.py`)
- `scripts/udev/` (1 files, .sh): Give the daemon's service user serial access to the Reachy Eyes LED (first: `reachy-eyes-setup.sh`)
