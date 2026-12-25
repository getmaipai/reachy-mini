#!/usr/bin/env bash
# Intent: prove the illusion checker itself (unit tests with recorded log excerpts); `scripts/robot/illusion_check.py` is the watched proof.
# Usage: bash scripts/verify.sh robot-illusion   (never touches the robot)
# Placement: bot verify mode. Upstream: none.
set -eu
cd "$(dirname "$0")/.."
PY=python3; [ -x host/.venv/bin/python ] && PY=host/.venv/bin/python
"$PY" scripts/robot/illusion_check.py --lint-scenes
exec "$PY" -m unittest discover -s scripts/robot/tests -p "test_illusion*.py"
