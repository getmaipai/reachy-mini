#!/usr/bin/env bash
# Intent: put the MaiPai Agent on the robot with a stamp, a kept copy of what it replaces, hooks and a one-command rollback.
# A deploy holds a lock on the robot and waits while a conversation is open (AGENT_DEPLOY_WAIT_S, default 600; AGENT_DEPLOY_FORCE=1 skips the wait).
# Usage: bash scripts/agent-deploy.sh [--rollback | --undo HOOK | --verify | --files-only | --local DIR] [robot-host]
#   (no flag)   run the offline tests, send agent/ with SHA-256 hashes, swap it in, restart the kit, say which commit runs
#   --rollback  put back the files the last deploy replaced
#   --undo HOOK run one system hook's undo (HOOK is the file name without .sh, for example 20-ports)
#   --verify    check the files on the robot against the hashes of the last deploy
#   --files-only send the same files with the same hash check and stamp, then stop: no tests, hooks or restart (agent/install.sh uses it)
#   --local DIR the same steps against a scratch home directory (offline tests); no robot, no restart
# Key: AGENT_SSH_KEY, else ~/.ssh/id_reachy_mini. AGENT_SRC overrides the agent/ directory (the deploy proof uses it).
# agent.env, the venv, models, eyes-lib and logs are never touched. Files in agent/system/NN-name.sh are hooks: apply, undo, pre-deploy, post-deploy.
# Placement: Reachy-only body tooling. Upstream: none.
set -u
cd "$(dirname "$0")/.." || exit 2
ACTION=deploy; LOCAL=""; HOST=""; HOOK=""; FILES_ONLY=""
while [ $# -gt 0 ]; do
  case "$1" in
    --rollback) ACTION=rollback ;;
    --verify) ACTION=verify ;;
    --files-only) FILES_ONLY=1 ;;
    --undo) ACTION=undo; HOOK="${2:-}"; shift ;;
    --local) LOCAL="${2:-}"; shift ;;
    -*) echo "agent-deploy: unknown option $1. See the usage at the top of this script."; exit 2 ;;
    *) HOST="$1" ;;
  esac
  shift
done
HOST="${HOST:-reachy-mini.local}"
SRC="${AGENT_SRC:-agent}"
. scripts/lib/ssh.sh; robot_ssh 10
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

