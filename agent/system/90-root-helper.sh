#!/bin/bash
# Intent: install the one narrow root helper (/usr/local/sbin/maipai-system) and the sudoers file that lets pollen run only that path with no password (slice 6).
# Usage: 90-root-helper.sh apply | undo | finalize | status | pre-deploy | post-deploy   (apply, undo and the others run by agent-deploy.sh; finalize is run once by hand)
# apply runs through the broad grant (/etc/sudoers.d/pollen-nopasswd) that Pollen's image ships; it checks the new sudoers file with visudo -c before it keeps it.
# finalize is the LAST step of slice 6 and is refused until the helper alone has been proven: it needs the proof marker $KIT/.helper-proven (written by
# scripts/verify-robot-root.sh after a deploy, a rollback and every hook ran with the broad grant moved aside). It then moves the broad grant to
# /root/pollen-nopasswd.removed (the helper's restore-grant puts it back, same day only; the next helper version drops that subcommand).
# Placement: Reachy-only body hook. Upstream: none. A new root need is a helper version the owner approves.
KIT="${KIT:-$HOME/maipai-agent}"
HELPER="${MAIPAI_HELPER_PATH:-/usr/local/sbin/maipai-system}"
SUDOERS="${MAIPAI_SUDOERS:-/etc/sudoers.d/maipai}"
GRANT="${MAIPAI_GRANT:-/etc/sudoers.d/pollen-nopasswd}"
SRC="$KIT/system/maipai-system"
USER_NAME="${MAIPAI_HELPER_USER:-pollen}"
case "${1:-}" in
  apply)
    [ -f "$SRC" ] || { echo "root helper: $SRC is missing from the kit. Deploy again with: bash scripts/agent-deploy.sh" >&2; exit 1; }
    bash -n "$SRC" || { echo "root helper: the helper file has a syntax error; nothing was installed." >&2; exit 1; }
    # Already installed and identical: nothing to do, and no root needed. A changed helper is a new version the owner approves; it is
    # installed through the broad grant by hand, never by the helper itself. With no broad grant and an older helper still installed, the hook says it is waiting and exits 0. (a helper that installs files from the kit would be full root).
    if cmp -s "$SRC" "$HELPER" && sudo -n "$HELPER" version >/dev/null 2>&1; then
      echo "root helper: version $(sudo -n "$HELPER" version) already installed"; exit 0
    fi
    if ! sudo -n install -m 0755 -o root -g root "$SRC" "$HELPER"; then
      # An installed helper still answers: keep it, say what waits and exit 0, so a deploy is not rolled back for want of the owner's password.
      if HAVE="$(sudo -n "$HELPER" version 2>/dev/null)" && [ -n "$HAVE" ]; then
        WANT="$(sed -n 's/^VERSION=\([0-9]*\).*/\1/p' "$SRC" | head -1)"
        echo "root helper: waiting for the owner. Version $HAVE stays installed; the kit has version ${WANT:-newer}, which needs the pollen password. Sign in to the robot and run once: sudo install -m 0755 -o root -g root $SRC $HELPER"
        exit 0
      fi
      exit 1
    fi
    TMP="$(mktemp)"; printf '%s ALL=(root) NOPASSWD: %s\n' "$USER_NAME" "$HELPER" > "$TMP"
    sudo -n visudo -cf "$TMP" >/dev/null || { rm -f "$TMP"; echo "root helper: visudo rejected the sudoers file; it was not installed." >&2; exit 1; }
    sudo -n install -m 0440 -o root -g root "$TMP" "$SUDOERS"; rm -f "$TMP"
    sudo -n visudo -c >/dev/null || { sudo -n rm -f "$SUDOERS"; echo "root helper: visudo found a problem with the sudoers set; the new file was removed." >&2; exit 1; }
    echo "root helper: version $(sudo -n "$HELPER" version) installed"
    ;;
  undo)
    if [ ! -e "$HELPER" ] && [ ! -e "$SUDOERS" ]; then
      echo "root helper: not installed, nothing to remove"; exit 0
    fi
    if [ ! -f "$GRANT" ]; then
      echo "root helper: the broad grant is already removed, so undo would lock remote management out. Run: ssh <robot> sudo -n $HELPER restore-grant, then undo again." >&2; exit 1
    fi
    sudo -n rm -f "$SUDOERS" "$HELPER"
    echo "root helper: removed"
    ;;
  finalize)
    [ -f "$KIT/.helper-proven" ] || { echo "root helper: refused. Run bash scripts/verify.sh robot-root first; it writes the proof that the helper alone manages the robot." >&2; exit 1; }
    sudo -n "$HELPER" version >/dev/null || { echo "root helper: the helper does not answer through sudo; keeping the broad grant." >&2; exit 1; }
    sudo -n "$HELPER" detach-grant || exit 1
    echo "root helper: the broad grant is gone; remote management uses the helper only"
    ;;
  status)
    echo "helper=$(sudo -n "$HELPER" version 2>/dev/null || echo none) grant=$([ -f "$GRANT" ] && echo present || echo removed) sudoers=$([ -f "$SUDOERS" ] && echo present || echo none)"
    ;;
  pre-deploy|post-deploy) exit 0 ;;
  *) echo "usage: 90-root-helper.sh apply|undo|finalize|status|pre-deploy|post-deploy" >&2; exit 2 ;;
esac
