---
title: "The Mind page"
type: reference
audience: user
summary: "A live page in the dashboard showing what the robot sees, senses, decides and does."
---
# The Mind page

The Mind page shows, live, what the robot sees and senses, which mode it is in, what it is doing and why. Nothing is saved, and the robot only reports while the page is open.

## Open it

1. Start the dashboard: `bash scripts/dashboard-run.sh start`.
2. Get your token: `reachy-mini settings-token`.
3. Open the dashboard address followed by `/mind?token=YOUR-TOKEN`. After that, the Mind item in the sidebar works in that browser.

Only the computer running the dashboard, or someone with the token, can open the page. On a phone, open the address directly: the bottom bar has no room for Mind.

## What it shows

- The camera picture, with the position of a face it found.
- The mode (idle, listening, thinking, speaking, reconnecting or sleeping), how long it has been in it and what caused it.
- What the body is doing, such as searching for a voice, following a face or recentering.
- Sound direction, wake, handling, power and health.
- Moves made and skipped, sounds ignored, and the reason for each.
- Words heard and said, including anyone the robot hears, children too. Lines Home judged not meant for the robot are not shown.
- Names, objects and rooms when Home looks and sends them.
- A timeline, newest first. Everything is live only and never saved.

## What it cannot show yet

Home's reasons for answering are kept private by Home's rules. Words, names, objects and rooms appear live when available and are never saved.
