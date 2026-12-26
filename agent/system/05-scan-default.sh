#!/bin/bash
# Usage: 05-scan-default.sh apply | undo | pre-deploy | post-deploy (run by agent-deploy.sh)
# Migrates the old disabled search default before the kit restarts. Marker is intentionally retained on undo.
set -euo pipefail
KIT="${KIT:-$HOME/maipai-agent}"
case "${1:-}" in
  apply) bash "$KIT/scan-default-migrate.sh" ;;
  undo|pre-deploy|post-deploy) exit 0 ;;
  *) echo "usage: 05-scan-default.sh apply|undo|pre-deploy|post-deploy" >&2; exit 2 ;;
esac
