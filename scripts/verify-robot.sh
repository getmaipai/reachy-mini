#!/usr/bin/env bash
# Intent: print the robot's health in one line (daemon version, control loop rate, volume). One SSH session.
# Usage: bash scripts/verify.sh robot   (or run this directly)
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
exec python3 -I scripts/robot/probe.py "$@"
