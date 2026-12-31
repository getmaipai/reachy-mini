"""Home's alarm command: a chime and Home's recorded alarm line, at the volume floor, until Home says the alarm is over."""
import inspect
import json
import os

import pytest

import agent_service
import home_clips
import safety_alarm
import speaker
from test_home_clips import FakeHome
from test_home_notify import companion

HERE = os.path.dirname(os.path.abspath(__file__))


def home_set(tmp_path, lines):
    """A set Home recorded, as recorded_set.sync leaves it: the wavs and a manifest with each line's text."""
    home_dir = tmp_path / "home-clips"
    home_dir.mkdir()
    for clip_id in lines:
        (home_dir / f"{clip_id}.wav").write_bytes(b"RIFF" + clip_id.encode())
    (home_dir / "manifest.json").write_text(json.dumps(
        {"clips": [{"id": i, "text": t, "file": f"{i}.wav", "sha256": ""} for i, t in lines.items()]}))
    return str(home_dir)


class Rig:
    def __init__(self, tmp_path, lines, level=40):
        self.played, self.stops, self.sent, self.looks, self.level, self.now = [], 0, [], [], level, 0.0
        self.alarm = safety_alarm.build(
            home_dir=home_set(tmp_path, lines), sounds_dir=str(tmp_path / "sounds"),
            play=lambda path: self.played.append(os.path.basename(path)), stop=self.stop,
            send=lambda frame: self.sent.append(frame) or True,
            get_volume=lambda: self.level, set_volume=lambda v: setattr(self, "level", v),
            present=self.looks.append, clock=lambda: self.now)

    def stop(self):
        self.stops += 1


def test_an_active_alarm_chimes_says_homes_lines_loud_and_ends_when_home_clears_it(tmp_path):
    rig = Rig(tmp_path, {"alarm-generic": "A home alarm is on.", "alarm-child": "Go and find a grown-up."})
    rig.alarm.handle_command({"alarm_id": "a1", "kind": "smoke", "area": "kitchen", "state": "active"})
    assert rig.played == ["alarm_chime.wav", "alarm-generic.wav", "alarm-child.wav"]
    assert rig.level == safety_alarm.VOLUME_FLOOR and rig.looks == [True]
    assert os.path.getsize(tmp_path / "sounds" / "alarm_chime.wav") > 1000
    rig.alarm.handle_command({"alarm_id": "a1", "state": "cleared"})
    assert rig.stops == 1 and rig.level == 40 and rig.looks == [True, False] and not rig.alarm.active


def test_the_line_that_names_the_area_is_said_instead_of_the_general_one(tmp_path):
    rig = Rig(tmp_path, {"alarm-generic": "A home alarm is on.", "alarm-smoke-1": "Smoke in the kitchen."})
    rig.alarm.handle_command({"alarm_id": "a1", "kind": "smoke", "area": "Kitchen", "state": "active"})
    assert rig.played == ["alarm_chime.wav", "alarm-smoke-1.wav"]


def test_with_no_line_from_home_the_chime_still_plays_and_a_lost_repeat_is_replayed(tmp_path):
    rig = Rig(tmp_path, {})
    rig.alarm.handle_command({"alarm_id": "a1", "state": "active"})
    assert rig.played == ["alarm_chime.wav"]
    rig.now = 29.0
    rig.alarm.tick()
    assert len(rig.played) == 1
    rig.now = 31.0                       # one and a half times the 20 s repeat with no word from Home
    rig.alarm.tick()
    assert rig.played == ["alarm_chime.wav", "alarm_chime.wav"]


def test_a_spoken_stop_is_one_acknowledgement_and_silences_nothing(tmp_path):
    rig = Rig(tmp_path, {})
    rig.alarm.handle_command({"alarm_id": "a1", "state": "active"})
    assert rig.alarm.on_spoken("stop") and not rig.alarm.on_spoken("stop")
    assert rig.sent == [{"type": "alarm_action", "alarm_id": "a1", "action": "acknowledge", "speaker_evidence": {}}]
    assert rig.alarm.active and rig.stops == 0


def test_the_agent_hands_homes_alarm_command_and_settings_to_the_controller():
    class Alarm:
        got, settings = [], []

        def handle_command(self, payload):
            if "alarm_id" not in payload:
                raise ValueError("alarm command needs an alarm_id")
            self.got.append(payload)

        def apply_settings(self, values):
            self.settings.append(values)

    c = companion()
    c.alarm = Alarm()
    assert c.home_command("alarm", {"alarm_id": "a1", "state": "active"}) == {"result": "ok"}
    assert Alarm.got == [{"alarm_id": "a1", "state": "active"}] and c.home.woke == 0
    assert c.home_command("alarm", {"state": "active"})["result"].startswith("refused")
    c.home_command("settings_changed", {"values": {"safety.alarm.repeat_seconds": 30}})
    assert Alarm.settings == [{"safety.alarm.repeat_seconds": 30}]


