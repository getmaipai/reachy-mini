"""Wake-first on this robot: only the seam. The rule (a body never speaks asleep) is commons `maipai_bot_host.presence.wake_first`.

`ReachyWakeFirst` answers the three questions the shared rule asks: is the body asleep, wake it, is it confirmed awake (as the main
loop reads the pose: head up, eyes open). `speak` keeps the call shape agent_service and its tests use and hands over to the shared rule.
StackChan has its own copy of the rule in its firmware-side host; its session replaces that with the same shared module.
"""
import time

from maipai_bot_host.presence import wake_first as _shared
from maipai_bot_host.presence.wake_first import POLL_S  # noqa: F401  (tests read it here)


class ReachyWakeFirst:
    """The seam: asleep() and wake() are the body's own; awake is confirmed when the main loop no longer reads it asleep."""

    def __init__(self, asleep, wake, awake_confirmed=None):
        self._asleep, self._wake = asleep, wake
        self._confirmed = awake_confirmed or (lambda: not self._asleep())

    def asleep(self):
        return bool(self._asleep())

    def wake(self):
        self._wake()

    def awake_confirmed(self):
        return bool(self._confirmed())


def speak(say, *, asleep, wake, tucked=lambda: False, wait_s=12.0, sleep=time.sleep, clock=time.monotonic, log=print):
    """Wake if asleep, confirm awake, then say(). Returns "said", "refused:wake_failed" or "refused:busy"."""
    return _shared.speak(say, ReachyWakeFirst(asleep, wake), tucked=tucked, wait_s=wait_s, sleep=sleep, clock=clock, log=log)
