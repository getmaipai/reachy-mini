"""The robot's pulse for MaiPai Home: one small record (spec RobotPulse), full when something changes, a keepalive otherwise.

The logic is shared (``maipai_bot_host.pulse``): what to send, when, the keepalive and the last gasp. This file only says what
this robot can tell about itself, and puts a record on Home's pulse route with the robot's own sign-in. Every reader is cheap
(a file or a value already in memory), because the pulse reads them every two seconds. This robot does not know which room it
is in and has no dock, so it sends no place.
"""

from maipai_bot_host import pulse as shared
from maipai_bot_host import pulse_seams
from maipai_bot_host.pulse_seams import health, link, posture, signal  # noqa: F401  (seams() and the tests read them here)

import home_report

WIRELESS = "/proc/net/wireless"


def power(record):
    """home_report.power_record as the pulse's power: this robot measures volts and no percent."""
    return pulse_seams.power(record, home_report.URGENT_VOLTS)


def _read(path):
    try:
        with open(path) as handle:
            return handle.read()
    except OSError:
        return ""


def seams(*, power_record, health_record, handling, asleep, talking, wireless=lambda: _read(WIRELESS)):
    """This robot's seams. ``handling`` returns the handling watch (or None when it is off)."""
    def seen():
        watch = handling()
        return getattr(watch, "_seen", None) if watch is not None else None

    def holding():
        return bool(getattr(handling(), "_was_holding", False))

    return shared.Seams(
        power=lambda: power(power_record()),
        posture=lambda: posture(seen(), holding()),
        activity=lambda: "asleep" if asleep() else "talking" if talking() else "awake",
        link=lambda: link(wireless()),
        health=lambda: health(health_record()),
    )


class Sender(pulse_seams.SignedSender):
    """The shared signed sender with this robot's certificate for Home."""

    def __init__(self, session, put=None, log=print):
        import home_pair
        super().__init__(session, put=put, log=log, context=home_pair.ssl_context)


def start(session, robot_seams, stop_event, version=None, thread=None, log=print):
    """Run the shared sender on its own thread. Returns it, so a shutdown path can call ``last_gasp``."""
    import threading
    sender = shared.PulseSender(shared.Pulse(robot_seams, version=version), Sender(session, log=log), stop_event)
    (thread or threading.Thread)(target=sender.run, daemon=True, name="home-pulse").start()
    return sender
