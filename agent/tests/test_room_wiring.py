"""The real paths of the room numbers, so that no step of the wiring can be lost: the service's wakes and event loop, and the
voice client's samples and command loop."""
import asyncio
import json
import sys
import threading
from unittest import mock

import pytest

import agent_service
import home_client
import room_file
from maipai_bot_host import identity
from maipai_bot_host.presence import room_talk_view
from test_home_mode import companion as waking_companion
from test_self_voice import poll_evidence
from test_wake_in_conversation import companion as talking_companion

BLOCK = {"talk_share": 0.4, "talk_through_wake": 1, "directions_deg": None, "background_dbfs": -52.5}


def real_home():
    home = agent_service.HomeVoice(None)
    home.said_lines = []
    home._say = home.said_lines.append
    return home


def told_room(home):
    words = [word for word in home.said_lines[-1].split() if word.startswith("room=")]
    return json.loads(words[0][5:]) if words else None


def test_a_wake_word_takes_the_numbers_to_the_client(monkeypatch):
    service = waking_companion(monkeypatch, [])
    service.home = real_home()
    service.heard_room = dict(BLOCK)
    service._wake_home("wake word")
    assert told_room(service.home) == BLOCK and service.heard_room is None


def test_a_wake_word_in_a_conversation_takes_the_numbers_too(monkeypatch):
    comp = talking_companion(monkeypatch, [])
    comp.home = real_home()
    comp.home.active = True
    comp.heard_room = dict(BLOCK)
    assert comp.wake_in_conversation("WAKE 0.91", 100.0) is True
    assert told_room(comp.home) == BLOCK and comp.heard_room is None


class Done(BaseException):
    pass


def run_service(monkeypatch, tmp_path, *events):
    """The real agent_service.main with the hardware stood in: the voice client's lines are handled by its own event loop."""
    comp = mock.MagicMock()
    comp.stock_tick.side_effect = Done
    comp.tick.return_value = None

    def home(queue):
        for word, rest in events:
            queue.put(("home", (word, rest)))
        client = mock.MagicMock()
        client.woke_at = 0.0
        return client

    monkeypatch.setenv("AGENT_BRAIN_MODE", "home")
    monkeypatch.setattr(agent_service, "BRAIN_MODE", "home")
    monkeypatch.setattr(agent_service, "KIT", str(tmp_path))
    monkeypatch.setattr(agent_service, "HomeVoice", home)
    monkeypatch.setattr(agent_service, "Companion", lambda: comp)
    monkeypatch.setattr(agent_service, "Eyes", mock.MagicMock)
    monkeypatch.setattr(agent_service, "threading", mock.MagicMock())
    monkeypatch.setattr(agent_service, "subprocess", mock.MagicMock())
    monkeypatch.setattr(agent_service, "handling_watch", mock.MagicMock())
    monkeypatch.setattr(agent_service, "AGENT", 0)
    monkeypatch.setattr(agent_service, "AGENT_DISCOVERY", 0)
    monkeypatch.setattr(agent_service, "CLIPS", 0)
    for name in ("log", "check_app_version", "make_sounds", "restore_wake_sound", "set_volume_later", "start_extras", "preload_lines",
                 "find_sensor", "get_json"):
        monkeypatch.setattr(agent_service, name, mock.MagicMock(return_value=None))
    import link_watchdog
    monkeypatch.setattr(link_watchdog, "start", lambda log: None)
    monkeypatch.setattr(room_file, "start", lambda: None)
    with pytest.raises(Done):
        agent_service.main()
    return [call for call in comp.mock_calls if call[0] in ("room_talk", "hearing_help")]


def test_the_service_loop_hands_on_what_the_client_says_and_a_new_client_starts_off(monkeypatch, tmp_path):
    got = run_service(monkeypatch, tmp_path, ("UP", "paired"), ("ROOMTALK", "on"), ("HEARINGHELP", "on screen"))
    assert got == [mock.call.room_talk(False), mock.call.room_talk(True), mock.call.hearing_help("on screen")]


def test_a_late_reading_after_the_hub_stopped_asking_writes_nothing(monkeypatch, tmp_path):
    monkeypatch.setattr(room_file, "ROOM_DIR", str(tmp_path / "shm"))
    service = agent_service.Companion.__new__(agent_service.Companion)
    service.listener = None
    service.room_talk(True)
    service.room_talk(False)
    service.show_room(BLOCK)          # the listener's reader had already passed its own check
    room_file.hearing(True, "screen")
    assert not (tmp_path / "shm" / "room.json").exists()


# The voice client.

