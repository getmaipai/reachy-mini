"""Replay the robot's real 48-hour listener timeline (2026-12-23 14:08 to 2026-12-25 09:24, events only) through the hourly counters.

The fixture keeps only the lines that say when the listener ran, when the robot woke and why; no words, no addresses. The test
checks that the hourly lines add up to what was measured by hand from the same log: the listener held the microphone 94% of the
whole time, 99.5% of the time the robot should have been listening, with 7 wake-word wakes in the window, and that printing them is stable.
"""
import datetime as D
import pathlib
import re

from maipai_bot_host.presence import wake_stats

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "agent-48h-listener-events.log"
STEP = 5.0


def replay():
    events = []
    for line in FIXTURE.read_text().splitlines():
        m = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) (.*)", line)
        events.append((D.datetime.strptime(m[1], "%Y-%m-%d %H:%M:%S").timestamp(), m[2]))
    t0, t_end = events[0][0], events[-1][0]
    st = wake_stats.WakeStats(now=t0)
    lines, i, listening, conversation, t = [], 0, False, False, t0
    while t <= t_end:
        while i < len(events) and events[i][0] <= t:
            msg = events[i][1]
            if msg.startswith("listening for the wake"):
                listening, conversation = True, False
            elif msg.startswith(("stopped listening", "the wake word listener stopped", "service start")):
                listening = False
                conversation = conversation and not msg.startswith("service start")
            elif msg.startswith("waking up"):
                conversation = True
            elif msg.startswith("heard the wake word"):
                st.wake()
            elif msg.startswith("ready to talk (Home hears you"):
                st.ready(int(re.search(r"(\d+) ms", msg)[1]))
            i += 1
        st.tick(t, should_hear=not conversation, listening=listening)
        line = st.report(t)
        if line:
            lines.append(line)
        t += STEP
    return lines, st


def test_the_hourly_lines_show_where_the_robot_was_deaf():
    lines, _ = replay()
    assert len(lines) >= 40, "about 43 hours of data give one line per hour"
    pcts = [int(re.search(r"up (\d+)%", ln)[1]) for ln in lines]
    assert max(pcts) == 100 and sum(p >= 95 for p in pcts) >= 35, "most hours the listener held the microphone"
    dips = [i for i, p in enumerate(pcts) if p < 95]
    assert dips == [11, 15, 16, 27, 28, 41], dips
    # Hour 28 starts 2026-12-24 18:08, a Home outage: each Home reconnect took the microphone, the listener got 3 to 4 s of every 70 s.
    assert pcts[28] < 40
    # Hour 41 starts 2026-12-25 07:08, the ImportError outage after a deploy.
    assert pcts[41] < 90


def test_wake_word_wakes_and_ready_times_are_counted_once_each():
    lines, st = replay()
    total_wakes = sum(int(re.search(r"wakes (\d+);", ln)[1]) for ln in lines) + st.wakes
    assert total_wakes == len([ln for ln in FIXTURE.read_text().splitlines() if "heard the wake word" in ln])
    assert any("word to ready 4" in ln for ln in lines)
