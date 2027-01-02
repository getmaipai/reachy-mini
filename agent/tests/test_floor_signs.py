"""The listening signs show Home's floor and nothing else, once Home sends floor messages (owner design, 2027-01-02). The robot
raised them from its own speech flag about 20 times in six minutes while Home was answering nobody. And the robot tells Home
the moment its own detector hears the wake word, in the same session."""
import json
import math
import time

import home_body
import home_client


class Proc:
    returncode = None

    def poll(self):
        return None


def body(monkeypatch):
    b = home_client.BodyFeatures(enabled=True)
    b.proc = Proc()
    sent, said = [], []
    monkeypatch.setattr(b, "_enqueue", lambda line: sent.append(json.loads(line)))
    monkeypatch.setattr(home_client, "emit", lambda line: said.append(line))
    b.session_opened("wake_word")
    return b, sent, said


def poses(sent):
    return [(m["command"], m.get("hold_s")) for m in sent if m["command"] in ("listen_on", "listen_off")]


def test_an_open_floor_shows_the_signs_for_its_seconds_and_a_closed_floor_ends_them(monkeypatch):
    b, sent, said = body(monkeypatch)
    b.floor(True, 12.0, None)
    assert poses(sent) == [("listen_on", 12.0)] and said[-1].startswith("POSE on")
    b.floor(False, None, "quiet")
    assert poses(sent)[-1][0] == "listen_off" and said[-1].startswith("POSE off")


def test_while_the_robot_thinks_or_speaks_the_signs_are_down_and_come_back_with_the_floor(monkeypatch):
    b, sent, _ = body(monkeypatch)
    b.floor(True, 12.0, None)
    b.state("thinking", 1.0)
    assert poses(sent)[-1][0] == "listen_off"
    b.state("speaking", 2.0)
    b.played = lambda: False
    b.state("listening", 3.0)
    assert poses(sent)[-1][0] == "listen_off"              # still saying its answer
    b.played = lambda: True
    b.floor(True, 12.0, None)                             # Home renews the floor when the answer has played
    assert poses(sent)[-1] == ("listen_on", 12.0)


def test_with_a_closed_floor_speech_in_the_room_raises_no_signs(monkeypatch):
    b, sent, _ = body(monkeypatch)
    b.floor(False, None, "closed")
    sent.clear()
    b.speech_polls = home_client.HEARING_POLLS
    assert b.floor_allows_speech_signs() is False
    b2, _, _ = body(monkeypatch)
    assert b2.floor_allows_speech_signs() is True          # an older Home that sends no floor message: as before


def test_the_body_holds_the_pose_for_the_floor_and_not_its_own_eight_seconds(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(home_body.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(home_body, "_listening", False)
    monkeypatch.setattr(home_body, "tell_client", lambda word: None)
    home_body.set_listening_pose(True, "floor", hold_s=12.0)
    now[0] += 11.0
    assert home_body.listening_pose() is True             # past the 8 s "nobody spoke" end
    now[0] += 3.0
    assert home_body.listening_pose() is False            # and it still ends by itself if the close is lost


class Voice:
    def __init__(self):
        self.body = type("B", (), {"quiet_wake": True, "home_listening": False, "listen_pose": lambda self, on, why: None})()
        self.engagement, self.woke, self.pending_woke = object(), "soft_word", None


def test_a_confirmed_wake_is_queued_for_home_with_the_bearing():
    voice = Voice()
    home_client.confirm_wake(voice, 30.0)
    assert voice.pending_woke == {"type": "woke", "woke": "wake_word", "wake_rad": math.radians(60.0)}
    voice2 = Voice()
    home_client.confirm_wake(voice2, None)
    assert voice2.pending_woke == {"type": "woke", "woke": "wake_word"}


def test_the_kit_passes_the_bearing_of_the_wake_word(monkeypatch):
    import agent_service
    from test_soft_word_keeps_hearing import quiet_open
    comp, _, _ = quiet_open(monkeypatch)
    told = []
    comp.home.confirmed = lambda bearing=None: told.append(bearing)
    monkeypatch.setattr(agent_service.BEARINGS, "at_wake", lambda at: 30.0)
    comp.soft_until = time.monotonic() + 5
    comp.wake_q.put("WAKE 0.95")
    comp.tick(100.0, False, True, True)
    assert told == [30.0]


def test_homes_wait_for_a_quiet_wake_sets_the_drop_time():
    voice = home_client.quiet_wait_holder()
    voice.quiet_wake_wait(14.0)
    voice.begin_soft()
    assert voice.engagement.drop_after_s == 14.0
