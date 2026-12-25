"""A spoken question opens the microphone (owner report 2026-12-25: the robot asked a question and did not listen).

Home's "listen" message goes through the shared client loop into this robot's real reply handler; the voice client says LISTEN
once the line has played out; the real kit then holds the conversation open. An announce that asks tells Home what was said and
opens a conversation. The kit, the voice client and the shared client are the real classes; only the socket, the audio
position and the pipe to the client process are stand-ins.
"""
import asyncio
import json
import os
import sys
import types

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import agent_service  # noqa: E402
import home_client  # noqa: E402
import reply_listen  # noqa: E402
from maipai_bot_host.presence.room_survey import Trigger  # noqa: E402
from maipai_bot_host.speech import duplex_wire  # noqa: E402
from maipai_bot_host.speech.duplex import DuplexClient  # noqa: E402

QUESTION = "Dinner is ready. Are you coming?"


class Socket:
    """Frames Home sends, one per read; `between` runs after each, as time passing on the robot."""

    def __init__(self, frames, between=lambda index: None):
        self.frames, self.between, self.sent = frames, between, []

    def __aiter__(self):
        return self._go()

    async def _go(self):
        for index, frame in enumerate(self.frames):
            yield json.dumps(frame)
            self.between(index)
            await asyncio.sleep(0.03)
        await asyncio.sleep(0.3)

    async def send(self, data):
        self.sent.append(json.loads(data))


class Audio:
    """The played-position tracker's two answers the handler reads."""

    def __init__(self):
        self.playing, self.generation = False, 0

    def start(self, generation):
        self.generation, self.playing = generation, True

    def drained(self):
        return not self.playing

    def position_ms(self):
        return 0

    def push(self, data):
        pass

    def flush(self, fade_ms):
        self.playing = False


def heard_by_the_kit(monkeypatch, frames, between=lambda index, audio: None):
    """Run Home's frames through the shared client loop and this robot's handler; return the lines the client printed."""
    lines = []
    monkeypatch.setattr(home_client, "emit", lines.append)
    voice = home_client.HomeVoice()
    monkeypatch.setattr(voice.body, "state", lambda value: None)
    audio = Audio()
    handler = voice.reply_handler(None, audio, home_client.IdleClock(600))
    socket = Socket(frames, lambda index: between(index, audio))
    handler.socket = socket

    async def run():
        await DuplexClient._listen(socket, handler)
        await asyncio.sleep(0.4)

    asyncio.run(run())
    return [line for line in lines if line.startswith("LISTEN")], lines


def test_home_listen_message_reaches_the_kit_only_after_the_line_has_played(monkeypatch):
    seen_while_playing = []

    def between(index, audio):
        if index == 0:
            audio.playing = True            # the reply's audio is still coming out of the speaker
        if index == 2:
            seen_while_playing.append(True)
            audio.playing = False           # the last word is out

    frames = [{"type": "audio", "generation": 1}, duplex_wire.reply_window(15), {"type": "state", "value": "listening"}]
    listens, lines = heard_by_the_kit(monkeypatch, frames, between)
    assert listens == ["LISTEN 15"]
    assert lines.index("LISTEN 15") > lines.index("STATE listening")        # not before Home had sent it all
    assert seen_while_playing == [True]


def test_a_reply_that_asks_nothing_prints_no_listen(monkeypatch):
    listens, _ = heard_by_the_kit(monkeypatch, [{"type": "audio", "generation": 1}, {"type": "state", "value": "listening"}],
                                  lambda index, audio: setattr(audio, "playing", False))
    assert listens == []


def companion(monkeypatch):
    """The real kit object with the real Home voice wrapper; the pipe to the client process records what was written."""
    c = agent_service.Companion.__new__(agent_service.Companion)
    c.home = agent_service.HomeVoice(events=None)
    c.said = []
    monkeypatch.setattr(c.home, "_say", c.said.append)
    c.handling = types.SimpleNamespace(handled=False, _was_holding=False)
    c.app_running, c.last_talk, c.busy, c.local, c.home_gone = True, 0.0, None, None, False
    c.stop_listener = lambda: None
    c.woken = []
    monkeypatch.setattr(c, "_wake_home", lambda why: (c.woken.append(why), c.home.wake())[0])
    return c


