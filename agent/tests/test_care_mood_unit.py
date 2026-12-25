"""Care mood on this robot (commons care_mood, capability care_mood): the body counts a pat and a conversation, keeps the day it
last was cared for in a file, takes Home's rule from a settings push, and puts the mood record in its check-in."""
import datetime
import json

import care_mood_unit


def make(tmp_path, day=1):
    clock = {"day": datetime.date(2026, 12, day)}
    return care_mood_unit.CareMood(str(tmp_path / "mood.json"), today=lambda: clock["day"]), clock


def test_a_robot_never_cared_for_has_no_day_count(tmp_path):
    mood, _ = make(tmp_path)
    assert mood.record() == {"level": "plain", "reason": "unknown", "sad_after_days": 7}


def test_a_pat_today_is_happy_and_names_the_care(tmp_path):
    mood, _ = make(tmp_path)
    mood.care("pet")
    assert mood.record() == {"level": "happy", "reason": "cared_for", "sad_after_days": 7, "last_care": "pet", "days_since_care": 0}


def test_days_pass_and_the_face_drops_to_sad_at_the_rule_limit(tmp_path):
    mood, clock = make(tmp_path)
    mood.care("pet")
    clock["day"] = datetime.date(2026, 12, 7)
    assert mood.record()["level"] == "plain" and mood.record()["days_since_care"] == 6
    clock["day"] = datetime.date(2026, 12, 8)
    assert mood.record()["level"] == "sad" and mood.record()["reason"] == "no_care_days"


def test_a_conversation_counts_unless_the_rule_says_no(tmp_path):
    mood, _ = make(tmp_path)
    mood.care("talk")
    assert mood.record()["last_care"] == "talk"
    (tmp_path / "x").mkdir()
    other, _ = make(tmp_path / "x")
    other.settings({"robot.mood.care_from_talk": False})
    other.care("talk")
    assert other.record().get("days_since_care") is None


def test_a_settings_push_sets_the_rule_and_a_partial_push_keeps_the_rest(tmp_path):
    mood, clock = make(tmp_path)
    mood.settings({"robot.mood.sad_after_days": 3})
    mood.settings({"robot.mood.neglect_below_plain": True})
    assert mood.rule.sad_after_days == 3 and mood.rule.below_plain is True
    mood.settings({"robot.follow_reactions": True})            # nothing about mood: nothing changes
    assert mood.rule.sad_after_days == 3
    mood.settings({"robot.mood.care": False})
    assert mood.record() == {"level": "plain", "reason": "rule_off"}


def test_the_state_survives_a_restart_and_two_processes_share_it(tmp_path):
    mood, clock = make(tmp_path)
    mood.care("pet")
    mood.settings({"robot.mood.sad_after_days": 2})
    again = care_mood_unit.CareMood(str(tmp_path / "mood.json"), today=lambda: clock["day"])        # the voice client reads the same file
    assert again.record()["days_since_care"] == 0 and again.rule.sad_after_days == 2
    assert json.loads((tmp_path / "mood.json").read_text())["last_care"] == "pet"


def test_a_broken_file_is_a_robot_never_cared_for_not_a_crash(tmp_path):
    (tmp_path / "mood.json").write_text("{not json")
    mood, _ = make(tmp_path)
    assert mood.record()["reason"] == "unknown"
    mood.care("pet")
    assert mood.record()["level"] == "happy"


def test_the_check_in_carries_the_mood(monkeypatch, tmp_path):
    import home_client

    mood, _ = make(tmp_path)
    mood.care("pet")
    monkeypatch.setattr(care_mood_unit, "DEFAULT", mood)
    assert home_client.checkin_mood()["level"] == "happy"


def test_a_pat_and_a_settings_push_reach_the_mood(monkeypatch, tmp_path):
    import agent_service

    mood, _ = make(tmp_path)
    monkeypatch.setattr(care_mood_unit, "DEFAULT", mood)
    agent_service.note_pat()
    assert mood.record()["last_care"] == "pet"
    agent_service.care_mood_settings({"robot.mood.sad_after_days": 4})
    assert mood.rule.sad_after_days == 4


def test_the_resting_eyes_follow_the_mood(monkeypatch, tmp_path):
    import agent_service

    mood, clock = make(tmp_path)
    monkeypatch.setattr(care_mood_unit, "DEFAULT", mood)
    agent_service.MOOD_LOOK.at = -1e9                                   # drop the cached reading
    assert agent_service.idle_look(0.0) == agent_service.IDLE            # never cared for: plain, the usual white
    mood.care("pet")
    assert agent_service.idle_look(100.0)["c"] == "AMBER"                # cared for today: happy, warm
    clock["day"] = datetime.date(2026, 12, 9)                            # eight days with no care
    sad = agent_service.idle_look(200.0)
    assert sad["c"] == "BLUE" and sad["i"] < agent_service.IDLE["i"]
    mood.settings({"robot.mood.care": False})                            # Home turned the rule off: plain again
    assert agent_service.idle_look(300.0) == agent_service.IDLE


def test_the_mood_is_read_at_most_every_few_seconds(monkeypatch, tmp_path):
    import agent_service

    mood, _ = make(tmp_path)
    reads = []
    monkeypatch.setattr(care_mood_unit, "DEFAULT", mood)
    monkeypatch.setattr(mood, "record", lambda: reads.append(1) or {"level": "plain"})
    agent_service.MOOD_LOOK.at = -1e9
    for t in (0.0, 0.5, 1.0, 2.0):
        agent_service.idle_look(t)
    assert len(reads) == 1


def test_the_idle_branch_of_the_main_loop_asks_for_the_mood_look():
    import inspect

    import agent_service

    assert 'look, ctx = idle_look(now), "idle"' in inspect.getsource(agent_service)
