import base64
import json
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


def test_senses_offer_words_and_home_seen_but_not_home_reasons():
    source = MindSource(SimpleNamespace(extras={}))
    senses = {item["id"]: item for item in source.senses()}
    assert senses["words"]["available"] is True
    assert senses["identities"]["available"] is True
    assert "when Home looks" in senses["identities"]["why"]
    assert senses["home"]["available"] is False


def test_mind_stream_holds_the_ssh_input_open(monkeypatch):
    # The robot side ends the stream at end of input, and a backgrounded dashboard's own stdin is /dev/null.
    import maipai_body.reachy_dashboard.mind_source as module
    seen = []

    def popen(*args, **kwargs):
        seen.append(kwargs)
        source.stop_event.set()
        raise OSError("enough")

    monkeypatch.setattr(module.subprocess, "Popen", popen)
    source = MindSource(SimpleNamespace(extras={}))
    source.start(lambda item: None, lambda jpeg: None)
    source.thread.join(1)
    assert seen and seen[0]["stdin"] == module.subprocess.PIPE