def test_the_kit_holds_the_conversation_open_until_the_window_closes(monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(agent_service.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(agent_service, "SURVEY", True)
    c = companion(monkeypatch)
    c.survey = Trigger(settle_s=0.0, quiet_s=0.0)
    c.survey.note_held(clock[0] - 5, True)
    c.survey.note_held(clock[0] - 4, False)           # set down: a look-around is due
    started = []
    monkeypatch.setattr(c, "_run", lambda fn, *args: started.append(args[0]))

    assert not c.reply_waiting()
    assert c.reply_expected("15")
    clock[0] += 14.0
    assert c.reply_waiting() and c.last_talk == clock[0]          # the idle clock is kept fresh: no auto-sleep, no rest
    assert c.survey_tick(clock[0], False) is False and started == []     # a look-around would close the conversation
    clock[0] += 2.0
    assert not c.reply_waiting()
    assert c.survey_tick(clock[0], False) is True and started == ["set_down"]


def test_the_persons_answer_ends_the_wait_and_a_bad_line_opens_nothing(monkeypatch):
    c = companion(monkeypatch)
    assert not c.reply_expected("soon") and not c.reply_waiting()
    c.reply_expected("15")
    assert c.reply_waiting()
    c.reply_answered()
    assert not c.reply_waiting()


def test_an_announce_that_asks_tells_home_and_opens_a_conversation(monkeypatch):
    monkeypatch.setattr(agent_service.announce, "run", lambda text, urgent, **kw: True)
    monkeypatch.setitem(agent_service.AGENT_STATE, "asleep", False)
    c = companion(monkeypatch)
    assert c.home_command("announce", {"text": QUESTION})["result"] == "said"
    assert c.woken == ["question asked"]
    assert c.said[0] == reply_listen.said_command(QUESTION) and c.said[1].startswith("wake")     # said first: the hello carries it
    assert c.reply_waiting()


def test_an_announce_that_asks_nothing_opens_nothing(monkeypatch):
    monkeypatch.setattr(agent_service.announce, "run", lambda text, urgent, **kw: True)
    monkeypatch.setitem(agent_service.AGENT_STATE, "asleep", False)
    c = companion(monkeypatch)
    assert c.home_command("announce", {"text": "Dinner is ready."})["result"] == "said"
    assert c.woken == [] and c.said == [] and not c.reply_waiting()


def test_an_announce_in_an_open_conversation_tells_home_without_a_second_wake(monkeypatch):
    monkeypatch.setattr(agent_service.announce, "run", lambda text, urgent, **kw: True)
    monkeypatch.setitem(agent_service.AGENT_STATE, "asleep", False)
    c = companion(monkeypatch)
    c.home.active = True
    c.home_command("announce", {"text": QUESTION})
    assert c.woken == [] and c.said == [reply_listen.said_command(QUESTION)] and c.reply_waiting()


def test_the_voice_client_tells_home_now_in_a_session_and_in_the_hello_otherwise():
    voice = home_client.HomeVoice()
    text = reply_listen.said_text(reply_listen.said_command(QUESTION))
    assert text == QUESTION
    assert asyncio.run(voice.tell_said(text)) is False and voice.said == QUESTION        # no session: kept for the hello
    voice.said = None
    socket = Socket([])
    voice.live_client = types.SimpleNamespace(socket=socket)
    assert asyncio.run(voice.tell_said(text)) is True and voice.said is None
    assert duplex_wire.parse_robot_message(json.dumps(socket.sent[0])) == {"type": "said", "text": QUESTION}
    assert reply_listen.said_text("said not json") is None


def test_a_session_that_is_still_opening_gets_the_line_once_its_socket_is_up():
    voice = home_client.HomeVoice()
    socket = Socket([])
    voice.live_client = types.SimpleNamespace(socket=None)

    async def run():
        task = asyncio.ensure_future(voice.tell_said(QUESTION))
        await asyncio.sleep(0.25)
        voice.live_client.socket = socket          # Home answered: the session is up
        return await task

    assert asyncio.run(run()) is True and voice.said is None
    assert socket.sent == [duplex_wire.said(QUESTION)]
