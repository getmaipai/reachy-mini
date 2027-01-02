"""Absolute Home aim commands and pose-bearing find pictures."""
import json
import os
import sys
import queue
import threading

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import home_body  # noqa: E402
import home_client  # noqa: E402
import motion_gate  # noqa: E402
from maipai_bot_host.aim import AimLimits, Pose, geometry_hello, parse_aim, picture_query  # noqa: E402


LIMITS = AimLimits(-motion_gate.YAW_LIMIT_DEG, motion_gate.YAW_LIMIT_DEG,
                   motion_gate.PITCH_MIN_DEG, motion_gate.PITCH_MAX_DEG,
                   home_body.FREE_MOVE_DEG_PER_S)


def test_aim_parser_clamps_angles_speed_and_hold_and_ignores_malformed():
    aim = parse_aim({"type": "command", "name": "aim", "aim_id": "f_1", "yaw_deg": 999,
                     "pitch_deg": -999, "max_deg_per_s": 999, "hold_s": 5000}, LIMITS)
    assert (aim.yaw_deg, aim.pitch_deg, aim.max_deg_per_s, aim.hold_s, aim.clamped) == (
        motion_gate.YAW_LIMIT_DEG, motion_gate.PITCH_MIN_DEG, home_body.FREE_MOVE_DEG_PER_S, 1800.0, True)
    assert parse_aim({"type": "command", "name": "aim", "aim_id": "bad id"}, LIMITS) is None
    assert parse_aim({"type": "command", "name": "aim", "aim_id": "ok", "yaw_deg": True}, LIMITS) is None


def test_aim_is_absolute_replaces_prior_plan_and_does_not_return():
    plan = home_body.CommandPlan()
    plan.look_by((10.0, -30.0), 20.0, 10.0, 30.0, now=100.0)
    plan.aim((25.0, -30.0), None, 0.0, 30.0, 0.0, now=101.0)
    last = (25.0, -30.0)
    steps = []
    while (step := plan.next(2000.0)) is not None:
        assert max(abs(step[0] - last[0]), abs(step[1] - last[1])) <= 60.0 + 1e-9
        steps.append(step)
        last = step[:2]
    assert steps and steps[-1][:2] == pytest.approx((25.0, 0.0))
    assert plan.next(5000.0) is None


def test_aim_held_is_immediate_empty_blocked_picture_and_never_moves(monkeypatch):
    assert picture_query("find", aim_id="a1", blocked="held") == "purpose=find&aim_id=a1&blocked=held"


def test_run_camera_posts_one_empty_find_when_motion_is_blocked(monkeypatch):
    posts = []
    stopping = threading.Event()
    requests = queue.Queue()
    requests.put((1, "a1", False, "held"))
    monkeypatch.setattr(home_body.home_ports, "HomePorts", lambda _base: type("Ports", (), {"base_for": lambda _self, _role: "http://home.example.com"})())
    monkeypatch.setattr(home_body.home_pair, "ssl_context", lambda: None)

    class Response:
        def close(self):
            stopping.set()

    def post(request, **_kwargs):
        posts.append(request)
        return Response()

    monkeypatch.setattr(home_body.urllib.request, "urlopen", post)
    home_body.run_camera(None, "http://home.example.com", "cookie", stopping,
                         find_requests=requests, find_wakeup=threading.Event(), find_generation=[1])
    assert len(posts) == 1
    assert posts[0].data == b""
    assert posts[0].full_url.endswith("purpose=find&aim_id=a1&blocked=held")


def test_pose_picture_query_and_geometry_hello():
    pose = Pose(12.3, -4.5, 9.0, True)
    assert picture_query("find", pose, "abc", True) == (
        "purpose=find&aim_id=abc&yaw=12.3&pitch=-4.5&body_yaw=9.0&settled=1&clamped=1")
    assert geometry_hello(75.0, 44.0, LIMITS)["geometry"]["yaw_max_deg"] == motion_gate.YAW_LIMIT_DEG


