"""The sleep sound at a lower volume in MaiPai Home mode: only the daemon calls. The rule is commons speech/quiet_action.py.

Pollen's go_sleep.wav plays inside the daemon's goto_sleep move, which has no gain. The only control is the speaker volume, so the
kit lowers it to `gain` of the normal level just before the move and puts it back after the sound is over. Only the Home-mode
sleep path calls this; stock mode and every other sound are untouched. gain 1.0 changes nothing."""
from maipai_bot_host.speech.quiet_action import SOUND_S, clamp_gain, quiet_during  # noqa: F401  (the kit and its tests read these here)


def go_to_sleep(post, volume, gain, schedule=None):
    """Lower the volume to gain x volume, post goto_sleep, and restore the volume later. post(path, body=None) talks to the daemon."""
    quiet_during(lambda level: post("/api/volume/set", {"volume": level}), volume, gain,
                 lambda: post("/api/move/play/goto_sleep"), schedule)
