"""Canned clips for the moments the brain is down: pure rules, no audio and no network.

The kit asks `ClipRules.observe` once per tick with what it knows; the answer is a list of (clip id, eyes look) to play.
The clip pack (agent/clips) is rendered once on the computer with the Local Mini voice; nothing is synthesized on the robot.
Lines are said once per 5 minutes, never within 30 s of speech (an active conversation), and never while the brain is still getting ready at wake
(the soft ready pulse covers that).
"""
import json
import os
import random
import re

HERE = os.path.dirname(os.path.abspath(__file__))
LOST, BACK, RETRY, NO_REPLY = "brain.lost", "brain.back", "brain.retry", "error.generic"
LOOKS = {LOST: "STARTLE", RETRY: "STARTLE", NO_REPLY: "STARTLE", BACK: "ACK"}


def load_pack(directory=None):
    """The clip ids in the manifest, mapped to their wav paths."""
    directory = directory or os.path.join(HERE, "clips")
    with open(os.path.join(directory, "manifest.json")) as f:
        manifest = json.load(f)
    return {c["id"]: os.path.join(directory, c["file"]) for c in manifest["clips"]}

# The extra recordings of the outage lines, and what the offline commands say. A Home that has not recorded them yet is not
# an incomplete set.
VARIANT = re.compile(r"^(brain\.(lost|back|retry)\.\d+|battery\.low\.\d+|battery\.urgent(\.\d+)?|cmd\.\w+|char\.\d)$")


def variants(base, pack):
    """The line itself and its extra recordings, by id."""
    return [i for i in pack if i == base or (VARIANT.match(i) and i.startswith(base + "."))]


def pick_line(base, pack, home_dir, last=None, rng=random):
    """One recording of a line, never `last` when there is another. Once Home's set is installed only its recordings count, so the
    robot never switches voice between two lines."""
    found = variants(base, pack)
    if home_dir and os.path.exists(os.path.join(home_dir, "bundle.sha")):
        found = [i for i in found if os.path.exists(os.path.join(home_dir, os.path.basename(pack[i])))] or found[:1]
    return rng.choice([i for i in found if i != last] or found) if found else base


class ClipRules:
    def __init__(self, cooldown_s=300.0, after_speech_s=30.0, wake_grace_s=25.0, lost_grace_s=2.0, no_reply_s=15.0):
        self.cooldown_s, self.after_speech_s = cooldown_s, after_speech_s
        self.wake_grace_s, self.lost_grace_s, self.no_reply_s = wake_grace_s, lost_grace_s, no_reply_s
        self.said = {}              # clip id -> when it was last said
        self.reset()
        self.reported_turn = None   # the user turn already reported as unanswered

    def reset(self):
        self.started = None         # when the app was first seen running
        self.ever_connected = False
        self.down_since = None
        self.announced_down = False

    def _can_say(self, clip_id, now, speech_at):
        if speech_at is not None and 0 <= now - speech_at < self.after_speech_s:
            return False
        last = self.said.get(clip_id)
        return last is None or now - last >= self.cooldown_s

    def _say(self, clip_id, now):
        self.said[clip_id] = now
        return (clip_id, LOOKS.get(clip_id))

    def observe(self, now, app_running, connected, speech_at, user_at, audio_at):
        """now: seconds on any steady clock; connected: True, False, or None when the app does not answer."""
        if not app_running:
            self.reset()
            return []
        if self.started is None:
            self.started = now
        out = []
        if connected:
            self.ever_connected = True
            self.down_since = None
            if self.announced_down and self._can_say(BACK, now, speech_at):
                self.announced_down = False
                out.append(self._say(BACK, now))
            if user_at is not None and user_at != self.reported_turn and (audio_at is None or audio_at < user_at) \
                    and now - user_at >= self.no_reply_s and self._can_say(NO_REPLY, now, speech_at):
                self.reported_turn = user_at
                out.append(self._say(NO_REPLY, now))
            return out
        if self.down_since is None:
            self.down_since = now
        grace = self.lost_grace_s if self.ever_connected else self.wake_grace_s
        since = now - (self.down_since if self.ever_connected else self.started)
        if since < grace:
            return []
        clip = RETRY if self.announced_down else LOST
        if self._can_say(clip, now, speech_at) and (clip == LOST or now - self.said.get(LOST, now) >= self.cooldown_s):
            self.announced_down = True
            out.append(self._say(clip, now))
        return out
