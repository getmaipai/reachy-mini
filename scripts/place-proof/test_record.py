"""The sweep recorder, with a fake head and a fake camera. No robot and no real picture is used."""
import json
import tempfile
import unittest
from pathlib import Path

from record import record_sweep, sweep_yaws


class SweepYawTests(unittest.TestCase):
    def test_default_covers_both_sides_through_zero(self):
        self.assertEqual(sweep_yaws(), [-135.0, -90.0, -45.0, 0.0, 45.0, 90.0, 135.0])

    def test_never_passes_the_limit(self):
        self.assertEqual(sweep_yaws(limit_deg=100.0, step_deg=60.0), [-60.0, 0.0, 60.0])


class RecordSweepTests(unittest.TestCase):
    def run_sweep(self, grab, name="kitchen-day1"):
        self.moves, self.sleeps = [], []
        out = Path(tempfile.mkdtemp())

        def move(yaw, pitch):
            self.moves.append((yaw, pitch))
            return yaw - 1.0, pitch            # the head reports where it really stopped

        manifest = record_sweep(name, out, move, grab, [-45.0, 0.0, 45.0], pitch=5.0, settle_s=0.5,
                                sleep=self.sleeps.append, clock=lambda: 1765800000.0)
        return out, manifest

    def test_writes_one_picture_per_view_and_a_manifest(self):
        frames = iter([b"jpeg-a", b"jpeg-b", b"jpeg-c"])
        out, manifest = self.run_sweep(lambda: next(frames))
        self.assertEqual(self.moves, [(-45.0, 5.0), (0.0, 5.0), (45.0, 5.0)])
        self.assertEqual(self.sleeps, [0.5, 0.5, 0.5])
        self.assertEqual((out / "kitchen-day1" / "view_0.jpg").read_bytes(), b"jpeg-a")
        self.assertEqual((out / "kitchen-day1" / "view_2.jpg").read_bytes(), b"jpeg-c")
        saved = json.loads((out / "kitchen-day1" / "manifest.json").read_text())
        self.assertEqual(saved, manifest)
        self.assertEqual(saved["name"], "kitchen-day1")
        self.assertEqual(saved["taken_at"], 1765800000.0)
        self.assertEqual(saved["views"], [
            {"file": "view_0.jpg", "yaw": -46.0, "pitch": 5.0},
            {"file": "view_1.jpg", "yaw": -1.0, "pitch": 5.0},
            {"file": "view_2.jpg", "yaw": 44.0, "pitch": 5.0}])

    def test_a_missing_picture_is_left_out(self):
        frames = iter([b"jpeg-a", None, b"jpeg-c"])
        out, manifest = self.run_sweep(lambda: next(frames))
        self.assertEqual([v["file"] for v in manifest["views"]], ["view_0.jpg", "view_2.jpg"])
        self.assertFalse((out / "kitchen-day1" / "view_1.jpg").exists())

    def test_a_sweep_stops_when_the_robot_is_picked_up(self):
        answers = iter([False, False, False, False, True])   # two checks per view (before the move, after it): views 0 and 1 are free, held before view 2
        frames = iter([b"jpeg-a", b"jpeg-b", b"jpeg-c"])
        self.moves, self.sleeps = [], []
        out = Path(tempfile.mkdtemp())
        manifest = record_sweep("kitchen-day1", out, lambda y, p: (self.moves.append(y) or (y, p)), lambda: next(frames),
                                [-45.0, 0.0, 45.0], held=lambda: next(answers), sleep=self.sleeps.append)
        self.assertEqual(self.moves, [-45.0, 0.0])
        self.assertEqual([v["file"] for v in manifest["views"]], ["view_0.jpg", "view_1.jpg"])
        self.assertEqual(manifest["stopped"], "held")

    def test_a_picture_taken_while_held_is_dropped(self):
        answers = iter([False, True])             # free before the move, held after the head settled
        self.moves, self.sleeps = [], []
        out = Path(tempfile.mkdtemp())
        manifest = record_sweep("kitchen-day1", out, lambda y, p: (self.moves.append(y) or (y, p)), lambda: b"jpeg",
                                [0.0, 45.0], held=lambda: next(answers), sleep=self.sleeps.append)
        self.assertEqual(manifest["views"], [])
        self.assertEqual(manifest["stopped"], "held")
        self.assertFalse((out / "kitchen-day1" / "view_0.jpg").exists())

    def test_a_sweep_that_finishes_has_no_stopped_mark(self):
        out, manifest = self.run_sweep(lambda: b"x")
        self.assertNotIn("stopped", manifest)

    def test_a_name_with_a_path_in_it_is_refused(self):
        with self.assertRaises(ValueError) as caught:
            self.run_sweep(lambda: b"x", name="../kitchen")
        self.assertIn("letters, digits", str(caught.exception))
        self.assertEqual(self.moves, [])


if __name__ == "__main__":
    unittest.main()
