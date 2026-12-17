"""Time, timer, volume and stop on the robot itself, for when MaiPai Home is away. Off unless AGENT_LOCAL_COMMANDS=1.

The command list, the replies, the timer and the keyword spotter are the shared ones (maipai_bot_host). This file adds the
robot's microphone and volume. Run as a program it listens once for a few seconds and prints "HEARD <phrase>" or nothing:
the spotter's memory is then only held while someone is being listened to.

Not measured on the robot: the spotter's CPU time beside the wake word model, its load time, and how often it mishears.
"""
import argparse
import os
import queue
import subprocess
import sys
import threading
import time
import zoneinfo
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


def _zone(name):
    """The zone to tell the time in, or None for the robot's own clock (its image ships set to London)."""
    if not name:
        return None
    try:
        return zoneinfo.ZoneInfo(name)
    except (ValueError, zoneinfo.ZoneInfoNotFoundError):
        print(f"local commands: AGENT_TIMEZONE {name!r} is not a timezone; use a name such as America/New_York",
              file=sys.stderr, flush=True)
        return None


class LocalCommands:
    """The closed list of commands. `handle` returns (name, clip ids), or None for anything not on it."""

    # Muting is left to the robot's own controls here: the agent has no local unmute.
    SKIPPED = ("listen_again", "stop_listening")

    def __init__(self, *, get_volume, set_volume, clock=time.monotonic, wall_clock=time.time, models=None, timezone=None):
        commands, _ = _shared()
        from maipai_bot_host.link.state_machine import LinkStateMachine
        self.commands = commands
        self.models = models or os.path.join(HERE, "models", "kws")
        self.timers = commands.LocalTimers(clock)
        self.argv = [sys.executable, os.path.abspath(__file__), "--models", self.models]
        self._listener = None
        self._lines = None

        class Volume:
            def get_level(self):
                return get_volume()

            def set_level(self, level):
                set_volume(level)

        self.router = commands.CommandRouter(volume=Volume(), timers=self.timers, machine=LinkStateMachine(clock=clock),
                                             wall_clock=wall_clock, tz=_zone(timezone))

    def warm(self):
        """Start the listener ahead of a wake. Loading takes about 8 s on the robot, so it stays up while Home is away."""
        if self._listener is not None and self._listener.poll() is None:
            return
        try:
            self._listener = subprocess.Popen(self.argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, cwd=HERE)
        except OSError as ex:
            print(f"local commands: the listener did not start ({ex}); run install.sh again", file=sys.stderr, flush=True)
            self._listener = None
            return
        self._lines = queue.Queue()
        threading.Thread(target=_pump, args=(self._listener.stdout, self._lines), daemon=True).start()

    def close(self):
        """Home is back: give the memory back."""
        process, self._listener = self._listener, None
        if process is None:
            return
        process.kill()
        process.wait()

    def listen(self):
        """What was said in the next few seconds, or None."""
        self.warm()
        if self._listener is None:
            return None
        try:
            self._listener.stdin.write("listen\n")
            self._listener.stdin.flush()
            while True:
                line = self._lines.get(timeout=LISTEN_TIMEOUT_S)
                if line is None:
                    raise OSError("it stopped; see the error above in agent.log")
                if line == "NONE":
                    return None
                if line.startswith("HEARD "):
                    return line[6:]
        except (OSError, queue.Empty) as ex:
            print(f"local commands: the listener did not answer ({ex or 'timed out'}); try again", file=sys.stderr, flush=True)
            self.close()
            return None

    def handle(self, heard):
        command = self.commands.route_phrase(heard) if heard else None
        if command is None or command.value in self.SKIPPED:
            return None
        if command is self.commands.LocalCommand.CONNECTED:
            return command.value, ["brain.retry"]
        return command.value, list(self.router.handle(command).clip_ids)

    def timer_due(self):
        return self.timers.pop_due()


def _pump(stream, lines):
    for line in stream:
        lines.put(line.strip())
    lines.put(None)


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
    engine = kws.SherpaKeywordEngine(Path(args.models), keywords_file=keywords_file(kws.KEYWORDS_FILE, args.models))
    print("READY", flush=True)
    for _request in sys.stdin:          # one line per wake; ends when the agent goes away
        recorder = subprocess.Popen(ARECORD, stdout=subprocess.PIPE)
        try:
            heard = kws.KeywordSpotterRecognizer(engine, window_s=WINDOW_S).listen(_Microphone(recorder.stdout), threading.Event())
        finally:
            recorder.terminate()
            recorder.wait()
        print(f"HEARD {heard}" if heard else "NONE", flush=True)


if __name__ == "__main__":
    main()
