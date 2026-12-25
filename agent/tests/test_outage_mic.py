"""Home unreachable: the wake listener keeps the microphone. A retry takes it only after Home has answered.

Found in 48 h of a robot's log (2026-12-24): during a Home outage every retry stopped the wake listener and opened the microphone
for a connection that never came, so the robot heard its name 31 percent of the time."""
import asyncio
import sys
import types

import agent_service
import home_client
from maipai_bot_host.speech import duplex
from test_home_outage import DOWN, rig

ATTEMPT_FAILS_AFTER_S = 6.0      # the socket's open timeout on a dead link
STEP_S = 0.5


class Home:
    """The kit's voice client as the service sees it, with Home unreachable: every attempt fails after the open timeout."""

    def __init__(self):
        self.active = self.trying = False
        self.said = []

    def wake(self, since=None, bearing=None):
        self.active = True
        self.said.append("wake")

    def reconnect(self):
        self.trying = True
        self.said.append("reconnect")

    def mic(self):
        self.said.append("mic")

    def sleep(self):
        self.active = self.trying = False
        self.said.append("sleep")


def outage(monkeypatch, seconds):
    """Run the service through an outage. Returns the service, the share of the time the listener could hold the microphone,
    and what happened in order."""
    service, clock = rig(monkeypatch)
    service.home = Home()
    order = []
    monkeypatch.setattr(service, "stop_listener", lambda: order.append("stop_listener"))
    service._wake_and_chat("wake word")              # a person wakes it; Home is down
    service.home_closed(DOWN)
    del order[:]
    attempts_before = len(service.home.said)
    started, heard, steps = None, 0, 0
    asleep = False
    while steps * STEP_S < seconds:
        clock[0] += STEP_S
        steps += 1
        if service.reconnecting():
            service.reconnect_tick(asleep)
        if "sleep" in service.home.said:
            asleep = True                              # it gave up and lay down: the listener has the microphone
        if (service.home.active or service.home.trying) and started is None:
            started = clock[0]
        if started is not None and clock[0] - started >= ATTEMPT_FAILS_AFTER_S:
            started = None
            service.home_closed(DOWN)
        # the same rule tick() uses to give the wake listener the microphone
        waiting = asleep or not service.home.active
        heard += bool(waiting and not service.app_running)
    return service, heard / steps, order, service.home.said[attempts_before:]


def test_through_five_minutes_of_outage_the_listener_holds_the_microphone(monkeypatch):
    service, share, order, said = outage(monkeypatch, 300)
    assert "reconnect" in said, "the robot must keep trying to reach Home"
    assert share >= 0.95, f"the wake listener held the microphone {share:.0%} of the outage"
    assert "stop_listener" not in order, "a retry stopped the wake listener before Home answered"
    assert "wake" not in said and "mic" not in said


def test_a_retry_takes_the_microphone_only_when_home_answered(monkeypatch):
    service, clock = rig(monkeypatch)
    service.home = Home()
    order = []
    monkeypatch.setattr(service, "stop_listener", lambda: order.append("stop_listener"))
    service._wake_and_chat("wake word")
    service.home_closed(DOWN)
    del order[:]
    clock[0] += 9
    service.reconnect_tick(asleep=False)
    assert service.home.said[-1] == "reconnect" and order == [] and not service.app_running and not service.home.active
    service.home.mic = lambda: order.append("mic")
    service.home_answered()
    assert order == ["stop_listener", "mic"] and service.home.active and not service.home.trying and service.app_running


def test_a_second_retry_is_not_sent_while_one_is_still_out(monkeypatch):
    service, clock = rig(monkeypatch)
    service.home = Home()
    service._wake_and_chat("wake word")
    service.home_closed(DOWN)
    clock[0] += 9
    service.reconnect_tick(asleep=False)
    clock[0] += 9
    service.reconnect_tick(asleep=False)
    assert service.home.said.count("reconnect") == 1
    service.home_closed(DOWN)
    assert not service.home.trying
    clock[0] += 9
    service.reconnect_tick(asleep=False)
    assert service.home.said.count("reconnect") == 2


def test_the_kit_wrapper_sends_reconnect_and_mic_and_knows_an_attempt_from_a_session():
    home = agent_service.HomeVoice.__new__(agent_service.HomeVoice)
    home.active = home.trying = False
    sent = []
    home._say = sent.append
    home.reconnect()
    assert sent == ["reconnect"] and home.trying and not home.active
    home.mic()
    assert sent == ["reconnect", "mic"]


# ---------------------------------------------------------------- the voice client


class Body:
    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        if name in ("listen_pose", "take_stare", "voice_guard"):
            raise AttributeError(name)
        return lambda *a, **k: self.calls.append(name)

    async def face_wake_voice(self):
        self.calls.append("face_wake_voice")


