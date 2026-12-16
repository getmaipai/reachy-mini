"""Stamp a clip manifest and write its wav files with commons bot-host's clip_render (hash and duration per clip).

Run it with the host venv: `host/.venv/bin/python -I scripts/robot/render_clips.py MANIFEST SYNTHDIR OUTDIR`.
"""
import sys
from pathlib import Path

from maipai_bot_host.speech.clip_render import render_all, write_manifest
from maipai_bot_host.speech.offline_clips import load_manifest

manifest_path, synth, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
manifest = load_manifest(manifest_path)
by_text = {c.text: (synth / f"{c.id}.wav").read_bytes() for c in manifest.clips}
stamped = render_all(manifest, out, lambda text: by_text[text])
write_manifest(stamped, manifest_path)
for clip in stamped.clips:
    print(clip.id, clip.file, clip.sha256[:12], round(clip.duration_s or 0, 2), "s")
