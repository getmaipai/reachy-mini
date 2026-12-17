"""Time, timer, volume and stop on the robot itself, for when MaiPai Home is away. Off unless AGENT_LOCAL_COMMANDS=1.

The command list, the replies, the timer and the keyword spotter are the shared ones (maipai_bot_host). This file adds the
robot's microphone and volume. Run as a program it listens once for a few seconds and prints "HEARD <phrase>" or nothing:
the spotter's memory is then only held while someone is being listened to.

Not measured on the robot: the spotter's CPU time beside the wake word model, its load time, and how often it mishears.
"""
import argparse
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

RATE = 16000
BLOCK = 512                  # the spotter's block: 32 ms
WINDOW_S = 4.0
LISTEN_TIMEOUT_S = 20.0      # loading the model plus the window
ARECORD = ["arecord", "-q", "-D", "plug:reachymini_audio_src", "-f", "S16_LE", "-r", str(RATE), "-c", "1", "-t", "raw"]
# The pin of the shared spec's asset list; install.sh downloads and checks the same file.
MODEL_ID, MODEL_FILE = "sherpa-kws-zipformer-gigaspeech-3_3m", "sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01.tar.bz2"
MODEL_SHA = "f170013b4716e41b62b9bfd809687c207cef798ef9bc6534d524e17af9b6561a"
HERE = os.path.dirname(os.path.abspath(__file__))


def _shared():
    """The shared modules, told what only the bot knows: where pins come from and which phrases exist."""
    from maipai_bot_host import model_assets, seams
    if seams.pin_source is None:
        model_assets.configure_pin_source(lambda _id, hint: model_assets.PinnedAsset(MODEL_ID, MODEL_FILE, MODEL_SHA, hint))
    from maipai_bot_host.link import commands
    from maipai_bot_host.speech import kws
    kws.configure_command_phrases(lambda: [p[0] for p in commands.COMMAND_PHRASES.values()])
    return commands, kws


def keywords_file(shared_file, models):
    """The shared phrase list without the two commands this robot skips, written beside the model. The pinned model
    cannot tokenize them, and one bad line stops the whole spotter from loading (seen on the robot, 2026-12-17)."""
    skipped = tuple("@" + name for name in LocalCommands.SKIPPED)
    lines = [line for line in Path(shared_file).read_text(encoding="utf-8").splitlines() if not line.strip().endswith(skipped)]
    path = Path(models) / "agent_keywords.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


class LocalCommands:
    """The closed list of commands. `handle` returns (name, clip ids), or None for anything not on it."""

    # Muting is left to the robot's own controls here: the agent has no local unmute.
    SKIPPED = ("listen_again", "stop_listening")

    def __init__(self, *, get_volume, set_volume, clock=time.monotonic, wall_clock=time.time, models=None):
        commands, _ = _shared()
        from maipai_bot_host.link.state_machine import LinkStateMachine
        self.commands = commands
        self.models = models or os.path.join(HERE, "models", "kws")
        self.timers = commands.LocalTimers(clock)

        class Volume:
            def get_level(self):
                return get_volume()

            def set_level(self, level):
                set_volume(level)

        self.router = commands.CommandRouter(volume=Volume(), timers=self.timers, machine=LinkStateMachine(clock=clock),
                                             wall_clock=wall_clock)

    def listen(self):
        """What was said in the next few seconds, or None."""
        try:
            out = subprocess.run([sys.executable, os.path.abspath(__file__), "--models", self.models],
                                 capture_output=True, text=True, timeout=LISTEN_TIMEOUT_S, cwd=HERE)
        except (OSError, subprocess.TimeoutExpired) as ex:
            print(f"local commands: the listener did not answer ({ex}); try again", file=sys.stderr, flush=True)
            return None
        if out.returncode:
            print(f"local commands: {out.stderr.strip().splitlines()[-1:]}; run install.sh again", file=sys.stderr, flush=True)
            return None
        heard = [line[6:] for line in out.stdout.splitlines() if line.startswith("HEARD ")]
        return heard[0] if heard else None

    def handle(self, heard):
        command = self.commands.route_phrase(heard) if heard else None
        if command is None or command.value in self.SKIPPED:
            return None
        if command is self.commands.LocalCommand.CONNECTED:
            return command.value, ["brain.retry"]
        return command.value, list(self.router.handle(command).clip_ids)

    def timer_due(self):
        return self.timers.pop_due()


class _Microphone:
    def __init__(self, stream):
        self.stream = stream

    def poll_blocks(self):
        import numpy as np
        raw = self.stream.read(BLOCK * 2)
        if len(raw) < BLOCK * 2:
            return []
        return [np.frombuffer(raw, "<i2").astype("float32") / 32768.0]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--models", required=True)
    args = ap.parse_args()
    _, kws = _shared()
    recorder = subprocess.Popen(ARECORD, stdout=subprocess.PIPE)     # first, so words said while the model loads are kept
    try:
        engine = kws.SherpaKeywordEngine(Path(args.models), keywords_file=keywords_file(kws.KEYWORDS_FILE, args.models))
        print("READY", flush=True)
        heard = kws.KeywordSpotterRecognizer(engine, window_s=WINDOW_S).listen(_Microphone(recorder.stdout), threading.Event())
    finally:
        recorder.terminate()
    if heard:
        print(f"HEARD {heard}", flush=True)


if __name__ == "__main__":
    main()
