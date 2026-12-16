#!/usr/bin/env bash
# Intent: prove the Local Mini tier installs on this computer through bot-host's brain setup, answers typed turns on loopback, and keeps nothing outside the home open.
# Usage: bash scripts/verify.sh mini-install   (the first run downloads about 2.5 GB; MINI_TIER picks the tier, default small; needs `host-deploy.sh host`)
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
TIER="${MINI_TIER:-small}"
OUT="$(bash scripts/host-deploy.sh mini "$TIER" 2>&1 | tail -1)"
python3 -I - "$OUT" "$TIER" <<'PY'
import json
import sys
sys.path.insert(0, "scripts/robot")
import result
raw, tier = sys.argv[1], sys.argv[2]
try:
    d = json.loads(raw)
except ValueError:
    d = {"error": raw[:120]}
limit = {"tiny": 1.6, "small": 3.5, "medium": 6.3, "large": 10.3}[tier]
ok = "error" not in d and d["tier"] == tier and d["rss_gb"] <= limit and d["first_token_s"] <= 1.0 and d["non_lan"] == 0 and d["tiers_offered"] == 4
measured = [("tier", tier)] + [(k, d[k]) for k in ("rss_gb", "first_token_s", "non_lan", "tiers_offered") if k in d]
want = ["tier=%s" % tier, "rss_gb<=%s" % limit, "first_token_s<=1.0", "non_lan=0", "tiers_offered=4"]
text = result.line("PASS" if ok else "FAIL", "mini-install", 7, "mini", "host", measured, want)
result.record(text + ("" if ok else " first_fail=" + str(d.get("error", d)).replace(" ", "_")[:100]), "mini-install")
sys.exit(0 if ok else 1)
PY