def client_rig(monkeypatch, run):
    order = []
    voice = home_client.HomeVoice.__new__(home_client.HomeVoice)
    voice.sleep_requested, voice.sleep_reason = asyncio.Event(), "quiet"
    voice.body = Body()
    voice.clip = types.SimpleNamespace(ask=lambda payload: False, reset=lambda: None, block=lambda block: None)
    voice.base, voice.cookie, voice.woke, voice.idle_seconds = "http://192.0.2.20:8787", None, None, 60.0
    voice.session_running = False
    voice.capture_cmd = [sys.executable, "-c", "import time; time.sleep(5)"]
    voice.playback_cmd = [sys.executable, "-c", "import sys; sys.stdin.read()"]
    voice.paired = lambda: True
    voice.check_in_soon = lambda: None

    async def no_overheard(socket):
        return None

    voice.send_overheard = no_overheard
    monkeypatch.setattr(home_client.HomeVoice, "_play", lambda self, player, playback, stop, body: None)
    monkeypatch.setattr(home_client.care_mood_unit, "DEFAULT", types.SimpleNamespace(care=lambda what: None))
    monkeypatch.setattr(home_client, "emit", lambda line: order.append(line.split()[0]))
    real = asyncio.create_subprocess_exec

    async def spawn(*cmd, **kw):
        order.append("capture")
        return await real(*cmd, **kw)

    monkeypatch.setattr(home_client.asyncio, "create_subprocess_exec", spawn)

    class Client:
        cookie = "session=abc"
        socket = object()

        async def run(self, mic, handler, player, *, hello=None, on_open=None, on_first_block=None, tasks=()):
            return await run(order, on_open)

    voice.duplex_client = lambda: Client()
    return voice, order


def test_a_reconnect_opens_the_microphone_only_after_home_answered_and_the_kit_let_it_go(monkeypatch):
    async def run(order, on_open):
        order.append("connected")
        await on_open()
        return "sleep"

    voice, order = client_rig(monkeypatch, run)

    async def go():
        voice.connect_first = True
        voice.mic_released = asyncio.Event()
        task = asyncio.create_task(voice.session(0.0))
        await asyncio.sleep(0.2)
        assert "ANSWERED" in order and "capture" not in order      # Home answered; the kit still holds the microphone
        voice.mic_released.set()                                    # the kit's "mic": the wake listener let go
        await task

    asyncio.run(go())
    assert [w for w in order if w in ("connected", "ANSWERED", "capture")] == ["connected", "ANSWERED", "capture"]


def test_a_reconnect_that_home_never_answers_never_opens_the_microphone(monkeypatch):
    async def run(order, on_open):
        raise duplex.DuplexFault("could not reach MaiPai Home at http://192.0.2.20:8787 (timed out); check that Home is on")

    voice, order = client_rig(monkeypatch, run)
    voice.connect_first = True
    voice.mic_released = asyncio.Event()
    try:
        asyncio.run(voice.session(0.0))
    except home_client.Fault as fault:
        assert "could not reach MaiPai Home" in str(fault)
    else:
        raise AssertionError("an unreachable Home must end the attempt with its plain reason")
    assert "capture" not in order and "ANSWERED" not in order


def test_a_persons_wake_still_listens_while_home_connects(monkeypatch):
    async def run(order, on_open):
        order.append("connected")
        await on_open()
        return "sleep"

    voice, order = client_rig(monkeypatch, run)
    voice.connect_first = False
    asyncio.run(voice.session(0.0))
    assert order.index("capture") < order.index("connected")       # the first words are kept


# ---------------------------------------------------------------- a wake during the outage


def test_a_wake_during_the_outage_reaches_the_local_commands_and_says_one_plain_line(monkeypatch):
    """Time, timer, volume and stop are answered on the robot, and the outage is said once, in plain words, with what happens next."""
    import datetime
    import json
    import os

    import local_commands

    service, clock = rig(monkeypatch)
    service.home = Home()
    level = [60]
    heard = []
    local = local_commands.LocalCommands(get_volume=lambda: level[0], set_volume=lambda v: level.__setitem__(0, v),
                                         clock=lambda: clock[0],
                                         wall_clock=lambda: datetime.datetime(2026, 5, 1, 14, 5).timestamp())
    monkeypatch.setattr(local, "warm", lambda: None)
    monkeypatch.setattr(local, "close", lambda: None)
    monkeypatch.setattr(local, "listen", lambda: heard.pop(0))
    service.local = local
    said = []
    monkeypatch.setattr(service, "say_clips", said.extend)
    service.home_status("away")                      # the check-in found Home gone; nobody was told yet

    for phrase, name in (("what time is it", "cmd.time_prefix"), ("timer", "cmd.timer_set"), ("louder", "cmd.louder")):
        heard.append(phrase)
        clock[0] += 20
        service._wake_and_chat("wake word")
        assert name in said, f"'{phrase}' was not answered on the robot while Home was away"
        assert service.reconnecting()                # it keeps trying in the background
    assert level[0] == 70 and not local.timer_due()
    assert said.count("brain.lost") == 1 and said[0] == "brain.lost"      # said once, before the first answer
    assert "wake" not in service.home.said           # a command is never sent to a Home that is not there
    clock[0] += 301
    assert local.timer_due()                         # the timer set during the outage rings
    heard.append("stop")
    service._wake_and_chat("wake word")
    assert "cmd.stopped" in said and "sleep" in service.home.said and not service.reconnecting()

    manifest = json.load(open(os.path.join(os.path.dirname(agent_service.__file__), "clips", "manifest.json")))
    lines = [clip["text"] for clip in manifest["clips"] if clip["id"].split(".")[:2] == ["brain", "lost"]]
    assert lines, "the outage line is missing from the installed pack"
    for line in lines:      # what is wrong, then what happens next
        assert any(w in line.lower() for w in ("can't reach", "can't connect", "lost my connection")), line
        assert any(w in line.lower() for w in ("keep trying", "give me a moment")), line
