# Dashboard review, 2026-12-16

Every page and row of the Reachy dashboard was walked against the real robot in Home mode (read only) and against the fake kit in stock, spark, home and unreachable. One line each: what was wrong, the verdict, and the test (`host/tests/test_dashboard_review_fixes.py`, `test_settings_kit_mode_pages.py`).

| # | Where | Finding | Verdict |
|---|---|---|---|
| V1 | Voice, AI, search | Said "MaiPai Mini AI" and offered voice downloads, a wake word package, the Mini AI panel, Interpreter, Language coach, Web search | Fixed: one card per kit mode, Local-only rows removed (commit e4885649 and earlier) |
| R01 | /settings/home | Card said "Not connected" and showed no name: the settings backend never got the robot callback | Fixed: `wire_settings_backend` sets `backend.robot`, and it reports the real client link |
| R02 | /health | Offered "Keep the host running", which installs the Local host as a service | Fixed: the dashboard passes `service=False` |
| R03 | /brain | Empty page (Stock or Local Mini, needs MaiPai Local) and `/api/brain` took 10 s to say "did not answer" | Fixed: the address shows the Robot page. The `/api/brain` code stays until Local ships: removing it is a separate cleanup |
| R04 | /control | Title "Body reachy_mini connected", a link "Choose a brain" to the empty page, a status line stuck on "current choice" | Fixed: title "Move and watch", link removed (the sidebar has Robot), status line names the analytics choice |
| R05 | /robot | Badge read "Mode: home"; kit settings looked live in Stock mode, where the kit is stopped | Fixed: mode label, one line about Stock |
| R06 | / card | "Volume 100%" is the setting, not a reading (the app resets the volume and the kit puts it back) | Fixed: "Volume setting 100%" |
| R07 | Search | "language" found "Model and address"; "download" found Voice; "phone" found Listening engine | Fixed: row and words removed |
| R08 | / card, voice, AI | A refused ssh login said "check that the robot is on the network", which is the wrong advice | Fixed: says to start the dashboard with `KIT_SSH_KEY` |
| L01 | System | Host version and address describe the dashboard computer | Left: true, plain |
| L02 | /health | "No parts are watched yet" | Left: true for the dashboard host |
| L03 | /control | Usage analytics status takes about 5 s (the robot daemon answers slowly) | Left: the wording now says what it reads; a faster read needs a daemon change |
| L04 | `spark/default-volume.sh` | Defaults to 85 when `KIT_VOLUME` is unset, the kit to 100 | Left: MaiPai Agent change, needs the robot; reported to the owner |
| L05 | Console | Shared settings page logs an invalid icon path for "phone" | Left: in commons `bot-host`, no visible effect |
