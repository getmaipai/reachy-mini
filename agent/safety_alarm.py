"""Home's `alarm` command, Reachy's seam: a chime and Home's recorded alarm line, loud, until Home says the alarm is over.

The whole behavior is commons (maipai_bot_host.initiative.alarm.AlarmController): play on every `active`, replay when Home's
repeat does not come, raise the volume to the floor and put it back, one acknowledgement for a spoken "stop". Which line is
said is commons too (speech.offline_clips.alarm_clip_ids). This file holds what is Reachy's: where Home's recorded lines are,
the chime file, the speaker, the daemon's volume and the amber eyes.

The agent does not know who is in the room, so it counts the room as unknown and always adds the child line when Home
recorded one. It has no alarm pose yet: the eyes pulse amber and the head stays where it is.
"""
import json
import os
import re
import threading
import types
import wave
from collections import deque

from maipai_bot_host.initiative.alarm import ACK_PHRASES, VOLUME_FLOOR, AlarmController, chime_samples  # noqa: F401  (the tests read these here)
from maipai_bot_host.speech.offline_clips import alarm_child_clip_ids, alarm_clip_ids

PREFIX = "alarm-"                # Home's ids for its alarm lines (alarm-generic, alarm-child, alarm-<kind>-<n>)
CHIME_FILE = "alarm_chime.wav"   # play() gives every sound whose name starts with "alarm" the safety place on the speaker
CHIME_RATE = 16000
ACTIVE = threading.Event()       # set while an alarm is on: the eyes read it


def wanted(clip_id):
    """Whether a line in Home's set is an alarm line this robot keeps."""
    return isinstance(clip_id, str) and clip_id.startswith(PREFIX) and re.fullmatch(r"[a-z0-9-]+", clip_id) is not None


def lines(home_dir):
    """Home's alarm lines installed on this robot, as (id, text, file). None installed, or a set that cannot be read: an empty list."""
    try:
        with open(os.path.join(home_dir, "manifest.json")) as f:
            clips = json.load(f)["clips"]
        return [types.SimpleNamespace(id=c["id"], text=str(c.get("text", "")), file=c["file"]) for c in clips
                if wanted(c.get("id")) and os.path.isfile(os.path.join(home_dir, c["file"]))]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def write_chime(path):
    """Write the shared alarm chime once, as a wav the robot's player takes. Returns the path."""
    if not os.path.isfile(path):
        samples = chime_samples(CHIME_RATE)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with wave.open(path + ".part", "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(CHIME_RATE)
            w.writeframes((samples.clip(-1.0, 1.0) * 32767).astype("<i2").tobytes())
        os.replace(path + ".part", path)
    return path


class Player:
    """The controller's player: the chime, then Home's lines, each through `play(path)`; `stop()` ends the sound playing now."""

    def __init__(self, home_dir, sounds_dir, play, stop):
        self.home_dir, self.sounds_dir, self._play, self._stop = home_dir, sounds_dir, play, stop

    def chime(self):
        self._play(write_chime(os.path.join(self.sounds_dir, CHIME_FILE)))

    def clips(self, clip_ids):
        files = {line.id: line.file for line in lines(self.home_dir)}
        said = False
        for clip_id in clip_ids:
            if clip_id in files:
                self._play(os.path.join(self.home_dir, files[clip_id]))
                said = True
        return said

    def stop(self):
        self._stop()


class PlayQueue:
    """The alarm's sounds on their own thread, so neither the main loop nor Home's channel waits for a sound to end.

    Give its play() and stop() to build(). A new chime drops what has not started yet: the newest repeat replaces the older one.
    """

    def __init__(self, play, stop, log=lambda line: None):
        self._play, self._stop, self._log = play, stop, log
        self._lock = threading.Lock()
        self._waiting = deque()
        self._thread = None

    def play(self, path):
        with self._lock:
            if os.path.basename(path) == CHIME_FILE:
                self._waiting.clear()
            self._waiting.append(path)
            if self._thread is None:
                self._thread = threading.Thread(target=self._drain, name="alarm-sound", daemon=True)
                self._thread.start()

    def stop(self):
        """Forget what is waiting and end the sound playing now."""
        with self._lock:
            self._waiting.clear()
        self._stop()

    def _drain(self):
        while True:
            with self._lock:
                if not self._waiting:
                    self._thread = None
                    return
                path = self._waiting.popleft()
            try:
                self._play(path)
            except Exception as ex:  # noqa: BLE001 - one sound that fails never silences the rest of the alarm
                self._log(f"an alarm sound failed: {ex}. Check agent.log; Home repeats the alarm.")


class Volume:
    """The daemon's speaker level, read and set through the two calls the agent already makes."""

    def __init__(self, get, set_):
        self._get, self._set = get, set_

    def get_level(self):
        return int(self._get())

    def set_level(self, level):
        self._set(int(level))


def present(active):
    """The alarm look: the eyes pulse amber while the alarm is on (agent_service picks the look from ACTIVE)."""
    (ACTIVE.set if active else ACTIVE.clear)()


POSE_S = 0.8


def presenter(head, post, can_move, log=lambda line: None):
    """The alarm look and pose. The pose is upright and facing front, asked of the head's one owner; a robot that
    cannot move right now (asleep, or a Home session holds the head) keeps the eyes and skips the pose."""
    def goto():
        post("/api/move/goto", {"head_pose": {"x": 0, "y": 0, "z": 0, "roll": 0, "pitch": 0, "yaw": 0},
                                "duration": POSE_S, "interpolation": "minjerk"})
        return 0.0, 0.0

    def show(active):
        present(active)
        if not active or not can_move():
            return
        try:
            head.run("alarm", goto)
        except Exception as ex:  # noqa: BLE001 - the sound and the eyes matter more than the pose
            log(f"alarm pose failed (the alarm still sounds): {ex}")
    return show


def build(*, home_dir, sounds_dir, play, stop, send, get_volume, set_volume, present=present, **kw):
    """The shared controller with this robot's seams. `send(frame)` goes up Home's command channel."""
    def has(clip_id):
        return any(line.id == clip_id for line in lines(home_dir))

    return AlarmController(
        player=Player(home_dir, sounds_dir, play, stop),
        present=present,
        resolve_clips=lambda kind, area: alarm_clip_ids(types.SimpleNamespace(clips=lines(home_dir)), has, kind, area),
        child_clips=lambda: alarm_child_clip_ids(has),
        send_action=send,
        audience=lambda: [{}],              # nobody is identified here, so the room counts as unknown
        is_child=lambda entry: True,        # unknown is treated as a child: the child line is added
        evidence=lambda: {},
        volume=Volume(get_volume, set_volume),
        **kw,
    )
