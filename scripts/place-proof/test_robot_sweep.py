"""The held-robot guard of robot_sweep, with fakes. No robot is touched."""
import unittest

from robot_sweep import start_guard


class GuardTests(unittest.TestCase):
    def test_a_missing_detector_refuses_to_move_the_head(self):
        with self.assertRaises(SystemExit) as caught:
            start_guard(lambda: None)                 # the guard could not start
        self.assertIn("will not move", str(caught.exception))
        self.assertIn("install.sh", str(caught.exception))

    def test_a_started_guard_reports_the_flag(self):
        flag = {"on": False}
        held = start_guard(lambda: object(), blocked=lambda: flag["on"])
        self.assertFalse(held())
        flag["on"] = True
        self.assertTrue(held())


if __name__ == "__main__":
    unittest.main()
