"""cut-release.sh refuses a missing changelog section before it builds or signs anything."""
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_plan_sc4_missing_changelog_fails_before_prepare(tmp_path):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    for name in ("cut-release.sh", "signing-key.sh"):
        shutil.copy(ROOT / "scripts" / name, scripts / name)
    (scripts / "prepare-release.sh").write_text(f'#!/bin/bash\ntouch "{tmp_path}/.git/prepared"\nexit 1\n')
    (scripts / "prepare-release.sh").chmod(0o755)
    (tmp_path / "host").mkdir()
    (tmp_path / "host/pyproject.toml").write_text('version = "9.9.9"\n')
    (tmp_path / "CHANGELOG.md").write_text("## [0.0.1] - 2026-01-01\nold\n")
    git = ["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@example.com"]
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "x"]):
        subprocess.run(git + args, check=True, capture_output=True)
    run = subprocess.run(["bash", str(scripts / "cut-release.sh"), "v9.9.9", "--signing-key", "unused"],
                         capture_output=True, text=True, cwd=tmp_path)
    assert run.returncode != 0 and "no section for 9.9.9" in run.stderr
    assert not (tmp_path / ".git/prepared").exists()
