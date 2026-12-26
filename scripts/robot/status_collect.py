"""Intent: collect the build facts for the Reachy build status page into one JSON document.
Usage: python3 -I scripts/robot/status_collect.py <repo> <proofs.tsv> <out.json> [robot-json]
Placement: repo tooling, read only. No secrets, no addresses: the page says "the robot" and "the nearby computer"."""
import json, re, subprocess, sys, datetime, pathlib

repo, proofs, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
robot = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}
# This file is pushed to a page outside the home, so only these robot facts go in it: never the network name, an address or a host name.
ROBOT_KEYS = ("reachable", "last_contact", "uptime", "volume", "daemon_state", "daemon_version", "journal_persistent", "cpu_temp", "throttled", "battery")
robot = {k: robot[k] for k in ROBOT_KEYS if k in robot}
now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
def doc(name):
    rel = "docs/design/reachy-experience/" + name
    g = subprocess.run(["git", "-C", str(repo), "show", "origin/main:" + rel], capture_output=True, text=True, timeout=20)
    return g.stdout if g.returncode == 0 and g.stdout else (repo / rel).read_text()
plan, board = doc("daily-plan.md"), doc("parity-scoreboard.md")
runs = out.parent

# headline counts: the MATCH row of the scoreboard counts block
m = re.search(r"\| MATCH \| (\d+) \| (\d+) \| (\d+) \| (\d+) \|", board)
stock, mini, own, home = (int(x) for x in m.groups()) if m else (0, 0, 0, 0)
counts = {"home": home, "home_of": 118, "mini": mini, "mini_of": 81, "own": own, "own_of": 58, "stock": stock, "stock_of": 120}

# proofs: keep newest record for each proof name and slice across live and archived files
proof_lines = []
if proofs.exists():
    proof_lines.extend(proofs.read_text().splitlines())
for archived in pathlib.Path.home().glob(".local/share/reachy-proofs/*-proofs.tsv"):
    try:
        proof_lines.extend(archived.read_text().splitlines())
    except OSError:
        pass
proof_latest = {}
for ln in dict.fromkeys(proof_lines):
    parts = ln.split()
    fields = dict(p.split("=", 1) for p in parts[2:] if "=" in p) if len(parts) >= 2 else {}
    if len(parts) >= 2 and "slice" in fields:
        key = (fields.get("name", parts[1]), fields["slice"])
        if key not in proof_latest or fields.get("at", "") >= proof_latest[key]["fields"].get("at", ""):
            proof_latest[key] = {"line": ln, "parts": parts, "fields": fields}
last, passed = {}, {}
events = []
proofs_data = []
for rec in proof_latest.values():
    parts, f = rec["parts"], rec["fields"]
    verdict, kind, sl, at = parts[0], parts[1], f["slice"], f.get("at", "")
    last[sl] = verdict
    if verdict == "PASS": passed[sl] = at
    proofs_data.append({"name": f.get("name", kind), "slice": sl, "verdict": verdict, "at": at})
    events.append({"at": at, "text": f"{kind} proof {'passed' if verdict == 'PASS' else 'failed'} for slice {sl}", "kind": verdict.lower()})

# owner actions and what they block
owner = []
sec = plan.split("## What the owner must do", 1)[1].split("\n## ", 1)[0]
for row in sec.splitlines():
    c = [x.strip() for x in row.strip("|").split("|")]
    if len(c) == 3 and c[0] not in ("Action", "---") and not c[0].startswith("---"):
        nums = {n for n in re.findall(r"\b(\d{1,2})\b", re.sub(r"after slice \d+", "", c[2]))}
        owner.append({"ask": c[0], "why": c[1], "blocks": c[2], "slices": sorted(nums, key=int)})

slices = []
for h in re.finditer(r"^## Slice (\d+): (.+)$", plan, re.M):
    n, title = h.group(1), h.group(2)
    body = plan[h.end():].split("\n## ", 1)[0]
    g = re.search(r"\*\*Gate: (.+?)\.? Day", body) or re.search(r"gated on ([^.;]+)", body)
    s = {"n": int(n), "title": title, "status": "queued", "detail": ""}
    if n in passed:
        s.update(status="done", detail="proven " + passed[n][:10])
    elif last.get(n) == "FAIL":
        s.update(status="running", detail="last proof failed, being fixed")
    elif g:
        s.update(status="gated", detail="waits for " + re.sub(r"[`]", "", g.group(1).strip())[:70])
    blk = [o for o in owner if n in o["slices"] and o["ask"] and "Nothing" not in o["blocks"][:8]]
    if s["status"] not in ("done",) and blk:
        s.update(status="owner", detail="waits for the owner: " + blk[0]["ask"].split(".")[0][:70])
    slices.append(s)
for ex in runs.glob("status-running.txt"):
    for tok in ex.read_text().split():
        for s in slices:
            if str(s["n"]) == tok and s["status"] in ("queued",):
                s.update(status="running", detail="being built now")
nxt = 0
for s in slices:
    if s["status"] == "queued" and nxt < 4:
        s["status"], s["detail"] = "next", "ready, ungated"; nxt += 1

# landed commits as events
try:
    log = subprocess.run(["git", "-C", str(repo), "log", "origin/main", "-8", "--format=%cI|%s"], capture_output=True, text=True, timeout=20).stdout
    for ln in log.splitlines():
        t, s = ln.split("|", 1)
        events.append({"at": t[:16] + "Z", "text": "landed: " + s[:90], "kind": "landed"})
except Exception:
    pass
if robot:
    events.append({"at": now, "text": "robot reachable" if robot.get("reachable") else "robot not reachable", "kind": "robot"})
