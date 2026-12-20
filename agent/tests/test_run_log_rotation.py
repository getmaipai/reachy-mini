"""run.sh keeps the kit's logs small. The kept copy must be on disk before the log is emptied: a power switch flipped in between lost both (2026-12-19)."""
import os
import stat
import subprocess
from pathlib import Path

RUN = Path(__file__).resolve().parents[1] / "run.sh"


def _tool(bin_dir, name, body):
    path = bin_dir / name
    path.write_text("#!/bin/sh\n" + body + "\n")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


def test_the_kept_copy_is_synced_before_the_log_is_emptied(tmp_path):
    kit = tmp_path / "maipai-agent"
    bin_dir = tmp_path / "bin"
    kit.mkdir()
    bin_dir.mkdir()
    (kit / "agent.log").write_bytes(b"x" * (6 * 1024 * 1024))
    seen = tmp_path / "seen"
    _tool(bin_dir, "stat", 'wc -c < "$3" | tr -d " "')
    _tool(bin_dir, "sync", f'echo "$1 $(wc -c < "$1") $(wc -c < "{kit}/agent.log")" >> "{seen}"')
    _tool(bin_dir, "flock", "exit 0")
    env = dict(os.environ, HOME=str(tmp_path), PATH=f"{bin_dir}:{os.environ['PATH']}")
    subprocess.run(["bash", str(RUN)], env=env, check=True, timeout=30)
    name, kept, live = seen.read_text().split()
    assert name.endswith("agent.log.1")
    assert int(kept) == 1048576
    assert int(live) == 6 * 1024 * 1024
    assert (kit / "agent.log").stat().st_size < 1048576
