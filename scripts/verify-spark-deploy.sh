#!/usr/bin/env bash
# Intent: prove on the real robot that a deploy is stamped and hashed, the kit runs, and one command undoes it.
# Usage: bash scripts/verify.sh spark-deploy   (needs the robot; KIT_SSH_KEY or ~/.ssh/id_reachy_mini; about 1 minute)
# Steps: deploy this commit; deploy a copy with one changed comment line; roll back; check each stamp and hash. Ends on this commit.
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
KEY="${KIT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
SSH=(ssh -o ConnectTimeout=10 -o BatchMode=yes)
[ -f "$KEY" ] && SSH+=(-i "$KEY" -o IdentitiesOnly=yes)
HOST="${1:-reachy-mini.local}"
r() { "${SSH[@]}" "pollen@$HOST" "$1"; }
fail() { python3 -I - "$@" <<'PY'
import sys
sys.path.insert(0, "scripts/robot")
import result
result.record(result.line("FAIL", "spark-deploy", 2, "none", "spark", [("first_fail", sys.argv[1])], ["stamp=ok", "hashes=ok", "kit_running=1", "rollback_ok=1"]), "spark-deploy")
PY
exit 1; }
WORK="$(mktemp -d)"; trap 'rm -rf "${WORK:?}"' EXIT
cp -R spark "$WORK/spark"; rm -rf "${WORK:?}/spark/tests"
echo "# deploy proof marker" >> "$WORK/spark/kit.env.example"

bash scripts/spark-deploy.sh "$HOST" > "$WORK/a.out" 2>&1 || { cat "$WORK/a.out"; fail "first deploy failed"; }
STAMP_A="$(r 'cat ~/maipai-kit/DEPLOYED')"
HEAD_SHORT="$(git rev-parse --short HEAD)"
case "$STAMP_A" in *"commit=$HEAD_SHORT"*) STAMP=ok ;; *) STAMP="bad:$STAMP_A" ;; esac
SUM_A="$(r 'sha256sum ~/maipai-kit/kit.env.example' | cut -d' ' -f1)"
SPARK_SRC="$WORK/spark" SPARK_SKIP_TESTS=1 bash scripts/spark-deploy.sh "$HOST" > "$WORK/b.out" 2>&1 || { cat "$WORK/b.out"; fail "second deploy failed"; }
[ "$(r 'sha256sum ~/maipai-kit/kit.env.example' | cut -d' ' -f1)" != "$SUM_A" ] || fail "second deploy changed nothing"
HASHES=ok; bash scripts/spark-deploy.sh --verify "$HOST" > "$WORK/v.out" 2>&1 || HASHES=bad
bash scripts/spark-deploy.sh --rollback "$HOST" > "$WORK/rb.out" 2>&1 || { cat "$WORK/rb.out"; fail "rollback failed"; }
ROLLBACK=0
[ "$(r 'sha256sum ~/maipai-kit/kit.env.example' | cut -d' ' -f1)" = "$SUM_A" ] && [ "$(r 'cat ~/maipai-kit/DEPLOYED')" = "$STAMP_A" ] && ROLLBACK=1
RUNNING=0; r 'pgrep -f maipai-kit/kit_service.py >/dev/null' && RUNNING=1
bash scripts/spark-deploy.sh --verify "$HOST" > "$WORK/v2.out" 2>&1 || HASHES=bad
VERDICT=PASS
[ "$STAMP" = ok ] && [ "$HASHES" = ok ] && [ "$RUNNING" = 1 ] && [ "$ROLLBACK" = 1 ] || VERDICT=FAIL
python3 -I - "$VERDICT" "$STAMP" "$HASHES" "$RUNNING" "$ROLLBACK" <<'PY'
import sys
sys.path.insert(0, "scripts/robot")
import result
v, stamp, hashes, running, rb = sys.argv[1:6]
result.record(result.line(v, "spark-deploy", 2, "none", "spark",
    [("stamp", stamp[:60]), ("hashes", hashes), ("kit_running", running), ("rollback_ok", rb)],
    ["stamp=ok", "hashes=ok", "kit_running=1", "rollback_ok=1"]), "spark-deploy")
PY
[ "$VERDICT" = PASS ]
