"""The agent's name is "MaiPai Agent". "Spark" was its old name and is never used as one.

The lowercase word stays where it is an identifier: the old AGENT_BRAIN_MODE value and old file paths.
"""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAME = re.compile(r"(?<!DGX )\bSpark\b(?!-TTS)")  # DGX Spark is hardware, Spark-TTS a model
# Decision records keep their rename notes and .runs holds old worker output. CLAUDE.md and AGENTS.md
# are instruction files, changed by their owner: their old lines are still open.
SKIP = ("docs/decisions/", ".runs/", "CLAUDE.md", "AGENTS.md", "agent/tests/test_agent_name.py")


def test_agent_is_not_called_spark():
    files = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True, text=True).stdout.split("\0")
    found = []
    for name in filter(None, files):
        if name.startswith(SKIP):
            continue
        try:
            text = (ROOT / name).read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        found += [f"{name}:{n}" for n, line in enumerate(text.splitlines(), 1) if NAME.search(line)]
    assert not found, f'{len(found)} lines still call the agent "Spark"; write "MaiPai Agent". First: {found[:10]}'
