#!/bin/bash
# Intent: install the Tailscale client on the robot, capped small, so it can reach Home from any Wi-Fi. Off until agent.env sets AGENT_TAILSCALE=1.
# Usage: 70-tailscale.sh apply | undo | status | pre-deploy | post-deploy   (run by agent-deploy.sh)
# apply installs and caps tailscaled; it does not join. Joining needs an auth key the owner puts in ~/maipai-kit/ts.key (never in the repo): run `sudo -n maipai-system tailscale-up ~/maipai-kit/ts.key`.
# Placement: Reachy-only body hook. Upstream: none.
KIT="${KIT:-$HOME/maipai-agent}"
. "$(dirname "${BASH_SOURCE[0]}")/lib-root.sh"
[ -f "$KIT/agent.env" ] && . "$KIT/agent.env"
case "${1:-}" in
  apply)
    [ "${AGENT_TAILSCALE:-0}" = 1 ] || { echo "tailscale: off (set AGENT_TAILSCALE=1 in agent.env to install it)"; exit 0; }
    command -v tailscaled >/dev/null 2>&1 && { echo "tailscale: already installed"; exit 0; }
    sys tailscale-install ;;
  undo) sys tailscale-down; echo "tailscale: left the tailnet (the package stays installed; remove it with apt by hand if you want it gone)" ;;
  status) tailscale status 2>&1 | head -5 || echo "tailscale: not installed" ;;
  pre-deploy|post-deploy) exit 0 ;;
  *) echo "usage: 70-tailscale.sh apply|undo|status|pre-deploy|post-deploy" >&2; exit 2 ;;
esac
