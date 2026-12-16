"""Synthesize each clip text of a manifest with KittenTTS (the Local Mini voice) into <out>/<clip id>.wav at 24 kHz, 16-bit mono.

Run it with the front's own venv: `<route-a venv>/bin/python -I scripts/robot/kitten_synth.py MANIFEST OUTDIR`.
"""
import json
import sys
import wave

import numpy as np

from kittenml.kittentts_legacy import download_from_huggingface

manifest, out = sys.argv[1], sys.argv[2]
voice = json.load(open(manifest))["voice"]["name"] or "Bruno"
model = download_from_huggingface("KittenML/kitten-tts-mini-0.8", backend="cpu")
for clip in json.load(open(manifest))["clips"]:
    audio = np.asarray(model.generate_single_chunk(text=model.preprocessor(clip["text"]), voice=voice), dtype=np.float32).reshape(-1)
    pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype(np.int16)
    with wave.open(f"{out}/{clip['id']}.wav", "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(pcm.tobytes())
    print("synthesized", clip["id"], round(len(pcm) / 24000, 2), "s")
