#!/usr/bin/env bash
# Intent: the MaiPai Agent's offline tests (journal patterns, deploy and rollback against a scratch home). No robot needed.
# Usage: bash scripts/verify.sh agent
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
PY=python3; [ -x host/.venv/bin/python ] && PY=host/.venv/bin/python
exec "$PY" -m pytest -q agent/tests
