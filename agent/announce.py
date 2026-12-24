"""Home's `announce` command: speak a line in Home's voice for this robot (a notice, a weather alert, an arrival).

Home decides when to send one and writes the words; the robot fetches the speech from Home (/api/tts, its own voice) and plays
it. It waits while someone is talking or another sound has the speaker; an urgent line may cut in on a lower one.
"""
import io
import json
import os
import tempfile
import threading
import time
import urllib.error
import urllib.request
import wave

import speaker

TRY_S = 0.5
WAIT_S = 30.0               # after this a line that still cannot be said is dropped
MAX_S = 45.0
ACK_WAIT_S = 12.0           # an announce that is answered waits this long for the floor; Home waits 20 s for the answer


def fetch(session, text):
    """The wav for a line, from Home, signed in as this robot (blocking). A lapsed sign-in is renewed once."""
    import home_pair
    for attempt in (1, 2):
        cookie = session.cookie or session.sign_in()
        target = session.ports.base_for("voice")
        request = urllib.request.Request(f"{target}/api/tts", data=json.dumps({"text": text}).encode(), method="POST",
                                         headers={"Content-Type": "application/json", "Origin": target, "Cookie": cookie})
        try:
            with urllib.request.urlopen(request, timeout=30, context=home_pair.ssl_context()) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            if exc.code != 401 or attempt == 2:
                raise
            session.cookie = None


def seconds_of(data):
    """How long a wav lasts, from its own bytes: a streamed wav may claim the wrong length in its header."""
    try:
        with wave.open(io.BytesIO(data)) as w:
            per_second = w.getframerate() * w.getnchannels() * w.getsampwidth()
    except (wave.Error, EOFError):
        return MAX_S
    return min(MAX_S, len(data) / float(per_second) + 0.3)


def say(text, urgent, fetch, sound, spk=None, talking=lambda: False, log=print, sleep=time.sleep, wait_s=WAIT_S):
    """Fetch the line and play it when the floor is free. sound(path, seconds) plays one file. True when it was said."""
    spk = spk or speaker.DEFAULT
    try:
        data = fetch(text)
    except Exception as exc:
        log(f"could not get the words to announce from MaiPai Home ({exc}); check that Home is on")
        return False
    seconds = seconds_of(data)
    with tempfile.NamedTemporaryFile(prefix="maipai-announce-", suffix=".wav", delete=False) as f:
        f.write(data)
    try:
        for _ in range(int(wait_s / TRY_S)):
            if not talking() and spk.play(speaker.CUT_IN if urgent else speaker.OTHER, "announce",
                                          lambda: sound(f.name, seconds), ttl=seconds + 6):
                return True
            sleep(TRY_S)
        log("an announcement from MaiPai Home was dropped: someone was talking or the speaker was busy for half a minute")
        return False
    finally:
        os.remove(f.name)


def run(text, urgent, **kw):
    """say() on the calling thread, so the command can be answered with what happened. True when it was said."""
    kw.setdefault("wait_s", ACK_WAIT_S)
    return say(text, urgent, **kw)


def start(text, urgent, **kw):
    """say() on its own thread, so the command is acknowledged at once."""
    threading.Thread(target=say, args=(text, urgent), kwargs=kw, daemon=True, name="announce").start()
