"""The robot notices you at rest: a person comes into view after nobody was there, the resting robot perks once. No wake, no session.
Driven at the agent's own entry: FACE lines from the watcher (or samples in the same shape) and rest_tick."""
import time
import types

import pytest

import agent_service
import body_features
import home_client
from test_notify_gesture import LOG, played, resting_robot


@pytest.fixture(autouse=True)
def look_on(monkeypatch):
    monkeypatch.setattr(body_features.BodyFeatures, "stare", (True, "medium"))
    monkeypatch.setattr(body_features.BodyFeatures, "camera_off", False)
    monkeypatch.setattr(agent_service, "REST_NOTICE", "1")


def rig(monkeypatch, quiet=False):
    c, posts = resting_robot(monkeypatch, quiet=quiet)
    monkeypatch.setattr(c, "start_watcher", lambda: None, raising=False)
    monkeypatch.setattr(c, "stop_watcher", lambda: None, raising=False)
    monkeypatch.setattr(c, "_sway", lambda: None, raising=False)
    c.face_samples, c.rest_notice = [], None
    c.clock = 1000.0
    return c, posts


def feed(c, seconds, present, asleep=False):
    for _ in range(int(seconds)):
        c.face_samples.append((c.clock, present))
        c.rest_tick(c.clock, asleep=asleep)
        c.clock += 1.0


def moves(posts):
    return [p for p in posts if p[0] == "/api/move/goto"]


def arrival(c, away=70, stay=4):
    feed(c, away, False)
    feed(c, stay, True)
    played(c)


def test_a_person_arriving_after_absence_gets_one_perk(monkeypatch):
    c, posts = rig(monkeypatch)
    arrival(c)
    tilt, back = (p[1]["head_pose"] for p in moves(posts))
    assert tilt["roll"] != 0.0 and back["roll"] == 0.0 and len(moves(posts)) == 2
    assert LOG.count("rest notice: someone came into view, perk") == 1
    assert not c.home.active and c.resting is not None        # no session, still resting


def test_a_person_who_stays_gets_no_second_perk(monkeypatch):
    c, posts = rig(monkeypatch)
    arrival(c)
    feed(c, 120, True)
    played(c)
    assert len(moves(posts)) == 2


def test_a_flicker_gives_nothing(monkeypatch):
    c, posts = rig(monkeypatch)
    feed(c, 70, False)
    for _ in range(5):
        feed(c, 1, True)
        feed(c, 20, False)
    played(c)
    assert moves(posts) == []


def test_a_person_already_there_when_resting_began_gives_nothing(monkeypatch):
    c, posts = rig(monkeypatch)
    feed(c, 90, True)
    played(c)
    assert moves(posts) == []


def test_the_watcher_lines_are_read_into_samples(monkeypatch):
    c, posts = rig(monkeypatch)
    c._read_watcher(types.SimpleNamespace(stdout=iter(["FACE 0\n", "STARE\n", "FACE 1\n"])))
    assert [p for _, p in c.face_samples] == [False, True] and c.stare_heard


HOLDS = (("asleep", lambda c, mp: agent_service.AGENT_STATE.update(asleep=True)),
         ("being handled", lambda c, mp: setattr(c, "handling", types.SimpleNamespace(handled=True))),
         ("stuck or fallen", lambda c, mp: setattr(agent_service.GUARD, "faulted", True)),
         ("speaking", lambda c, mp: mp.setattr(agent_service.speaker.DEFAULT, "holder_prio", lambda: 1)),
         ("waking", lambda c, mp: setattr(c, "looking", True)),
         ("too soon", lambda c, mp: setattr(c, "rest_gesture_at", time.monotonic() - 3.0)))


@pytest.mark.parametrize("reason,setup", HOLDS)
def test_each_hold_logs_a_reason_and_posts_no_motion(monkeypatch, reason, setup):
    c, posts = rig(monkeypatch)
    monkeypatch.setattr(c, "_sleep_home", lambda why, settle=0.3: None)      # handled, fallen and asleep end the rest; not under test here
    setup(c, monkeypatch)
    asleep = bool(agent_service.AGENT_STATE.get("asleep"))
    feed(c, 70, False, asleep)
    feed(c, 4, True, asleep)
    played(c)
    assert moves(posts) == [], reason
    if reason == "asleep":
        assert c.resting is None        # asleep ends the rest on the first tick: the watcher stops, so there is nothing to notice with
    else:
        assert f"rest notice: perk held, {reason}" in LOG


def test_quiet_hours_hold_and_post_no_motion(monkeypatch):
    c, posts = rig(monkeypatch, quiet=True)
    arrival(c)
    assert moves(posts) == []
    assert "rest notice: perk held, quiet hours" in LOG


def test_log_only_decides_but_never_moves(monkeypatch):
    c, posts = rig(monkeypatch)
    monkeypatch.setattr(agent_service, "REST_NOTICE", "log")
    arrival(c)
    assert moves(posts) == [] and "rest notice: perk would play (AGENT_REST_NOTICE=log)" in LOG


def test_off_does_nothing_at_all(monkeypatch):
    c, posts = rig(monkeypatch)
    monkeypatch.setattr(agent_service, "REST_NOTICE", "0")
    arrival(c)
    assert moves(posts) == [] and not any("rest notice" in line for line in LOG)


def test_the_watch_reports_a_face_in_view_once_per_picture():
    import stare_feed
    seen, now = [], [0.0]

    class Worker:
        answers = iter([[], [{"x": 0.5, "yaw": 90.0, "pitch": 0.0, "size": 0.01, "eyes": True}], []])

        def ask(self, jpeg):
            return next(self.answers)

        def close(self):
            pass

    made = stare_feed.StareFeed(lambda: b"jpeg", Worker, lambda: None, lambda: True, clock=lambda: now[0], on_presence=seen.append)
    for _ in range(3):
        made.step(True, "medium")
        now[0] += 0.2
    assert seen == [False, True, False]
