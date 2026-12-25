"""Listen for "Hey Reachy" and print WAKE when heard.

Part of the MaiPai interim companion kit. The kit service starts this only
while the robot is asleep, after asking Pollen's daemon to release the
microphone (POST /api/media/release, Pollen's own "direct access" mode). The
service stops it and hands the microphone back before the robot wakes.

Audio is read straight from the Reachy Mini Audio card with arecord, which
costs far less than receiving Pollen's WebRTC stream (that stream always
carries video, and decoding it took about 1.5 CPU cores). Detection uses the
openWakeWord v0.5.1 feature models with the "Hey Reachy" head (downloaded by
install.sh).

Output, one line per event on stdout:
  READY                 the microphone is open
  WAKE <score>          the wake word was heard
"""
import argparse
import os
import signal
import subprocess
import sys
import time

import numpy as np
import onnxruntime as ort

import media_words

FRAME = 1280          # 80 ms at 16 kHz, the size openWakeWord expects


class Detector:
    """openWakeWord-compatible pipeline using only numpy and onnxruntime.

    16 kHz int16 audio -> melspectrogram (mel/10 + 2) -> embedding on the last
    76 mel frames -> wake head on the last 16 embeddings. Checked against the
    openwakeword 0.6.0 package: identical scores on test clips.
    """

    def __init__(self, models):
        o = ort.SessionOptions()
        o.intra_op_num_threads = 1
        o.inter_op_num_threads = 1

        def load(name):
            return ort.InferenceSession(os.path.join(models, name), o, providers=["CPUExecutionProvider"])

        self.mel = load("melspectrogram.onnx")
        self.emb = load("embedding_model.onnx")
        self.head = load("hey_reachy.onnx")
        self.n_emb = self.head.get_inputs()[0].shape[1]
        self.reset()

    def reset(self):
        self.tail = np.zeros(0, dtype=np.float32)
        self.mels = np.ones((76, 32), dtype=np.float32)
        self.embs = np.zeros((self.n_emb, 96), dtype=np.float32)

    def feed(self, frame):
        x = frame.astype(np.float32)
        buf = np.concatenate([self.tail[-480:], x]) if self.tail.size else x
        self.tail = buf
        mel = self.mel.run(None, {self.mel.get_inputs()[0].name: buf[None, :]})[0]
        mel = np.squeeze(mel) / 10.0 + 2.0
        self.mels = np.vstack([self.mels, mel[-8:]])[-76:]
        e = self.emb.run(None, {self.emb.get_inputs()[0].name: self.mels[None, :, :, None]})[0]
        self.embs = np.vstack([self.embs, np.squeeze(e)[None, :]])[-self.n_emb:]
        s = self.head.run(None, {self.head.get_inputs()[0].name: self.embs[None, :, :]})[0]
        return float(np.squeeze(s))


NAME_FLOOR = 0.4        # the name head reports from here; the service applies robot.wake.soft_word_sensitivity
NAME_GAP_S = 3.0
NAME_MODEL = "reachy_name.onnx"


class NameHead:
    """A second small head on the embeddings the wake word already computes (soft wake word: the name said in a sentence).

    It adds one tiny model run per 80 ms block and no feature work. The model is trained on the name alone; without the file the
    soft wake word is off and nothing is loaded."""

    def __init__(self, models):
        o = ort.SessionOptions()
        o.intra_op_num_threads = 1
        o.inter_op_num_threads = 1
        self.head = ort.InferenceSession(os.path.join(models, NAME_MODEL), o, providers=["CPUExecutionProvider"])
        self.n_emb = self.head.get_inputs()[0].shape[1]

    def score(self, embs):
        window = embs[-self.n_emb:]
        s = self.head.run(None, {self.head.get_inputs()[0].name: window[None, :, :]})[0]
        return float(np.squeeze(s))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--threshold", type=float, default=0.7)
    ap.add_argument("--device", default="plug:reachymini_audio_src")
    ap.add_argument("--name-head", action="store_true", help="also listen for the robot's name (models/reachy_name.onnx)")
    args = ap.parse_args()

    for name in ("melspectrogram.onnx", "embedding_model.onnx", "hey_reachy.onnx"):
        if not os.path.exists(os.path.join(args.models, name)):
            sys.exit(f"Wake word model {name} is missing from {args.models}. Run install.sh again to download it.")

    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))   # run the cleanup below
    asked = []
    try:                       # overheard: a failure here must never cost the wake word
        import overheard_keeper
        keeper = overheard_keeper.Keeper()
        signal.signal(signal.SIGUSR1, lambda *_: asked.append(1))
    except Exception as exc:
        keeper = None
        print(f"overheard is off: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
    det = Detector(args.models)
    name = None
    if args.name_head:
        try:
            name = NameHead(args.models)
        except Exception as exc:       # a missing or bad name model must never cost the wake word
            print(f"the name head is off: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
    stats = os.environ.get("AGENT_LISTENER_STATS") == "1"
    blocks, stats_at, name_at = 0, time.monotonic(), 0.0
    words = media_words.Words()      # HUM-97, off unless Home turned it on
    rec = subprocess.Popen(
        ["arecord", "-q", "-D", args.device, "-f", "S16_LE", "-r", "16000", "-c", "1", "-t", "raw"],
        stdout=subprocess.PIPE)
    print("READY", flush=True)
    parent = os.getppid()
    last = 0.0
    near = 0.0
    try:
        while True:
            if os.getppid() != parent:     # the kit service is gone: stop, free the microphone
                sys.exit(0)
            raw = rec.stdout.read(FRAME * 2)
            if len(raw) < FRAME * 2:
                sys.exit(f"The microphone stopped ({args.device}). The kit service restarts the listener.")
            block = np.frombuffer(raw, dtype=np.int16)
            words.block(block)
            if keeper is not None:
                try:
                    keeper.add(block, time.monotonic())
                    if asked:
                        asked.clear()
                        keeper.serve()
                except Exception as exc:
                    print(f"overheard failed: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
            score = det.feed(block)
            blocks += 1
            if name is not None:
                heard = name.score(det.embs)
                if heard >= NAME_FLOOR and time.monotonic() - name_at > NAME_GAP_S:
                    name_at = time.monotonic()
                    print(f"NAME {heard:.2f}", flush=True)
            if stats and time.monotonic() - stats_at >= 60:
                stats_at = time.monotonic()      # measurement: this process's CPU seconds so far, with or without the name head
                print(time.strftime("%H:%M:%S"), f"STATS cpu_s={time.process_time():.1f} blocks={blocks} name_head={name is not None}",
                      file=sys.stderr, flush=True)
            if 0.2 <= score < args.threshold and time.time() - near > 10:
                near = time.time()   # a near miss: logged (at most every 10 s) so the threshold can be tuned
                print(time.strftime("%H:%M:%S"), f"near miss {score:.2f}", file=sys.stderr, flush=True)
            if score >= args.threshold and time.time() - last > 3:
                last = time.time()
                print(f"WAKE {score:.2f}", flush=True)
                det.reset()
    finally:
        rec.terminate()


if __name__ == "__main__":
    main()
