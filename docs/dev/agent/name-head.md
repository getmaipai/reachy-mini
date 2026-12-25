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

## Score a head before it ships

`scripts/score-name-head.py` judges any `reachy_name.onnx` against the switch-on bar. Run it niced with the python of the training venv (it needs `maipai-bot-host`, `onnx`, `sherpa-onnx` and `ffmpeg`):

```sh
nice -n 10 ~/scratch/maipai-weights/name-head/venv/bin/python -I scripts/score-name-head.py \
  --head out/reachy_name.onnx --label final --max-real 700 --max-noise 400 --out final.json
```

It scores only audio the run did not train on: LibriSpeech files past the run's first `--max-real` training files plus every held-out file, and MUSAN noise past the first `--max-noise` training files plus held-out. It reports false accepts per hour at 0.65 and 0.8, and false rejects on held-out name clips (held-out voices and sentences, local Kokoro). Embeddings are cached, so a second head is scored in seconds. Pass the same `--max-real` and `--max-noise` the run used, or the scorer may count training files as unseen.

Bar for a switch-on at 0.8: at least 10 hours of unseen audio, at most 0.5 false accepts per hour, false reject under 10 percent. The bar is necessary, not sufficient: read speech and noise stand in for a family room (no TV, music or children's speech is on disk), and the name clips are synthetic voices. After the bar, a log-only shadow mode on the robot (scores logged, nobody woken; not built yet) for a day would close the gap before the head wakes anyone.

## Shadow mode

`AGENT_SOFT_WORD_MODE` in `agent.env` takes `off`, `shadow` or `on`. With no model installed the head never runs, whatever is set. With the model installed and the setting unset, the mode is `shadow`: the listener scores the name and the service writes one line to `agent.log` for each name it would have woken on, for example `soft word shadow: heard its name (0.83) and would have woken; the wake word followed within 5 s: no`. The robot stays asleep, Home is not told the robot hears its name, and no audio is kept. A name said in a conversation, or inside the 15 second cooldown, is not a would-be wake. Count the lines per hour of a normal day: the lines with `no` are the false wakes the head would have caused. Only `AGENT_SOFT_WORD_MODE=on` wakes the robot and declares `wake_soft_word` to Home.

## Ship

1. Publish `reachy_name.onnx` and `recipe.json` as assets of a GitHub release of this repo.
2. Put the asset URL in `NAME_MODEL_URL` and its sha256 in `NAME_MODEL_SUM` in `agent/install.sh`. While they are empty the install skips the model and the soft word stays inert.
3. Deploy. The head runs in shadow mode when `models/reachy_name.onnx` is installed (see above); set `AGENT_SOFT_WORD_MODE=on` only after the shadow lines look right. `AGENT_SOFT_WORD_HEAD=0` still turns it off.

Never commit the model file: the repo rule is download, do not vendor (`RELEASES-AND-DEPENDENCIES.md` in the org docs).

The soft word also runs with no model, by the words route: [soft-word-words-route.md](soft-word-words-route.md).
