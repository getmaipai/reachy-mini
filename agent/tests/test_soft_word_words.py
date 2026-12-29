"""Soft wake word by the words route: no name model. A burst of speech heard while asleep wakes the robot quietly, the clip goes to Home on
the home network, and Home decides whether the robot was called by name. Home says on with robot.wake.soft_word; until then nothing happens."""
import io
import pathlib
import threading

import home_report
from test_soft_word_wake import asleep, on
from test_stare_rest import look_on, rig  # noqa: F401  (the fixture and the rig)


def test_without_the_model_the_words_route_is_the_default_and_off_still_means_off(tmp_path):
    models = tmp_path / "models"
    models.mkdir()
    assert home_report.soft_word_mode("", -1, str(models)) == "words"
    assert home_report.soft_word_mode("words", -1, str(models)) == "words"
    assert home_report.soft_word_mode("on", -1, str(models)) == "words"        # asked for the head, none installed: the words route serves
    assert home_report.soft_word_mode("shadow", -1, str(models)) == "words"
    assert home_report.soft_word_mode("typo", -1, str(models)) == "words"
    assert home_report.soft_word_mode("off", -1, str(models)) == "off"
    assert home_report.soft_word_mode("", 0, str(models)) == "off"             # the older switch still turns it off


def test_with_the_model_the_modes_are_unchanged(tmp_path):
    models = tmp_path / "models"
    models.mkdir()
    (models / "reachy_name.onnx").write_bytes(b"x")
    assert home_report.soft_word_mode("", -1, str(models)) == "shadow"
    assert home_report.soft_word_mode("on", -1, str(models)) == "on"
    assert home_report.soft_word_mode("words", -1, str(models)) == "words"


def _comp(monkeypatch, mode):
    import agent_service
    logged = []
    monkeypatch.setattr(agent_service, "log", logged.append)
    monkeypatch.setattr(agent_service, "SOFT_WORD_MODE", mode)
    comp = object.__new__(agent_service.Companion)
    comp.name_q = agent_service.queue.Queue()
    return comp, logged


def _listener(*lines):
    class Proc:
        stdout = io.StringIO("".join(line + "\n" for line in lines))
    return Proc()


def test_a_burst_from_the_listener_becomes_a_quiet_wake_candidate_only_in_words_mode(monkeypatch):
    import agent_service
    comp, _ = _comp(monkeypatch, "words")
    comp._read_listener(_listener("BURST 1.4"))
    assert comp.name_q.qsize() == 1 and comp.name_q.get().startswith("NAME ")
    for mode in ("off", "shadow", "on"):
        comp, _ = _comp(monkeypatch, mode)
        comp._read_listener(_listener("BURST 1.4"))
        assert comp.name_q.empty(), mode
    # the listener counts the 0.4 s hang after speech in a burst: 0.5 s is one click. A lone "Reachy" is about 0.5 s of voice.
    assert 0.8 <= agent_service.WORDS_MIN_S <= 1.0


def test_a_burst_wakes_quietly_with_its_clip_and_home_decides(monkeypatch):
    service, events = rig(monkeypatch)
    import agent_service
    monkeypatch.setattr(agent_service, "SOFT_WORD_MODE", "words")
    service.name_q = agent_service.queue.Queue()
    service.cooldown = 0.0
    asleep(service)
    on(service)
    clip = ({"ok": True, "started_ms_ago": 3000, "ended_ms_ago": 900}, b"\x01\x00" * 16000)
    monkeypatch.setattr(service, "take_overheard", lambda: clip)
    monkeypatch.setattr(service, "_run", lambda fn, *a: fn(*a))
    service._read_listener(_listener("BURST 1.4"))
    service.take_names(agent_service.time.monotonic(), waiting=True)
    assert service.home.woke_by == "soft_word" and service.quiet_ready
    assert service.home.overheard == clip
    assert ("post", "/api/move/play/wake_up") not in events          # no head lift until Home takes it up


def test_a_burst_does_nothing_until_home_turns_the_soft_word_on(monkeypatch):
    service, _ = rig(monkeypatch)
    import agent_service
    monkeypatch.setattr(agent_service, "SOFT_WORD_MODE", "words")
    service.name_q = agent_service.queue.Queue()
    service.cooldown = 0.0
    asleep(service)
    monkeypatch.setattr(service, "_run", lambda fn, *a: fn(*a))
    service._read_listener(_listener("BURST 2.0"))
    service.take_names(agent_service.time.monotonic(), waiting=True)
    assert getattr(service.home, "woke_by", None) is None


