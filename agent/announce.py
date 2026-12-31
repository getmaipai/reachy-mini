"""Home's `announce` command, Reachy's seam: speak a line in Home's voice (a notice, a weather alert, an arrival).

Waiting for the floor, urgent cut-in and the wav length are commons (maipai_bot_host.link.announce_speech, capability
announce_speech). This file holds what is Reachy's: fetching the speech from Home signed in as this robot, and the speaker.
"""
import json

import home_pair
import speaker
from maipai_bot_host.link import announce_speech as _shared
from maipai_bot_host.link.signed_request import signed_request
from maipai_bot_host.link.announce_speech import ACK_WAIT_S, MAX_S, TRY_S, WAIT_S, seconds_of  # noqa: F401  (the tests read these here)


def fetch(session, text):
    """The wav for a line, from Home, signed in as this robot (blocking). A lapsed sign-in is renewed once."""
    return signed_request(session, session.ports.base_for("voice"), "/api/tts", data=json.dumps({"text": text}).encode(), method="POST",
                          content_type="application/json", timeout=30, context=home_pair.ssl_context())[1]


def say(text, urgent, fetch, sound, spk=None, **kw):
    """The shared say() with this robot's speaker as the default lease. True when the line was said."""
    return _shared.say(text, urgent, fetch=fetch, sound=sound, spk=spk or speaker.DEFAULT, **kw)


def run(text, urgent, **kw):
    """say() on the calling thread, so the command can be answered with what happened. True when it was said."""
    kw.setdefault("wait_s", ACK_WAIT_S)
    return say(text, urgent, **kw)


def start(text, urgent, **kw):
    """say() on its own thread, so the command is acknowledged at once."""
    import threading
    threading.Thread(target=say, args=(text, urgent), kwargs=kw, daemon=True, name="announce").start()
