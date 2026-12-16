#!/usr/bin/env bash
# Intent: put the duplex demo's Python packages and both speech models on the robot, checksummed and idempotent.
# Usage: bash setup-robot.sh   (run it on the robot; it needs python3, curl, tar and bzip2)
set -euo pipefail

ROOT="$HOME/maipai-duplex"
MODELS="$ROOT/models"
VENV="$ROOT/venv"

KWS_URL="https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01.tar.bz2"
KWS_SHA="f170013b4716e41b62b9bfd809687c207cef798ef9bc6534d524e17af9b6561a"
KWS_BYTES=17626723
KWS_FILE="$MODELS/sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01.tar.bz2"

VAD_URL="https://github.com/snakers4/silero-vad/raw/57053ec6ef95ab4704d380e3ff5b98c2f093586c/src/silero_vad/data/silero_vad.onnx"
VAD_SHA="f6f4407b41e05e277e7f5cfd9b9ae957b1dfe763c6076a934734c0b448e09b31"
VAD_BYTES=2204103
VAD_FILE="$MODELS/silero_vad.onnx"

mkdir -p "$MODELS"

if [ ! -x "$VENV/bin/python" ]; then
  echo "setup-robot: creating the venv at $VENV"
  python3 -m venv "$VENV"
fi
"$VENV/bin/python" -m pip install --quiet --upgrade numpy onnxruntime sherpa-onnx

fetch() { # $1 url, $2 destination, $3 sha256, $4 expected bytes
  local url="$1" dest="$2" want="$3" size="$4" got actual
  # The robot is Linux, so prefer sha256sum and fall back to the macOS shasum.
  if command -v sha256sum >/dev/null 2>&1; then
    digest() { sha256sum "$1" | cut -d' ' -f1; }
  else
    digest() { shasum -a 256 "$1" | cut -d' ' -f1; }
  fi
  if [ -f "$dest" ]; then
    got="$(wc -c < "$dest" | tr -d ' ')"
    actual="$(digest "$dest")"
    if [ "$got" = "$size" ] && [ "$actual" = "$want" ]; then
      echo "setup-robot: $(basename "$dest") already in place"
      return 0
    fi
    rm -f "$dest"
  fi
  echo "setup-robot: downloading $(basename "$dest")"
  curl -L --fail --retry 3 -o "$dest.part" "$url"
  mv "$dest.part" "$dest"
  got="$(wc -c < "$dest" | tr -d ' ')"
  actual="$(digest "$dest")"
  if [ "$got" != "$size" ]; then
    echo "setup-robot: FAIL $(basename "$dest") is $got bytes, expected $size. Delete it and run this again." >&2
    exit 1
  fi
  if [ "$actual" != "$want" ]; then
    echo "setup-robot: FAIL $(basename "$dest") sha256 is $actual, expected $want. Delete it and run this again." >&2
    exit 1
  fi
}

fetch "$KWS_URL" "$KWS_FILE" "$KWS_SHA" "$KWS_BYTES"
fetch "$VAD_URL" "$VAD_FILE" "$VAD_SHA" "$VAD_BYTES"

if [ ! -f "$MODELS/tokens.txt" ]; then
  echo "setup-robot: unpacking the keyword model"
  tar -xjf "$KWS_FILE" -C "$MODELS" --strip-components=1 \
    sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01/tokens.txt \
    sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01/bpe.model \
    sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01/encoder-epoch-12-avg-2-chunk-16-left-64.int8.onnx \
    sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01/decoder-epoch-12-avg-2-chunk-16-left-64.int8.onnx \
    sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01/joiner-epoch-12-avg-2-chunk-16-left-64.int8.onnx
fi

for name in tokens.txt encoder-epoch-12-avg-2-chunk-16-left-64.int8.onnx \
            decoder-epoch-12-avg-2-chunk-16-left-64.int8.onnx \
            joiner-epoch-12-avg-2-chunk-16-left-64.int8.onnx silero_vad.onnx; do
  [ -f "$MODELS/$name" ] || { echo "setup-robot: FAIL $MODELS/$name is missing. Run this again." >&2; exit 1; }
done

echo "setup-robot: done. Models are in $MODELS, the venv is $VENV."