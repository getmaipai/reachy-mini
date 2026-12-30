"""MaiPai Home unreachable: the robot says so once, answers every wake, stays alive, and says once that Home is back."""
import pytest

import agent_service
import home_pair
from test_home_mode import companion

DOWN = "could not reach MaiPai Home at http://192.0.2.20:8787 (refused); check that Home is on"
SIGN_IN_DOWN = "could not reach Home at http://192.0.2.20:8787 (refused); check the address in AGENT_HOME_URL and retry. If Home"
DROP = "the voice session stopped (ConnectionClosedError: no close frame received or sent)"


def rig(monkeypatch):
    events, clock = [], [1000.0]
    service = companion(monkeypatch, events)
    service.spoken = []
    monkeypatch.setattr(agent_service.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(agent_service, "get_json", lambda path: {"head_pose": {"yaw": 0.0, "pitch": 0.0}})
    monkeypatch.setattr(service, "_run", lambda fn, *args: fn(*args))
    monkeypatch.setattr(service, "say_clip", service.spoken.append)
    monkeypatch.setattr(service, "_camera_back", lambda: None)
    return service, clock


def wake_and_fail(service, why=DOWN):
    service._wake_and_chat("wake word")
    service.home_closed(why)


@pytest.mark.parametrize("why", [
    DOWN, SIGN_IN_DOWN,
    "Home answered 502 on /api/auth/devices/redeem: Bad Gateway; check Home and retry",
    "Home refused the voice connection (503); run home_pair.py",
])
def test_these_faults_mean_home_is_unreachable(why):
    assert home_pair.unreachable(why)


@pytest.mark.parametrize("why", ["this robot is not paired with MaiPai Home; pair it", "Home answered 404: full duplex voice is off there", DROP])
def test_these_faults_do_not(why):
    assert not home_pair.unreachable(why)


def test_a_wake_with_home_down_says_so_and_stays_up(monkeypatch):
    service, clock = rig(monkeypatch)
    wake_and_fail(service)
    assert service.spoken == ["brain.lost"]
    assert service.reconnecting() and "sleep" not in service.home.said   # alive: it sways and keeps trying


def test_the_line_is_said_once_however_many_retries_fail(monkeypatch):
    service, clock = rig(monkeypatch)
    wake_and_fail(service)
    for _ in range(5):
        clock[0] += 9
        service.reconnect_tick(asleep=False)
        service.home_closed(DOWN)
    assert service.spoken == ["brain.lost"]


def test_every_later_wake_is_answered(monkeypatch):
    service, clock = rig(monkeypatch)
    wake_and_fail(service)
    clock[0] += 500
    service.reconnect_tick(asleep=False)                  # gave up and lay down
    assert "sleep" in service.home.said
    wake_and_fail(service)
    assert service.spoken == ["brain.lost", "brain.retry"]
    assert service.reconnecting()


def test_a_wake_from_sleep_keeps_trying_while_the_head_is_still_on_its_way_up(monkeypatch):
    service, clock = rig(monkeypatch)
    wake_and_fail(service)                                # a refused connection fails at once
    service.reconnect_tick(asleep=True)
    assert service.reconnecting()
    clock[0] += 20
    service.reconnect_tick(asleep=True)                   # really put to sleep by someone
    assert not service.reconnecting()


def test_a_short_drop_mid_conversation_says_nothing(monkeypatch):
    service, clock = rig(monkeypatch)
    service.home.active = True
    service.home_closed(DROP)
    clock[0] += 6
    service.reconnect_tick(asleep=False)
    service.reconnected()
    assert service.spoken == []


def test_back_is_said_once_when_the_check_in_succeeds_again(monkeypatch):
    service, clock = rig(monkeypatch)
    wake_and_fail(service)
    service.home_status("back")
    service.home_status("back")
    service.reconnected()
    assert service.spoken == ["brain.lost", "brain.back"]


def test_back_is_said_when_a_retry_gets_through_first(monkeypatch):
    service, clock = rig(monkeypatch)
    wake_and_fail(service)
    clock[0] += 9
    service.reconnect_tick(asleep=False)
    service.reconnected()
    assert service.spoken == ["brain.lost", "brain.back"]


def test_it_does_not_talk_over_the_person_who_just_woke_it(monkeypatch):
    service, clock = rig(monkeypatch)
    wake_and_fail(service)
    service._wake_and_chat("wake word")
    service.reconnected()
    assert service.spoken == ["brain.lost"]


def test_an_outage_nobody_noticed_is_never_announced(monkeypatch):
    service, clock = rig(monkeypatch)
    service.home_status("away")
    service.home_status("back")
    assert service.spoken == []


def test_the_outage_lines_are_in_the_installed_pack():
    import clip_rules
    pack = clip_rules.load_pack()
    for clip_id in ("brain.lost", "brain.retry", "brain.back"):
        assert clip_id in pack


def test_with_home_known_away_a_retry_does_not_take_the_microphone_from_local_commands(monkeypatch):
    """An open retry can hang for 30 s on a dead link, and the robot does not hear its name meanwhile."""
    service, clock = rig(monkeypatch)
    service.local = type("Local", (), {"warm": lambda s: None, "close": lambda s: None,
                                       "listen": lambda s: "", "handle": lambda s, heard: None})()
    service.home_status("away")
    service._wake_and_chat("wake word")
    before = list(service.home.said)
    clock[0] += 9
    service.reconnect_tick(asleep=False)
    assert service.home.said == before and not service.home.active
    service.home_status("back")
    clock[0] += 9
    service.reconnect_tick(asleep=False)
    assert service.home.said == before + ["reconnect"]


def test_giving_up_waits_for_the_sway_to_finish_before_lying_down(monkeypatch):
    """The daemon rejects a move while another runs: the robot stayed sitting up and was woken again."""
    service, clock = rig(monkeypatch)
    wake_and_fail(service)
    waited = []
    monkeypatch.setattr(agent_service.time, "sleep", waited.append)
    clock[0] += 9
    service.reconnect_tick(asleep=False)                  # sways for 3 s
    clock[0] += 1
    service._sleep_home("Home did not come back")
    assert waited and waited[-1] >= 1.5                      # the rest of the antenna wave


def test_home_coming_back_while_the_robot_sleeps_says_nothing(monkeypatch):
    """Owner, 2026-12-20: it said "I'm back" with its head down. A sleeping robot does not announce itself."""
    service, clock = rig(monkeypatch)
    wake_and_fail(service)
    service._sleep_home("Home did not come back")
    service.spoken.clear()
    service.home_status("back")
    service.reconnected()
    assert service.spoken == []
    service.home_status("away")                                 # and a later outage is still told once awake
    service.last_asleep = False
    service.told_away = True
    service.home_status("back")
    assert service.spoken == ["brain.back"]


def test_a_reconnect_does_not_chime_but_a_persons_wake_still_does(monkeypatch):
    """Owner, 2026-12-20: "why does it keep chiming": every reconnect while Home flapped played the ready chime."""
    service, clock = rig(monkeypatch)
    rang = []
    monkeypatch.setattr(agent_service.CUE, "home_chime", lambda: rang.append(1) or True)
    wake_and_fail(service)
    assert service.home_hearing() is True and len(rang) == 1        # the person woke it
    clock[0] += 6
    service.reconnect_tick(asleep=False)
    assert service.home_hearing() is False and len(rang) == 1       # the reconnect is silent
    service._wake_and_chat("wake word")
    assert service.home_hearing() is True and len(rang) == 2


def test_losing_home_with_nobody_talking_is_silent_both_ways(monkeypatch):
    service, clock = rig(monkeypatch)
    service.home.active = True
    service.asked = False
    service.home_closed(DOWN)
    assert service.spoken == [] and service.reconnecting()
    service.reconnected()
    service.home_status("back")
    assert service.spoken == []


@pytest.mark.parametrize("why", ["revive", "resume", "announce", "soft word", "look", "question asked"])
def test_a_wake_no_person_asked_for_does_not_announce_the_outage(monkeypatch, why):
    service, clock = rig(monkeypatch)
    service._wake_and_chat(why)
    service.home_closed(DOWN)
    assert service.spoken == []


def test_each_retry_waves_the_antennas_and_leaves_them_where_they_were(monkeypatch):
    service, clock = rig(monkeypatch)
    posts = []
    monkeypatch.setattr(agent_service, "post", lambda path, body=None, timeout=30: posts.append((path, body)))
    monkeypatch.setattr(agent_service, "get_json", lambda path: {"antennas_position": [0.1, -0.1], "head_pose": {}})
    monkeypatch.setattr(agent_service.threading, "Thread", lambda target, args=(), daemon=True, **_k: type("T", (), {"start": lambda self: target(*args), "is_alive": lambda self: False})())
    monkeypatch.setattr(agent_service, "SEARCH_PAUSE", lambda seconds: None)
    service.home_closed(DOWN)
    clock[0] += 9
    service.reconnect_tick(asleep=False)
    waves = [body["antennas"] for path, body in posts if path == "/api/move/goto" and "antennas" in body]
    assert len(waves) >= 3 and waves[0] != [0.1, -0.1] and waves[-1] == [0.1, -0.1]
    assert not any("head_pose" in body for _p, body in posts if body)
