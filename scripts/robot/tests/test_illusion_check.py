"""Tests for illusion_check.py with log excerpts recorded from the robot on 2026-12-25 (spoken words never appear in them)."""
import datetime
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import illusion_check as ic  # noqa: E402
import illusion_scenes  # noqa: E402

NOW = datetime.datetime(2026, 12, 25, 8, 0, 0)
SINCE = datetime.datetime(2026, 12, 25, 7, 0, 0)

AGENT = b"""2026-12-25 07:08:11 waking up (wake word), MaiPai Home is away: local commands
2026-12-25 07:08:12 MaiPai Home is away: saying clip_away myself
2026-12-25 07:08:13 local command: time
2026-12-25 07:09:00 microphone open 159 ms after the wake
2026-12-25 07:09:01 ready to talk (Home hears you 1300 ms after the wake)
2026-12-25 07:09:30 microphone open 300 ms after the wake
2026-12-25 07:10:00 lost Home: staying up and reconnecting for up to 60 s
2026-12-25 07:10:30 Home is back
2026-12-25 07:11:00 heard its name (0.91): waking quietly, Home decides whether it was meant for it
2026-12-25 07:11:20 the words were not for the robot: back to sleep, quietly
2026-12-25 07:12:00 link gateway=192.0.2.1:ok brain=n/a
2026-12-25 07:12:01 \x00\xff\xfe[reachy-eyes] Failed to initialize: binary bytes \xc3
Traceback (most recent call last):
2026-12-25 06:00:00 microphone open 9000 ms after the wake
"""

HOME = b"""06:59:59 move: face lock head 1.0 -> 2.0 deg, pitch 0.0 -> 1.0, 0.3 s
07:30:00 move: face lock head -22.7 -> -19.9 deg, pitch -31.5 -> -30.0, 0.3 s
07:30:05 cue: sound started
move: sound refused (holding a face)
sound: loud but no glance, the bearing did not change (a held value)
sound: loud but no glance, the head was moving
sound: loud but the sound card gave no bearing
07:30:09 cue: sound skipped (already looking)
07:31:00 shared look picture not sent: URLError
07:31:10 move: cue head -20.2 -> -19.9 deg, pitch -33.9 -> -30.0, 0.5 s
07:32:00 turn: sending target=12.0 (clear speaker)
07:33:00 turn clock: waited 2.1 s for Home (first sound 1.0 s, 1 thinking motions, answered)
07:34:00 pose: listening on (woke by wake_word, Home hears the microphone)
"""


def logs_for(agent=AGENT, home=HOME, now=NOW):
    return {"agent": ic.stamp_agent(ic.decode(agent).splitlines()),
            "home": ic.stamp_home(ic.decode(home).splitlines(), now)}


def judge(bid, logs=None, since=SINCE, until=NOW):
    ic.compile_evidence()
    return ic.judge(bid, logs or logs_for(), since, until)


class Scenes(unittest.TestCase):
    def test_ten_scenes_each_with_a_sentence(self):
        self.assertEqual(len(illusion_scenes.SCENES), 10)
        for scene in illusion_scenes.SCENES:
            self.assertTrue(scene["do"].endswith((".", "?\"")))

    def test_every_behavior_has_evidence_rules(self):
        self.assertEqual(sorted(ic.EVIDENCE), sorted(illusion_scenes.behavior_ids()))

    def test_every_pattern_compiles_and_names_a_log(self):
        ic.compile_evidence()
        for spec in ic.EVIDENCE.values():
            for key in ("fired", "tried", "refused", "evidence"):
                for log, rx in spec.get(key, []):
                    self.assertIn(log, ("agent", "home"))


