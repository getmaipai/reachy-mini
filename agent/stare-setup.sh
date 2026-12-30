#!/bin/bash
# Set up look to wake on the robot: a small Python venv with mediapipe and the face landmarker model.
# Safe to run again: it keeps what is already there. Run from ~/maipai-agent, or anywhere: paths are absolute.
set -euo pipefail

STARE="$HOME/maipai-agent/stare"
MODEL_URL="https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"
# The checksum of the model this was built and measured with (2026-12-21).
MODEL_SHA256="64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"

mkdir -p "$STARE" || { echo "Could not create $STARE. Check that ~/maipai-agent exists and is writable, then run this again."; exit 1; }

if [ ! -x "$STARE/.venv/bin/python" ]; then
  /venvs/apps_venv/bin/python -m venv "$STARE/.venv" \
    || { echo "Could not create the venv at $STARE/.venv with /venvs/apps_venv/bin/python. Check that file exists, then run bash stare-setup.sh again."; exit 1; }
fi

"$STARE/.venv/bin/pip" install --timeout 120 --retries 10 mediapipe==0.10.18 \
  || { echo "Installing mediapipe 0.10.18 failed. Check the robot's internet connection, then run bash stare-setup.sh again. Do not use 1.5.0: it needs AES and crashes on this processor."; exit 1; }

if [ ! -f "$STARE/face_landmarker.task" ]; then
  curl -sfL --connect-timeout 10 --max-time 300 -o "$STARE/face_landmarker.task.part" "$MODEL_URL" \
    || { rm -f "$STARE/face_landmarker.task.part"; echo "Could not download the face landmarker model. Check the robot's internet connection, then run bash stare-setup.sh again."; exit 1; }
  mv "$STARE/face_landmarker.task.part" "$STARE/face_landmarker.task"
fi

if [ -n "$MODEL_SHA256" ]; then
  if ! echo "$MODEL_SHA256  $STARE/face_landmarker.task" | sha256sum -c --quiet; then
    echo "$STARE/face_landmarker.task did not match its pinned checksum. Delete that file and run bash stare-setup.sh again."
    exit 1
  fi
fi

echo "Look to wake is ready: $STARE/.venv/bin/python and $STARE/face_landmarker.task"
