"""Quiet for a while: until the time Home gave, the robot starts no speech of its own, also after a restart. Urgent lines still sound."""
import datetime
import json

import agent_service

from test_plan_p31 import posts, robot   # noqa: F401  (posts is a fixture)

KEY = "robot.quiet_until"


def until(minutes):
    end = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=minutes)
    return end.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def quiet(comp, value):
    comp.home_command("settings_changed", {"values": {KEY: value}})


def listening(monkeypatch, comp):
    spoken = []
    monkeypatch.setattr(comp, "announce", lambda text, urgent: spoken.append((text, urgent)) or {"result": "ok"})
    return spoken


def announce(comp, urgent=False):
    return comp.home_command("announce", {"text": "The washing is done.", "urgent": urgent})


def test_plan_p32_an_unprompted_line_is_refused_after_a_restart(monkeypatch, posts):   # noqa: F811
    quiet(robot(monkeypatch), until(20))
    again = robot(monkeypatch)
    spoken = listening(monkeypatch, again)
    assert announce(again) == {"result": "refused:quiet"} and spoken == []


def test_plan_p32_an_urgent_line_still_sounds(monkeypatch, posts):   # noqa: F811
    comp = robot(monkeypatch)
    quiet(comp, until(20))
    spoken = listening(monkeypatch, comp)
    announce(comp, urgent=True)
    assert spoken == [("The washing is done.", True)]


def test_plan_p32_it_ends_on_time_or_when_cleared(monkeypatch, posts):   # noqa: F811
    comp = robot(monkeypatch)
    spoken = listening(monkeypatch, comp)
    quiet(comp, until(-1))
    announce(comp)
    quiet(comp, until(20))
    quiet(comp, "")
    announce(comp)
    assert len(spoken) == 2


def test_plan_p32_a_time_it_cannot_read_counts_as_quiet(monkeypatch, posts, tmp_path):   # noqa: F811
    for value in ("in a bit", 20, None):
        comp = robot(monkeypatch)
        quiet(comp, value)
        listening(monkeypatch, comp)
        assert announce(comp) == {"result": "refused:quiet"}, value


def test_plan_p32_an_older_home_changes_nothing(monkeypatch, posts):   # noqa: F811
    comp = robot(monkeypatch)
    spoken = listening(monkeypatch, comp)
    announce(comp)
    assert len(spoken) == 1


def test_plan_p32_it_does_not_announce_homes_return_while_quiet(monkeypatch, posts):   # noqa: F811
    comp = robot(monkeypatch)
    said = []
    monkeypatch.setattr(comp, "say_clip", said.append)
    quiet(comp, until(20))
    comp.told_away, comp.local, comp.asked, comp.last_asleep = True, None, False, False
    comp.home_status("back")
    comp.told_away = True
    comp.reconnected()
    assert said == []