class Parsing(unittest.TestCase):
    def test_binary_bytes_do_not_break_the_read(self):
        lines = ic.stamp_agent(ic.decode(AGENT).splitlines())
        self.assertTrue(any("Failed to initialize" in t for _, t in lines))
        self.assertFalse(any("\x00" in t for _, t in lines))

    def test_unstamped_agent_line_takes_the_line_before(self):
        lines = ic.stamp_agent(["2026-12-25 07:00:00 a", "Traceback (most recent call last):"])
        self.assertEqual(lines[1][0], datetime.datetime(2026, 12, 25, 7, 0, 0))

    def test_home_days_step_back_across_midnight(self):
        now = datetime.datetime(2026, 12, 25, 0, 5, 0)
        lines = ic.stamp_home(["23:50:00 a", "unstamped", "00:01:00 b"], now)
        self.assertEqual(lines[0][0], datetime.datetime(2026, 12, 24, 23, 50, 0))
        self.assertEqual(lines[1][0], datetime.datetime(2026, 12, 24, 23, 50, 0))
        self.assertEqual(lines[2][0], datetime.datetime(2026, 12, 25, 0, 1, 0))

    def test_times_must_be_readable(self):
        with self.assertRaises(ValueError):
            ic.parse_time("tomorrow")


class Behaviors(unittest.TestCase):
    def test_face_lock_fires_only_inside_the_window(self):
        self.assertEqual(judge("turns_to_person"), (ic.FIRED, "x1"))

    def test_sound_glance_refused_with_reasons_and_tried_count(self):
        status, detail = judge("sound_glance")
        self.assertEqual(status, ic.REFUSED)
        self.assertIn("holding a face x1", detail)
        self.assertIn("the head was moving x1", detail)
        self.assertIn("the bearing did not change (a held value) x1", detail)
        self.assertIn("already looking x1", detail)
        self.assertIn("the sound card gave no bearing x1", detail)
        self.assertIn("tried 1", detail)

    def test_sound_glance_fires_when_the_head_moves(self):
        home = HOME + b"07:35:00 move: sound head 0.0 -> 40.0 deg, pitch 0.0, 0.5 s\n"
        self.assertEqual(judge("sound_glance", logs_for(home=home))[0], ic.FIRED)

    def test_shared_look_failure_is_refused_and_names_the_reason(self):
        status, detail = judge("shared_look")
        self.assertEqual(status, ic.REFUSED)
        self.assertIn("URLError x1", detail)

    def test_no_line_yet_names_the_session(self):
        self.assertEqual(judge("greets")[0], ic.NO_LINE)
        self.assertIn("hum-greeting", judge("greets")[1])
        self.assertEqual(judge("cut_in_stops")[0], ic.NO_LINE)

    def test_name_answers_and_ignores(self):
        self.assertEqual(judge("name_answers")[0], ic.FIRED)
        self.assertEqual(judge("name_ignores")[0], ic.FIRED)

    def test_answers_and_listening(self):
        self.assertEqual(judge("tease_answers")[0], ic.FIRED)

    def test_stays_quiet_is_refused_when_it_spoke_up(self):
        status, detail = judge("stays_quiet")
        self.assertEqual(status, ic.REFUSED)
        self.assertIn("turn clock: waited", detail)

    def test_stays_quiet_fires_when_voices_were_heard_and_it_did_not_answer(self):
        home = b"07:32:00 turn: sending target=12.0 (clear speaker)\n"
        self.assertEqual(judge("stays_quiet", logs_for(home=home))[0], ic.FIRED)

    def test_stays_quiet_not_seen_with_no_voices(self):
        self.assertEqual(judge("stays_quiet", logs_for(home=b"07:32:00 look: paused (no face in view)\n"))[0], ic.NOT_SEEN)

    def test_idle_life_and_not_frozen(self):
        self.assertEqual(judge("idle_life")[0], ic.FIRED)
        self.assertEqual(judge("not_frozen")[0], ic.FIRED)

    def test_frozen_is_refused(self):
        agent = AGENT + b"2026-12-25 07:20:00 awake but not moving for 60 s: restarting the conversation\n"
        status, detail = judge("not_frozen", logs_for(agent=agent))
        self.assertEqual((status, detail), (ic.REFUSED, "awake but not moving x1"))

    def test_home_unreachable_behaviors(self):
        self.assertEqual(judge("says_away")[0], ic.FIRED)
        self.assertEqual(judge("local_commands")[0], ic.FIRED)
        self.assertEqual(judge("reconnects")[0], ic.FIRED)

    def test_home_never_came_back_is_refused_when_it_did_not(self):
        agent = b"2026-12-25 07:10:00 Home did not come back: going to sleep\n"
        status, detail = judge("reconnects", logs_for(agent=agent))
        self.assertEqual(status, ic.REFUSED)
        self.assertIn("Home did not come back", detail)

    def test_empty_window_is_not_seen(self):
        far = datetime.datetime(2026, 12, 24, 1, 0, 0)
        self.assertEqual(judge("turns_to_person", since=far, until=far + datetime.timedelta(minutes=5))[0], ic.NOT_SEEN)


