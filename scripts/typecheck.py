#!/usr/bin/env python3
"""Type check (mypy) of the files listed in scripts/typecheck-files.txt (bot-owned; a missing or empty list is an error). Imported modules are read but not reported.
Usage: python3 scripts/typecheck.py     Exit 0 clean, 1 findings (printed, at most 20 lines), 2 configuration or checker failure.
Placement: repo gate helper. Upstream: none."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MYPY = ROOT / "host" / ".venv" / "bin" / "mypy"
LIST = ROOT / "scripts" / "typecheck-files.txt"  # bot-owned list, one path per line
files = [l.strip() for l in LIST.read_text().splitlines() if l.strip() and not l.startswith("#")] if LIST.is_file() else []
if not files:
    print("typecheck: scripts/typecheck-files.txt is missing or empty. Add the robot-owned Python paths to check, then run again.")
    sys.exit(2)
if not MYPY.exists():
    print("typecheck: mypy is not installed. Run: cd host && uv sync")
    sys.exit(2)
r = subprocess.run([str(MYPY), "--follow-imports=silent", "--ignore-missing-imports", "--no-error-summary", "--cache-dir", str(ROOT / ".runs" / "mypy-cache"), *files], cwd=ROOT, capture_output=True, text=True)
out = [l for l in r.stdout.splitlines() if ": error:" in l]
if out:
    print("\n".join(out[:20]))
    print(f"typecheck: {len(out)} type errors in the core files. Fix the argument or return type named above, then run again.")
    sys.exit(1)
if r.returncode != 0:
    print((r.stdout + r.stderr).strip())
    print("typecheck: mypy could not complete. Fix the diagnostic above, then run again.")
    sys.exit(2)
print(f"typecheck: {len(files)} files clean")