def test_the_hourly_cap_keeps_a_television_from_costing_the_hub_a_transcription_every_15_seconds(monkeypatch):
    import agent_service
    comp, logged = _comp(monkeypatch, "words")
    ran = []
    comp.cooldown, comp.app_running = 0.0, False
    monkeypatch.setattr(comp, "_run", lambda fn, *a: ran.append(a))
    monkeypatch.setattr(agent_service, "WORDS_PER_HOUR", 3)
    for i in range(10):                                        # Home has it off: these bursts must not use up the hour
        comp.name_q.put("NAME 1.00 words")
        comp.take_names(900.0 + i, waiting=True)
    assert ran == [] and not logged
    comp.soft_settings({"robot.wake.soft_word": True})
    for i in range(5):
        comp.name_q.put("NAME 1.00 words")
        comp.take_names(1000.0 + 20 * i, waiting=True)
        if len(ran) > i:
            comp.words_used(1000.0 + 20 * i)                   # name_heard does this when it really wakes
    assert len(ran) == 3
    comp.name_q.put("NAME 1.00 words")
    comp.take_names(1000.0 + 3700.0, waiting=True)           # an hour on, the count starts over
    assert len(ran) == 4
    assert sum("hourly limit" in m for m in logged) == 1       # said once, not for every burst


def test_the_capability_is_declared_for_the_words_route_too():
    src = (pathlib.Path(__file__).resolve().parents[1] / "agent_service.py").read_text()
    assert 'SOFT_WORD_ON = SOFT_WORD_MODE in ("on", "words")' in src
    assert 'SOFT_WORD_RUNS = SOFT_WORD_MODE in ("shadow", "on")' in src


def _words_wake(monkeypatch, clip):
    service, events = rig(monkeypatch)
    asleep(service)
    on(service)
    import agent_service
    monkeypatch.setattr(agent_service, "SOFT_WORD_MODE", "words")
    monkeypatch.setattr(service, "take_overheard", lambda: clip)
    return service, events


def test_a_burst_with_nothing_to_send_does_not_wake_the_robot_or_use_the_hour(monkeypatch):
    service, _ = _words_wake(monkeypatch, None)             # the keeper had no speech: Home could only drop it
    assert service.name_heard("NAME 1.00 words") is False
    assert getattr(service.home, "woke_by", None) is None and not service.words_times


def test_a_click_is_not_speech_a_clip_under_four_tenths_of_a_second_wakes_nothing(monkeypatch):
    clip = ({"ok": True, "started_ms_ago": 300, "ended_ms_ago": 0}, b"\x01\x00" * 1600)    # 0.1 s
    service, _ = _words_wake(monkeypatch, clip)
    assert service.name_heard("NAME 1.00 words") is False and getattr(service.home, "woke_by", None) is None


def test_a_real_clip_wakes_and_uses_one_of_the_hour_and_the_log_says_it_is_a_quiet_check(monkeypatch):
    import agent_service
    clip = ({"ok": True, "started_ms_ago": 2000, "ended_ms_ago": 0}, b"\x01\x00" * 16000)    # 1 s
    service, _ = _words_wake(monkeypatch, clip)
    logged = []
    monkeypatch.setattr(agent_service, "log", logged.append)
    assert service.name_heard("NAME 1.00 words") is True and len(service.words_times) == 1
    text = " ".join(logged)
    assert "waking up (soft word), MaiPai Home answers" not in text and "quiet check" in text


def _burst_service(monkeypatch):
    service, events = rig(monkeypatch)
    import agent_service
    monkeypatch.setattr(agent_service, "SOFT_WORD_MODE", "words")
    service.name_q = agent_service.queue.Queue()
    service.cooldown = 0.0
    asleep(service)
    on(service)
    clip = ({"ok": True, "started_ms_ago": 3000, "ended_ms_ago": 900}, b"\x01\x00" * 16000)
    monkeypatch.setattr(service, "take_overheard", lambda: clip)
    monkeypatch.setattr(service, "_run", lambda fn, *a: fn(*a))
    return service, agent_service


