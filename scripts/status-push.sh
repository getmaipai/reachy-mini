#!/usr/bin/env bash
# Intent: collect the build facts (counts, slices, proofs, robot health) into .runs/status/current.json for the Reachy build status page.
# Usage: bash scripts/status-push.sh [proofs.tsv]   (read only, safe to run any time, same facts give the same file)
# Placement: repo tooling. The page's data lives in the artifact database: after this runs, the session pushes the file with
#   ArtifactData set, collection data, doc_id status, file_path .runs/status/current.json, url from scripts/status-url.txt.
cd "$(dirname "$0")/.." || exit 2
# STATUS_DIR holds the output (default .runs/status); STATUS_REPO is any checkout of this repo (default here).
dir="${STATUS_DIR:-.runs/status}"; repo="${STATUS_REPO:-.}"
mkdir -p "$dir"
if [ -n "$1" ]; then proofs="$1"; else
  proofs="$dir/proofs-all.tsv"
  common="$(git -C "$repo" rev-parse --path-format=absolute --git-common-dir)"
  { cat "$(dirname "$common")"/.claude/worktrees/*/.runs/proofs.tsv 2>/dev/null
    cat "$HOME"/.local/share/reachy-proofs/*-proofs.tsv 2>/dev/null
  } | awk 'NF && !seen[$0]++' > "$proofs"
fi
[ -f "$proofs" ] || proofs=/dev/null
key="${REACHY_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
raw=$(ssh -i "$key" -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=8 pollen@reachy-mini.local '
echo "up=$(uptime -p)"; echo "wifi=$(nmcli -t -f ACTIVE,SSID dev wifi | sed -n s/^yes://p | head -1)"
echo "journal=$(grep -rhs "^Storage=" /etc/systemd/journald.conf.d/ | tail -1)"
echo "vol=$(curl -s localhost:8000/api/volume/current)"; echo "daemon=$(curl -s localhost:8000/api/daemon/status)"
echo "temp=$(vcgencmd measure_temp 2>/dev/null)"; echo "throttled=$(vcgencmd get_throttled 2>/dev/null)"' 2>/dev/null)
last="$dir/last-contact"
robot=$(RAW="$raw" LAST="$last" python3 -I - <<'PY'
import os, re, json, datetime
raw = os.environ["RAW"]; last = os.environ["LAST"]
now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
kv = dict(l.split("=", 1) for l in raw.splitlines() if "=" in l)
ok = bool(kv)
if ok: open(last, "w").write(now)
def j(k, f):
    m = re.search(f, kv.get(k, "")); return m.group(1) if m else ""
r = {"reachable": ok, "last_contact": open(last).read() if os.path.exists(last) else "never"}
if ok:
    r.update(uptime=kv.get("up", "").replace("up ", ""), wifi=kv.get("wifi", ""), volume=j("vol", r'"volume":\s*(\d+)'),
             daemon_state=j("daemon", r'"state":"(\w+)"'), journal_persistent=kv.get("journal") == "Storage=persistent")
    v = j("daemon", r'"version":"([^"]+)"'); r["daemon_version"] = v
    r["cpu_temp"] = j("temp", r"temp=([^']+)") or "unknown"
    r["throttled"] = j("throttled", r"throttled=([0-9a-fx]+)") or "unknown"
print(json.dumps(r))
PY
)
python3 -I "$(dirname "$0")/robot/status_collect.py" "$repo" "$proofs" "$dir/current.json" "$robot"
echo "file: $dir/current.json  (push with ArtifactData update, see the header of this script)"
