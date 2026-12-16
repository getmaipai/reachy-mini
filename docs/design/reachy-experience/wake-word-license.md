---
title: "Wake word license check (Slice 24 prep)"
type: reference
audience: developer
---
# Wake word license check (Slice 24 prep)

Summary: we may ship the openWakeWord code (Apache 2.0) and a head we train ourselves. We may not ship Pollen's "Hey Reachy" head or any openWakeWord pretrained head. The two shared feature files have no stated license, so we ask for written confirmation first. Checked 2026-12-11; this is not legal advice.

## Findings

| Part | License | Ship it? |
|---|---|---|
| openWakeWord code | Apache 2.0 | Yes |
| `melspectrogram.onnx`, `embedding_model.onnx` | None stated (embedding derives from Google speech_embedding, Apache 2.0; [issue 348](https://github.com/dscripka/openWakeWord/issues/348) is open) | Low risk, unconfirmed: ask dscripka in writing, or convert the embedding from Google's module ourselves |
| Pretrained heads | CC BY-NC-SA 4.0 (training data) | No |
| Pollen's `hey_reachy` head | No license shown on [the model card](https://huggingface.co/pollen-robotics/wake-word-detector) | No |
| A head we train on our own synthetic clips | Ours | Yes, if the training inputs are clean |

## Training inputs to avoid or replace

The official notebook pulls in the LibriTTS-R Piper voice (believed CC BY 4.0, unverified), MIT room impulse responses, AudioSet (mixed YouTube licenses), FMA small (some tracks NC) and ACAV100M negatives (YouTube-derived). Use a commercially clean voice and negatives, and record each source and license beside the model.

## Next steps

1. Ask dscripka for written license confirmation of the two feature files.
2. Pick a single-word-friendly name the recognizer spells well, train with clean data, log provenance.
3. Keep the current "Hey Reachy" head only in the interim kit, never in a release.
