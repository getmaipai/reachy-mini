"""scripts/publish-release.sh and scripts/robot-drift.sh: the key never rides on a command line, and the drift check says up front whether the robot answers."""
import pathlib
import unittest

SCRIPTS = pathlib.Path(__file__).resolve().parents[1]
PUBLISH = (SCRIPTS / "publish-release.sh").read_text()
DRIFT = (SCRIPTS / "robot-drift.sh").read_text()


class KeyNotOnACommandLine(unittest.TestCase):
    def test_plan_sc9_key_not_on_a_command_line(self):
        # The Keychain insert must read the PEM from a file descriptor or stdin, not from "$(cat key.pem)",
        # which would put the whole private key into argv where any process can read it.
        self.assertIn("security add-generic-password", PUBLISH)
        for line in PUBLISH.splitlines():
            if "add-generic-password" not in line:
                continue
            self.assertNotIn("-w \"$(cat", line)
            self.assertTrue(
                "-w /dev/fd/" in line or "-w -" in line,
                f"the signing key insert does not pass the key through a file descriptor: {line}",
            )


class DriftProbe(unittest.TestCase):
    def test_plan_sc9_drift_check_probes_the_robot_first(self):
        # A preliminary connectivity probe runs before the per-file comparisons, so an unreachable
        # robot prints one clear line instead of a DIFF line for every kit file.
        self.assertIn("ssh", DRIFT)
        probe_at = DRIFT.find("unreachable")
        self.assertGreaterEqual(probe_at, 0, "no preliminary connectivity probe in scripts/robot-drift.sh")
        first_diff_at = DRIFT.find("DIFF  $f")
        self.assertGreater(probe_at, 0)
        self.assertLess(probe_at, first_diff_at, "the connectivity probe must run before the file comparisons")


if __name__ == "__main__":
    unittest.main()