def test_mind_seen_is_watch_only_and_reports_summaries_and_boxes(monkeypatch):
    events = []
    watched = [False]
    monkeypatch.setattr(home_body.mind_tap, "_watch", lambda: watched[0])
    monkeypatch.setattr(home_body.mind_tap, "event", lambda lane, kind, summary, **kw: events.append((lane, kind, summary() if callable(summary) else summary, kw)))
    monkeypatch.setattr(home_body.mind_tap, "emit", lambda lane, kind, summary, **kw: events.append((lane, kind, summary() if callable(summary) else summary, kw)))
    payload = json.dumps({"seen": {"names": ["Rin"], "objects": [{"label": "cup", "count": 2, "uncertain": False,
                              "box": [.1, .2, .3, .4]}], "unknown": 1, "room": "kitchen"}})
    home_body._mind_seen(payload)
    assert not events
    assert home_body._scene_picture_query("purpose=scene") == "purpose=scene"
    watched[0] = True
    home_body._mind_seen(payload)
    assert [row[1] for row in events] == ["names", "objects", "room"]
    assert events[1][3]["boxes"][0]["label"] == "cup"
    assert home_body._scene_picture_query("purpose=scene") == "purpose=scene&mind=1"
    before = len(events)
    home_body._mind_seen('{"person":true}')
    home_body._mind_seen("bad json")
    assert len(events) == before


def test_home_client_forwards_aim_and_duplex_hello_contains_geometry(monkeypatch):
    voice = home_client.HomeVoice()
    calls = []
    voice.body = type("Body", (), {"command": lambda self, item: calls.append(item) or True})()
    payload = {"type": "command", "name": "aim", "command_id": "aim", "aim_id": "abc",
               "yaw_deg": 42, "pitch_deg": 0, "max_deg_per_s": 25, "hold_s": 30}
    assert voice.perform_command(payload) is True
    assert calls == [{"command": "aim", "aim_id": "abc", "yaw_deg": 42.0, "pitch_deg": 0.0,
                      "max_deg_per_s": 25.0, "hold_s": 30.0}]
    hello = home_client.geometry_hello_for_robot()
    assert hello["geometry"]["hfov_deg"] == 75.0 and hello["geometry"]["vfov_deg"] == 44.0


def test_run_camera_posts_the_picture_with_the_reached_pose(monkeypatch):
    posts = []
    stopping = threading.Event()
    requests = queue.Queue()
    requests.put((1, "a2", False, Pose(12.0, 0.0, 3.0, True)))
    monkeypatch.setattr(home_body.home_ports, "HomePorts", lambda _base: type("Ports", (), {"base_for": lambda _self, _role: "http://home.example.com"})())
    monkeypatch.setattr(home_body.home_pair, "ssl_context", lambda: None)

    class Response:
        def close(self):
            stopping.set()

    def post(request, **_kwargs):
        posts.append(request)
        return Response()

    camera = type("Camera", (), {"get_frame_jpeg": lambda _self: b"jpeg"})()
    monkeypatch.setattr(home_body.urllib.request, "urlopen", post)
    home_body.run_camera(camera, "http://home.example.com", "cookie", stopping,
                         find_requests=requests, find_generation=[1])
    assert [p.data for p in posts] == [b"jpeg"]
    assert posts[0].full_url.endswith("purpose=find&aim_id=a2&yaw=12.0&pitch=0.0&body_yaw=3.0&settled=1")


def test_an_aim_holds_on_the_way_there_and_for_hold_s_after():
    plan = home_body.CommandPlan()
    plan.aim((0.0, -30.0), 100.0, 0.0, 60.0, 30.0, now=0.0)
    assert plan.aim_held(100.0), "the hold covers the way there, however long it takes"
    plan.steps = []
    plan.arrived(now=5.0)
    assert plan.aim_held(34.0) and not plan.aim_held(35.0)
    plan.aim((0.0, -30.0), None, None, 60.0, 0.0, now=36.0)
    assert not plan.aim_held(36.0)


def test_a_face_bearing_uses_the_one_measured_camera_width():
    import math

    import home_client

    assert home_client.EVIDENCE_TAN_HALF_FOV == pytest.approx(math.tan(math.radians(home_client.CAMERA_HFOV_DEG / 2)))
