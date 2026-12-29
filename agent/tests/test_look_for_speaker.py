"""Someone speaks to her and no face is in view: she looks for them as a person would (owner, 2026-12-16)."""
import asyncio
import random
from pathlib import Path

import home_body
import home_client
import motion_gate
from test_scan_recenter import FakeProc, lines


def walk(search):
    steps = []
    while (step := search.next(None)) is not None:
        steps.append(step[0])
    return steps


def test_she_looks_a_little_toward_the_voice_then_wider_then_behind_and_comes_back():
    for seed in range(50):
        search = home_body.Search(rng=random.Random(seed))
        assert search.begin(0.0, 100.0, None, "x", voice_yaw=-10.0)
        yaws = walk(search)
        assert yaws[0] == -10.0                                   # the voice itself first
        assert -42 <= yaws[1] <= -26 and min(yaws) <= -145        # then a little wider, then behind that shoulder
        assert yaws[-1] == -10.0                                  # nobody found: back to the voice (owner, 2026-12-28)
        assert max(abs(y) for y in yaws) <= motion_gate.YAW_LIMIT_DEG
        assert all(abs(b - a) <= home_body.FREE_MOVE_MAX_DEG for a, b in zip([0.0] + yaws, yaws))
    assert home_body.LOOK_DEG_PER_S * 1.5 <= motion_gate.CEILING_DEG_PER_S


def test_the_looks_are_not_the_same_every_time():
    plans = set()
    for seed in range(20):
        search = home_body.Search(rng=random.Random(seed))
        search.begin(0.0, 100.0, None, "x")
        plans.add(tuple(walk(search)))
    assert len(plans) > 15


def test_out_of_time_she_goes_back_to_rest_in_small_moves():
    search = home_body.Search(rng=random.Random(1))
    search.begin(0.0, 100.0, None, "x", voice_yaw=30.0)
    for _ in range(3):
        last = search.next(None, 101.0)[0]
    home = []
    while (step := search.next(None, 111.0)) is not None:
        home.append(step[0])
    assert home[-1] == 30.0 and all(abs(b - a) <= home_body.FREE_MOVE_MAX_DEG for a, b in zip([last] + home, home))


def test_once_in_thirty_seconds_and_not_with_a_face_just_in_view():
    search = home_body.Search()
    assert search.begin(0.0, 100.0, None, "x", face_seen_at=99.0) is None      # they were there a second ago
    assert search.begin(0.0, 100.0, None, "x", face_seen_at=90.0)
    search.steps = []
    assert search.begin(0.0, 129.0, None, "x") is None
    assert search.begin(0.0, 131.0, None, "x")


def test_it_is_on_unless_switched_off_and_waking_stays_still(monkeypatch):
    monkeypatch.delenv("AGENT_SCAN", raising=False)
    assert home_body.scan_enabled() is True
    assert home_body.make_wake_scan(object()) is None
    monkeypatch.setenv("AGENT_SCAN", "0")
    assert home_body.scan_enabled() is False


def test_words_meant_for_her_ask_for_a_look_even_when_the_voice_is_in_front():
    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    for i in range(3):
        body.note_direction(99.5 + i * 0.1, 30.0)
    body.state("thinking", now=100.0)
    asked = [row for row in lines(body) if row.get("command") == "scan"]
    assert len(asked) == 1 and abs(asked[0]["yaw"] - 30.0) < 1


def test_scan_search_steps_use_the_governed_speed_ceiling():
    assert home_body.SCAN_DEG_PER_S <= motion_gate.CEILING_DEG_PER_S
    assert home_body.scan_move_duration(0.0, 45.0) >= 45.0 / motion_gate.CEILING_DEG_PER_S


def test_an_explicit_seek_bypasses_both_scan_gaps_and_can_use_a_yaw():
    search = home_body.Search()
    assert search.begin(0.0, 100.0, None, "automatic")
    search.steps = []
    assert search.begin(0.0, 101.0, None, "explicit", scan_on=True, voice_yaw=35.0, explicit=True)
    assert search.steps[0][0] > 0


def test_home_seek_and_look_at_speaker_issue_explicit_searches():
    voice = home_client.HomeVoice()
    voice.body = home_client.BodyFeatures(enabled=True)
    voice.body.proc = FakeProc()
    assert voice.perform_command({"name": "seek", "yaw_deg": 25}) is True
    assert lines(voice.body)[0] == {"command": "scan", "yaw": 25.0, "explicit": True}
    assert voice.perform_command({"name": "scan"}) is True
    assert lines(voice.body)[0] == {"command": "scan", "explicit": True}


def test_the_install_migrates_the_old_disabled_default_once():
    root = Path(__file__).resolve().parents[1]
    install = (root / "install.sh").read_text()
    example = (root / "agent.env.example").read_text()
    assert 'bash "$KIT/scan-default-migrate.sh"' in install
    assert "if [ ! -e .scan-default-migrated ]; then" in (root / "scan-default-migrate.sh").read_text()
    assert "sed '/^AGENT_SCAN=0$/d' agent.env > agent.env.new" in (root / "scan-default-migrate.sh").read_text()
    assert "# AGENT_SCAN=1" in example and "\nAGENT_SCAN=0\n" not in example


def test_look_at_speaker_also_requests_a_search(monkeypatch):
    voice = home_client.HomeVoice()
    voice.body = home_client.BodyFeatures(enabled=True)
    voice.body.proc = FakeProc()
    monkeypatch.setattr(home_client.time, "monotonic", lambda: 100.0)
    voice.body.turn_samples = [(99.5, 18.0), (99.7, 19.0), (99.9, 20.0)]
    handler = voice.reply_handler(object(), None, None)
    asyncio.run(handler.command({"name": "look_at_speaker"}))
    assert lines(voice.body) == [
        {"command": "turn_to", "yaw": 19.0},
        {"command": "scan", "yaw": 19.0, "explicit": True},
    ]


def test_voice_search_holds_camera_and_explicit_seek_skips_confirmation():
    import threading

    searching = threading.Event()
    scan_wanted, scan_since, explicit = home_body.start_voice_search(
        searching, explicit=True, now=100.0)
    assert searching.is_set()
    assert scan_wanted is True and scan_since == 100.0 - home_body.LOOK_CONFIRM_S and explicit is True


def test_voice_search_arrival_releases_camera_and_asks_for_frame():
    import threading

    searching, look_now, turned = threading.Event(), threading.Event(), threading.Event()
    searching.set()
    home_body.finish_voice_search(searching, look_now, turned)
    assert not searching.is_set() and look_now.is_set() and turned.is_set()
