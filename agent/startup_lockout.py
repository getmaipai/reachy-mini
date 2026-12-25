"""Keep Pollen's chat app from ever starting in a MaiPai mode (Home, Mini, your own AI).

Pollen's daemon starts its chat app by itself on an antenna touch and on the first wake after a restart. Its
touch detector also fired on our own wake lift (2026-12-18), so the app started, the kit stopped it, and the
stop threw the robot back to zero at full speed. The cure is to take the start away: the daemon's startup app
is cleared in every mode but stock, and the kit reads the antennas itself (TouchDetector) to wake from a touch.
"""
import time  # noqa: F401

from maipai_bot_host.presence.sleep_touch import SleepTouch


def lock_out(get, put, log):
    """Clear the daemon's startup app when one is set. get() and put(body) call /api/apps/startup-app. True when it cleared one."""
    try:
        current = (get() or {}).get("startup_app")
        if not current:
            return False
        put({"startup_app": None})
        log(f"cleared the daemon's startup app ({current}): in this mode the chat app never starts by itself")
        return True
    except Exception as ex:
        log(f"could not clear the daemon's startup app: {ex}. The kit stops the chat app when it starts.")
        return False


class TouchDetector(SleepTouch):
    """An antenna pushed away from where it rests while the robot sleeps: the shared rule (commons presence/sleep_touch.py), read from
    the kit's own polling of the daemon."""