def test_the_agent_builds_its_controller_once_and_ticks_it():
    assert "safety_alarm.build(" in inspect.getsource(agent_service.Companion.alarm_controller)
    assert "self.alarm.tick()" in inspect.getsource(agent_service.Companion)
    assert "safety_alarm.ACTIVE" in inspect.getsource(agent_service)


def test_an_alarm_sound_takes_the_safety_place_on_the_speaker(monkeypatch, tmp_path):
    prios = []
    monkeypatch.setattr(agent_service.speaker.DEFAULT, "play", lambda prio, name, fn, ttl=10: prios.append(prio) or True)
    agent_service.play(safety_alarm.write_chime(str(tmp_path / "alarm_chime.wav")))
    agent_service.play(str(tmp_path / "alarm-generic.wav"))
    assert prios == [speaker.SAFETY, speaker.SAFETY]


def test_the_sync_keeps_homes_alarm_lines(tmp_path):
    home = FakeHome()
    for name, text in (("alarm-generic", "A home alarm is on."), ("alarm-child", "Go and find a grown-up.")):
        data = b"RIFF" + name.encode() * 8
        home.files[f"/api/devices/me/assets/clip:{name}"] = data
        home.bundle["clips"].append({"id": name, "text": text, "voice_id": "alba", "sha256": __import__("hashlib").sha256(data).hexdigest(),
                                     "bytes": len(data), "file": f"{name}.wav"})
    home.bundle["clips"].sort(key=lambda c: c["id"])
    home.bundle["bundle_sha256"] = __import__("hashlib").sha256("".join(c["sha256"] for c in home.bundle["clips"]).encode()).hexdigest()
    dest = str(tmp_path / "home-clips")
    assert home_clips.sync(home.get, os.path.join(os.path.dirname(HERE), "clips"), dest) == "updated"
    assert {line.id: line.text for line in safety_alarm.lines(dest)} == {
        "alarm-generic": "A home alarm is on.", "alarm-child": "Go and find a grown-up."}


def test_the_new_file_is_installed_and_checked_for_drift():
    root = os.path.dirname(os.path.dirname(HERE))
    assert os.path.isfile(os.path.join(root, "agent", "safety_alarm.py"))   # every file under agent/ ships (test_plan_f10_installer)
    assert "safety_alarm.py" in open(os.path.join(root, "scripts/robot-drift.sh")).read()


class FakeHead:
    def __init__(self):
        self.runs = []

    def run(self, source, move, **kw):
        self.runs.append((source, move()))


def test_the_alarm_pose_is_asked_of_the_one_head_owner_and_faces_front():
    head, posts = FakeHead(), []
    show = safety_alarm.presenter(head, lambda path, body: posts.append((path, body)), can_move=lambda: True)
    show(True)
    assert safety_alarm.ACTIVE.is_set()
    assert head.runs == [("alarm", (0.0, 0.0))]
    path, body = posts[0]
    assert path == "/api/move/goto"
    assert {body["head_pose"][k] for k in ("roll", "pitch", "yaw")} == {0}
    show(False)
    assert not safety_alarm.ACTIVE.is_set() and len(posts) == 1          # releasing moves nothing


def test_a_robot_that_cannot_move_keeps_the_eyes_and_skips_the_pose():
    head, posts = FakeHead(), []
    show = safety_alarm.presenter(head, lambda path, body: posts.append(path), can_move=lambda: False)
    show(True)
    assert safety_alarm.ACTIVE.is_set() and head.runs == [] and posts == []
    show(False)


def test_a_pose_that_fails_never_stops_the_alarm_look():
    def broken(path, body):
        raise OSError("daemon gone")

    show = safety_alarm.presenter(FakeHead(), broken, can_move=lambda: True)
    show(True)
    assert safety_alarm.ACTIVE.is_set()
    show(False)


def test_the_kit_builds_the_alarm_with_the_pose():
    import inspect

    import agent_service
    assert "safety_alarm.presenter(self.head, post" in inspect.getsource(agent_service.Companion.alarm_controller)


def test_the_pose_is_skipped_asleep_and_while_home_holds_the_head():
    import types

    import agent_service
    kit = agent_service.Companion.__new__(agent_service.Companion)
    kit.home, kit.last_asleep = None, False
    assert kit.alarm_can_move()
    kit.last_asleep = True
    assert not kit.alarm_can_move()
    kit.home, kit.last_asleep = types.SimpleNamespace(active=True), False
    assert not kit.alarm_can_move()
