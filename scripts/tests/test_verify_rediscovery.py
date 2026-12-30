"""scripts/verify-robot-rediscovery.sh: refuse to run when the announcer module is missing.

The script starts a background python process that serves
``maipai_body.link.discovery``. If that module does not exist, the process
dies immediately and the script would keep going and report a false pass.
The script must check up front and refuse with a non-zero exit.
"""

import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "verify-robot-rediscovery.sh"
HOST = pathlib.Path(__file__).resolve().parents[2] / "host"
VENV_PYTHON = HOST / ".venv" / "bin" / "python"


def run_script(tmpdir: str):
    """Run the script with a fake ssh (sleep, always succeeds) and the real
    host venv python, so the announcer import check is exercised for real
    while no robot is involved."""
    fake_ssh = os.path.join(tmpdir, "ssh")
    with open(fake_ssh, "w") as f:
        f.write("#!/usr/bin/env bash\nexit 0\n")
    os.chmod(fake_ssh, 0o755)
    env = {
        "PATH": tmpdir + os.pathsep + os.environ.get("PATH", ""),
        "AGENT_SSH_KEY": os.path.join(tmpdir, "key"),
        "MAIPAI_ROBOT_IP": "192.0.2.10",
        "MAIPAI_BRAIN_IP": "192.0.2.20",
        "MAIPAI_HOST_PYTHON": str(VENV_PYTHON),
    }
    with open(os.path.join(tmpdir, "key"), "w") as f:
        f.write("unused\n")
    return subprocess.run(
        [shutil.which("bash"), str(SCRIPT)],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


class AnnouncerMissing(unittest.TestCase):
    def test_plan_hc6_refuses_when_announcer_is_missing(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            proc = run_script(tmpdir)
        self.assertNotEqual(
            proc.returncode,
            0,
            "script must exit non-zero when the announcer module is missing "
            f"(stdout: {proc.stdout!r}, stderr: {proc.stderr!r})",
        )
        combined = proc.stdout + proc.stderr
        self.assertIn(
            "maipai_body.link.discovery",
            combined,
            "refusal message must name the missing module "
            f"(output: {combined!r})",
        )


if __name__ == "__main__":
    unittest.main()
