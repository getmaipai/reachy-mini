"""Care mood on this robot: only the counting. The rule and the record are commons `maipai_bot_host.care_mood` (capability care_mood);
Home sets the rule (robot.mood.*) and explains the mood in the companion's own words.

The robot counts two kinds of care: a pat (the antenna touch that wakes it) and a conversation (when the rule says one counts).
It keeps only the day of the last care and the rule in one small file, because the touch is read by the agent and the conversation by
the voice client, two processes; each call reads the file first. Nothing else about a person is kept."""
import datetime
import json
import os
import tempfile

from maipai_bot_host import care_mood

PATH = os.environ.get("AGENT_MOOD_FILE", os.path.join(os.path.expanduser("~"), "maipai-agent", "mood.json"))
KEYS = (care_mood.KEY_ON, care_mood.KEY_DAYS, care_mood.KEY_BELOW_PLAIN, care_mood.KEY_TALK)


class CareMood:
    def __init__(self, path=None, today=datetime.date.today):
        self.path, self.today = path or PATH, today
        self.rule, self.last_day, self.last_care = care_mood.Rule(), None, None
        self._load()

    def _load(self):
        try:
            with open(self.path) as f:
                data = json.load(f)
            self.rule = care_mood.Rule.from_settings(data.get("rule"))
            day = data.get("last_day")
            self.last_day = datetime.date.fromisoformat(day) if isinstance(day, str) else None
            self.last_care = data.get("last_care")
        except (OSError, ValueError, AttributeError, TypeError):
            self.rule, self.last_day, self.last_care = care_mood.Rule(), None, None

    def _save(self):
        data = {"rule": {care_mood.KEY_ON: self.rule.enabled, care_mood.KEY_DAYS: self.rule.sad_after_days,
                         care_mood.KEY_BELOW_PLAIN: self.rule.below_plain, care_mood.KEY_TALK: self.rule.care_from_talk},
                "last_day": self.last_day.isoformat() if self.last_day else None, "last_care": self.last_care}
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(self.path) or ".")
        with os.fdopen(fd, "w") as f:
            json.dump(data, f)
        os.replace(tmp, self.path)

    def settings(self, values):
        """Home's settings push. Only the mood keys it carries change; the rest of the rule stays."""
        if not isinstance(values, dict) or not any(k in values for k in KEYS):
            return
        self._load()
        merged = {care_mood.KEY_ON: self.rule.enabled, care_mood.KEY_DAYS: self.rule.sad_after_days,
                  care_mood.KEY_BELOW_PLAIN: self.rule.below_plain, care_mood.KEY_TALK: self.rule.care_from_talk}
        merged.update({k: values[k] for k in KEYS if k in values})
        self.rule = care_mood.Rule.from_settings(merged)
        self._save()

    def care(self, kind):
        """One act of care: "pet" or "talk". A conversation is ignored when the rule says it does not count."""
        self._load()
        if kind == "talk" and not self.rule.care_from_talk:
            return
        self.last_day, self.last_care = self.today(), kind
        self._save()

    def record(self):
        """The mood record (spec RobotState.mood) for the check-in."""
        self._load()
        days = (self.today() - self.last_day).days if self.last_day else None
        if days is not None and days < 0:
            days = None                      # the clock went backwards: not a day count
        return care_mood.state(self.rule, days, cared_well=days == 0, last_care=self.last_care)


DEFAULT = CareMood()
