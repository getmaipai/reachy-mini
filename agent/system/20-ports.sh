#!/bin/bash
# Intent: let only the hub and the owner's computers reach the robot's SSH (22), daemon API (8000) and app page (7860).
# Usage: 20-ports.sh apply | undo | render | pre-deploy | post-deploy   (run by agent-deploy.sh)
# Reads MAIPAI_REACHY_HUB_ADDRESS and MAIPAI_REACHY_ADMIN_ADDRESSES (space separated IPs) from agent.env; agent-deploy.sh writes them there
# from the computer's environment. pre-deploy refuses to run without an admin address, so a deploy cannot lock everyone out.
# Safety: until ~/maipai-agent/.ports-confirmed exists, apply arms a timer that removes the rules after 180 s.
# scripts/verify-robot-ports.sh creates that file after proving SSH still works from the computer. Rules reload at boot from cron.
# undo removes the rules, the cron line and the confirmation. Placement: Reachy-only body hook. Upstream: none.
KIT="${KIT:-$HOME/maipai-agent}"
# The root helper only reads rule files named in ~/maipai-kit; after the folder move that is a link to this folder.
HKIT="$KIT"
[ -L "$HOME/maipai-kit" ] && [ "$HOME/maipai-kit" -ef "$KIT" ] && HKIT="$HOME/maipai-kit"
. "$(dirname "${BASH_SOURCE[0]}")/lib-root.sh"
TEMPLATE="$KIT/system/maipai-input.nft"
RULES="$HKIT/maipai-input.rules"
[ -f "$KIT/agent.env" ] && . "$KIT/agent.env"
HUB="${MAIPAI_REACHY_HUB_ADDRESS:-}"
ADMIN="${MAIPAI_REACHY_ADMIN_ADDRESSES:-}"

elements() {  # elements FAMILY ADDRESSES... : the nft elements text for the addresses of that family, or nothing
  local fam="$1"; shift
  local a out=""
  for a in "$@"; do
    case "$a" in
      "") continue ;;
      *:*) [ "$fam" = 6 ] || continue; case "$a" in *[!0-9a-fA-F:/]*) continue ;; esac ;;
      *) [ "$fam" = 4 ] || continue; case "$a" in *[!0-9./]*) continue ;; esac ;;
    esac
    out="${out:+$out, }$a"
  done
  [ -n "$out" ] && echo "    elements = { $out }"
}

render() {  # print the full rules text
  local fam set sets=""
  for fam in 4 6; do
    local type="ipv${fam}_addr"
    sets="$sets  set admin$fam { type $type; flags interval; $(elements $fam $ADMIN | tr -d '\n') }
  set api$fam { type $type; flags interval; $(elements $fam $ADMIN $HUB | tr -d '\n') }
"
  done
  local tmp; tmp="$(mktemp)"; printf '%s' "$sets" > "$tmp"
  sed -e "/^@SETS@$/{r $tmp" -e 'd;}' "$TEMPLATE"
  rm -f "${tmp:?}"
}

boot_rules() { sys boot-rules sync >/dev/null 2>&1 || echo "ports: the root helper cannot load the rules early in boot (it needs version 6); they load from the boot job as before"; }
admin_ok() { [ -n "$(elements 4 $ADMIN)$(elements 6 $ADMIN)" ]; }

case "${1:-}" in
  render) render ;;
  pre-deploy)
    admin_ok || { echo "ports: no admin address is set, so the port rules would lock you out. Set MAIPAI_REACHY_ADMIN_ADDRESSES (the IP addresses of the computers that manage the robot) on the computer and deploy again." >&2; exit 1; }
    ;;
  apply)
    admin_ok || { echo "ports: no admin address in agent.env (MAIPAI_REACHY_ADMIN_ADDRESSES); refusing to close the ports." >&2; exit 1; }
    render > "$RULES" || exit 1
    sys nft-load "$RULES" || { echo "ports: nft rejected the rules (see above); nothing was changed." >&2; exit 1; }
    ( crontab -l 2>/dev/null | grep -v 'maipai-input.rules'; echo "@reboot [ -f $KIT/.ports-confirmed ] && $(helper_cmd) nft-load $RULES" ) | crontab -
    # Confirmed rules also load before the network is up. An older helper cannot do that, and the boot job above still loads them.
    boot_rules
    if [ ! -f "$KIT/.ports-confirmed" ]; then
      setsid nohup bash -c "sleep 180; [ -f '$KIT/.ports-confirmed' ] || $(helper_cmd) nft-drop" >/dev/null 2>&1 < /dev/null &
      echo "ports: rules loaded; they lift themselves in 180 s unless scripts/verify-robot-ports.sh confirms them"
    else
      echo "ports: rules loaded"
    fi
    ;;
  undo)
    sys nft-drop 2>/dev/null
    ( crontab -l 2>/dev/null | grep -v 'maipai-input.rules' ) | crontab -
    rm -f "${KIT:?}/.ports-confirmed" "${RULES:?}"
    boot_rules
    echo "ports: rules removed"
    ;;
  post-deploy) exit 0 ;;
  *) echo "usage: 20-ports.sh apply|undo|render|pre-deploy|post-deploy" >&2; exit 2 ;;
esac
