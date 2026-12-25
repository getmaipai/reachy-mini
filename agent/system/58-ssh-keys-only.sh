#!/bin/bash
# Intent: turn SSH password login off on the robot, so only a key gets in. Off until agent.env sets AGENT_SSH_KEYS_ONLY=1.
# Usage: 58-ssh-keys-only.sh apply | undo | status | pre-deploy | post-deploy   (run by agent-deploy.sh)
# apply: refuses when pollen has no authorized key; asks the root helper for the drop-in (it runs sshd -t and reloads, which keeps open sessions);
# then logs in a SECOND time over loopback with a throwaway key (added to authorized_keys for the check, always removed) and checks that a
# password is refused. If either check fails the drop-in is removed and ssh reloaded again. The session that ran the deploy is never closed.
# With the flag unset the hook changes nothing, except that a drop-in left from an earlier run is removed (unset the flag and deploy = undo).
# undo removes the drop-in. Placement: Reachy-only body hook. Upstream: none.
KIT="${KIT:-$HOME/maipai-agent}"
. "$(dirname "${BASH_SOURCE[0]}")/lib-root.sh"
[ -f "$KIT/agent.env" ] && . "$KIT/agent.env"
AUTH="${AGENT_AUTHORIZED_KEYS:-$HOME/.ssh/authorized_keys}"
CONF="${AGENT_SSHD_DROPIN:-/etc/ssh/sshd_config.d/00-maipai-keys-only.conf}"
TARGET="${AGENT_SSH_CHECK_TARGET:-pollen@127.0.0.1}"
SSHOPT=(-o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=8 -o LogLevel=ERROR)
TMP=""; MARK="maipai-keycheck-$$"
cleanup() {  # the throwaway key never stays behind
  if [ -n "$TMP" ]; then
    [ -f "$AUTH" ] && { grep -v "$MARK" "$AUTH" > "$TMP/auth.keep"; cat "$TMP/auth.keep" > "$AUTH"; }
    rm -rf "${TMP:?}"
  fi
}
revert() { sys ssh-keys-only undo >/dev/null 2>&1; }
case "${1:-}" in
  pre-deploy|post-deploy) exit 0 ;;
  status) [ -f "$CONF" ] && echo "ssh: keys only (drop-in present)" || echo "ssh: password login not turned off by the kit" ;;
  undo)
    # No drop-in: nothing to undo, and an older helper would answer a usage error for the subcommand.
    [ -f "$CONF" ] || { echo "ssh: nothing to undo (no drop-in); password login is as the image ships it"; exit 0; }
    sys ssh-keys-only undo || exit 1; echo "ssh: drop-in removed; password login is back to the image default" ;;
  apply)
    if [ "${AGENT_SSH_KEYS_ONLY:-0}" != 1 ]; then
      # never set: sshd is left alone. Set once and then removed: put password login back.
      if [ -f "$CONF" ]; then
        sys ssh-keys-only undo || exit 1
        echo "ssh: AGENT_SSH_KEYS_ONLY is no longer 1, so the drop-in was removed and password login is back"
      else
        echo "ssh: password login left as is (set AGENT_SSH_KEYS_ONLY=1 in agent.env to turn it off)"
      fi
      exit 0
    fi
    grep -Eq '^(ssh-|ecdsa-|sk-)' "$AUTH" 2>/dev/null || { echo "ssh: $AUTH has no key, so turning passwords off would lock everyone out. Add your public key (ssh-copy-id), then deploy again." >&2; exit 1; }
    HAVE="$(sys version 2>/dev/null)"
    case "$HAVE" in ""|*[!0-9]*) HAVE=0 ;; esac
    [ "$HAVE" -ge 4 ] || { echo "ssh: waiting for the owner. Password login stays on until the root helper is version 4 (the robot has version $HAVE); see the root helper line above for the one step the owner takes."; exit 0; }
    TMP="$(mktemp -d)"; trap cleanup EXIT
    ssh-keygen -q -t ed25519 -N "" -C "$MARK" -f "$TMP/k" || { echo "ssh: could not make the check key. Nothing was changed." >&2; exit 1; }
    cat "$TMP/k.pub" >> "$AUTH"
    sys ssh-keys-only apply || { revert; echo "ssh: the root helper could not apply the drop-in (it needs helper version 4); nothing is left changed." >&2; exit 1; }
    if ! ssh "${SSHOPT[@]}" -i "$TMP/k" -o IdentitiesOnly=yes -o PreferredAuthentications=publickey -o PasswordAuthentication=no "$TARGET" true >/dev/null 2>&1; then
      revert; echo "ssh: a key login failed after the change, so the drop-in was removed and ssh reloaded. Password login is back. Check ~/.ssh permissions and run: journalctl -u ssh -n 30" >&2; exit 1
    fi
    out="$(ssh "${SSHOPT[@]}" -o PubkeyAuthentication=no -o PreferredAuthentications=password,keyboard-interactive "$TARGET" true 2>&1)"
    case "$out" in
      *"Permission denied (publickey)"*) ;;
      *) revert; echo "ssh: password login is still offered ($out), so the drop-in was removed. Check that /etc/ssh/sshd_config has an Include for sshd_config.d." >&2; exit 1 ;;
    esac
    echo "ssh: password login is off; a key login was proved over a second connection" ;;
  *) echo "usage: 58-ssh-keys-only.sh apply|undo|status|pre-deploy|post-deploy" >&2; exit 2 ;;
esac
