"""The sleep sound at a lower volume in MaiPai Home mode.

Pollen's go_sleep.wav plays inside the daemon's goto_sleep move, which has no gain. The only control is the speaker volume, so the
kit lowers it to `gain` of the normal level just before the move and puts it back after the sound is over. Only the Home-mode
sleep path calls this; stock mode and every other sound are untouched. gain 1.0 changes nothing."""
import threading

SOUND_S = 6.0           # the sound plays at the start of a move of about 2 s plus a 2 s wait; restore after this long


def clamp_gain(value):
    try:
        gain = float(value)
    except (TypeError, ValueError):
        return 0.5
    return max(0.0, min(1.0, gain))


def go_to_sleep(post, volume, gain, schedule=None):
    """Lower the volume to gain x volume, post goto_sleep, and restore the volume later. post(path, body=None) talks to the daemon."""
    gain = clamp_gain(gain)
    if gain >= 1.0:
        post("/api/move/play/goto_sleep")
        return
    low = max(1, int(round(volume * gain)))
    schedule = schedule or (lambda seconds, fn: threading.Timer(seconds, fn).start())

    def restore():
        try:
            post("/api/volume/set", {"volume": int(volume)})
        except Exception:
            pass                    # the next wake sets the volume again anyway

    try:
        post("/api/volume/set", {"volume": low})
    except Exception:
        low = None                  # could not lower it: sleep at the normal volume rather than not at all
    try:
        post("/api/move/play/goto_sleep")
    finally:
        if low is not None:
            schedule(SOUND_S, restore)
