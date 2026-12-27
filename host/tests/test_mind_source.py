import base64
import json
import threading
import time
from types import SimpleNamespace

from maipai_body.reachy_dashboard.mind_source import MindSource


def test_mind_source_fake_ssh_publishes_lines_and_frame_and_stops(monkeypatch):
    class Proc:
        def __init__(self, *args, **kwargs):
            self.stdout = iter([json.dumps({"lane":"do","kind":"mode","summary":"idle"}) + "\n",
                                json.dumps({"frame":base64.b64encode(b"jpeg").decode()}) + "\n"])
            self.killed = False
        def wait(self, timeout=None): return 0
        def poll(self): return None if not self.killed else -9
        def terminate(self): self.killed = True
        def kill(self): self.killed = True
    import maipai_body.reachy_dashboard.mind_source as module
    made = []
    monkeypatch.setattr(module.subprocess, "Popen", lambda *a, **kw: made.append(Proc()) or made[-1])
    source = MindSource(SimpleNamespace(extras={"robot_agent": SimpleNamespace(host="example.com", key=None)}))
    lines, frames = [], []
    source.start(lines.append, frames.append)
    deadline = time.monotonic() + 1
    while len(lines) < 1 or len(frames) < 1:
        if time.monotonic() >= deadline: break
        time.sleep(0.01)
    source.stop()
    source.thread.join(1)
    assert lines[0]["summary"] == "idle" and frames == [b"jpeg"]
    assert made and made[0].killed
