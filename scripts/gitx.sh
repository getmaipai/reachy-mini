#!/usr/bin/env bash
# Intent: git with the https environment already applied, so a session never sources the env file by hand. Usage: bash scripts/gitx.sh <git args>
# Sources the file named by MAIPAI_GIT_ENV when it exists; a machine without it just runs plain git. Placement: repo helper. Upstream: none.
ENVF="${MAIPAI_GIT_ENV:-}"
[ -n "$ENVF" ] && [ -f "$ENVF" ] && . "$ENVF" 2>/dev/null
exec git "$@"
