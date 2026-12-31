"""Home's settings arrive in the kit's process; the body runs in the voice client's. They must cross the pipe.

Found on the robot 2026-12-21: look to wake showed on in Home while the camera helper had AGENT_WAKE_STARE=0.
"""
import io
import json
import os
import subprocess
import sys
import types

import agent_service
import home_client


class Pipe(io.StringIO):
    def lines(self):
        return self.getvalue().splitlines()


def voice_with_pipe():
    voice = agent_service.HomeVoice(events=None)
    voice.proc = types.SimpleNamespace(stdin=Pipe(), poll=lambda: None)
    return voice


def test_look_to_wake_from_home_reaches_the_voice_client(monkeypatch):
    for name, value in (("stare", (False, "medium")), ("camera_off", False)):
        monkeypatch.setattr(home_client.BodyFeatures, name, value)
    monkeypatch.delenv("AGENT_WAKE_STARE", raising=False)
    voice = voice_with_pipe()
    agent_service.Companion.stare_settings(types.SimpleNamespace(home=voice), {"robot.wake.stare": True})
    sent = voice.proc.stdin.lines()
    assert len(sent) == 1 and sent[0].startswith("features ")

    monkeypatch.setattr(home_client.BodyFeatures, "stare", (False, "medium"))   # the other process knows nothing yet
    body = home_client.BodyFeatures(enabled=False)
    home_client.apply_features(body, json.loads(sent[0][len("features "):]))
    assert home_client.BodyFeatures.stare == (True, "medium")


def test_a_restarted_client_is_told_again(monkeypatch, tmp_path):
    voice = voice_with_pipe()
    voice.features({"hand_gestures": True})
    started = Pipe()
    monkeypatch.setattr(agent_service.subprocess, "Popen",
                        lambda *args, **kwargs: types.SimpleNamespace(stdin=started, stdout=iter(()), poll=lambda: None))
    monkeypatch.setattr(agent_service, "KIT", str(tmp_path))
    monkeypatch.setattr(voice, "_read", lambda proc: None)
    voice.proc = None
    voice.start()
    assert started.lines() == ['features {"hand_gestures": true}']


def test_plan_f21_the_supervisor_does_not_load_numpy():
    """A fresh process: importing the supervisor and applying Home's settings must not pull in numpy (heat and memory)."""
    code = (
        "import io, sys, types, conftest, agent_service\n"
        "voice = agent_service.HomeVoice(events=None)\n"
        "voice.proc = types.SimpleNamespace(stdin=io.StringIO(), poll=lambda: None)\n"
        "agent_service.Companion.stare_settings(types.SimpleNamespace(home=voice), {'robot.wake.stare': True})\n"
        "assert voice.proc.stdin.getvalue().startswith('features ')\n"
        "print('numpy' in sys.modules)\n"
    )
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path))
    result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().splitlines()[-1] == "False"
