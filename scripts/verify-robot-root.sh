#!/usr/bin/env bash
# Intent: prove the robot can be managed with the one root helper alone (slice 6): deploy, rollback and every system hook run while the broad password-free grant is moved aside.
# Usage: bash scripts/verify.sh robot-root            phase 1: the grant is moved aside for the run and always put back (a root timer on the robot puts it back after 10 minutes if this script dies)
#        bash scripts/verify-robot-root.sh final      after `90-root-helper.sh finalize` removed the grant: deploy once more and check sudo allows nothing but the helper
# Needs AGENT_SSH_KEY and MAIPAI_REACHY_ADMIN_ADDRESSES (the same as agent-deploy.sh). Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
PHASE="${1:-}"
HOST="${MAIPAI_ROBOT_HOST:-reachy-mini.local}"
KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
SSH=(ssh -o ConnectTimeout=10 -o BatchMode=yes -i "$KEY" -o IdentitiesOnly=yes "pollen@$HOST")
H=/usr/local/sbin/maipai-system
G=/etc/sudoers.d/pollen-nopasswd
FAILED=""
note() { echo "robot-root: $*" >&2; }
fail() { FAILED="${FAILED:+$FAILED,}$1"; note "FAILED $1"; }
SUDO_ANY="unknown"; HELPER_OK=0; REMOTE=fail
if [ "$PHASE" = "final" ]; then
  if "${SSH[@]}" 'sudo -n true' >/dev/null 2>&1; then SUDO_ANY=allowed; else SUDO_ANY=denied; fi
  "${SSH[@]}" "sudo -n $H version" 2>/dev/null | grep -qx 1 && HELPER_OK=1
  bash scripts/agent-deploy.sh >/dev/null 2>&1 && bash scripts/agent-deploy.sh --verify >/dev/null 2>&1 && REMOTE=ok
else
  "${SSH[@]}" "sudo -n $H version" 2>/dev/null | grep -qx 1 && HELPER_OK=1 || fail helper
  "${SSH[@]}" "sudo -n -l" 2>/dev/null | grep -q "$H" || fail sudo-l
  # a root timer puts the grant back after 10 minutes whatever happens to this script
  "${SSH[@]}" "sudo -n systemd-run --unit=maipai-grant-backstop --on-active=600 /bin/mv $G.aside $G" >/dev/null 2>&1 || fail backstop
  trap 'restore_now' EXIT
  restore_now() { "${SSH[@]}" "[ -f $G.aside ] && sudo -n $H restore-aside; sudo -n systemctl stop maipai-grant-backstop.timer 2>/dev/null; true" >/dev/null 2>&1; }
  if [ -z "$FAILED" ]; then
    "${SSH[@]}" "sudo -n mv $G $G.aside" >/dev/null 2>&1 || fail aside
    if "${SSH[@]}" 'sudo -n true' >/dev/null 2>&1; then fail grant-still-works; else SUDO_ANY=denied-in-run; fi
  fi
  if [ -z "$FAILED" ]; then
    bash scripts/agent-deploy.sh >.runs/robot-root-deploy1.log 2>&1 || fail deploy
    bash scripts/agent-deploy.sh --rollback >.runs/robot-root-rollback.log 2>&1 || fail rollback
    bash scripts/agent-deploy.sh >.runs/robot-root-deploy2.log 2>&1 || fail deploy-again
    for hook in 15-user-audio-off 20-ports 30-journal 40-wifi-powersave; do
      bash scripts/agent-deploy.sh --undo "$hook" >".runs/robot-root-undo-$hook.log" 2>&1 || fail "undo-$hook"
    done
    bash scripts/agent-deploy.sh >.runs/robot-root-deploy3.log 2>&1 || fail deploy-after-undo   # every hook applies again
  fi
  restore_now; trap - EXIT
  [ -z "$FAILED" ] && { bash scripts/verify.sh robot-ports >/dev/null 2>&1 || fail ports-reach; }
  "${SSH[@]}" "[ -f $G ] && echo back" 2>/dev/null | grep -q back || fail grant-not-restored
  if [ -z "$FAILED" ]; then REMOTE=ok; "${SSH[@]}" 'touch ~/maipai-agent/.helper-proven' >/dev/null 2>&1; fi
fi
python3 -I - "$PHASE" "$SUDO_ANY" "$HELPER_OK" "$REMOTE" "$FAILED" <<'PY'
import sys
sys.path.insert(0, "scripts/robot")
import result
phase, sudo_any, helper_ok, remote, failed = sys.argv[1:6]
if phase == "final":
    ok = sudo_any == "denied" and helper_ok == "1" and remote == "ok"
    want = ["sudo_any=denied", "helper=ok", "remote_manage=ok"]
else:
    ok = not failed and remote == "ok" and helper_ok == "1"
    want = ["sudo_any=denied-in-run", "helper=ok", "remote_manage=ok"]
measured = [("sudo_any", sudo_any), ("helper", "ok" if helper_ok == "1" else "missing"), ("remote_manage", remote)]
text = result.line("PASS" if ok else "FAIL", "robot-root" + ("-final" if phase == "final" else ""), 6, "none", "robot", measured, want)
result.record(text + ("" if ok else " first_fail=" + (failed or "see_log")), "robot-root")
sys.exit(0 if ok else 1)
PY
