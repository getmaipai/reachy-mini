#!/usr/bin/env bash
# Intent: put the MaiPai Agent on the robot with a stamp, a kept copy of what it replaces, hooks and a one-command rollback.
# Usage: bash scripts/agent-deploy.sh [--rollback | --undo HOOK | --verify | --local DIR] [robot-host]
#   (no flag)   run the offline tests, send agent/ with SHA-256 hashes, swap it in, restart the kit, say which commit runs
#   --rollback  put back the files the last deploy replaced
#   --undo HOOK run one system hook's undo (HOOK is the file name without .sh, for example 20-ports)
#   --verify    check the files on the robot against the hashes of the last deploy
#   --local DIR the same steps against a scratch home directory (offline tests); no robot, no restart
# Key: AGENT_SSH_KEY, else ~/.ssh/id_reachy_mini. AGENT_SRC overrides the agent/ directory (the deploy proof uses it).
# agent.env, the venv, models, eyes-lib and logs are never touched. Files in agent/system/NN-name.sh are hooks: apply, undo, pre-deploy, post-deploy.
# Placement: Reachy-only body tooling. Upstream: none.
set -u
cd "$(dirname "$0")/.." || exit 2
ACTION=deploy; LOCAL=""; HOST=""; HOOK=""
while [ $# -gt 0 ]; do
  case "$1" in
    --rollback) ACTION=rollback ;;
    --verify) ACTION=verify ;;
    --undo) ACTION=undo; HOOK="${2:-}"; shift ;;
    --local) LOCAL="${2:-}"; shift ;;
    -*) echo "agent-deploy: unknown option $1. See the usage at the top of this script."; exit 2 ;;
    *) HOST="$1" ;;
  esac
  shift
done
HOST="${HOST:-reachy-mini.local}"
SRC="${AGENT_SRC:-agent}"
KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
SSH=(ssh -o ConnectTimeout=10 -o BatchMode=yes)
[ -f "$KEY" ] && SSH+=(-i "$KEY" -o IdentitiesOnly=yes)
UNREACHABLE="agent-deploy: could not reach the robot. Check power, Wi-Fi and AGENT_SSH_KEY."

rcmd() {  # run a shell command on the robot (or in the scratch home)
  if [ -n "$LOCAL" ]; then HOME="$LOCAL" AGENT_LOCAL=1 bash -c "$1"; else "${SSH[@]}" "pollen@$HOST" "$1"; fi
}
sha() { shasum -a 256 "$1" | cut -d' ' -f1; }
run_remote() {  # run deploy-remote.sh from the stage; the stage is removed afterwards except for a deploy, which removes it itself
  rcmd "bash ${AGENT_TRACE:+-x} ~/maipai-agent/.stage/deploy-remote.sh $*; rc=\$?; [ '$ACTION' = deploy ] || rm -rf ~/maipai-agent/.stage; exit \$rc"
}

# A robot still installed as maipai-kit is moved first, so nothing is staged beside it.
MIGRATE="$SRC/migrate.sh"; [ -f "$MIGRATE" ] || MIGRATE=agent/migrate.sh
rcmd 'bash -s' < "$MIGRATE" || { echo "$UNREACHABLE"; exit 1; }

case "$ACTION" in
  rollback|verify|undo)
    [ -f "$SRC/deploy-remote.sh" ] || { echo "agent-deploy: $SRC/deploy-remote.sh is missing. Restore it from git."; exit 1; }
    rcmd 'rm -rf ~/maipai-agent/.stage && mkdir -p ~/maipai-agent/.stage' || { echo "$UNREACHABLE"; exit 1; }
    tar -C "$SRC" -cf - deploy-remote.sh | rcmd 'tar -C ~/maipai-agent/.stage -xf -' || { echo "$UNREACHABLE"; exit 1; }
    run_remote "$ACTION $HOOK"; exit $?
    ;;
esac

if [ -z "$LOCAL" ] && [ "${AGENT_SKIP_TESTS:-}" != 1 ]; then
  if ! bash scripts/verify.sh agent >/dev/null; then
    echo "agent-deploy: the offline tests failed:"
    named="$(grep -E '^(FAILED|ERROR) ' .runs/verify-agent.log | cut -c1-240)"
    if [ -n "$named" ]; then echo "$named"; else tail -n 12 .runs/verify-agent.log | cut -c1-240; fi   # the last lines when pytest never got as far as naming a test
    echo "agent-deploy: nothing was sent to the robot. Full log: .runs/verify-agent.log. Fix the test, then run the deploy again."
    exit 1
  fi
