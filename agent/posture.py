"""What MaiPai Home last said about how this robot should sit: the settings it keeps across a restart.

They are stored beside the kit (posture.json), so a robot that restarts, or starts while Home is off, keeps what it was told.
A setting Home never sent keeps its default, so an older Home changes nothing. A stored or sent mute that cannot be read
counts as muted: the robot never opens its microphone on a guess.
"""
import datetime
import json
import os

MUTED_KEY = "robot.muted"
QUIET_KEY = "robot.quiet_until"
LIVELINESS_KEY = "robot.liveliness"
LEVELS = ("still", "calm", "lively")     # how much it moves on its own; calm is how it moves without the setting
FILE = "posture.json"


class Posture:
    def __init__(self, path, log=print):
        self.path, self.log = path, log
        self.muted, self.quiet_until, self.liveliness = False, "", "calm"
        try:
            with open(path, encoding="utf-8") as handle:
                stored = json.load(handle)
            if not isinstance(stored, dict):
                raise ValueError("not a table of settings")
        except FileNotFoundError:
            return
        except (OSError, ValueError) as ex:
            self.muted, self.quiet_until = True, "unreadable"
            log(f"cannot read {path} ({type(ex).__name__}), so the robot stays muted. Turn Muted off in the robot's settings in MaiPai Home.")
            return
        self._take(stored)

    def _take(self, values):
        if MUTED_KEY in values:
            self.muted = values[MUTED_KEY] is not False
        if QUIET_KEY in values:
            until = values[QUIET_KEY]
            self.quiet_until = until if isinstance(until, str) else "unreadable"
        if LIVELINESS_KEY in values:
            level = values[LIVELINESS_KEY]
            self.liveliness = level if level in LEVELS else "calm"

    def _stored(self):
        return {MUTED_KEY: self.muted, QUIET_KEY: self.quiet_until, LIVELINESS_KEY: self.liveliness}

    def quiet(self, now=None):
        """True while the robot was told not to speak first. A time it cannot read counts as quiet, never as free to talk."""
        if not self.quiet_until:
            return False
        try:
            end = datetime.datetime.fromisoformat(self.quiet_until.replace("Z", "+00:00"))
            return (now or datetime.datetime.now(datetime.timezone.utc)) < end
        except (ValueError, TypeError):
            return True

    def apply(self, values):
        """Take the settings Home sent and keep them. A key that is not there stays as it was. The names that changed."""
        if not isinstance(values, dict):
            return set()
        before = self._stored()
        self._take(values)
        after = self._stored()
        changed = {key for key in after if after[key] != before.get(key)}
        if changed or any(key in values for key in after):
            self._save(after)
        return changed

    def _save(self, stored):
        temp = self.path + ".tmp"
        try:
            with open(temp, "w", encoding="utf-8") as handle:
                json.dump(stored, handle)
            os.replace(temp, self.path)
        except OSError as ex:
            self.log(f"could not save {self.path} ({type(ex).__name__}): the settings hold until a restart. Free some space on the robot.")
