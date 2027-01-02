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
  ROOM <json>           only once the service said "room on" (the hub asked): four numbers about talk in the room,
                        no audio or words, just before WAKE
  ROOM now <json>       the same numbers about every 10 s, for the robot's own panel; never sent to the hub

Input, one line per order on stdin: room on | room off
"""
import argparse
import json
import math
import os
import signal
import subprocess
import sys
import threading
import time

os.environ["ORT_DISABLE_TELEMETRY"] = "1"   # onnxruntime phones home to Microsoft unless this is set before it is imported; the kit sends nothing out

try:
    import onnxruntime
    onnxruntime.disable_telemetry_events()   # belt and braces; the variable above is what stops it
except ImportError:
    pass
import numpy as np
from maipai_bot_host.speech import onnx_wake
from maipai_bot_host.envvars import env_value
from maipai_bot_host.presence import wake_stats

import media_words

FRAME = onnx_wake.FRAME          # 80 ms at 16 kHz, the size openWakeWord expects


class Detector(onnx_wake.Detector):
    """The shared openWakeWord pipeline (commons speech/onnx_wake.py) with the "Hey Reachy" head."""

    def __init__(self, models):
        super().__init__(models, "hey_reachy.onnx")


NAME_FLOOR = 0.4        # the name head reports from here; the service applies robot.wake.soft_word_sensitivity
NAME_GAP_S = 3.0
NAME_MODEL = "reachy_name.onnx"


class NameHead(onnx_wake.NameHead):
    """A second small head on the embeddings the wake word already computes (soft wake word: the name said in a sentence); the shared
    head (commons speech/onnx_wake.py) with this robot's model file. Without the file the soft wake word is off and nothing is loaded."""

    def __init__(self, models):
        super().__init__(models, NAME_MODEL)


def open_mic(device, wait_s, retry_s, parent):
    """Open the card and read its first frame, trying again while it is busy (the daemon or the Home voice client is still letting go).

    Returns (arecord process, first frame bytes). A busy open prints BUSY on stdout (the service counts it). Gives up after wait_s
    seconds with one clear message, so the service never waits 30 s for a card that frees up in two.
    """
    deadline = time.monotonic() + wait_s
    while True:
        rec = subprocess.Popen(
            ["arecord", "-q", "-D", device, "-f", "S16_LE", "-r", "16000", "-c", "1", "-t", "raw"], stdout=subprocess.PIPE)
        raw = rec.stdout.read(FRAME * 2)
        if len(raw) == FRAME * 2:
            return rec, raw
        rec.terminate()
        rec.wait()
        print("BUSY", flush=True)
        if os.getppid() != parent:
            sys.exit(0)
        if time.monotonic() >= deadline:
            sys.exit(f"The microphone ({device}) was busy or silent for {wait_s:.0f} s. The kit service restarts the listener.")
        time.sleep(retry_s)


SHORT_GAP_S = 5.0      # at most one SHORT line per this many seconds

def wake_due(now, last, gap=3.0):
    """Whether a wake is outside its debounce window, using monotonic seconds."""
    return now - last > gap


