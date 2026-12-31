import pytest
"""Home brain option: the wake word starts the resident Home voice client, never Pollen's chat app."""
import pathlib
import subprocess

import agent_service
import body_features

ROOT = pathlib.Path(__file__).resolve().parents[1]


class FakeHome:
    def __init__(self):
        self.active = False
        self.said = []

    def wake(self, since=None):
        self.active = True
        self.said.append("wake")

    trying = False

    def reconnect(self):
        self.trying = True              # a retry: Home has not answered, the wake listener keeps the microphone
        self.said.append("reconnect")

    def mic(self):
        self.said.append("mic")

    def sleep(self):
        self.active = self.trying = False
        self.said.append("sleep")


def companion(monkeypatch, events):
    service = agent_service.Companion.__new__(agent_service.Companion)
    service.app = "conversation"
    service.app_running = False
    service.last_talk = 0
    service.cooldown = 0
    service.home = FakeHome()
    service.last_asleep = False
    service.mic_borrowed = False
    monkeypatch.setattr(agent_service, "log", lambda message: events.append(("log", message)))
    monkeypatch.setattr(service, "stop_listener", lambda: events.append(("stop_listener", None)))
    monkeypatch.setattr(service, "return_mic", lambda: events.append(("return_mic", None)))
    monkeypatch.setattr(service, "_app_state", lambda: None)
    monkeypatch.setattr(agent_service, "post", lambda path, *a, **k: events.append(("post", path)))
    monkeypatch.setattr(agent_service, "set_volume_now", lambda: events.append(("volume", None)))
    monkeypatch.setattr(agent_service, "set_volume_later", lambda *a: events.append(("volume_later", None)))
    monkeypatch.setattr(agent_service.CUE, "begin", lambda: events.append(("cue", None)))
    monkeypatch.setattr(agent_service.time, "sleep", lambda s: None)
    return service


def test_home_wake_never_starts_the_chat_app(monkeypatch):
    events = []
    service = companion(monkeypatch, events)
    service._wake_and_chat("wake word")
    posts = [path for kind, path in events if kind == "post"]
    assert not any("start-app" in path for path in posts)
    assert service.home.said == ["wake"]
    assert "/api/move/goto" in posts and "/api/motors/set_mode/enabled" in posts


def test_home_wake_frees_the_microphone_before_the_client_listens(monkeypatch):
    events = []
    service = companion(monkeypatch, events)
    service.home.wake = lambda since=None: events.append(("home", "wake"))
    service._wake_and_chat("wake word")
    assert events.index(("stop_listener", None)) < events.index(("home", "wake"))
    assert events.index(("post", "/api/move/goto")) < events.index(("home", "wake"))   # listening pose does not wait for the body helper


@pytest.mark.parametrize("why", ["wake word", "antenna touch"])
@pytest.mark.parametrize("offline", [False, True])
def test_awake_person_wake_posts_listening_pose_before_home_wake(monkeypatch, why, offline):
    events = []
    service = companion(monkeypatch, events)
    monkeypatch.setattr(agent_service, "post", lambda path, *a, **k: events.append(("post", path, a[0] if a else k)))
    service.last_asleep = False
    service.home_gone = offline
    service.local = object()
    service._local_command = lambda: events.append(("local", "command"))
    service.home.wake = lambda *a: events.append(("home", "wake"))
    service._wake_home(why)
    posts = [e for e in events if e[0] == "post"]
    pose = next(e for e in posts if e[1] == "/api/move/goto")
    assert pose[2] == {"antennas": [0.25, -0.25], "duration": 0.3}
    assert events.index(pose) < events.index(("local", "command") if offline else ("home", "wake"))
    assert not any(e[1] == "/api/move/play/wake_up" for e in posts)


def test_a_failed_listening_pose_post_does_not_stop_the_wake(monkeypatch):
    events = []
    service = companion(monkeypatch, events)
    service.home.wake = lambda *a: events.append(("home", "wake"))
    def fail_pose(path, *args, **kwargs):
        if path == "/api/move/goto":
            raise OSError("daemon unavailable")
        events.append(("post", path))
    monkeypatch.setattr(agent_service, "post", fail_pose)
    service._wake_home("wake word")
    assert ("home", "wake") in events
    assert any(kind == "log" and "daemon unavailable" in message and "wake still continues" in message for kind, message in events)


def test_sleep_wake_keeps_wake_up_move(monkeypatch):
    events = []
    service = companion(monkeypatch, events)
    service.last_asleep = True
    service._wake_home("wake word")
    assert ("post", "/api/move/play/wake_up") in events


def test_a_home_session_counts_as_awake_and_talking(monkeypatch):
    events = []
    service = companion(monkeypatch, events)
    service.home.active = True
    assert service.talking() is True
    service.home.active = False
    assert service.talking() is False


