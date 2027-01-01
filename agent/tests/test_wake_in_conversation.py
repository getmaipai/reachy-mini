"""A wake word said while a conversation is open is a wake.

Owner, 2027-01-01: the robot reconnected to Home by itself after Home restarted, which opened a conversation nobody asked
for. In an open conversation the kit stopped its wake word listener and left the name to Home's reading of the words. The
owner said "Hey Reachy, turn on the light" twice; Home did not see the name and set both aside. The robot's own detector
never ran, so nothing told Home a person had just called the robot.
"""
import asyncio
import types

import agent_service
import home_client


class Home:
    def __init__(self):
        self.active, self.woke_by, self.said = True, None, []

    def wake(self, since=None, bearing=None):
        self.active = True
        self.said.append(("wake", self.woke_by, bearing))
        self.woke_by = None


def companion(monkeypatch, logged):
    comp = agent_service.Companion.__new__(agent_service.Companion)
    comp.home, comp.cooldown, comp.voice_state, comp.heard_at = Home(), 0.0, "listening", 0.0
    comp.looking, comp.soft_until, comp.taking_overheard = False, 0.0, False
    comp.last_talk = 0.0
    comp.stats = lambda: types.SimpleNamespace(wake=lambda: None, ignored=lambda *a: None)
    monkeypatch.setattr(agent_service, "log", logged.append)
    monkeypatch.setattr(agent_service.BEARINGS, "at_wake", lambda at: 14.0)
    return comp


def test_the_listener_stays_on_while_a_home_conversation_is_open(monkeypatch):
    comp = companion(monkeypatch, [])
    assert comp.listener_may_stop() is False          # the wake word is never left to Home's reading of the words alone
    comp.home.active = False
    assert comp.listener_may_stop() is True


def test_a_wake_word_in_an_open_conversation_wakes_home_again(monkeypatch):
    logged = []
    comp = companion(monkeypatch, logged)
    assert comp.wake_in_conversation("WAKE 0.91", 100.0) is True
    assert comp.home.said == [("wake", "wake_word", 14.0)]      # Home is told a person woke the robot, and from where
    assert comp.cooldown == 115.0
    assert any("during a conversation" in line for line in logged)


def test_the_robots_own_voice_and_a_wake_just_taken_do_not_wake_it_again(monkeypatch):
    comp = companion(monkeypatch, [])
    comp.voice_state = "speaking"                     # its own voice saying a name is not a person calling it
    assert comp.wake_in_conversation("WAKE 0.91", 100.0) is True and comp.home.said == []
    comp.voice_state, comp.cooldown = "listening", 110.0
    assert comp.wake_in_conversation("WAKE 0.91", 100.0) is True and comp.home.said == []
    comp.home.active = False                          # no conversation: the ordinary wake path takes it
    assert comp.wake_in_conversation("WAKE 0.91", 200.0) is False


def test_the_client_restarts_its_session_for_a_wake_word_and_reports_no_closed_conversation(monkeypatch):
    """The kit would take a CLOSED line for a lost Home and start reconnecting. A session ended to make room for a wake
    word says nothing: the new session's own lines follow."""
    said = []
    monkeypatch.setattr(home_client, "emit", said.append)

    class Voice:
        rewaking = False
        sleep_reason = ""
        sleep_requested = asyncio.Event()

        async def session(self, woke_at):
            await asyncio.sleep(60)

    async def run():
        voice = Voice()
        task = asyncio.create_task(home_client.HomeVoice.run_session(voice, 0.0))
        await asyncio.sleep(0)
        await home_client.end_for_wake(voice, task)
        assert task.done() and voice.rewaking is False

    asyncio.run(run())
    assert said == []