import time, os, shlex
def sh(cmd, t=15):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=t).stdout
    except Exception:
        return ""
def scrub(x):
    x = re.sub(r"\b\d{1,3}(\.\d{1,3}){3}\b", "[address]", x)
    x = re.sub(r"[A-Za-z0-9_\-]{32,}", "[token]", x)
    return re.sub(r"\s+", " ", x).strip()[:110]
def iso(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
nowt = time.time()
workers = []
sf = runs / "status-sessions.json"          # Claude Code sessions: written from list_sessions by the pushing session
if sf.exists():
    workers += json.loads(sf.read_text())
for line in sh(["tmux", "list-sessions", "-F", "#{session_name}|#{session_created}|#{session_activity}|#{pane_current_command}|#{pane_current_path}"]).splitlines():
    nm, cr, act, cmd, cwd = (line.split("|") + ["", "", "", "", ""])[:5]
    kind = "Codex worker" if "-codex-" in nm else "Claude API worker" if "-api-" in nm else "local coder (pi-lane)" if "pi" in nm.split("-")[-1:] or "-lane-" in nm else "tmux job"
    pane = [l for l in sh(["tmux", "capture-pane", "-p", "-t", nm]).splitlines() if l.strip()][-1:] or [""]
    age = nowt - int(act or 0)
    busy = cmd not in ("zsh", "bash", "sh", "fish", "")
    state = ("running" if age < 900 else "stuck") if busy else "finished"
    workers.append({"name": nm, "kind": kind, "doing": scrub(pane[0]) or "no output", "started": iso(int(cr or 0)), "last": iso(int(act or 0)), "state": state, "where": re.sub(r"^.*/Developer/", "", cwd)[:80], "project": nm.split("-api-", 1)[0].split("-codex-", 1)[0] if "-api-" in nm or "-codex-" in nm else nm.split("-", 1)[0]})
sessions = workers
groups = {"robot": robot.get("last_contact", "never"), "workers": now}
worker_groups = {}
for w in workers:
    group = worker_groups.setdefault(w["project"], {"running": 0, "idle": 0, "finished": 0, "stuck": 0})
    group[w["state"]] = group.get(w["state"], 0) + 1
try:
    groups["parity"] = subprocess.run(["git", "-C", str(repo), "log", "-1", "--format=%cI", "origin/main", "--","docs/design/reachy-experience/parity-scoreboard.md"], capture_output=True, text=True, timeout=20).stdout.strip()[:16] + "Z"
except Exception:
    groups["parity"] = "never"
groups["slices"] = max((e["at"] for e in events if e["kind"] in ("pass", "fail")), default="never")
# worktree activity: last commit, newest result file
for wt in sh(["git", "-C", str(repo), "worktree", "list", "--porcelain"]).split("\n\n"):
    m1 = re.search(r"worktree (.+)", wt)
    if not m1 or "reachy" not in m1.group(1):
        continue
    t = sh(["git", "-C", m1.group(1), "log", "-1", "--format=%ct|%s"]).strip()
    if "|" in t and nowt - int(t.split("|")[0]) < 3600:
        events.append({"at": iso(int(t.split("|")[0])), "text": "commit in " + os.path.basename(m1.group(1)) + ": " + scrub(t.split("|", 1)[1]), "kind": "landed"})
    for rf in pathlib.Path(m1.group(1), ".runs").glob("*.result.md"):
        if nowt - rf.stat().st_mtime < 3600:
            events.append({"at": iso(rf.stat().st_mtime), "text": "result written: " + rf.name, "kind": "result"})
events = sorted((e for e in events if e["at"]), key=lambda e: e["at"], reverse=True)
hour = iso(nowt - 3600)
feed = [e for e in events if e["at"] >= hour][:40]
events = events[:10]

done = sum(s["status"] == "done" for s in slices); run = sum(s["status"] == "running" for s in slices)
running_workers = sum(w.get("state") == "running" for w in sessions)
ledger_path = pathlib.Path.home() / ".claude/promises/reachy-map.json"
ledger = {"done": 0, "total": 0, "not_done": []}
try:
    items = json.loads(ledger_path.read_text()).get("items", [])
    ledger = {"done": sum(item.get("verdict") == "DONE" for item in items), "total": len(items),
              "not_done": [{"id": str(item.get("id", "")), "claim": re.sub(r"\s+", " ", str(item.get("claim", ""))).strip()} for item in items if item.get("verdict") != "DONE"]}
except (OSError, ValueError, TypeError):
    pass
headline = f"{done} of {len(slices)} slices proven, {run} slices running, {running_workers} workers running, robot {'reachable' if robot.get('reachable') else 'not reachable'}"
owner_open = [o for o in owner if o["slices"] and any(s["status"] == "owner" and str(s["n"]) in o["slices"] for s in slices)]
headline = f"{done} of {len(slices)} slices proven, {run} slices running, {running_workers} workers running, robot {'reachable' if robot.get('reachable') else 'not reachable'}"
doc = {"updated_at": now, "headline": headline, "counts": counts, "slices": slices, "events": events, "sessions": sessions,
       "robot": {"battery": "unknown", **robot}, "groups": groups, "worker_groups": worker_groups, "workers_running": running_workers,
       "proofs": sorted(proofs_data, key=lambda p: (p["name"], p["slice"])), "ledger": ledger,
       "promise_headline": f"Design and build ledger: {ledger['done']} of {ledger['total']} DONE",
       "feed": feed, "owner": owner_open, "total": len(slices), "done": done, "running": run}
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(doc, indent=1))
print(headline)
