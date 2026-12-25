---
title: "Train and ship the Reachy name head"
type: how-to
audience: developer
---
# Train and ship the Reachy name head

The name head hears "Reachy" inside a sentence, so the soft wake word can offer Home the clip and let Home judge addressed or mentioned. It is a small model trained on this Mac, on the embeddings openWakeWord already computes, and it is shipped by `agent/install.sh` from a pinned, hashed source.

## Who owns what

The trainer, the data recipe and the runner are in commons `bot-host` (`maipai_bot_host.tools.train_name_head`, `name_head_data`, `name_head_run`; page `bot-host/docs/name-head.md`), so any bot can train its own name. This repo holds only the Reachy inputs: the name, the pinned feature models, and the model file `reachy_name.onnx` that the listener's `--name-head` flag reads.

## Train

On the Mac Studio, in a scratch folder under `~/scratch/maipai-weights/name-head/` (a hook requires it), with a Python 3.13 venv that has `maipai-bot-host[train]`, `sherpa-onnx<1.12.5` and `ffmpeg` on the path:

```sh
python -m maipai_bot_host.tools.name_head_run --name Reachy \
  --models models --kokoro ../voice-compare/kokoro-int8-en-v0_19 --out out \
  --negatives speech=DIR --license speech=LICENSE
```

`models` holds `melspectrogram.onnx` and `embedding_model.onnx` (the pinned copies from `agent/install.sh`). Only local text to speech makes the synthetic positives; no keyed or outside service is called. The runner prints the held-out numbers and writes `out/reachy_name.onnx` and `out/recipe.json` (every source with license and hash).

## Check before shipping

- False accepts per hour at the low, medium and high thresholds (0.8, 0.65, 0.5), on speech and on household sound, from files the training never saw.
- False reject rate on held-out name clips, asks and mentions separately. Firing on a mention is fine: Home decides.
- Listener CPU on the robot with the model installed and `AGENT_LISTENER_STATS=1`, against `AGENT_SOFT_WORD_HEAD=0` (the steps are in `design-lessons.md`).

## Ship

1. Publish `reachy_name.onnx` and `recipe.json` as assets of a GitHub release of this repo.
2. Put the asset URL in `NAME_MODEL_URL` and its sha256 in `NAME_MODEL_SUM` in `agent/install.sh`. While they are empty the install skips the model and the soft word stays inert.
3. Deploy. With `AGENT_SOFT_WORD_HEAD` unset the head runs exactly when `models/reachy_name.onnx` is installed (`home_report.name_head_on`), and the robot declares `wake_soft_word` to Home only then. `AGENT_SOFT_WORD_HEAD=0` turns it off.

Never commit the model file: the repo rule is download, do not vendor (`RELEASES-AND-DEPENDENCIES.md` in the org docs).
