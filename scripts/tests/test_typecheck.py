"""Exercise the gate command in an isolated checkout without running robot code."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def checkout(tmp_path):
    (tmp_path / "scripts").mkdir()
    shutil.copy2(ROOT / "scripts/typecheck.py", tmp_path / "scripts/typecheck.py")
    return tmp_path


def run(root):
    return subprocess.run([sys.executable, str(root / "scripts/typecheck.py")],
                          cwd=root, text=True, capture_output=True)


@pytest.mark.parametrize("contents", [None, "", "# no targets\n"])
def test_plan_dc8_missing_or_empty_list_fails(checkout, contents):
    if contents is not None:
        (checkout / "scripts/typecheck-files.txt").write_text(contents)
    result = run(checkout)
    assert result.returncode != 0
    assert "typecheck-files.txt" in result.stdout
    assert "Add" in result.stdout or "Restore" in result.stdout


@pytest.mark.parametrize("status", [0, 2])
def test_plan_dc8_mypy_exit_status_is_preserved(checkout, status):
    (checkout / "scripts/typecheck-files.txt").write_text("host/example.py\n")
    target = checkout / "host/example.py"
    target.parent.mkdir()
    target.write_text("value: int = 1\n")
    mypy = checkout / "host/.venv/bin/mypy"
    mypy.parent.mkdir(parents=True)
    mypy.write_text(f"#!{sys.executable}\nimport sys\nprint('checker diagnostic', file=sys.stderr)\nsys.exit({status})\n")
    mypy.chmod(0o755)
    result = run(checkout)
    assert (result.returncode == 0) == (status == 0)
    if status:
        assert "checker diagnostic" in result.stdout + result.stderr
        assert "clean" not in result.stdout


def test_plan_dc8_repository_checks_real_targets():
    result = run(ROOT)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "files clean" in result.stdout
