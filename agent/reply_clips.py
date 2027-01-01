"""Which of Pollen's recorded emotions shows each reply mood, cut to a short move (plan P25).

The mood names are the shared vocabulary (maipai_bot_host.reply_tags.MOODS). The clips are read from the files of Pollen's
library already cached on the robot: nothing is fetched. A robot without them shows the shared primitive instead
(maipai_bot_host.presence.reply_shows.MOOD_PRIMITIVE).
"""
import bisect
import glob
import json
import math
import os

LIBRARY_CACHE = "datasets--pollen-robotics--reachy-mini-emotions-library"
CUT_S = 3.0

# mood -> (Pollen clip, plain name). "neutral" shows nothing.
MOOD_CLIPS = {
    "happy": ("cheerful1", "cheerful"), "sad": ("sad1", "sad"), "surprised": ("surprised1", "surprised"),
    "angry": ("irritated1", "a little cross"), "doubt": ("uncertain1", "not sure"), "love": ("loving1", "fond"),
    "sleepy": ("tired1", "tired"), "funny": ("laughing1", "laughing"), "crying": ("downcast1", "downhearted"),
    "loving": ("loving1", "fond"), "embarrassed": ("shy1", "shy"), "cool": ("serenity1", "easy"),
    "relaxed": ("calming1", "calm"), "delicious": ("enthusiastic1", "keen"), "kissy": ("loving1", "fond"),
    "confident": ("proud1", "proud"), "confused": ("confused1", "puzzled"),
}


def angles(matrix):
    """(yaw, pitch, roll) in degrees of a 4x4 head pose."""
    yaw = math.atan2(matrix[1][0], matrix[0][0])
    pitch = math.asin(max(-1.0, min(1.0, -matrix[2][0])))
    roll = math.atan2(matrix[2][1], matrix[2][2])
    return math.degrees(yaw), math.degrees(pitch), math.degrees(roll)


def read_move(data):
    """(duration, sample(t)) of a recorded move's JSON; sample gives (yaw, pitch, roll, right antenna, left antenna)."""
    times = [float(t) for t in data["time"]]
    times = [t - times[0] for t in times]
    frames = [(*angles(frame["head"]), *(float(a) for a in frame["antennas"])) for frame in data["set_target_data"]]
    if not times or len(times) != len(frames):
        raise ValueError("the recorded move has no frames")
    return times[-1], lambda t: frames[min(bisect.bisect_left(times, t), len(frames) - 1)]


def library_dirs():
    """The cached snapshots of Pollen's library on this robot."""
    cache = os.environ.get("HF_HUB_CACHE") or os.path.join(
        os.environ.get("HF_HOME") or os.path.expanduser("~/.cache/huggingface"), "hub")
    return sorted(glob.glob(os.path.join(cache, LIBRARY_CACHE, "snapshots", "*")))


def load_clip(mood):
    """(plain name, duration, sample) for a mood, or None when it has no clip here."""
    entry = MOOD_CLIPS.get(mood)
    if entry is None:
        return None
    clip, plain = entry
    for folder in library_dirs():
        try:
            with open(os.path.join(folder, clip + ".json"), encoding="utf-8") as handle:
                return (plain, *read_move(json.load(handle)))
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            continue
    return None
