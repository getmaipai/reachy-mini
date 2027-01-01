"""Reply mood, tags, gestures, dance, games and taught moves, driven through the session's own handler and the body helper."""
import asyncio
import json
import math
import sys

import numpy as np
import pytest

import home_client
import home_shows
import reply_clips

from test_home_cue_wiring import listen, wait_for
from test_turn_to import FakeProc, run_main

SETTINGS = ("AGENT_REPLY_MOOD", "AGENT_SENTENCE_GESTURES", "AGENT_MUSIC_DANCE", "AGENT_BODY_GAMES", "AGENT_TEACH_MOVES")


@pytest.fixture(autouse=True)
def clean_settings(monkeypatch, tmp_path):
    for name in SETTINGS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "hub"))
    monkeypatch.setattr(home_shows, "TAUGHT_FILE", str(tmp_path / "taught.json"))
    monkeypatch.setattr(home_shows, "NOISE_FILE", str(tmp_path / "noise.json"))


def voice_with_body():
    voice = home_client.HomeVoice()
    voice.body = home_client.BodyFeatures(enabled=True)
    voice.body.proc = FakeProc()
    return voice


def shown(voice):
    return [line for line in map(json.loads, list(voice.body.lines.queue)) if line["command"] == "show"]


def helper(monkeypatch):
    holder = {}
    run_main(monkeypatch, [json.dumps({"command": "listening"})], holder)
    return holder["manager"], sys.stdin


# ---- P1: the mood cue


MOOD = {"type": "cue", "cue": "mood", "mood": "happy"}


def test_plan_p1_the_mood_cue_is_asked_for_and_shown_only_when_switched_on(monkeypatch, capsys):
    voice, lines = listen([MOOD])
    assert lines == [] and "reply_mood" not in voice.shows.capabilities(home_client.HELLO_CAPABILITIES)
    monkeypatch.setenv("AGENT_REPLY_MOOD", "1")
    voice, lines = listen([MOOD])
    assert lines == [{"command": "show", "kind": "mood", "mood": "happy"}]
    assert "reply_mood" in voice.shows.capabilities(home_client.HELLO_CAPABILITIES)
    assert "MOOD happy" in capsys.readouterr().out


def test_plan_p1_the_body_helper_moves_the_head_for_a_mood(monkeypatch):
    manager, stdin = helper(monkeypatch)
    stdin.lines.append(json.dumps({"command": "show", "kind": "mood", "mood": "doubt"}))
    assert wait_for(lambda: any(move.target_head_pose[3] != 0 for move in manager.moves))


def test_plan_p1_the_eyes_take_the_moods_color():
    source = open(home_client.__file__.replace("home_client.py", "agent_service.py")).read()
    assert 'word == "MOOD"' in source and "reply_clips.MOOD_CLIPS" in source


# ---- P2: tags in a reply


def test_plan_p2_a_tag_in_the_reply_is_shown_and_never_kept_in_the_line(monkeypatch, capsys):
    monkeypatch.setenv("AGENT_REPLY_MOOD", "1")
    _, lines = listen([{"type": "transcript", "role": "assistant", "text": "[sad] I am sorry. [rain]It rains[/rain]"}])
    assert lines == [{"command": "show", "kind": "mood", "mood": "sad"}]
    out = capsys.readouterr().out
    assert "ASSISTANT I am sorry. It rains" in out and "[" not in out


# ---- P25: the clip table


