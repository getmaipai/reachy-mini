"""Home's settings arrive in the kit's process; the body runs in the voice client's. They must cross the pipe.

Found on the robot 2026-12-21: look to wake showed on in Home while the camera helper had AGENT_WAKE_STARE=0.
"""
import io
import json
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
