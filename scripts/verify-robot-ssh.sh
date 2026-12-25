#!/usr/bin/env bash
# Intent: prove from this computer that the robot takes your key and refuses a password, in a second connection while the first stays open.
# Usage: AGENT_SSH_KEY=~/.ssh/key bash scripts/verify-robot-ssh.sh [robot-host]   (read only; changes nothing on the robot)
# Placement: bot-owned verify mode. Upstream: none.
set -u
HOST="${1:-reachy-mini.local}"
KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
OPT=(-o ConnectTimeout=8 -o StrictHostKeyChecking=accept-new -o LogLevel=ERROR -o BatchMode=yes)
if ssh "${OPT[@]}" -i "$KEY" -o IdentitiesOnly=yes -o PasswordAuthentication=no "pollen@$HOST" true; then
  echo "key login: works"
else
  echo "key login: FAILED. Do not close your other session. Check AGENT_SSH_KEY and that the robot is on."; exit 1
fi
out="$(ssh "${OPT[@]}" -o PubkeyAuthentication=no -o PreferredAuthentications=password,keyboard-interactive "pollen@$HOST" true 2>&1)"
case "$out" in
  *"Permission denied (publickey)"*) echo "password login: refused (publickey only)" ;;
  *) echo "password login: still offered ($out). Turn it off with AGENT_SSH_KEYS_ONLY=1 and a deploy."; exit 1 ;;
esac
