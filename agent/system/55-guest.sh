#!/bin/bash
# Intent: lock the robot down on any Wi-Fi that is not trusted: default-drop firewall, reachable only through the tailnet.
# Usage: 55-guest.sh apply | undo | try [SECS] | confirm | status | pre-deploy | post-deploy   (run by agent-deploy.sh)
# Off until agent.env sets AGENT_TRUSTED_NETWORKS="name1 name2" (saved Wi-Fi connection names, no spaces; e.g. the home Wi-Fi and the phone hotspot).
# apply copies the rules, the dispatcher and the trusted list into the kit, then `maipai-system guest-install` puts them where root owns them.
# try loads the guest rules NOW for testing and lifts them after SECS (default 300) unless `confirm` ran: the self-revert that keeps a bad rule from locking the robot out.
# Placement: Reachy-only body hook. Upstream: none.
KIT="${KIT:-$HOME/maipai-agent}"
HKIT="$KIT"
[ -L "$HOME/maipai-kit" ] && [ "$HOME/maipai-kit" -ef "$KIT" ] && HKIT="$HOME/maipai-kit"
. "$(dirname "${BASH_SOURCE[0]}")/lib-root.sh"
[ -f "$KIT/agent.env" ] && . "$KIT/agent.env"
TRUSTED="${AGENT_TRUSTED_NETWORKS:-}"
OFF="$HKIT/maipai-guest-off.rules"
SECS="${2:-300}"; case "$SECS" in ""|*[!0-9]*) SECS=300 ;; esac
case "${1:-}" in
  pre-deploy|post-deploy) exit 0 ;;
  apply)
    [ -n "$TRUSTED" ] || { echo "guest: off (set AGENT_TRUSTED_NETWORKS in agent.env to the saved Wi-Fi names you trust, for example \"HomeWifi MyPhone\")"; exit 0; }
    case "$TRUSTED" in *[!A-Za-z0-9_.\ -]*) echo "guest: AGENT_TRUSTED_NETWORKS may hold only letters, digits, space, dot, dash and underscore. Rename the saved Wi-Fi connection or fix the list." >&2; exit 1 ;; esac
    for n in $TRUSTED; do echo "$n"; done > "$HKIT/maipai-guest-trusted" || exit 1
    cp "$KIT/system/maipai-guest.nft" "$HKIT/maipai-guest.nft" && cp "$KIT/system/maipai-guest-dispatch" "$HKIT/maipai-guest-dispatch" || exit 1
    sys guest-install || { echo "guest: the root helper could not install the guest rules. It needs helper version 3 (guest-install); ask the owner to approve it, then deploy again." >&2; exit 1; }
    echo "guest: installed; trusted networks: $TRUSTED" ;;
  undo)
    # Never installed (stock mode runs every undo): nothing to remove, and no root needed.
    if [ ! -e "$HKIT/maipai-guest.nft" ] && [ ! -e "$HKIT/maipai-guest-trusted" ] && [ ! -e "$HKIT/maipai-guest-dispatch" ]; then
      echo "guest: nothing installed, nothing to remove"; exit 0
    fi
    sys guest-remove || exit 1
    rm -f "${HKIT:?}/maipai-guest-trusted" "${HKIT:?}/maipai-guest.nft" "${HKIT:?}/maipai-guest-dispatch" "${KIT:?}/.guest-confirmed"
    echo "guest: removed" ;;
  try)
    rm -f "$KIT/.guest-confirmed"
    printf 'table inet maipai_guest\ndelete table inet maipai_guest\n' > "$OFF" || exit 1
    cp "$KIT/system/maipai-guest.nft" "$HKIT/maipai-guest.nft" || exit 1
    # the revert is armed first, so a failure after the load still lifts
    setsid nohup bash -c "sleep $SECS; [ -f '$KIT/.guest-confirmed' ] || $(helper_cmd) nft-load $OFF" >/dev/null 2>&1 < /dev/null &
    sys nft-load "$HKIT/maipai-guest.nft" || { echo "guest: nft rejected the rules; nothing was changed." >&2; exit 1; }
    echo "guest: rules loaded; they lift themselves in $SECS s unless you run: 55-guest.sh confirm" ;;
  confirm) touch "$KIT/.guest-confirmed"; echo "guest: confirmed, the timed revert is canceled (remove with undo or by connecting a trusted network)" ;;
  status)
    tables="$(sys nft-list 2>&1)" || { echo "guest: could not read the firewall rules; run agent/deploy.sh again. $tables" >&2; exit 1; }
    grep -A40 'table inet maipai_guest' <<<"$tables" | head -45 | grep . || echo "guest: no guest table loaded" ;;
  *) echo "usage: 55-guest.sh apply|undo|try [SECS]|confirm|status|pre-deploy|post-deploy" >&2; exit 2 ;;
esac
