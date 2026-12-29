#!/bin/bash
# Intent: the robot-side half of scripts/agent-deploy.sh: swap in a staged kit, keep the previous files, roll back, run hooks.
# Usage (run by agent-deploy.sh, with the stage already unpacked in ~/maipai-agent/.stage):
#   deploy-remote.sh deploy | rollback | undo <hook> | verify
# HOME may point at a scratch directory and AGENT_LOCAL=1 skips restarting the kit (offline tests).
# Placement: Reachy-only body tooling. Upstream: none.
set -u
KIT="${HOME:?}/maipai-agent"
STAGE="$KIT/.stage"
PREV="$KIT/.prev"
sha() { if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi; }
say() { echo "deploy: $*"; }
die() { echo "deploy: FAILED: $*" >&2; exit 1; }

hooks() {  # hooks ACTION DIR : run every system hook in DIR with ACTION, in name order
  local action="$1" dir="$2" h
  if [ "$action" = apply ] && grep -qx 'AGENT_BRAIN_MODE=stock' "$KIT/agent.env" 2>/dev/null; then
    say "Stock selected; skipping agent system changes (telemetry remains off)"
    return 0
  fi
  for h in "$dir"/system/[0-9][0-9]-*.sh; do
    [ -f "$h" ] || continue
    KIT="$KIT" bash "$h" "$action" || return 1
  done
}

restart_kit() {
  [ -n "${AGENT_LOCAL:-}" ] && return 0
  pkill -f "maipai-agent/agent_service.py" 2>/dev/null
  pkill -f "maipai-agent/wake_listener.py" 2>/dev/null
  local w
  # Give the old kit 3 s to exit, then kill it and its wake listener for sure and wait 2 s: the listener inherits the kit's lock, and a start
  # made right after a plain SIGTERM was seen to die within seconds on the robot (2026-12-11), while this order starts and stays up.
  for w in 1 2 3; do
    pgrep -f "maipai-agent/(agent_service|wake_listener).py" >/dev/null || break
    sleep 1
  done
  pkill -9 -f "maipai-agent/(agent_service|wake_listener).py" 2>/dev/null
  pkill -9 -u "$(id -u)" arecord 2>/dev/null   # the listener's recorder also inherits the lock
  for w in 1 2 3 4 5 6 7 8 9 10; do   # the lock is free when a non-blocking flock on it succeeds
    flock -n /tmp/maipai-agent.lock true 2>/dev/null && break
    sleep 1
  done
  sleep 1
  # Stock: the kit stays stopped. agent_service.py returns at once in Stock, so waiting for it below would read as "did not start" and roll back.
  if grep -qx 'AGENT_BRAIN_MODE=stock' "$KIT/agent.env" 2>/dev/null; then
    say "Stock selected; the agent is left stopped (brain-mode.sh agent or home starts it)"
    return 0
  fi
  setsid nohup "$KIT/run.sh" > "$KIT/restart.out" 2>&1 < /dev/null &
  local limit="${AGENT_START_WAIT:-120}" i=0
  # run.sh applies the motion governor before it starts the kit, and a newer governed_daemon.py makes that restart the daemon. The daemon puts
  # the robot to sleep first, which took 32 s on 2026-12-25 (the 15 s wait this replaces called that a failed start and rolled back).
  # So wait while run.sh is still running (it becomes the kit by exec), up to AGENT_START_WAIT seconds, and fail at once if it exits without a kit.
  while [ "$i" -lt "$limit" ]; do
    pgrep -f "maipai-agent/agent_service.py" >/dev/null && return 0
    pgrep -f "maipai-agent/run.sh" >/dev/null || { sleep 1; pgrep -f "maipai-agent/agent_service.py" >/dev/null && return 0; break; }
    sleep 1; i=$((i + 1))
  done
  if pgrep -f "maipai-agent/run.sh" >/dev/null; then
    echo "deploy: the kit did not start within ${limit} s. run.sh was still running, first applying the motion governor (it restarts the daemon when governed_daemon.py is newer, and the daemon sleeps the robot first). run.sh said: $(head -c 300 "$KIT/restart.out" 2>/dev/null)" >&2
  else
    echo "deploy: the kit did not start. run.sh exited without starting it. run.sh said: $(head -c 300 "$KIT/restart.out" 2>/dev/null); processes: $(pgrep -fa 'agent_service|wake_listener|flock' | head -4 | tr '\n' ';')" >&2
  fi
  return 1
}

check_manifest() {  # check_manifest MANIFEST ROOT : every listed file under ROOT has its hash
  local sum path bad=0
  while read -r sum path; do
    [ -n "$sum" ] || continue
    if [ -f "$2/$path" ] && [ "$(sha "$2/$path")" = "$sum" ]; then :; else echo "deploy: hash mismatch: $path" >&2; bad=1; fi
  done < "$1"
  return $bad
}

