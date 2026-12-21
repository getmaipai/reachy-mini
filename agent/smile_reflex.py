"""HUM-72 local smile gate. Classifier and cue are supplied by the body."""

import os
import time

MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "expression.onnx")
_KEYS = ("robot.perception.attributes", "robot.vision")
_known = {}


def wanted(values):
    """Home sends one changed setting at a time, so both are remembered here. None when this change is about neither."""
    if not isinstance(values, dict) or not any(key in values for key in _KEYS):
        return None
    _known.update({key: values[key] for key in _KEYS if key in values})
    # Home sends only settings somebody stored, so an unsaid camera setting is its default, continual.
    return _known.get(_KEYS[0]) is True and _known.get(_KEYS[1], "continual") == "continual"


def load(cue, path=MODEL_PATH):
    """The reflex, or None while no expression model is on this robot (none is pinned yet)."""
    if not os.path.isfile(path):
        return None
    try:
        import expression_model
        return SmileReflex(expression_model.load(path), cue)
    except (ImportError, OSError, ValueError):
        return None


class SmileReflex:
    """Run a supplied expression classifier at most twice per second."""

    def __init__(self, classify, cue, clock=time.monotonic):
        self.classify = classify
        self.cue = cue
        self.clock = clock
        self.last_check = float("-inf")
        self.last_smile = float("-inf")
        self.previous_smiling = False
        self.count = 0

    def observe(self, crop, *, enabled, held=False, lying=False, asleep=False):
        now = self.clock()
        if not enabled or held or lying or asleep or crop is None:
            self.previous_smiling = False
            return False
        if now - self.last_check < 0.5:
            return False
        self.last_check = now
        try:
            smiling = bool(self.classify(crop))
        finally:
            del crop
        returned = smiling and self.previous_smiling and now - self.last_smile >= 60.0
        self.previous_smiling = smiling
        if returned:
            self.last_smile = now
            self.count += 1
            self.cue()
        return returned
