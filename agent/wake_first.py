"""WAKE-FIRST (owner rule, 2026-12-24): this body never speaks asleep.

`speak` is the one gate in the speech path. Anything that needs the robot to talk (an alert, a proactive line, an
announce, a reminder) goes through it: if the body is asleep it wakes first, confirms it is awake (head up, eyes open,
as the main loop reads the pose), then speaks. A wake that fails or never confirms means no speech and the result
`refused:wake_failed`. Quiet hours and the child and teen gates are decided in Home, before this: they decide WHETHER
to speak, this only decides that speaking implies awake. The one exception is `tucked` (carried or fallen): no wake motion, speech only.
"""
import time

POLL_S = 0.25


def speak(say, *, asleep, wake, tucked=lambda: False, wait_s=12.0, sleep=time.sleep, clock=time.monotonic, log=print):
    """Wake if asleep, confirm awake, then say(). Returns "said", "refused:wake_failed" or "refused:busy"."""
    try:
        carried = bool(tucked())
    except Exception:
        carried = True      # unsure: the safe answer is never to move
    # The one exception (owner rule, 2026-12-24): carried, or fallen asleep with the head tucked. It may speak with no wake
    # motion at all (no head raise, no motors), so it cannot tip over or strain a servo; the body stays tucked until set down.
    if asleep() and not carried:
        try:
            wake()
        except Exception as exc:
            log(f"wake before speech failed: {exc}")
            return "refused:wake_failed"
        end = clock() + wait_s
        while asleep():
            if clock() >= end:
                log(f"the body did not wake within {wait_s:g} s: not speaking")
                return "refused:wake_failed"
            sleep(POLL_S)
    return "said" if say() else "refused:busy"