def client_with_room(monkeypatch):
    monkeypatch.setattr(identity, "declared_capabilities", lambda: frozenset({"room_talk"}))
    voice = home_client.HomeVoice()
    voice.room = dict(BLOCK)
    voice.evidence = home_client.SourceEvidence()
    voice.evidence.hub_says("session_start", {"accepts": ["source_evidence_room"]})
    return voice


@pytest.mark.parametrize("own", [True, False])
def test_every_sample_of_the_conversation_carries_the_room(monkeypatch, own):
    sent = poll_evidence(client_with_room(monkeypatch), own=own)
    samples = [message["source"] for message in sent if message.get("type") == "evidence"]
    assert samples and all(sample["room"] == BLOCK for sample in samples)


def test_the_client_command_loop_reads_the_room_and_forwards_hearing_help(monkeypatch, capsys):
    monkeypatch.setattr(room_talk_view, "hub_said", room_talk_view.hub_said)
    seen, ran = [], threading.Event()

    async def run_session(self, woke_at):
        seen.append(self.room)
        room_talk_view.hub_said(True, "screen")
        ran.set()
        await asyncio.sleep(60)

    class Stdin:
        def __iter__(self):
            yield "wake by=wake_word room=" + json.dumps(BLOCK, separators=(",", ":")) + "\n"
            ran.wait(10)

    monkeypatch.setattr(home_client.HomeVoice, "run_session", run_session)
    monkeypatch.setattr(home_client.HomeVoice, "paired", lambda self: False)
    monkeypatch.setattr(sys, "stdin", Stdin())
    asyncio.run(asyncio.wait_for(home_client.main(), 30))
    assert seen == [BLOCK]
    assert "HEARINGHELP on screen" in capsys.readouterr().out.splitlines()


# Listening all the time was turned off at the hub: nothing is asked for any more.

@pytest.mark.parametrize("reason", ["ambient", "not_robot"])
def test_when_the_hub_turns_listening_off_the_tracker_stops_and_the_block_goes_at_once(monkeypatch, tmp_path, reason):
    monkeypatch.setattr(room_file, "ROOM_DIR", str(tmp_path / "shm"))
    service = agent_service.Companion.__new__(agent_service.Companion)
    service.listener = mock.MagicMock()
    service.listener.poll.return_value = None
    service.room_talk(True)
    service.show_room(BLOCK)
    service.heard_room = dict(BLOCK)
    service.hearing_help(f"off {reason}")
    held = json.loads((tmp_path / "shm" / "room.json").read_text())
    assert held.get("block") is None and held["hearing"] == [False, reason]
    assert service.listener.stdin.write.call_args_list[-1] == mock.call("room off\n")
    assert service.heard_room is None and not service.room_wanted
    service.show_room(BLOCK)                                # a late line from the listener brings nothing back
    assert json.loads((tmp_path / "shm" / "room.json").read_text()).get("block") is None
    service.room_talk(True)                                 # a later session_start asks again: the old "off" is not carried over
    service.show_room(BLOCK)
    held = json.loads((tmp_path / "shm" / "room.json").read_text())
    assert held["block"] == BLOCK and held["hearing"] is None
    service.room_talk(False)


def test_another_reason_for_off_changes_nothing(monkeypatch, tmp_path):
    monkeypatch.setattr(room_file, "ROOM_DIR", str(tmp_path / "shm"))
    service = agent_service.Companion.__new__(agent_service.Companion)
    service.listener = None
    service.room_talk(True)
    service.show_room(BLOCK)
    service.hearing_help("off quiet")
    assert service.room_wanted and json.loads((tmp_path / "shm" / "room.json").read_text())["block"] == BLOCK
    service.room_talk(False)


@pytest.mark.parametrize("reason", ["ambient", "not_robot"])
def test_after_the_off_message_the_next_sample_has_no_room_until_a_hub_asks_again(monkeypatch, capsys, reason):
    monkeypatch.setattr(room_talk_view, "hub_said", room_talk_view.hub_said)
    voice = client_with_room(monkeypatch)
    voice.room_told = True
    home_client.forward_hearing_help(voice)
    room_talk_view.hub_said(False, reason)
    assert voice.room is None and not voice.evidence.hub_room
    voice.room = dict(BLOCK)
    sent = poll_evidence(voice)
    samples = [message["source"] for message in sent if message.get("type") == "evidence"]
    assert samples and not any("room" in sample for sample in samples)
    capsys.readouterr()
    voice.hub_says("session_start", {"accepts": ["source_evidence_room"]})
    assert voice.evidence.hub_room and "ROOMTALK on" in capsys.readouterr().out.splitlines()
