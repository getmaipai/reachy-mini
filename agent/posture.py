"""What MaiPai Home last said about how this robot should sit: the settings it keeps across a restart.

They are stored beside the kit (posture.json), so a robot that restarts, or starts while Home is off, keeps what it was told.
A setting Home never sent keeps its default, so an older Home changes nothing. A stored or sent mute that cannot be read
counts as muted: the robot never opens its microphone on a guess.
"""
import json
import os

MUTED_KEY = "robot.muted"
FILE = "posture.json"


class Posture:
    def __init__(self, path, log=print):
        self.path, self.log = path, log
        self.muted = False
        try:
            with open(path, encoding="utf-8") as handle:
                stored = json.load(handle)
            if not isinstance(stored, dict):
                raise ValueError("not a table of settings")
        except FileNotFoundError:
            return
        except (OSError, ValueError) as ex:
            self.muted = True
            log(f"cannot read {path} ({type(ex).__name__}), so the robot stays muted. Turn Muted off in the robot's settings in MaiPai Home.")
            return
        self._take(stored)

    def _take(self, values):
        if MUTED_KEY in values:
            self.muted = values[MUTED_KEY] is not False

    def _stored(self):
        return {MUTED_KEY: self.muted}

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
