"""Starts the real body helper (agent/home_body.py) as its own process against the stand-ins in hw/ and a recording Home, for acceptance tests.

What the test sees from outside: the commands it writes to the helper's stdin (the same lines home_client.py sends), every head and body
target the robot library received (ACCEPT_POSE_LOG), every move queued with whether it was asked through the head owner (ACCEPT_QUEUE_LOG),
the helper's stderr lines and what it posted to Home."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
AGENT = HERE.parent.parent
sys.path.insert(0, str(AGENT / "tests"))
import fake_daemon  # noqa: E402


class Body:
    def __init__(self, tmp_path, extra_env=None):
        self.poses, self.queued = tmp_path / "poses.jsonl", tmp_path / "queued.jsonl"
        self.poses.write_text("")
        self.queued.write_text("")
        self.home, base = fake_daemon.start()
        home_dir = tmp_path / "home"
        home_dir.mkdir()
        env = dict(os.environ, PYTHONPATH=f"{HERE / 'hw'}:{AGENT}", ACCEPT_POSE_LOG=str(self.poses), ACCEPT_QUEUE_LOG=str(self.queued),
                   HOME=str(home_dir), AGENT_HOME_URL=base, AGENT_HOME_COOKIE="session=test", AGENT_API=base)
        env.update(extra_env or {})
        self.proc = subprocess.Popen([sys.executable, "-u", str(AGENT / "home_body.py")], stdin=subprocess.PIPE, stderr=subprocess.PIPE,
                                     stdout=subprocess.PIPE, env=env, text=True)
        self.errors = []
        import threading
        threading.Thread(target=self._drain, daemon=True).start()
        self.wait_for(lambda: any("movement manager" not in line for line in self.errors) or time.sleep(0.2) or self.proc.poll() is None, 5)
        time.sleep(2.0)                                   # the helper starts its manager and loops
        assert self.proc.poll() is None, "the body helper did not stay up: " + "\n".join(self.errors[-5:])

    def _drain(self):
        for line in self.proc.stderr:
            self.errors.append(line.rstrip())

    def send(self, **command):
        self.proc.stdin.write(json.dumps(command) + "\n")
        self.proc.stdin.flush()

    @staticmethod
    def rows(path):
        return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]

    def moves_queued(self):
        return self.rows(self.queued)

    def pose_log(self):
        return self.rows(self.poses)

    def wait_for(self, check, seconds):
        end = time.time() + seconds
        while time.time() < end:
            if check():
                return True
            time.sleep(0.05)
        return False

    def stop(self):
        try:
            self.proc.stdin.close()
        except Exception:
            pass
        time.sleep(0.5)
        if self.proc.poll() is None:
            self.proc.terminate()
        try:
            self.proc.wait(5)
        except Exception:
            self.proc.kill()
        self.home.shutdown()
