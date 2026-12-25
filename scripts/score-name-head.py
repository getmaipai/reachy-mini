#!/usr/bin/env python3
"""Score a name head (reachy_name.onnx) for the switch-on decision: false accepts per hour and false rejects.

Run it with the python of the name-head venv (it has maipai-bot-host, onnxruntime, onnx, sherpa-onnx, ffmpeg on PATH):

    nice -n 10 ~/scratch/maipai-weights/name-head/venv/bin/python -I scripts/score-name-head.py \
        --head OUT/reachy_name.onnx --label final --max-real 700 --max-noise 400

Reads only. It writes embeddings to its own cache folder (they do not depend on the head, so a second head is scored in
seconds) and a JSON report. No audio is recorded and nothing is downloaded or sent anywhere.

False accepts: real speech the run did not train on (LibriSpeech files past the first --max-real training files, plus every
held-out file) and noise the run did not train on (MUSAN noise past the first --max-noise training files, plus held-out).
False rejects: held-out name clips (held-out voices and sentences, made with the local Kokoro voice, same recipe as the run).

Pass bar for a switch-on at 0.8 (set by the audit session, 2026-12-25): at most 0.5 false accepts per hour over at least
10 hours of unseen audio, and a false reject rate under 10 percent.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from multiprocessing import get_context
from pathlib import Path

import numpy as np

from maipai_bot_host.tools import name_head_data as data
from maipai_bot_host.tools import name_head_run as run
from maipai_bot_host.tools import train_name_head as t

HOME = Path.home()
DEFAULT_SPEECH = [HOME / "maipai-datasets/librispeech-x"]
DEFAULT_NOISE = HOME / "maipai-datasets/musan-noise/musan/noise"
DEFAULT_MODELS = HOME / "scratch/maipai-weights/name-head/models"
DEFAULT_KOKORO = HOME / "scratch/maipai-weights/voice-compare/kokoro-int8-en-v0_19"
DEFAULT_CACHE = HOME / "scratch/maipai-weights/name-head-score/cache"
BAR_FA_PER_H = 0.5
BAR_FR = 0.10
BAR_HOURS = 10.0
MENTION_STARTS = ("I told you", "did you see", "my kids", "yesterday", "everyone", "we got", "do you know", "I think")

_EMB: t.Embedder | None = None


def _init(models: str) -> None:
    global _EMB
    _EMB = t.Embedder(models)


def _embed_file(args: tuple[str, str]) -> tuple[str, int]:
    """Embed one file into the cache; return (path, blocks). Skips files already cached."""
    path, cache_dir = args
    key = hashlib.sha256(f"{path}|{Path(path).stat().st_mtime_ns}".encode()).hexdigest()[:32]
    out = Path(cache_dir) / f"{key}.npy"
    if out.is_file():
        return path, int(np.load(out, mmap_mode="r").shape[0])
    assert _EMB is not None
    embs = _EMB.embed(run.read_audio(Path(path)))
    tmp = out.with_suffix(".tmp.npy")
    np.save(tmp, embs)
    tmp.replace(out)
    return path, len(embs)


def cache_path(path: str, cache_dir: Path) -> Path:
    key = hashlib.sha256(f"{path}|{Path(path).stat().st_mtime_ns}".encode()).hexdigest()[:32]
    return cache_dir / f"{key}.npy"


class OnnxHead:
    """The exported head (Flatten, Gemm, Relu, Gemm, Sigmoid) computed in numpy for many windows at once."""

    def __init__(self, path: Path) -> None:
        import onnx
        from onnx import numpy_helper

        m = onnx.load(str(path))
        w = {i.name: numpy_helper.to_array(i) for i in m.graph.initializer}
        self.w1, self.b1, self.w2, self.b2 = (w[k].astype(np.float32) for k in ("w1", "b1", "w2", "b2"))
        self.n_emb = int(m.graph.input[0].type.tensor_type.shape.dim[1].dim_value)
        self.path = path

    def score(self, windows: np.ndarray) -> np.ndarray:
        out = np.zeros(len(windows), np.float32)
        for i in range(0, len(windows), 20000):
            x = windows[i : i + 20000].reshape(min(20000, len(windows) - i), -1)
            h = np.maximum(x @ self.w1 + self.b1, 0.0)
            out[i : i + len(x)] = (1.0 / (1.0 + np.exp(-(h @ self.w2 + self.b2)))).reshape(-1)
        return out

    def check_against_onnxruntime(self, windows: np.ndarray) -> float:
        import onnxruntime as ort

        s = ort.InferenceSession(str(self.path), providers=["CPUExecutionProvider"])
        want = np.array([s.run(None, {"x": windows[i : i + 1]})[0][0, 0] for i in range(len(windows))], np.float32)
        return float(np.abs(want - self.score(windows)).max())


def unseen_files(folder: Path, max_train: int) -> list[Path]:
    train, held = run.real_files(folder)
    return train[max_train:] + held


def false_accepts(files: list[str], cache_dir: Path, head: OnnxHead, thresholds: list[float]) -> dict:
    hits = {th: 0.0 for th in thresholds}
    blocks = 0
    best = 0.0
    for f in files:
        embs = np.load(cache_path(f, cache_dir))
        if len(embs) <= head.n_emb:
            continue
        s = head.score(t.windows(embs, head.n_emb))
        blocks += len(s)
        best = max(best, float(s.max()))
        hours = len(s) * t.BLOCK_S / 3600.0
        for th in thresholds:
            hits[th] += t.false_accepts_per_hour(s, t.BLOCK_S, threshold=th) * hours
    hours = blocks * t.BLOCK_S / 3600.0
    return {
        "hours": round(hours, 2),
        "false_accepts": {str(th): round(hits[th]) for th in thresholds},
        "per_hour": {str(th): round(hits[th] / hours, 3) if hours else None for th in thresholds},
        "best_score": round(best, 3),
    }


def false_rejects(args: argparse.Namespace, head: OnnxHead, thresholds: list[float], emb: t.Embedder, noise_held: list[np.ndarray]) -> dict:
    spk = run.Speaker(Path(args.kokoro))
    held_voices = [v for v in run.HELD_OUT_VOICES if v < spk.voices]
    pos_held = data.split(data.positive_sentences(args.name), held_out=0.25, seed=args.seed)[1]
    clips: list[tuple[np.ndarray, int, bool]] = []
    for text, prefix in pos_held[: args.max_sentences]:
        for sid in held_voices:
            key = f"heldpos|{args.name}|{text}|{sid}|{args.seed}"
            pcm, end = run.positive_clip(spk, text, prefix, sid, 1.0, run.key_rng(args.seed, key), noise_held)
            embs = emb.embed(pcm)
            end_w = max(0, end - (head.n_emb - 1))
            clips.append((head.score(t.windows(embs, head.n_emb)), end_w, text.startswith(MENTION_STARTS)))
    out: dict = {"clips": len(clips)}
    for group, pick in (("all", lambda m: True), ("asks", lambda m: not m), ("mentions", lambda m: m)):
        items = [(s, e) for s, e, m in clips if pick(m)]
        out[group] = {str(th): round(t.false_reject_rate(items, after_windows=run.AFTER_FRAMES, threshold=th), 3) for th in thresholds}
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--head", required=True, help="the reachy_name.onnx to score")
    p.add_argument("--label", required=True, help="what to call this run in the report, e.g. pilot or final")
    p.add_argument("--thresholds", default="0.65,0.8")
    p.add_argument("--speech", action="append", default=[], help="a folder of real speech (default: the LibriSpeech folder)")
    p.add_argument("--noise", default=str(DEFAULT_NOISE))
    p.add_argument("--max-real", type=int, default=700, help="the run's --max-real: training files before this index are skipped")
    p.add_argument("--max-noise", type=int, default=400, help="the run's --max-noise")
    p.add_argument("--limit", type=int, default=0, help="score only this many files per set (a quick try)")
    p.add_argument("--models", default=str(DEFAULT_MODELS))
    p.add_argument("--kokoro", default=str(DEFAULT_KOKORO))
    p.add_argument("--cache", default=str(DEFAULT_CACHE))
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--name", default="Reachy")
    p.add_argument("--max-sentences", type=int, default=150)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--skip-rejects", action="store_true")
    p.add_argument("--out", default="")
    args = p.parse_args(argv)

    thresholds = [float(x) for x in args.thresholds.split(",")]
    cache_dir = Path(args.cache)
    cache_dir.mkdir(parents=True, exist_ok=True)
    head = OnnxHead(Path(args.head))
    speech = [f for d in (args.speech or [str(x) for x in DEFAULT_SPEECH]) for f in unseen_files(Path(d), args.max_real)]
    noise = unseen_files(Path(args.noise), args.max_noise)
    if args.limit:
        speech, noise = speech[: args.limit], noise[: args.limit]
    print(f"[{args.label}] {len(speech)} unseen speech files, {len(noise)} unseen noise files", flush=True)

    started = time.time()
    jobs = [(str(f), str(cache_dir)) for f in speech + noise]
    with get_context("spawn").Pool(args.workers, _init, (args.models,)) as pool:
        for i, _ in enumerate(pool.imap_unordered(_embed_file, jobs, chunksize=4), 1):
            if i % 250 == 0:
                print(f"  embedded {i}/{len(jobs)} files, {round(time.time() - started)} s", flush=True)

    sample = np.load(cache_path(str(speech[0]), cache_dir))
    err = head.check_against_onnxruntime(t.windows(sample, head.n_emb)[:20])
    print(f"numpy head matches onnxruntime to {err:.2e}", flush=True)
    assert err < 1e-4, "the numpy scorer disagrees with onnxruntime: do not trust these numbers"

    report: dict = {
        "label": args.label,
        "head": str(head.path),
        "head_sha256": hashlib.sha256(Path(args.head).read_bytes()).hexdigest(),
        "thresholds": thresholds,
        "speech": false_accepts([str(f) for f in speech], cache_dir, head, thresholds),
        "noise": false_accepts([str(f) for f in noise], cache_dir, head, thresholds),
        "all_unseen": false_accepts([str(f) for f in speech + noise], cache_dir, head, thresholds),
    }
    if not args.skip_rejects:
        noise_held = [run.read_audio(p) for p in run.real_files(Path(args.noise))[1][: args.max_noise]]
        report["false_reject"] = false_rejects(args, head, thresholds, t.Embedder(args.models), noise_held)

    th = "0.8"
    fa = report["all_unseen"]
    fr = report.get("false_reject", {}).get("all", {}).get(th)
    report["bar"] = {
        "threshold": 0.8,
        "max_false_accepts_per_hour": BAR_FA_PER_H,
        "min_hours": BAR_HOURS,
        "max_false_reject": BAR_FR,
        "enough_hours": fa["hours"] >= BAR_HOURS,
        "false_accepts_ok": fa["per_hour"].get(th) is not None and fa["per_hour"][th] <= BAR_FA_PER_H,
        "false_reject_ok": fr is not None and fr < BAR_FR,
    }
    report["bar"]["pass"] = all(report["bar"][k] for k in ("enough_hours", "false_accepts_ok", "false_reject_ok"))
    text = json.dumps(report, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
