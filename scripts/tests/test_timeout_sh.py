"""scripts/timeout.sh: the perl fallback must not report success for a command a signal killed."""
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "timeout.sh"


def run(*cmd):
    # A PATH with perl, sh and bash but no timeout or gtimeout, so the perl fallback runs.
    with tempfile.TemporaryDirectory() as d:
        for tool in ("perl", "sh", "bash", "sleep"):
            os.symlink(shutil.which(tool), os.path.join(d, tool))
        return subprocess.run([shutil.which("bash"), str(SCRIPT), *cmd], env={"PATH": d}, capture_output=True, text=True).returncode


class TimeoutFallback(unittest.TestCase):
    def test_signal_death_is_not_success(self):
        self.assertEqual(run("5", "sh", "-c", "kill -9 $$"), 137)

    def test_exit_code_passes_through(self):
        self.assertEqual(run("5", "sh", "-c", "exit 3"), 3)

    def test_timeout_is_124(self):
        self.assertEqual(run("1", "sleep", "5"), 124)


if __name__ == "__main__":
    unittest.main()
