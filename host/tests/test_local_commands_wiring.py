"""LINK-STATE-01 rung 1 on Reachy: time, timer, volume and stop answered on the robot, behind a switch."""

from __future__ import annotations

import threading
from types import SimpleNamespace

import pytest
from maipai_bot_host.link.commands import LocalCommand, route_phrase
from maipai_bot_host.link.store import PairingStore
from maipai_bot_host.run_loop import ConversationLoop
from maipai_bot_host.speech.turn_client import TurnClient, TurnLinkLost

from maipai_body import app as app_module
from maipai_body.app import _attach_local_commands, _build_link_stack
from maipai_body.measure.stand_in_hub import StandInHub
from tests.test_link_lifecycle import _result
from tests.test_link_lifecycle_ladder import _AddressClient

ON = {"MAIPAI_REACHY_LOCAL_COMMANDS": "1"}


class _Clock:
    now = 100.0

    def __call__(self):
        return self.now


class _Volume:
    level = 50

    def get_output_volume(self):
        return self.level

    def set_output_volume(self, level):
        self.level = level
        return level


class _Heard:
    window_s = 4.0

    def __init__(self, *phrases):
        self.phrases = list(phrases)

    def listen(self, capture, stop_event):
        return self.phrases.pop(0)


class _Speaker:
    def __init__(self):
        self.said = []

    def can_say(self, clip_ids):
        return True

    def say(self, clip_ids, *, stop_event=None):
        self.said.extend(clip_ids)
        return True


def _stack(tmp_path, env, clock=None):
    store = PairingStore(tmp_path / "pairing.json")
    store.save(_result().pairing)
    return _build_link_stack(
        store,
        _AddressClient(set()),
        discover=lambda timeout_s: None,
        sleep_after_s=600.0,
        clock=clock or _Clock(),
        environ=env,
    )


def test_the_switch_is_off_by_default(tmp_path):
    stack = _stack(tmp_path, {})
    _attach_local_commands(stack.offline, _Volume(), tmp_path)
    assert stack.offline.recognizer is None and stack.offline.router is None


def test_commands_change_the_body_volume_and_a_timer_finishes_with_the_hub_gone(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "_build_command_recognizer", lambda cache_dir: _Heard())
    clock, volume = _Clock(), _Volume()
    stack = _stack(tmp_path, ON, clock)
    _attach_local_commands(stack.offline, volume, tmp_path)
    stack.offline.speaker = _Speaker()
    stack.machine.link_lost("unreachable: ConnectTimeout")

    stack.offline.router.handle(LocalCommand.QUIETER)
    assert volume.level < 50
    stack.offline.router.handle(LocalCommand.TIMER)
    clock.now += 301
    stack.supervisor.step()
    assert stack.offline.speaker.said == ["cmd.timer_done"]


def test_stop_listening_is_ignored_without_a_way_to_say_listen_again(tmp_path, monkeypatch):
    heard = _Heard("stop listening", "what time is it")
    monkeypatch.setattr(app_module, "_build_command_recognizer", lambda cache_dir: heard)
    stack = _stack(tmp_path, ON)
    _attach_local_commands(stack.offline, _Volume(), tmp_path, environ={})
    assert stack.offline.recognizer.listen(None, None) is None
    assert route_phrase(stack.offline.recognizer.listen(None, None)) is LocalCommand.TIME


def test_a_missing_spotter_leaves_the_status_line(tmp_path, monkeypatch):
    def broken(cache_dir):
        raise RuntimeError("no sherpa-onnx")

    monkeypatch.setattr(app_module, "_build_command_recognizer", broken)
    stack = _stack(tmp_path, ON)
    _attach_local_commands(stack.offline, _Volume(), tmp_path)
    assert stack.offline.recognizer is None


def test_cutting_the_stand_in_hub_the_loop_still_answers_the_time(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "_build_command_recognizer", lambda cache_dir: _Heard("what time is it"))
    stack = _stack(tmp_path, ON)
    _attach_local_commands(stack.offline, _Volume(), tmp_path)
    replies = []
    loop = SimpleNamespace(
        _offline=stack.offline,
        _capture=None,
        _render_ambient=lambda primitive: None,
        _speak_reply=lambda reply, command, stop_event: replies.append(reply),
    )
    with StandInHub() as hub:
        hub.cut()
        with pytest.raises(TurnLinkLost):
            list(TurnClient(hub.http_url, "cookie").stream("hi"))
        stack.machine.link_lost("unreachable: reset")
        ConversationLoop._run_offline_command(loop, threading.Event())
    assert replies[0].clip_ids[0] == "cmd.time_prefix"
