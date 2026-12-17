---
title: "Findings for the bot-host session from the Local Mini work"
type: reference
audience: developer
---

Seven findings in shared bot-host code (pinned 0.24.0) turned up while building slices 7, 10, 12 and 28: three in the Local Mini install (`brain_setup`), four in the dashboard shell and the AI page. We changed no threshold and edited no shared file; each row says what to change in bot-host.

> **Not available yet.** This page is about MaiPai Local, the full local AI for Reachy Mini. It is not ready and has not been tested on a robot. What works today is [MaiPai Spark](../../dev/agent/index.md).

| ID | Finding | Evidence | Proposed change in bot-host |
|---|---|---|---|
| BH-F1 | The small tier's model server uses 8.03 GB resident memory, not the stated 3.5 GB. | Slice 7, `bash scripts/verify.sh mini-install`, `llama-server` RSS on the nearby computer, 3 turns, `non_lan=0`. | Measure the tier's RSS after three turns on each platform and write the real figure into `catalog.py`; keep the guard at the stated budget until the catalog is corrected, so the mismatch stays visible. |
| BH-F2 | The server starts with a fixed 4096-token context. Pollen's conversation app sends about 1,350 tokens of prompt plus 17 tool definitions per turn and grows with history, so the server answers 400 and the robot says "I'm having trouble responding right now." | Slice 10, `front.log`, `POST /v1/chat/completions 400`; the same turns pass at 8192. | Take the context from the tier entry (`ctx`), default 8192 on tiers that fit it. |
| BH-F3 | The server port is a constant, 8081, shared by every product that uses the same catalog. On this computer StackChan's local stack already holds 8081, so the Mini cannot start beside it. | `lsof -iTCP:8081`: StackChan's `llama-server` for 21 hours. | Let `LlamaRunner.start` pick a free port and report it, or take it from `robot.toml`. |
| BH-F4 | The shared dashboard server sends `dashboard.html` as the bot wrote it, so every bot must wrap its own pages with `dashboard_shell.apply` through `get_route`. Reachy does so (`dashboard/pages.py`). | Slice 28: `/` and `/brain` rendered through `apply` on pinned bot-host 0.24.0. | Let `DashboardServer` call `apply` on the pages it serves from `static_dir`, so a bot ships content only. |
| BH-F5 | `apply` works only on text shaped `<style></style></head><body><main>` and the shell owns the class names `side`, `bar`, `pane`, `col`, `app` and `bottom`. A bot page that uses `.side` (Reachy's telemetry column did) lands in the sidebar's rules and renders at the wrong place. | Slice 28: the home page drew its sidebar on the right until the telemetry column was renamed. | Document the shape and the reserved class names in the module docstring, and make `apply` fail with a message when the shape is missing instead of returning an unwrapped page. |
| BH-F6 | The brand picture is served only by the settings backend (`/assets/brand/`), so a dashboard that does not list that prefix in `DashboardHooks.settings_prefixes` shows a broken logo in the sidebar. | Slice 28: the sidebar logo was a broken image until `settings_prefixes=("/assets/brand/",)`. | Have the server route `/assets/brand/` to the settings backend without a hook entry. |
| BH-F7 | The shared AI page (`aipaths`) only changes the saved mode in `robot.toml`. Reachy's Stock and Local Mini choice points Pollen's app on the robot at a hosted service or at the local front; there is no hook for a body-side switch with a health line per option, so `/brain` stays a Reachy page (content only, in the shared layout). | `dashboard/brain_switch.py`, proof `bash scripts/verify.sh brain-switch`. | Add a seam on the AI page: a bot gives a list of options with `status()` and `switch(id)`, and the page draws the cards, health lines and the 30 second wait. Reachy would then delete `static/brain.html` and `brain_switch.py` keeps only the body logic. |
| BH-F8 | The pinned `speech-to-speech` front writes only the first part of a reply into its history when the next speech starts right after the reply ends (replies stored as "I'm", "The capital of"). Found in slice 15; we work around the loop it feeds in `spark/route-a/mini_shape.py`. | Request log of 25 turns through a logging proxy, 2026-12-11. | Upstream issue to `huggingface/speech-to-speech`; no bot-host change. |

Until BH-F2 and BH-F3 land, `spark/route-a/serve.sh` starts the same binary and model from `mini/stack` on port 8092 with an 8192-token context. Slice 10's interim front is a labeled exception and is retired when Local Mini moves to our host.

## Where to read more

- [Daily plan, slices 7 and 10](daily-plan.md)
