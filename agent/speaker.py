"""The one owner of the speaker on this robot: only the lease file and the sink. The priority policy (safety lines beat Home speech
beat cues; a carry line cuts in) is commons `maipai_bot_host.speech.speaker_lease`.

Home's voice runs in its own process (home_client.py), so the lease is a file shared by both: AGENT_SPEAKER_LEASE names it. The sound
itself is played by the `fn` each caller hands to `Speaker.play` (sound_out.py, the aplay player)."""
import os

from maipai_bot_host.speech import speaker_lease as _shared
from maipai_bot_host.speech.speaker_lease import (  # noqa: F401  (the kit and its tests read these here)
    CUT_IN,
    CUT_IN_WAIT_S,
    HOME,
    OTHER,
    SAFETY,
    SAFETY_WAIT_S,
    Lease,
    _alive,
)

PATH = os.environ.get("AGENT_SPEAKER_LEASE", "/tmp/maipai-speaker.json")


class Speaker(_shared.Speaker):
    def __init__(self, path=None, **kw):
        super().__init__(path or PATH, **kw)


DEFAULT = Speaker()
