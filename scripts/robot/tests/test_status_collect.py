import json
import unittest
import os
import pathlib
import subprocess
import sys

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "status_collect.py"


def run_collect(tmp_path, proofs, monkeypatch, extra_env=None):
    repo = tmp_path / "repo"
    (repo / "docs/design/reachy-experience").mkdir(parents=True)
    (repo / "docs/design/reachy-experience/daily-plan.md").write_text(
        "## What the owner must do\n| Action | Why | Blocks |\n| --- | --- | --- |\n## Slice 1: One\n"
    )
    (repo / "docs/design/reachy-experience/parity-scoreboard.md").write_text("")
    (repo / ".runs").mkdir()
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    tmux = fakebin / "tmux"
    tmux.write_text("""#!/bin/sh
if [ \"$1\" = list-sessions ]; then
  now=$(date +%s)
  printf '%s\\n' \"reachy-multi-network-2aa19e-api-active|1700000000|$now|python|/tmp/Developer/repo\" \"stack-host-codex-idle|1700000001|$now|zsh|/tmp/Developer/repo\"
else
  echo 'running task'
fi
""")
    tmux.chmod(0o755)
    env = os.environ.copy()
    env["PATH"] = str(fakebin) + os.pathsep + env["PATH"]
    env["HOME"] = str(tmp_path)
    if extra_env:
        env.update(extra_env)
    out = tmp_path / "status/current.json"
    subprocess.run([sys.executable, "-I", str(SCRIPT), str(repo), str(proofs), str(out)], env=env, check=True, capture_output=True, text=True)
    return json.loads(out.read_text())


class StatusCollectTests(unittest.TestCase):
  def test_worker_active_command_counts_and_idle_shell_finished(self):
    with __import__("tempfile").TemporaryDirectory() as td:
      tmp_path = pathlib.Path(td)
      data = run_collect(tmp_path, tmp_path / "empty.tsv", None)
      self.assertEqual(data["workers_running"], 1)
      self.assertTrue(data["headline"].startswith("0 of 1 slices proven, 0 slices running, 1 workers running"))
      self.assertEqual([w["state"] for w in data["sessions"]], ["running", "finished"])
      self.assertEqual(data["worker_groups"]["reachy-multi-network-2aa19e"]["running"], 1)

  def test_ledger_is_included_and_reports_not_done_items(self):
    with __import__("tempfile").TemporaryDirectory() as td:
      tmp_path = pathlib.Path(td)
      ledger = tmp_path / ".claude/promises/reachy-map.json"
      ledger.parent.mkdir(parents=True)
      ledger.write_text(json.dumps({"items": [
        {"id": "R1", "claim": "First claim", "verdict": "DONE"},
        {"id": "R2", "claim": "Second claim", "verdict": "OPEN"},
    ]}))
      data = run_collect(tmp_path, tmp_path / "empty.tsv", None)
      self.assertEqual(data["ledger"], {"done": 1, "total": 2, "not_done": [{"id": "R2", "claim": "Second claim"}]})


  def test_two_proof_sources_merge_and_latest_per_name_slice_wins(self):
    with __import__("tempfile").TemporaryDirectory() as td:
      tmp_path = pathlib.Path(td)
      proofs = tmp_path / "live.tsv"
      proofs.write_text("PASS check name=alpha slice=1 at=2026-12-01\nPASS check name=beta slice=2 at=2026-12-02\n")
      backup = tmp_path / ".local/share/reachy-proofs/old-proofs.tsv"
      backup.parent.mkdir(parents=True)
      backup.write_text("FAIL check name=alpha slice=1 at=2026-11-30\nPASS check name=gamma slice=3 at=2026-11-29\n")
      env = {"HOME": str(tmp_path)}
      data = run_collect(tmp_path, proofs, None, env)
      self.assertEqual([(p["name"], p["verdict"]) for p in data["proofs"]], [("alpha", "PASS"), ("beta", "PASS"), ("gamma", "PASS")])


if __name__ == "__main__":
  unittest.main()
