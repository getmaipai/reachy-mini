#!/bin/bash
# One-time removal of the old example's disabled search setting.
set -euo pipefail
KIT="${KIT:-$HOME/maipai-agent}"
cd "$KIT"
if [ ! -e .scan-default-migrated ]; then
  sed '/^AGENT_SCAN=0$/d' agent.env > agent.env.new
  mv agent.env.new agent.env
  touch .scan-default-migrated
fi