class KnownAnswer(unittest.TestCase):
    def test_recorded_excerpts_give_the_recorded_report(self):
        import io
        import contextlib
        d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            ic.main(["--agent-log", d + "/illusion-agent.log", "--home-log", d + "/illusion-home.log",
                     "--now", "2026-12-25 08:00:00", "--hours", "1"])
        with open(d + "/illusion-expected.txt", encoding="utf-8") as f:
            self.assertEqual(out.getvalue(), f.read())

    def test_scenes_page_lists_every_scene_and_a_missing_one_fails(self):
        import tempfile
        self.assertEqual(ic.lint_scenes(ic.PAGE), [])
        with tempfile.TemporaryDirectory() as tmp:
            page = os.path.join(tmp, "p.md")
            with open(ic.PAGE, encoding="utf-8") as f, open(page, "w", encoding="utf-8") as g:
                g.write(f.read().replace("**Leave it alone.**", "**Gone.**"))
            self.assertEqual(len(ic.lint_scenes(page)), 1)


class Report(unittest.TestCase):
    def test_wake_times_use_the_window(self):
        times = ic.wake_times(logs_for(), SINCE, NOW)
        self.assertEqual(times["microphone open"], (2, 229.5, 300))
        self.assertEqual(times["ready to talk"], (1, 1300, 1300))

    def test_report_has_one_line_per_behavior_and_never_prints_log_text(self):
        lines = ic.report(logs_for(), SINCE, NOW)
        statuses = (ic.FIRED, ic.REFUSED, ic.NOT_SEEN, ic.NO_LINE)
        behavior_lines = [l for l in lines if l.startswith("  ") and l.strip().startswith(statuses)]
        self.assertEqual(len(behavior_lines), len(illusion_scenes.behavior_ids()))
        text = "\n".join(lines)
        self.assertNotIn("clip_away", text)
        self.assertNotIn("0.91", text)
        self.assertIn("Totals:", lines[-1])

    def test_main_reads_local_files(self):
        import io
        import tempfile
        import contextlib
        with tempfile.TemporaryDirectory() as tmp:
            a, h = os.path.join(tmp, "a.log"), os.path.join(tmp, "h.log")
            with open(a, "wb") as f:
                f.write(AGENT)
            with open(h, "wb") as f:
                f.write(HOME)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = ic.main(["--agent-log", a, "--home-log", h, "--now", "2026-12-25 08:00:00", "--hours", "1"])
            self.assertEqual(code, 0)
            self.assertIn("Scene 2: Clap off to one side", out.getvalue())

    def test_unreachable_robot_says_what_to_do(self):
        import io
        import contextlib
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = ic.main(["--since", "2026-12-25 07:00", "--host", "nobody@127.0.0.1", "--key", "/nonexistent"])
        self.assertEqual(code, 2)
        self.assertIn("Check the robot is on", out.getvalue())


if __name__ == "__main__":
    unittest.main()
