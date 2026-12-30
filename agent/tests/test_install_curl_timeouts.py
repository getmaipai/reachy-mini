"""Every install-time curl in the kit's setup scripts must set a timeout."""

from __future__ import annotations

import re
from pathlib import Path

AGENT_DIR = Path(__file__).resolve().parent.parent

FILES = [
    AGENT_DIR / "local-commands-setup.sh",
    AGENT_DIR / "stare-setup.sh",
    AGENT_DIR / "system" / "maipai-system",
    AGENT_DIR / "install.sh",
]

CURL_RE = re.compile(r"\bcurl\b")
TIMEOUT_RE = re.compile(r"--connect-timeout\s+\d+")


def _curl_lines(path: Path) -> list[tuple[int, str]]:
    lines: list[tuple[int, str]] = []
    for i, line in enumerate(path.read_text().splitlines(), start=1):
        if CURL_RE.search(line):
            lines.append((i, line))
    return lines


def _continuation_lines(path: Path, start: int) -> str:
    """Text of the line plus its backslash-continuation lines, so a curl that
    wraps across lines is checked as one command."""
    lines = path.read_text().splitlines()
    text = lines[start - 1]
    while text.rstrip().endswith("\\") and start < len(lines):
        start += 1
        text += " " + lines[start - 1].strip()
    return text


def test_plan_pv3_install_curls_set_connect_timeout() -> None:
    offenders: list[str] = []
    for path in FILES:
        for lineno, line in _curl_lines(path):
            command = _continuation_lines(path, lineno)
            if not TIMEOUT_RE.search(command):
                offenders.append(f"{path.name}:{lineno}: {line.strip()}")
    assert not offenders, "curl without --connect-timeout: " + "; ".join(offenders)


def test_plan_pv3_no_curl_without_any_timeout_flag() -> None:
    """A connect timeout must not be the only safeguard: a total time bound
    (--max-time or --limit-rate with a cap is not accepted, so use --max-time)
    must be on the same command."""
    max_time_re = re.compile(r"--max-time\s+\d+")
    offenders: list[str] = []
    for path in FILES:
        for lineno, line in _curl_lines(path):
            command = _continuation_lines(path, lineno)
            if not max_time_re.search(command):
                offenders.append(f"{path.name}:{lineno}: {line.strip()}")
    assert not offenders, "curl without --max-time: " + "; ".join(offenders)
