# Duplex overlap bench on the robot

Three policies for one long spoken reply: stop dead, duck to 25 percent, and graded (wait and see, slow when a voice persists, cut at a word boundary with a rendered tail). The policy is pure Python; capture and playback go through ALSA.

## Downloads

`setup-robot.sh` fetches both into `~/maipai-duplex/models`.

| Name | Source | Size | License |
|---|---|---|---|
| sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01.tar.bz2 | https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01.tar.bz2 | 17626723 bytes | Apache-2.0 |
| silero_vad.onnx | https://github.com/snakers4/silero-vad/raw/57053ec6ef95ab4704d380e3ff5b98c2f093586c/src/silero_vad/data/silero_vad.onnx | 2204103 bytes | MIT |

The keyword model gives the stop-word spotter (`tokens.txt` plus the encoder, decoder and joiner int8 files). Silero gives the per-frame voice probability.

## Copy the two folders to the robot

```
ssh <robot> mkdir -p maipai-duplex/scripts maipai-duplex/pack
rsync -a scripts/duplex/ <robot>:maipai-duplex/scripts/
rsync -a .runs/duplex-pack/ <robot>:maipai-duplex/pack/
```

Run `prepare` on a Mac first if the pack has no pace variants:

```
host/.venv/bin/python scripts/duplex/demo.py prepare --pack .runs/duplex-pack
```

## Set up once

```
bash ~/maipai-duplex/scripts/setup-robot.sh
```

It makes the venv at `~/maipai-duplex/venv`, installs numpy, onnxruntime and sherpa-onnx, downloads both models and checks each sha256. Running it again is safe.

## The three live commands

```
~/maipai-duplex/venv/bin/python ~/maipai-duplex/scripts/demo.py live \
  --pack ~/maipai-duplex/pack --vad ~/maipai-duplex/models/silero_vad.onnx \
  --kws ~/maipai-duplex/models --policy stop

~/maipai-duplex/venv/bin/python ~/maipai-duplex/scripts/demo.py live \
  --pack ~/maipai-duplex/pack --vad ~/maipai-duplex/models/silero_vad.onnx \
  --kws ~/maipai-duplex/models --policy duck

~/maipai-duplex/venv/bin/python ~/maipai-duplex/scripts/demo.py live \
  --pack ~/maipai-duplex/pack --vad ~/maipai-duplex/models/silero_vad.onnx \
  --kws ~/maipai-duplex/models --policy graded
```

Each run reads `reachymini_audio_src` and plays to `reachymini_audio_sink` by default. Override with `--input`, `--output`, `--channels`, `--channel`, `--out-channels`, `--period-time` and `--buffer-time`. One JSON line prints per 32 ms block until the reply finishes or a stop word ends it.

Nothing is recorded. The stop words are in `stop-keywords.txt`; edit that file to change them.