def wake_bar(base, history):
    """The shared wake bar (commons speech/wake.WakeBar), replayed from the agent's "s:<monotonic>,h:<monotonic>" history of how
    recent wakes ended (s: nothing was said). This process restarts after each conversation, so the agent keeps the history.
    Returns a function giving the threshold in use. Any trouble: the configured threshold, never a lost wake word."""
    try:
        from maipai_bot_host.speech.wake import WakeBar
        replay = [None]
        bar = WakeBar(base, clock=lambda: time.monotonic() if replay[0] is None else replay[0])
        for item in filter(None, history.split(",")):
            kind, at = item.split(":")
            replay[0] = float(at)
            bar.silent_session() if kind == "s" else bar.heard_speech()
        replay[0] = None
        if bar.threshold() > base:
            print(f"wake bar raised to {bar.threshold():.2f}: recent wakes were followed by no words", file=sys.stderr, flush=True)
        return bar.threshold
    except Exception as exc:
        print(f"the wake bar is off: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        return lambda: base



ROOM_NOW_BLOCKS = 125      # 10 s of 80 ms blocks


class Room:
    """The shared room tracker (commons presence/room_talk), built and fed only after the service said the hub asked.
    It runs in memory only. This process cannot tell where a voice came from, so the directions stay empty."""

    def __init__(self):
        self.wanted = False
        self.talk = None
        self.since = 0             # blocks since the last periodic reading

    def command(self, line):
        if line.strip() in ("room on", "room off"):
            self.wanted = line.strip() == "room on"

    def feed(self, voiced, rms):
        if not self.wanted:
            self.talk, self.since = None, 0
            return
        if self.talk is None:
            from maipai_bot_host.presence import room_talk
            self.talk = room_talk.RoomTalk()
        level = 20 * math.log10(rms / 32768) if rms > 0 else -120.0
        self.talk.feed(voiced, min(0.0, max(-120.0, level)))
        self.since += 1

    def now(self):
        """The periodic line when one is due, else None. It says nothing about a wake."""
        if not self.wanted or self.talk is None or self.since < ROOM_NOW_BLOCKS:
            return None
        self.since = 0
        return "ROOM now " + json.dumps(self.talk.block(), separators=(",", ":"))

    def line(self):
        """The ROOM line for a wake, or None when nothing is kept."""
        if not self.wanted or self.talk is None:
            return None
        self.talk.wake()
        return "ROOM " + json.dumps(self.talk.block(), separators=(",", ":"))


def follow_service(room, stream=None):
    """Read the service's orders beside the microphone loop."""
    def read():
        try:
            for line in stream if stream is not None else sys.stdin:
                room.command(line)
        except (OSError, ValueError):
            pass                   # no service on the other end: nothing is asked for

    thread = threading.Thread(target=read, daemon=True)
    thread.start()
    return thread


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--threshold", type=float, default=0.7)
    ap.add_argument("--device", default="plug:reachymini_audio_src")
    ap.add_argument("--name-head", action="store_true", help="also listen for the robot's name (models/reachy_name.onnx)")
    ap.add_argument("--wake-history", default="", help="how recent wakes ended (see wake_bar)")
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
    threshold = wake_bar(args.threshold, args.wake_history)
    name = None
    if args.name_head:
        try:
            name = NameHead(args.models)
        except Exception as exc:       # a missing or bad name model must never cost the wake word
            print(f"the name head is off: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
    stats = os.environ.get("AGENT_LISTENER_STATS") == "1"
    blocks, stats_at, name_at = 0, time.monotonic(), 0.0
    words = media_words.Words()      # HUM-97, off unless Home turned it on
    phone = None
    if os.environ.get("AGENT_FIND_PHONE") == "1":
        try:
            from maipai_bot_host.speech.ringing_phone import RingingPhoneDetector
            phone = RingingPhoneDetector()
        except Exception as exc:       # an extra: it never costs the wake word
            print(f"phone finding is off: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
    voiced, bursts = None, wake_stats.Bursts()      # counts speech-like bursts for the hourly stats; keeps no audio
    try:
        import overheard_keeper as _ok
        voiced = _ok.Voiced()
    except Exception:
        pass
    room = Room()
    follow_service(room)
    parent = os.getppid()
    wait_s = env_value("AGENT_MIC_OPEN_WAIT_S", 20.0)
    retry_s = env_value("AGENT_MIC_RETRY_S", 0.5)
    rec, raw = open_mic(args.device, wait_s, retry_s, parent)
    print("READY", flush=True)         # only now: the first frame has arrived, so the microphone is really open
    last = 0.0
    near = 0.0
    peak = 0.0
    short_at = -1e9
    try:
        while True:
            if os.getppid() != parent:     # the kit service is gone: stop, free the microphone
                sys.exit(0)
            if raw is None:
                raw = rec.stdout.read(FRAME * 2)
            if len(raw) < FRAME * 2:      # the stream ended: reopen here, with the same patience, not through a service restart
                rec.terminate()
                print(time.strftime("%H:%M:%S"), f"the microphone stream ended ({args.device}); reopening", file=sys.stderr, flush=True)
                rec, raw = open_mic(args.device, wait_s, retry_s, parent)
                det.reset()
            frame, raw = raw, None
            block = np.frombuffer(frame, dtype=np.int16)
            words.block(block)
            if voiced is not None:
                try:           # log-only counters: an error here switches them off, it never costs the wake word
                    flag = voiced(block)
                    length = bursts.feed(flag)
                    peak = max(peak, voiced.rms)                  # one comparison per block; the level of the run in progress
                    if length is not None:
                        print(f"BURST {length:.1f}", flush=True)
                    if bursts.short is not None:                  # a clap or a door: the service may log it (log only, it moves nothing)
                        if time.monotonic() - short_at >= SHORT_GAP_S:      # a noisy room cannot flood the pipe
                            short_at = time.monotonic()
                            print(f"SHORT {bursts.short:.2f} {peak:.0f}", flush=True)
                        bursts.short = None
                    if not voiced.hang and peak:
                        peak = 0.0
                except Exception as exc:
                    voiced = None
                    print(f"speech counters are off: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
            if voiced is not None:
                try:
                    room.feed(flag, voiced.rms)
                    if due := room.now():
                        print(due, flush=True)
                except Exception as exc:       # an extra: it never costs the wake word
                    room.wanted = False
                    print(f"room readings are off: {type(exc).__name__}", file=sys.stderr, flush=True)
            if phone is not None:
                try:
                    if phone.accept(block):
                        print("RING", flush=True)
                except Exception as exc:
                    phone = None
                    print(f"phone finding is off: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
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
            if 0.2 <= score < threshold() and wake_due(time.monotonic(), near, 10):
                near = time.monotonic()   # a near miss: logged (at most every 10 s) so the threshold can be tuned
                print(time.strftime("%H:%M:%S"), f"near miss {score:.2f}", file=sys.stderr, flush=True)
                print(f"NEAR {score:.2f}", flush=True)         # the service counts it for the hourly wake stats
            if score >= threshold() and wake_due(time.monotonic(), last):
                last = time.monotonic()
                try:
                    reading = room.line()
                except Exception as exc:
                    reading = None
                    print(f"room readings are off: {type(exc).__name__}", file=sys.stderr, flush=True)
                if reading:
                    print(reading, flush=True)
                print(f"WAKE {score:.2f}", flush=True)
                det.reset()
    finally:
        rec.terminate()


if __name__ == "__main__":
    main()
