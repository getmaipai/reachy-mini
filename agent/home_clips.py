"""The robot's recorded lines in the companion's voice: fetch the set MaiPai Home recorded, check it, swap it in whole."""
import json
import os
import re
import urllib.error
from pathlib import Path

import clip_rules

BUNDLE_PATH = "/api/devices/me/assets/clip-bundle"
CLIP_PATH = "/api/devices/me/assets/clip:"
SHA_FILE = "bundle.sha"


def home_id(clip_id):
    """Home's name for one of this robot's clip ids: dots and underscores become dashes."""
    return re.sub(r"[._]", "-", clip_id)


def installed_sha(home_dir):
    """The checksum of the set already installed, or "" when nothing is installed yet."""
    path = os.path.join(home_dir, SHA_FILE)
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


def resolve(path, bundled_dir, home_dir):
    """Where a bundled line really lives now: Home's copy once a set is installed, the bundled file otherwise."""
    if os.path.dirname(os.path.abspath(path)) != os.path.abspath(bundled_dir):
        return path
    if not installed_sha(home_dir):
        return path
    candidate = os.path.join(home_dir, os.path.basename(path))
    return candidate if os.path.exists(candidate) else path


def sync(get, bundled_dir, home_dir):
    """Fetch the set Home recorded and swap it in whole. Returns a short result string, never raises.

    The fetch, the checks, the reuse of unchanged files and the swap are the shared ones (maipai_bot_host.speech.recorded_set.sync).
    This file maps Home's dashed ids to this robot's own ids and files, wants every bundled line Home recorded (the outage and battery
    variants are optional), and takes Home's `move-` lines and its `alarm-` lines (safety_alarm.py) too."""
    from maipai_bot_host.speech import recorded_set

    def entries(clips):
        by_home_id = {c["id"]: c for c in clips}
        with open(os.path.join(bundled_dir, "manifest.json")) as f:
            wanted = json.load(f)["clips"]
        missing = [c["id"] for c in wanted if home_id(c["id"]) not in by_home_id and not clip_rules.VARIANT.match(c["id"])]
        if missing:
            return f"incomplete: Home has not recorded {missing[0]} yet"
        wanted = [c for c in wanted if home_id(c["id"]) in by_home_id]
        taken = {c["file"] for c in wanted}
        out = [{"id": c["id"], "file": c["file"], "clip": by_home_id[home_id(c["id"])]} for c in wanted]
        out += [{"id": c["id"], "file": f"{c['id']}.wav", "clip": c} for c in clips
                if c["id"].startswith(("move-", "alarm-")) and re.fullmatch(r"[a-z0-9-]+", c["id"]) and f"{c['id']}.wav" not in taken]
        return out

    def checked_get(path):
        try:
            return get(path)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise recorded_set.NotRecorded(path) from None
            raise

    def voice(clips):
        return {"engine": "maipai-home", "name": clips[0]["voice_id"]}

    return recorded_set.sync(checked_get, Path(home_dir), entries=entries, voice=voice)
