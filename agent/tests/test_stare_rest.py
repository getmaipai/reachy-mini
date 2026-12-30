"""Look to wake from idle: after a quiet spell the robot rests head up, conversation closed, watching for a held look."""
import pytest

import agent_service
import home_client
from test_home_mode import companion


@pytest.fixture(autouse=True)
def look_on(monkeypatch):
    monkeypatch.setattr(home_client.BodyFeatures, "stare", (True, "medium"))
    monkeypatch.setattr(home_client.BodyFeatures, "camera_off", False)


def rig(monkeypatch):
    events = []
    service = companion(monkeypatch, events)
    monkeypatch.setattr(service, "start_watcher", lambda: events.append(("watch", None)), raising=False)
    monkeypatch.setattr(service, "stop_watcher", lambda: events.append(("unwatch", None)), raising=False)
    monkeypatch.setattr(service, "_camera_back", lambda: None)
    service.home.active = True
    return service, events


def lowered(events):
    return ("post", "/api/move/play/goto_sleep") in events


def test_a_quiet_spell_rests_head_up_with_the_conversation_closed(monkeypatch):
    service, events = rig(monkeypatch)
    service._quiet("no one talked", 0.3)
    assert service.resting and not service.home.active and not lowered(events)


@pytest.mark.parametrize("stare,camera_off", [((False, "medium"), False), ((True, "medium"), True)])
def test_off_or_camera_off_sleeps_as_before(monkeypatch, stare, camera_off):
    service, events = rig(monkeypatch)
    monkeypatch.setattr(home_client.BodyFeatures, "stare", stare)
    monkeypatch.setattr(home_client.BodyFeatures, "camera_off", camera_off)
    service._quiet("no one talked", 0.3)
    assert not service.resting and lowered(events)


def test_a_held_look_wakes_quietly_without_the_head_lift(monkeypatch):
    service, events = rig(monkeypatch)
    service._quiet("no one talked", 0.3)
    del events[:]
    service.stare_seen()
    assert not service.resting and service.home.active and service.quiet_ready
    assert service.home.woke_by == "stare"
    assert events.index(("unwatch", None)) >= 0 and ("post", "/api/move/play/wake_up") not in events


def test_a_look_when_not_resting_does_nothing(monkeypatch):
    service, events = rig(monkeypatch)
    service.stare_seen()
    assert service.home.said == []


def test_resting_watches_and_ends_in_sleep_after_the_cap(monkeypatch):
    service, events = rig(monkeypatch)
    service._quiet("no one talked", 0.3)
    now = service.resting
    service.rest_tick(now + 1, asleep=False)
    assert ("watch", None) in events and not lowered(events)
    service.rest_tick(now + agent_service.STARE_REST_MIN * 60 + 1, asleep=False)
    assert not service.resting and lowered(events) and ("unwatch", None) in events


@pytest.mark.parametrize("change", ["switched_off", "camera_off", "asleep", "woken"])
def test_resting_ends_when_it_should(monkeypatch, change):
    service, events = rig(monkeypatch)
    service._quiet("no one talked", 0.3)
    now = service.resting
    if change == "switched_off":
        monkeypatch.setattr(home_client.BodyFeatures, "stare", (False, "medium"))
    if change == "camera_off":
        monkeypatch.setattr(home_client.BodyFeatures, "camera_off", True)
    if change == "woken":
        service.home.active = True
    service.rest_tick(now + 1, asleep=change == "asleep")
    assert not service.resting and ("unwatch", None) in events
    assert lowered(events) == (change in ("switched_off", "camera_off"))


def test_the_first_line_after_a_look_needs_no_name():
    assert agent_service.WOKE_BY["look"] == "stare"


def test_a_missing_detector_installs_itself_once(monkeypatch, tmp_path):
    import stare_feed

    started = []
    monkeypatch.setattr(stare_feed.os.path, "expanduser", lambda _path: str(tmp_path))
    monkeypatch.setattr(stare_feed.subprocess, "Popen", lambda argv, **_kw: started.append(argv))
    monkeypatch.setattr(stare_feed, "setup_started", False, raising=False)
    for _ in range(2):
        with pytest.raises(FileNotFoundError):
            stare_feed.default_worker()
    assert len(started) == 1 and started[0][0] == "bash" and started[0][1].endswith("stare-setup.sh")


def test_look_to_wake_waits_for_home_to_say(monkeypatch):
    """Home knows whose robot this is (RULES D1), so the robot keeps it off until told; agent.env 0 is a hard off."""
    import os
    import subprocess
    import sys
    import types

    code = "import sys; sys.path.insert(0,'.'); import home_client; print(home_client.BodyFeatures.stare[0])"
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for value, expected in ((None, "False"), ("", "False"), ("1", "True")):
        env = {k: v for k, v in os.environ.items() if k != "AGENT_WAKE_STARE"}
        if value is not None:
            env["AGENT_WAKE_STARE"] = value
        out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, cwd=here)
        assert out.stdout.strip() == expected, out.stderr
    fake = types.SimpleNamespace(home=None)
    monkeypatch.setattr(home_client.BodyFeatures, "stare", (False, "medium"))
    monkeypatch.setenv("AGENT_WAKE_STARE", "0")
    agent_service.Companion.stare_settings(fake, {"robot.wake.stare": True})
    assert home_client.BodyFeatures.stare[0] is False


def test_rest_watch_is_thermally_paced_and_hot_rest_sleeps(monkeypatch):
    """H3."""
    import thermal_shed

    class Shed:
        vision_hz = 2.0
        idle_still = False

    shed = Shed()
    from maipai_bot_host.presence.thermal import ThermalMonitor
    sampler = type("Sampler", (), {"read": lambda self: (71.0, False)})()
    monkeypatch.setattr(thermal_shed, "SHED", thermal_shed.ThermalShed(sampler, monitor=ThermalMonitor(sampler, interval_s=0.0)))
    import stare_feed
    feed = stare_feed.StareFeed(lambda: None, lambda: None, lambda: None, lambda: True)
    assert feed.every(0.0) >= 0.5
    monkeypatch.setattr(thermal_shed, "SHED", shed)

    service, events = rig(monkeypatch)
    service._quiet("no one talked", 0.3)
    shed.idle_still = True
    service.rest_tick(service.resting + 1, asleep=False)
    assert lowered(events)
    assert ("unwatch", None) in events


def test_hot_awake_quiet_time_shortens_before_sleep(monkeypatch):
    import thermal_shed

    class Shed:
        gestures_suspended = True
        idle_still = False
        motor_hot = False

    monkeypatch.setattr(thermal_shed, "SHED", Shed())
    assert agent_service.quiet_sleep_minutes() == agent_service.AUTO_SLEEP_MIN / 2