def write_library(tmp_path, seconds=6.0):
    folder = tmp_path / "hub" / reply_clips.LIBRARY_CACHE / "snapshots" / "abc"
    folder.mkdir(parents=True)
    times = [i / 10 for i in range(int(seconds * 10) + 1)]
    turn = math.radians(20)
    head = [[math.cos(turn), -math.sin(turn), 0, 0], [math.sin(turn), math.cos(turn), 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    data = {"time": times, "set_target_data": [{"head": head, "antennas": [0.5, -0.5]} for _ in times]}
    (folder / "cheerful1.json").write_text(json.dumps(data))


def test_plan_p25_every_mood_but_neutral_has_a_clip_with_a_plain_name():
    from maipai_bot_host.reply_tags import MOODS

    assert set(reply_clips.MOOD_CLIPS) == set(MOODS) - {"neutral"}
    assert all(plain and not plain[-1].isdigit() for _, plain in reply_clips.MOOD_CLIPS.values())


def test_plan_p25_a_stock_clip_is_cut_to_three_seconds_and_eases_back(monkeypatch, tmp_path, capsys):
    write_library(tmp_path)
    import body_show

    steps, what = body_show.mood_steps("happy", (0.0, 0.0), 100.0)
    assert what == "cheerful clip" and steps[-1][0] + body_show.STEP_S == pytest.approx(103.0)
    assert steps[0][1][1] == pytest.approx(20.0) and steps[-1][1][1] == pytest.approx(0.0)
    manager, stdin = helper(monkeypatch)
    stdin.lines.append(json.dumps({"command": "show", "kind": "mood", "mood": "happy"}))
    assert wait_for(lambda: any(move.target_head_pose[5] == pytest.approx(20.0) for move in manager.moves))
    assert "show: mood: cheerful clip" in capsys.readouterr().err


# ---- P70: a gesture for each sentence


def test_plan_p70_each_sentence_asks_for_one_move_when_switched_on(monkeypatch):
    said = {"type": "transcript", "role": "assistant", "text": "Would you like some tea?"}
    assert listen([said])[1] == []
    monkeypatch.setenv("AGENT_SENTENCE_GESTURES", "1")
    assert listen([said])[1] == [{"command": "show", "kind": "gesture", "name": "tilt"}]


def test_plan_p70_the_body_helper_performs_the_sentences_gesture(monkeypatch):
    manager, stdin = helper(monkeypatch)
    stdin.lines.append(json.dumps({"command": "show", "kind": "gesture", "name": "tilt"}))
    assert wait_for(lambda: any(move.target_head_pose[3] != 0 for move in manager.moves))


# ---- P71: dancing to music


def tone(seconds):
    t = np.arange(int(16000 * seconds)) / 16000
    beat = 0.25 + 0.75 * (np.sin(2 * np.pi * 2.0 * t) > 0.3)          # 120 beats a minute
    wave = (np.sin(2 * np.pi * 440 * t) + np.sin(2 * np.pi * 660 * t)) * 0.2 * beat
    return (wave * 32767).astype("<i2").tobytes()


def feed(voice, audio, speaking=False):
    clock = [0.0]
    voice.shows.clock = lambda: clock[0]
    for start in range(0, len(audio), 640):
        clock[0] += 0.02
        voice.shows.audio(audio[start:start + 640], speaking)


def test_plan_p71_steady_music_starts_a_dance_and_talking_stops_it(monkeypatch):
    voice = voice_with_body()
    feed(voice, tone(8))
    assert shown(voice) == []
    monkeypatch.setenv("AGENT_MUSIC_DANCE", "1")
    voice = voice_with_body()
    feed(voice, tone(8))
    assert shown(voice) == [{"command": "show", "kind": "dance", "on": True}]
    feed(voice, tone(0.1), speaking=True)
    assert shown(voice)[-1] == {"command": "show", "kind": "dance", "on": False}


def test_plan_p71_the_body_helper_sways_while_dancing(monkeypatch):
    manager, stdin = helper(monkeypatch)
    stdin.lines.append(json.dumps({"command": "show", "kind": "dance", "on": True}))
    assert wait_for(lambda: len({round(move.target_head_pose[3]) for move in manager.moves} - {0}) >= 2, 8.0)


# ---- P82: the tilt game


def run_game(voice, states, monkeypatch, capsys):
    monkeypatch.setattr(home_shows, "GAME_POLL_S", 0.001)
    monkeypatch.setattr(home_shows, "GAME_IDLE_S", 0.3)
    voice.shows.read_state = lambda: next(states, {"head_pose": {"roll": 0, "yaw": 0, "pitch": 0}, "antennas_position": [0, 0]})

    async def talk():
        handler = voice.reply_handler(None, home_client.Player(), home_client.IdleClock(0))
        handler.transcript("user", "Let's play the tilt game")
        if voice.shows.task is not None:
            await asyncio.wait_for(voice.shows.task, 5)

    asyncio.run(talk())
    return [line[4:] for line in capsys.readouterr().out.splitlines() if line.startswith("SAY ")]


def state(roll):
    return {"head_pose": {"roll": roll, "yaw": 0, "pitch": 0}, "antennas_position": [0, 0]}


def test_plan_p82_a_head_tilt_answers_the_quiz(monkeypatch, capsys):
    assert run_game(voice_with_body(), iter([]), monkeypatch, capsys) == []
    monkeypatch.setenv("AGENT_BODY_GAMES", "1")
    said = run_game(voice_with_body(), iter([state(0), state(0), state(-0.4)]), monkeypatch, capsys)
    assert "Which is bigger?" in said[0] and said[1].startswith("Right!")
    assert said[-1] == home_shows.GAME_LINES["idle"]


# ---- P83: teach a move


def test_plan_p83_a_move_taught_by_hand_is_kept_and_played_back(monkeypatch, capsys):
    monkeypatch.setenv("AGENT_TEACH_MOVES", "1")
    monkeypatch.setattr(home_shows, "TEACH_S", 0.3)
    monkeypatch.setattr(home_shows, "TEACH_HZ", 50.0)
    voice = voice_with_body()
    modes, angle = [], [0.0]
    voice.shows.set_motors = modes.append

    def read():
        angle[0] += 0.02
        return {"head_pose": {"roll": 0, "yaw": angle[0], "pitch": 0}, "antennas_position": [0, 0]}

    voice.shows.read_state = read

    async def talk():
        handler = voice.reply_handler(None, home_client.Player(), home_client.IdleClock(0))
        handler.transcript("user", "Learn a new move")
        await asyncio.wait_for(voice.shows.task, 5)
        handler.transcript("user", "Do my move")

    asyncio.run(talk())
    assert modes == ["gravity_compensation", "enabled"]
    (replay,) = shown(voice)
    assert replay["kind"] == "frames" and replay["frames"][-1][1] > 0
    assert home_shows.TEACH_LINES["done"] in capsys.readouterr().out


def test_plan_p83_the_motors_are_held_again_when_recording_fails(monkeypatch):
    monkeypatch.setenv("AGENT_TEACH_MOVES", "1")
    voice = voice_with_body()
    modes = []

    def motors(mode):
        modes.append(mode)
        if mode == "gravity_compensation":
            raise OSError("no")

    voice.shows.set_motors = motors
    asyncio.run(voice.shows.teach())
    assert modes == ["gravity_compensation", "enabled"]


def test_plan_p83_the_body_helper_plays_the_taught_frames(monkeypatch):
    manager, stdin = helper(monkeypatch)
    stdin.lines.append(json.dumps({"command": "show", "kind": "frames", "frames": [[0.0, 15.0, 0.0, 0.0], [0.5, 25.0, 0.0, 0.0]]}))
    assert wait_for(lambda: any(move.target_head_pose[5] == pytest.approx(25.0) for move in manager.moves))