def test_home_sleep_ends_the_session_and_lowers_the_head(monkeypatch):
    events = []
    service = companion(monkeypatch, events)
    import home_client

    monkeypatch.setattr(body_features.BodyFeatures, "stare", (False, "medium"))     # look to wake on rests instead (test_stare_rest)
    service.home.active = True
    service._sleep()
    posts = [path for kind, path in events if kind == "post"]
    assert service.home.said == ["sleep"]
    assert "/api/move/play/goto_sleep" in posts
    assert "/api/apps/stop-current-app" not in posts


def test_without_the_home_option_wake_still_starts_the_chat_app(monkeypatch):
    events = []
    service = companion(monkeypatch, events)
    service.home = None
    service._wake_and_chat("wake word")
    assert ("post", "/api/apps/start-app/conversation") in events


def test_brain_mode_script_accepts_home(tmp_path):
    kit = tmp_path / "maipai-agent"
    kit.mkdir()
    (kit / "agent.env").write_text("AGENT_BRAIN_MODE=stock\n")
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    state = tmp_path / "active-crontab"
    (fakebin / "crontab").write_text(
        "#!/bin/bash\n"
        f"state={str(state)!r}\n"
        "if [ \"${1:-}\" = -l ]; then [ -f \"$state\" ] && cat \"$state\"; exit $?; fi\n"
        "if [ \"${1:-}\" = - ]; then cat > \"$state\"; exit 0; fi\n"
        "exit 0\n")
    for cmd in ("pkill", "setsid", "curl"):
        (fakebin / cmd).write_text("#!/bin/bash\nexit 0\n")
    for path in fakebin.iterdir():
        path.chmod(0o755)
    env = {"HOME": str(tmp_path), "PATH": f"{fakebin}:/usr/bin:/bin", "AGENT_MODE_TEST": "1"}
    done = subprocess.run(["bash", str(ROOT / "brain-mode.sh"), "home"], env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert "AGENT_BRAIN_MODE=home" in (kit / "agent.env").read_text()
    assert "maipai-agent/run.sh" in state.read_text()


def test_the_installer_sends_the_home_client_and_keeps_stock_the_default():
    install = (ROOT / "install.sh").read_text()
    assert (ROOT / "home_client.py").is_file() and (ROOT / "home_pair.py").is_file() and "--files-only" in install
    assert "AGENT_BRAIN_MODE=stock" in (ROOT / "agent.env.example").read_text()
    assert "websockets==" in (ROOT / "requirements.lock").read_text()


def test_offer_uses_the_regular_home_wake_and_monotonic_clock(monkeypatch):
    events = []
    service = companion(monkeypatch, events)
    service.local = None
    service.home.active = False
    monkeypatch.setattr(agent_service.time, "time", lambda: 1.0)
    monkeypatch.setattr(agent_service.time, "monotonic", lambda: 900.0)
    wakes = []
    def wake(why):
        wakes.append(why)
        service.home.wake()
        service.last_talk = agent_service.time.monotonic()
    monkeypatch.setattr(service, "_wake_home", wake)
    service.home_command("offer", {})
    assert wakes == ["offer"]
    assert service.home.said == ["wake"]
    assert service.last_talk == 900.0


def test_a_robot_put_to_sleep_by_something_else_ends_the_home_session(monkeypatch):
    """A sleep from the dashboard or the API leaves the session open; the wake word would never listen again."""
    events = []
    service = companion(monkeypatch, events)
    service.home.active = True
    service.app_running = True
    service.next_app_poll = 1e12
    service.booted = False
    service.busy = None
    service.listener = None
    service.wake_q = agent_service.queue.Queue()
    monkeypatch.setattr(service, "start_listener", lambda: events.append(("start_listener", None)))
    service.tick(100.0, True, True, False)
    assert service.home.said == ["sleep"]
    assert service.app_running is False
    assert ("start_listener", None) in events                      # and the wake word listens again at once


def test_a_session_that_ends_by_itself_waits_for_the_head_lift_before_sleeping(monkeypatch):
    events = []
    service = companion(monkeypatch, events)
    waits = []
    monkeypatch.setattr(agent_service.time, "sleep", waits.append)
    service._sleep_home("the Home conversation ended", settle=4.0)
    assert waits and waits[0] >= 4.0
    assert ("post", "/api/move/play/goto_sleep") in events


def test_two_concurrent_run_requests_start_only_one_worker(monkeypatch):
    import threading

    events = []
    service = companion(monkeypatch, events)
    barrier = threading.Barrier(3)
    starts = []
    class Worker:
        def __init__(self, target, args, daemon):
            self.target = target
            self.args = args
            self.alive = False
        def start(self):
            self.alive = True
            starts.append((self.target, self.args))
        def is_alive(self):
            return self.alive

    real_thread = threading.Thread
    monkeypatch.setattr(agent_service.threading, "Thread", Worker)
    def invoke():
        barrier.wait(timeout=2)
        service._run(lambda: None)
    callers = [real_thread(target=invoke) for _ in range(2)]
    for caller in callers:
        caller.start()
    barrier.wait(timeout=2)
    for caller in callers:
        caller.join(3)
    assert len(starts) == 1


def test_wake_stays_queued_while_the_worker_slot_is_busy(monkeypatch):
    import threading

    events = []
    service = companion(monkeypatch, events)
    service.home.active = False
    service.app_running = False
    service.next_app_poll = 1e12
    service.booted = False
    service.listener = None
    service.wake_q = agent_service.queue.Queue()
    service.wake_q.put("WAKE 0.9")
    gate = threading.Event()
    busy = threading.Thread(target=gate.wait, daemon=True)
    busy.start()
    service.busy = busy
    service.tick(100.0, False, True, False)
    try:
        assert service.wake_q.qsize() == 1
    finally:
        gate.set()
        busy.join(1)


def test_an_awake_robot_with_no_home_session_still_listens(monkeypatch):
    """After the service restarts, the robot can be sitting up with nothing talking to it. It must hear the wake word."""
    events = []
    service = companion(monkeypatch, events)
    service.home.active = False
    service.app_running = False
    service.next_app_poll = 1e12
    service.booted = False
    service.busy = None
    service.listener = None
    service.wake_q = agent_service.queue.Queue()
    service.wake_q.put("WAKE 0.9")
    monkeypatch.setattr(service, "start_listener", lambda: events.append(("start_listener", None)))
    monkeypatch.setattr(service, "_run", lambda fn, *a: events.append(("run", a)))
    service.tick(100.0, False, True, False)
    assert ("start_listener", None) in events
    assert ("run", ("wake word",)) in events


def reading(antenna=0.0, z=0.0, mode="enabled"):
    return {"head_pose": {"roll": 0.0, "pitch": 0.0, "yaw": 0.0, "z": z},
            "antennas_position": [antenna, -antenna], "control_mode": mode}


def watched(monkeypatch, events, active):
    service = companion(monkeypatch, events)
    service.home.active = active
    service.busy = None
    service.cooldown = 0.0
    service.stillness = agent_service.Stillness()
    monkeypatch.setattr(service, "_run", lambda fn, *a: events.append(fn.__name__))
    return service


def run_for(service, seconds, start=0.0, state=lambda t: reading(), asleep=False):
    for step in range(int(seconds)):
        service.watch_motion(start + step, state(step), asleep)


@pytest.mark.parametrize("active, alive, revive", [(True, True, False), (True, False, True), (False, False, True)])
def test_a_robot_sitting_up_without_moving_is_revived(monkeypatch, active, alive, revive):
    """Keep a live Home session; revive a dead client or absent session."""
    events = []
    service = watched(monkeypatch, events, active)
    service.home.proc = type("Proc", (), {"poll": lambda self: None if alive else 1})()
    run_for(service, agent_service.STILL_S - 1)
    assert events == []
    run_for(service, 4, start=agent_service.STILL_S - 1)
    assert events == (["_revive"] if revive else [])


def test_a_live_session_resets_stillness_without_reviving(monkeypatch):
    events = []
    service = watched(monkeypatch, events, True)
    service.home.proc = type("Proc", (), {"poll": lambda self: None})()
    run_for(service, agent_service.STILL_S * 3)
    assert events == [] and service.stillness.since is None


def test_a_robot_that_stays_frozen_is_laid_down(monkeypatch):
    events = []
    service = watched(monkeypatch, events, False)
    run_for(service, int(agent_service.STILL_S * 8))      # each try also waits out its 15 s cooldown
    assert events[:3] == ["_revive", "_revive", "_sleep_home"]


def test_a_moving_sleeping_or_limp_robot_is_left_alone(monkeypatch):
    events = []
    service = watched(monkeypatch, events, True)
    run_for(service, 60, state=lambda t: reading(antenna=0.2 * (t % 3)))
    run_for(service, 60, start=100, state=lambda t: reading(z=0.003 * (t % 2)))
    run_for(service, 60, start=200, asleep=True)
    run_for(service, 60, start=300, state=lambda t: reading(mode="disabled"))
    assert events == []


def test_waking_takes_the_camera_back_at_once(monkeypatch):
    events = []
    service = companion(monkeypatch, events)
    posted = []
    monkeypatch.setattr(agent_service, "post", lambda path, *a, **k: posted.append(path))
    service.mic_borrowed = True
    service._camera_back()
    assert posted == ["/api/media/acquire"] and service.mic_borrowed is False
    service._camera_back()
    assert posted == ["/api/media/acquire"]          # nothing to take back twice


def test_a_hub_restart_keeps_the_robot_up_and_reconnects(monkeypatch):
    events, clock = [], [1000.0]
    service = companion(monkeypatch, events)
    monkeypatch.setattr(agent_service.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(agent_service, "get_json", lambda path: {"head_pose": {"yaw": 0.3, "pitch": -0.2}, "antennas_position": [0.1, -0.1]})
    monkeypatch.setattr(agent_service, "SEARCH_PAUSE", lambda seconds: None)
    service.home.active = True
    service.home_closed("the voice session stopped (ConnectionClosedError: no close frame received or sent)")
    assert service.reconnecting() and service.home.said == []             # not put to sleep
    service.reconnect_tick(asleep=False)
    assert service.home.said == []                                        # the hub needs a moment
    clock[0] += 6
    service.reconnect_tick(asleep=False)
    assert service.home.said == ["reconnect"]                             # a retry: the microphone stays with the listener
    assert ("stop_listener", None) not in events and not service.app_running
    service.waving.join(5)
    assert any(path == "/api/move/goto" for kind, path in events if kind == "post")    # alive, not frozen
    service.home_closed("could not reach MaiPai Home at http://192.0.2.20 (refused); check that Home is on")
    assert service.reconnecting()                                         # still restarting: try again
    service.reconnected()
    assert not service.reconnecting()


def test_it_sleeps_when_the_hub_stays_away_and_for_other_endings(monkeypatch):
    events, clock = [], [1000.0]
    service = companion(monkeypatch, events)
    monkeypatch.setattr(agent_service.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(service, "_run", lambda fn, *args: fn(*args))
    service.home.active = True
    service.home_closed("Home closed the voice connection; say Hey Reachy to start again")
    clock[0] += 200
    service.reconnect_tick(asleep=False)
    assert service.home.said == ["sleep"] and not service.reconnecting()
    service.home.said.clear()
    service.home.active = True
    service.home_closed("this robot is not paired with MaiPai Home; pair it")
    assert service.home.said == ["sleep"]


def test_a_restart_while_awake_resumes_without_the_wake_up_chime(monkeypatch):
    """The agent restarts with the robot already sitting up: the first revive after the start only opens the conversation again."""
    events = []
    service = companion(monkeypatch, events)
    service.started, service.resumed = agent_service.time.monotonic(), False
    service._revive()
    posts = [path for kind, path in events if kind == "post"]
    assert "/api/move/play/wake_up" not in posts
    assert service.home.said == ["wake"]                       # the conversation does restart
    events.clear()
    service._revive()                                          # a second freeze is a real one: the full wake
    assert "/api/move/play/wake_up" in [path for kind, path in events if kind == "post"]


def test_a_freeze_long_after_the_start_still_gets_the_full_wake(monkeypatch):
    events = []
    service = companion(monkeypatch, events)
    service.started, service.resumed = agent_service.time.monotonic() - 3600, False
    service._revive()
    assert "/api/move/play/wake_up" in [path for kind, path in events if kind == "post"]


def test_a_head_that_is_up_and_frozen_is_picked_up_within_seconds():
    """Owner, 2026-12-20: if the head is up, something on it must be animating. Two minutes of frozen was the old wait."""
    assert agent_service.STILL_S <= 10.0


def test_a_crash_restart_stops_the_old_children_first():
    import agent_service
    order = []

    def boom():
        raise RuntimeError("x")

    agent_service.run_until_done(boom, pause=lambda s: None, stop=lambda: order.append("stop"), restart=lambda: order.append("restart"))
    assert order == ["stop", "restart"]


def test_heard_words_give_one_grace_and_no_more():
    import home_client
    now = [0.0]
    idle = home_client.IdleClock(30, clock=lambda: now[0])
    now[0] = 29.0
    idle.heard()                      # a late question: the reply has time to start
    now[0] = 40.0
    assert not idle.expired()
    idle.heard()                      # ambient words after it do not extend again
    now[0] = 44.1
    assert idle.expired()


def test_a_hot_robot_holding_still_is_not_revived(monkeypatch):
    """H1: the still idle of a very hot robot is on purpose."""
    import thermal_shed
    events = []
    service = watched(monkeypatch, events, False)
    monkeypatch.setattr(thermal_shed, "SHED", type("Hot", (), {"idle_still": True})())
    run_for(service, int(agent_service.STILL_S * 3))
    assert events == []
