#!/bin/bash
# Intent: what offline commands (time, timer, volume, stop) need on the robot: packages and the keyword model.
# Usage: bash local-commands-setup.sh   (run by install.sh and after a deploy; does nothing unless agent.env has AGENT_LOCAL_COMMANDS=1)
# Placement: Reachy-only body tooling. Upstream: none.
set -euo pipefail
cd "$(dirname "$0")"
grep -Eq '^AGENT_LOCAL_COMMANDS="?1' agent.env 2>/dev/null || exit 0
.venv/bin/pip install -q -r local-commands.lock
kws="sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01"
[ -f models/kws/tokens.txt ] && exit 0
mkdir -p models
curl -sfL --connect-timeout 10 --max-time 300 -o models/kws.tar.bz2 "https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/$kws.tar.bz2" || { echo "Could not download the keyword model. Check the robot's internet connection, then run the deploy again."; exit 1; }
echo "f170013b4716e41b62b9bfd809687c207cef798ef9bc6534d524e17af9b6561a  models/kws.tar.bz2" | sha256sum -c --quiet || { rm -f models/kws.tar.bz2; echo "The keyword model did not match its pinned checksum, so it was not installed. Report this as a kit bug."; exit 1; }
mkdir -p models/kws && tar -xjf models/kws.tar.bz2 -C models/kws --strip-components=1 && rm -f models/kws.tar.bz2
