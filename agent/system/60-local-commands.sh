#!/bin/bash
# Intent: after a deploy, install what offline commands need when they are switched on.
# Usage: 60-local-commands.sh apply | undo | pre-deploy | post-deploy   (run by agent-deploy.sh)
# Placement: Reachy-only body hook. Upstream: none.
KIT="${KIT:-$HOME/maipai-agent}"
[ "${1:-}" = post-deploy ] || exit 0
[ -n "${AGENT_LOCAL:-}" ] && exit 0      # offline deploy tests: no packages, no download
bash "$KIT/local-commands-setup.sh"