def test_a_closed_conversation_holds_new_quiet_checks_so_the_robots_own_reply_cannot_start_another(monkeypatch):
    """Cooldown ran from the wake start (15 s), so a long reply outlived it: its tail, or the room's echo, woke a new quiet check with no new human speech."""
    service, agent_service = _burst_service(monkeypatch)
    now = agent_service.time.monotonic()
    service.watch_conversation(now, open_now=True)          # a quiet wake that Home answered is open
    service.watch_conversation(now + 20, open_now=False)    # and it closes
    assert service.soft_hold_until == now + 20 + agent_service.SOFT_HOLD_S
    service._read_listener(_listener("BURST 1.4"))
    service.take_names(now + 21, waiting=True)
    assert getattr(service.home, "woke_by", None) is None
    service._read_listener(_listener("BURST 1.4"))
    service.take_names(now + 20 + agent_service.SOFT_HOLD_S + 1, waiting=True)
    assert service.home.woke_by == "soft_word"


def test_a_dropped_quiet_check_does_not_hold_the_next_name(monkeypatch):
    service, agent_service = _burst_service(monkeypatch)
    now = agent_service.time.monotonic()
    service.soft_check_open = True     # name_heard set this before the quiet Home session opened
    service._wake_home("soft word")
    service.watch_conversation(now, open_now=True)
    gate = threading.Barrier(2)
    dropped = threading.Thread(target=lambda: (gate.wait(), service.soft_dropped()))
    dropped.start()
    gate.wait()
    service.watch_conversation(now + 1, open_now=False)
    dropped.join()
    assert service.soft_hold_until == 0.0


def test_a_real_wake_clears_the_quiet_check_marker_and_keeps_the_hold(monkeypatch):
    service, agent_service = _burst_service(monkeypatch)
    now = agent_service.time.monotonic()
    service._wake_home("soft word")
    service._wake_home("wake word")
    service.watch_conversation(now, open_now=True)
    service.watch_conversation(now + 1, open_now=False)
    assert service.soft_hold_until == now + 1 + agent_service.SOFT_HOLD_S


def test_an_unconfirmed_soft_word_leaves_only_the_short_drop_cooldown(monkeypatch):
    service, agent_service = _burst_service(monkeypatch)
    service._wake_home("soft word")
    assert service.cooldown > agent_service.time.monotonic() + 14

    service.soft_dropped()
    remaining = service.cooldown - agent_service.time.monotonic()
    assert 0 <= remaining <= 2


def test_a_confirmed_soft_word_keeps_the_full_cooldown_after_conversation(monkeypatch):
    service, agent_service = _burst_service(monkeypatch)
    now = agent_service.time.monotonic()
    service._wake_home("soft word")
    service.soft_engaged()
    service.watch_conversation(now, open_now=True)
    service.watch_conversation(now + 20, open_now=False)
    assert service.cooldown >= now + 14


def test_a_conversation_that_never_closed_sets_no_hold(monkeypatch):
    service, agent_service = _burst_service(monkeypatch)
    now = agent_service.time.monotonic()
    service.watch_conversation(now, open_now=False)         # asleep and idle: nothing closed
    service.watch_conversation(now + 1, open_now=True)
    assert service.soft_hold_until == 0.0


def test_the_name_said_just_after_a_dropped_check_is_heard(monkeypatch):
    """Home declined a burst (a television): the spotter's own 10 s quiet then ignored a real "Reachy" with no log and no count."""
    service, agent_service = _burst_service(monkeypatch)
    service._read_listener(_listener("BURST 1.4"))
    service.take_names(agent_service.time.monotonic(), waiting=True)
    assert service.home.woke_by == "soft_word"
    service.soft_dropped()
    service.home.woke_by = None
    service.app_running = False
    service._read_listener(_listener("BURST 1.4"))
    service.take_names(agent_service.time.monotonic() + 3, waiting=True)
    assert service.home.woke_by == "soft_word"


def test_the_name_said_ten_seconds_after_a_conversation_is_heard(monkeypatch):
    service, agent_service = _burst_service(monkeypatch)
    now = agent_service.time.monotonic()
    service.watch_conversation(now, open_now=True)
    service.watch_conversation(now + 1, open_now=False)
    service._read_listener(_listener("BURST 1.4"))
    service.take_names(now + 11, waiting=True)
    assert service.home.woke_by == "soft_word"
