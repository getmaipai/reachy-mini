"""The agent suite must run against the same shared library the robot installs.

A test environment left on an older maipai-bot-host once passed every agent test while the pinned release had removed a name the
agent imports, so the installed agent would not have started."""
import json
import re
from importlib.metadata import distribution
from pathlib import Path


def test_the_tests_run_against_the_commit_install_sh_pins():
    pinned = re.search(r'^BOT_HOST_COMMIT="([0-9a-f]{40})"', (Path(__file__).parents[1] / "install.sh").read_text(), re.M).group(1)
    origin = json.loads(distribution("maipai-bot-host").read_text("direct_url.json") or "{}")
    installed = origin.get("vcs_info", {}).get("commit_id")
    assert installed == pinned, f"maipai-bot-host is {installed}, install.sh pins {pinned}: run `uv sync` in host/ and use host/.venv"