# One deploy at a time: both sides use the shared stage folder, and two sessions deploying at once replaced each other's files (2027-01-02).
# The lock is a folder on the robot; one left by a deploy that died is taken over after 20 minutes.
LOCK_ME="$(hostname -s 2>/dev/null || echo computer) $$"
rcmd "K=\"\$HOME/maipai-agent\"; mkdir -p \"\$K\"; L=\"\$K/.deploy.lock\"
  [ -d \"\$L\" ] && [ -n \"\$(find \"\$L\" -maxdepth 0 -mmin +20 2>/dev/null)\" ] && rm -rf \"\$L\"
  if mkdir \"\$L\" 2>/dev/null; then echo '$LOCK_ME' > \"\$L/owner\"; else echo \"agent-deploy: another deploy is running (\$(cat \"\$L/owner\" 2>/dev/null)). Nothing was sent. Wait for it to finish, then run this again.\"; exit 3; fi" || exit 1
unlock() { rcmd 'L="$HOME/maipai-agent/.deploy.lock"; [ "$(cat "$L/owner" 2>/dev/null)" = "'"$LOCK_ME"'" ] && rm -rf "$L"' >/dev/null 2>&1; }
trap unlock EXIT
# A deploy restarts the agent, so it waits until no conversation is open and the last one closed 2 minutes ago. The agent writes that
# state to conversation.state (open=0|1 at=<seconds>). --verify changes nothing and does not wait.
idle() {
  rcmd 'F="$HOME/maipai-agent/conversation.state"; [ -f "$F" ] || exit 0
    [ -n "${AGENT_LOCAL:-}" ] || pgrep -f "maipai-agent/agent_service.py" >/dev/null || exit 0   # no agent running: the file is old
    open="$(sed -n "s/^open=\([01]\) .*/\1/p" "$F")"; at="$(sed -n "s/.* at=\([0-9]*\).*/\1/p" "$F")"
    [ "$open" = 1 ] && exit 1
    [ $(( $(date +%s) - ${at:-0} )) -ge '"${AGENT_DEPLOY_QUIET_S:-120}"' ]'
}
if [ "$ACTION" != verify ] && [ "${AGENT_DEPLOY_FORCE:-}" != 1 ]; then
  waited=0; limit="${AGENT_DEPLOY_WAIT_S:-600}"
  until idle; do
    if [ "$waited" -ge "$limit" ]; then
      echo "agent-deploy: a conversation is open on the robot, or one closed less than 2 minutes ago. Nothing was sent. Run this again when the robot has been quiet for 2 minutes, or set AGENT_DEPLOY_FORCE=1 to deploy anyway."
      exit 4
    fi
    [ "$waited" = 0 ] && echo "agent-deploy: waiting for the robot's conversation to end (up to ${limit} s)"
    sleep 5; waited=$((waited + 5))
  done
fi

case "$ACTION" in
  rollback|verify|undo)
    [ -f "$SRC/deploy-remote.sh" ] || { echo "agent-deploy: $SRC/deploy-remote.sh is missing. Restore it from git."; exit 1; }
    rcmd 'rm -rf ~/maipai-agent/.stage && mkdir -p ~/maipai-agent/.stage' || { echo "$UNREACHABLE"; exit 1; }
    tar -C "$SRC" -cf - deploy-remote.sh | rcmd 'tar -C ~/maipai-agent/.stage -xf -' || { echo "$UNREACHABLE"; exit 1; }
    run_remote "$ACTION $HOOK"; exit $?
    ;;
esac

if [ -z "$LOCAL$FILES_ONLY" ] && [ "${AGENT_SKIP_TESTS:-}" != 1 ]; then
  if ! bash scripts/verify.sh agent >/dev/null; then
    echo "agent-deploy: the offline tests failed:"
    named="$(grep -E '^(FAILED|ERROR) ' .runs/verify-agent.log | cut -c1-240)"
    if [ -n "$named" ]; then echo "$named"; else tail -n 12 .runs/verify-agent.log | cut -c1-240; fi   # the last lines when pytest never got as far as naming a test
    echo "agent-deploy: nothing was sent to the robot. Full log: .runs/verify-agent.log. Fix the test, then run the deploy again."
    exit 1
  fi
fi
WORK="$(mktemp -d)"; trap 'rm -rf "${WORK:?}"; unlock' EXIT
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
if [ -n "$FILES_ONLY" ]; then   # the installer: place the checked files and the stamp; it sets up and starts the kit itself
  rcmd 'set -e; K="$HOME/maipai-agent"; cd "$K/.stage/files"
    if command -v sha256sum >/dev/null 2>&1; then S=sha256sum; else S="shasum -a 256"; fi
    $S -c ../MANIFEST >/dev/null
    while read -r sum p; do
      mkdir -p "$(dirname "$K/$p")"; cp -p "$p" "$K/$p.new"; mv "$K/$p.new" "$K/$p"
      case "$p" in *.sh) chmod +x "$K/$p" ;; esac
    done < ../MANIFEST
    cp ../MANIFEST "$K/MANIFEST"
    { cat ../STAMP; echo "manifest=$($S ../MANIFEST | cut -d" " -f1)"; } | tr "\n" " " | sed "s/ $//" > "$K/DEPLOYED"; echo >> "$K/DEPLOYED"
    cd "$K"; rm -rf "$K/.stage" "$K/.prev"   # an older kept copy would roll back to before this install
  ' || { echo "agent-deploy: the files could not be installed. Check disk space on the robot, then run it again."; exit 1; }
  exit 0
fi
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
