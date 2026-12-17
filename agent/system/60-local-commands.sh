#!/bin/bash
# Intent: a deploy installs what offline commands need before the kit restarts, when they are switched on.
# Usage: 60-local-commands.sh apply | undo | pre-deploy | post-deploy   (run by agent-deploy.sh)
# Placement: Reachy-only body hook. Upstream: none.
KIT="${KIT:-$HOME/maipai-agent}"
[ "${1:-}" = apply ] || exit 0
[ -n "${AGENT_LOCAL:-}" ] && exit 0      # offline deploy tests: no packages, no download
bash "$KIT/local-commands-setup.sh"
