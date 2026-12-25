"""A spoken question opens the microphone: this robot's side of the shared rule (maipai_bot_host.speech.reply_window).

Home decides that a reply is expected and says so on the voice wire; the voice client waits until the line has played to its
end and prints "LISTEN <seconds>"; the kit then holds the conversation open with `ReplyWindow` until the answer comes or the
window closes. An announce the robot says by itself is judged here with `expects_reply`, and Home is told what was said.
"""
import json

from maipai_bot_host.speech.reply_window import (  # noqa: F401  (the kit and its tests read these here)
    DEFAULT_SECONDS,
    ReplyWindow,
    clamp,
    expects_reply,
)

PLAYED_WAIT_S = 60.0        # the longest the client waits for a line to finish before it says LISTEN anyway
CONNECT_WAIT_S = 5.0        # the longest it waits for an opening session's socket before keeping the line for the next hello
SAID_FRESH_S = 20.0         # a line said longer ago than this is not put in a hello: nobody is answering it now


def listen_seconds(rest):
    """The seconds in a "LISTEN <seconds>" line from the voice client, or None when it carries no usable number."""
    try:
        return clamp(float(str(rest).strip()))
    except ValueError:
        return None


def said_command(text):
    """The line the kit writes to the voice client: the robot just said this by itself."""
    return "said " + json.dumps(" ".join(str(text).split()))


def said_text(command):
    """The text of a "said <json>" line, or None when it is not one."""
    try:
        text = json.loads(command[len("said "):])
    except ValueError:
        return None
    return text if isinstance(text, str) and text.strip() else None