fi
WORK="$(mktemp -d)"; trap 'rm -rf "${WORK:?}"' EXIT
mkdir -p "$WORK/files"
# managed files: everything under agent/ except tests, docs, the installer and caches
( cd "$SRC" && find . -type f ! -path './tests/*' ! -path '*/__pycache__/*' ! -name '*.pyc' ! -name README.md ! -name install.sh ! -name deploy-remote.sh ! -name '.DS_Store' | sed 's|^\./||' | sort ) > "$WORK/list"
[ -s "$WORK/list" ] || { echo "agent-deploy: nothing to deploy under $SRC."; exit 1; }
: > "$WORK/MANIFEST"
while read -r f; do echo "$(sha "$SRC/$f")  $f" >> "$WORK/MANIFEST"; done < "$WORK/list"
tar -C "$SRC" -cf - -T "$WORK/list" | tar -C "$WORK/files" -xf -
COMMIT="$(git rev-parse --short HEAD 2>/dev/null || echo unknown)"
DIRTY=0
[ -n "$(git status --porcelain -- agent 2>/dev/null)" ] && DIRTY=1
[ "$SRC" = agent ] || DIRTY=1
printf 'commit=%s\ndirty=%s\nat=%s\n' "$COMMIT" "$DIRTY" "$(date -u +%Y-%m-%dT%H:%MZ)" > "$WORK/STAMP"
cp "$SRC/deploy-remote.sh" "$WORK/deploy-remote.sh"
: > "$WORK/ENV"   # settings the robot's hooks need, from this computer's environment
for k in MAIPAI_REACHY_HUB_ADDRESS MAIPAI_REACHY_ADMIN_ADDRESSES MAIPAI_REACHY_ROUTER_ADDRESS AGENT_EGRESS_MODE AGENT_EGRESS_LIFT_S AGENT_BODY_API AGENT_BOOT_TO_CHAT AGENT_DISCOVERY AGENT_BRAIN_INSTANCE AGENT_LOCAL_COMMANDS AGENT_TIMEZONE AGENT_SSH_KEYS_ONLY; do
  [ -n "${!k:-}" ] && echo "$k=${!k}" >> "$WORK/ENV"
done
rcmd 'rm -rf ~/maipai-agent/.stage && mkdir -p ~/maipai-agent/.stage' || { echo "$UNREACHABLE"; exit 1; }
tar -C "$WORK" -cf - files MANIFEST STAMP ENV deploy-remote.sh | rcmd 'tar -C ~/maipai-agent/.stage -xf -' || { echo "agent-deploy: the copy to the robot failed. Run it again."; exit 1; }
# The shared package is pinned in three Pythons: Pollen's daemon (the motion governor runs inside it), the agent's own venv (home_client imports it) and Pollen's apps venv (the body process home_body imports head_control there).
PIN="$(sed -n 's/^BOT_HOST_COMMIT="\([0-9a-f]\{40\}\)".*/\1/p' agent/install.sh)"
[ -n "$PIN" ] || { echo "agent-deploy: agent/install.sh has no BOT_HOST_COMMIT line. Restore it from git."; exit 1; }
rcmd "for PY in \"\${AGENT_DAEMON_PYTHON:-/venvs/mini_daemon/bin/python}\" \"\${AGENT_KIT_PYTHON:-\$HOME/maipai-agent/.venv/bin/python}\" \"\${AGENT_APPS_PYTHON:-/venvs/apps_venv/bin/python}\"; do
  [ -x \"\$PY\" ] || continue
  \"\$PY\" -m pip freeze 2>/dev/null | grep -q '$PIN' && continue
  \"\$PY\" -m pip install -q --no-deps --force-reinstall 'https://github.com/getmaipai/commons/archive/$PIN.tar.gz#subdirectory=bot-host' || exit 1
  echo \"deploy: updated the shared package in \$PY; the daemon loads it at its next restart.\"
done" ||
  { echo "agent-deploy: could not install the shared package on the robot. Check the robot's internet connection, then deploy again."; exit 1; }
run_remote deploy
