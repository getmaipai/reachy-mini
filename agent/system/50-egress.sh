#!/bin/bash
# Intent: let the robot's outbound traffic follow the endpoint: the home LAN, the router's DNS and NTP, and the brain computer; nothing else in closed mode.
# Usage: 50-egress.sh apply | undo | render | pre-deploy | post-deploy   (run by agent-deploy.sh)
# Reads MAIPAI_REACHY_HUB_ADDRESS (the brain computer), MAIPAI_REACHY_ROUTER_ADDRESS (DNS and NTP) and AGENT_EGRESS_MODE from agent.env; agent-deploy.sh writes them there
# from the computer's environment. AGENT_EGRESS_MODE is `closed` (everything off the LAN is dropped) or `stock` (the default, so a deploy changes nothing until you set closed: no drop rule: Stock reaches Pollen's hosted service names).
# Safety: until ~/maipai-agent/.egress-confirmed exists, apply arms a timer that removes the rules after 180 s. scripts/verify-robot-egress.sh creates that file. Rules reload at boot from cron.
# The root helper's nft-drop only knows the input table, so undo loads a two-line file that deletes this table. Placement: Reachy-only body hook. Upstream: none.
KIT="${KIT:-$HOME/maipai-agent}"
# The root helper only reads rule files named in ~/maipai-kit; after the folder move that is a link to this folder.
HKIT="$KIT"
[ -L "$HOME/maipai-kit" ] && [ "$HOME/maipai-kit" -ef "$KIT" ] && HKIT="$HOME/maipai-kit"
. "$(dirname "${BASH_SOURCE[0]}")/lib-root.sh"
TEMPLATE="$KIT/system/maipai-egress.nft"
RULES="$HKIT/maipai-egress.rules"
OFF="$HKIT/maipai-egress-off.rules"
[ -f "$KIT/agent.env" ] && . "$KIT/agent.env"
HUB="${MAIPAI_REACHY_HUB_ADDRESS:-}"
ROUTER="${MAIPAI_REACHY_ROUTER_ADDRESS:-}"
LIFT="${AGENT_EGRESS_LIFT_S:-180}"; case "$LIFT" in ""|*[!0-9]*) LIFT=180 ;; esac   # the self-lift delay; only the outbound check lengthens it
MODE="${AGENT_EGRESS_MODE:-stock}"   # stock until the owner opts in to closed: a deploy must not cut Stock off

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
  local fam sets=""
  for fam in 4 6; do
    sets="$sets  set brain$fam { type ipv${fam}_addr; $(elements $fam $HUB | tr -d '\n') }
"
  done
  sets="$sets  set dns4 { type ipv4_addr; $(elements 4 $ROUTER | tr -d '\n') }
  set ntp4 { type ipv4_addr; $(elements 4 $ROUTER | tr -d '\n') }
"
  if [ "$MODE" = stock ]; then
    sets="$sets  set stock4 { type ipv4_addr; flags interval; elements = { 0.0.0.0/0 } }
  set stock6 { type ipv6_addr; flags interval; elements = { ::/0 } }
"
  fi
  local tmp; tmp="$(mktemp)"; printf '%s' "$sets" > "$tmp"
  if [ "$MODE" = stock ]; then
    # Stock keeps every packet, so the closing drop rule goes away with it.
    sed -e "/^@SETS@$/{r $tmp" -e 'd;}' -e '/counter log prefix/d' "$TEMPLATE"
  else
    sed -e "/^@SETS@$/{r $tmp" -e 'd;}' "$TEMPLATE"
  fi
  rm -f "${tmp:?}"
  if [ "$MODE" = stock ]; then
    echo "egress: Stock reaches Pollen's hosted service names through huggingface.co and hf.space" >&2
  fi
}

router_ok() { [ -n "$(elements 4 $ROUTER)" ]; }

case "${1:-}" in
  render) render ;;
  pre-deploy)
    [ "$MODE" = stock ] && exit 0
    router_ok || { echo "egress: no router address is set, so the robot would have no DNS. Set MAIPAI_REACHY_ROUTER_ADDRESS (the IP address of your router) on the computer and deploy again." >&2; exit 1; }
    ;;
  apply)
    [ "$MODE" = stock ] || router_ok || { echo "egress: no router address in agent.env (MAIPAI_REACHY_ROUTER_ADDRESS); refusing to load the egress rules." >&2; exit 1; }
    render > "$RULES" || exit 1
    printf 'table inet maipai_egress\ndelete table inet maipai_egress\n' > "$OFF" || exit 1   # the 180 s timer and undo both load this
    sys nft-load "$RULES" || { echo "egress: nft rejected the rules (see above); nothing was changed." >&2; exit 1; }
    ( crontab -l 2>/dev/null | grep -v 'maipai-egress.rules'; echo "@reboot [ -f $KIT/.egress-confirmed ] && sudo -n $HELPER nft-load $RULES" ) | crontab -
    if [ ! -f "$KIT/.egress-confirmed" ]; then
      setsid nohup bash -c "sleep $LIFT; [ -f '$KIT/.egress-confirmed' ] || sudo -n $HELPER nft-load $OFF" >/dev/null 2>&1 < /dev/null &
      echo "egress: rules loaded ($MODE); they lift themselves in $LIFT s unless scripts/verify-robot-egress.sh confirms them"
    else
      echo "egress: rules loaded ($MODE)"
    fi
    ;;
  undo)
    printf 'table inet maipai_egress\ndelete table inet maipai_egress\n' > "$OFF" || exit 1
    sys nft-load "$OFF" || { echo "egress: nft could not remove the table. Check it with: sudo -n nft list tables" >&2; exit 1; }
    ( crontab -l 2>/dev/null | grep -v 'maipai-egress.rules' ) | crontab -
    rm -f "${KIT:?}/.egress-confirmed" "${RULES:?}"
    echo "egress: rules removed"
    ;;
  post-deploy) exit 0 ;;
  *) echo "usage: 50-egress.sh apply|undo|render|pre-deploy|post-deploy" >&2; exit 2 ;;
esac