do_rollback() {
  [ -d "$PREV" ] || die "nothing to roll back to (no previous deploy is kept). Deploy again with scripts/agent-deploy.sh."
  local f
  if [ -f "$PREV/NEW" ]; then   # files the deploy added: undo their hooks (newest first), then remove them
    for f in $(grep -E '^system/[0-9][0-9]-[^/]*\.sh$' "$PREV/NEW" | sort -r); do
      if [ -f "$KIT/$f" ]; then KIT="$KIT" bash "$KIT/$f" undo || say "undo of $f failed; continuing"; fi
    done
    while read -r f; do
      [ -n "$f" ] && rm -f "${KIT:?}/${f:?}"
    done < "$PREV/NEW"
  fi
  if [ -d "$PREV/files" ]; then
    (cd "$PREV/files" && find . -type f | sed 's|^\./||') | while read -r f; do
      mkdir -p "$(dirname "$KIT/$f")"
      cp -p "$PREV/files/$f" "$KIT/$f.new" && mv "$KIT/$f.new" "$KIT/$f"
    done
  fi
  if [ -f "$PREV/DEPLOYED" ]; then
    cp -p "$PREV/DEPLOYED" "$KIT/DEPLOYED"
    cp -p "$PREV/MANIFEST" "$KIT/MANIFEST" 2>/dev/null
  else
    rm -f "$KIT/DEPLOYED" "$KIT/MANIFEST"
  fi
  rm -rf "${PREV:?}"
  restart_kit || die "the kit did not start after the rollback. Check ~/maipai-agent/agent.log on the robot."
  hooks apply "$KIT" || die "the previous kit was restored, but a system hook failed to reapply. Check the hook and run scripts/agent-deploy.sh --rollback again."
  say "rolled back to $(grep -o 'commit=[^ ]*' "$KIT/DEPLOYED" 2>/dev/null || echo 'no earlier stamp')"
}

do_deploy() {
  [ -f "$STAGE/MANIFEST" ] || die "no staged files. Run scripts/agent-deploy.sh from the repo."
  mkdir -p "$KIT"
  check_manifest "$STAGE/MANIFEST" "$STAGE/files" || die "the copy on the robot does not match what was sent. Run the deploy again."
  if [ -f "$STAGE/ENV" ]; then   # settings the computer passes along (KEY=VALUE lines): written into agent.env, replacing an old line
    touch "$KIT/agent.env"
    while IFS='=' read -r key value; do
      [ -n "$key" ] || continue
      grep -v "^$key=" "$KIT/agent.env" > "$KIT/agent.env.new"; echo "$key=\"$value\"" >> "$KIT/agent.env.new"; mv "$KIT/agent.env.new" "$KIT/agent.env"
    done < "$STAGE/ENV"
  fi
  if ! hooks pre-deploy "$STAGE/files"; then rm -rf "${STAGE:?}"; die "a pre-deploy hook failed; nothing was changed."; fi
  # keep the files about to be replaced
  rm -rf "${KIT:?}/.prev.new"
  mkdir -p "$KIT/.prev.new/files"
  : > "$KIT/.prev.new/NEW"
  local sum path
  while read -r sum path; do
    [ -n "$sum" ] || continue
    if [ -f "$KIT/$path" ]; then
      mkdir -p "$(dirname "$KIT/.prev.new/files/$path")"
      cp -p "$KIT/$path" "$KIT/.prev.new/files/$path"
    else
      echo "$path" >> "$KIT/.prev.new/NEW"
    fi
  done < "$STAGE/MANIFEST"
  [ -f "$KIT/DEPLOYED" ] && cp -p "$KIT/DEPLOYED" "$KIT/.prev.new/DEPLOYED"
  [ -f "$KIT/MANIFEST" ] && cp -p "$KIT/MANIFEST" "$KIT/.prev.new/MANIFEST"
  rm -rf "${PREV:?}"
  mv "$KIT/.prev.new" "$PREV"
  # swap in, one atomic rename per file
  while read -r sum path; do
    [ -n "$sum" ] || continue
    mkdir -p "$(dirname "$KIT/$path")"
    if ! cp -p "$STAGE/files/$path" "$KIT/$path.new" || ! mv "$KIT/$path.new" "$KIT/$path"; then
      say "copy failed for $path; rolling back"
      do_rollback
      die "could not install $path; the previous kit is back. Check disk space and file permissions, then deploy again."
    fi
    case "$path" in *.sh) chmod +x "$KIT/$path" ;; esac
  done < "$STAGE/MANIFEST"
  cp "$STAGE/MANIFEST" "$KIT/MANIFEST"
  { cat "$STAGE/STAMP"; echo "manifest=$(sha "$STAGE/MANIFEST")"; } | tr '\n' ' ' | sed 's/ $//' > "$KIT/DEPLOYED"
  echo >> "$KIT/DEPLOYED"
  if ! hooks apply "$KIT"; then
    say "a hook failed to apply; rolling back"
    do_rollback
    die "a system hook failed; the previous kit is back."
  fi
  if ! restart_kit; then
    say "the kit did not start; rolling back"
    do_rollback
    die "the new kit did not start; the previous kit is back."
  fi
  hooks post-deploy "$KIT" || say "a post-deploy hook reported a problem (the kit is running)"
  rm -rf "${STAGE:?}"
  say "ok $(cat "$KIT/DEPLOYED")"
}

case "${1:-}" in
  deploy) do_deploy ;;
  rollback) do_rollback ;;
  undo)
    if [ -z "${2:-}" ] || [ ! -f "$KIT/system/$2.sh" ]; then
      die "no hook named '${2:-}' is installed. Installed: $(ls "$KIT/system" 2>/dev/null | sed 's/\.sh$//' | tr '\n' ' ')"
    fi
    KIT="$KIT" bash "$KIT/system/$2.sh" undo && say "undone $2"
    ;;
  verify)
    if [ ! -f "$KIT/DEPLOYED" ] || [ ! -f "$KIT/MANIFEST" ]; then die "no deploy stamp on the robot. Run scripts/agent-deploy.sh."; fi
    check_manifest "$KIT/MANIFEST" "$KIT" && echo "hashes=ok $(cat "$KIT/DEPLOYED")"
    ;;
  *) echo "usage: deploy-remote.sh deploy|rollback|undo <hook>|verify" >&2; exit 2 ;;
esac
