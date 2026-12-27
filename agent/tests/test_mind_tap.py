import json
import os
import sys
import io


def load(monkeypatch, tmp_path):
    monkeypatch.setenv("MAIPAI_MIND_DIR", str(tmp_path))
    sys.modules.pop("mind_tap", None)
    import mind_tap
    mind_tap._checked = 0
    return mind_tap


def test_no_watcher_writes_nothing(monkeypatch, tmp_path):
    tap = load(monkeypatch, tmp_path)
    tap.emit("think", "log", "safe")
    assert list(tmp_path.iterdir()) == []


def test_watched_writes_event_and_frame(monkeypatch, tmp_path):
    tap = load(monkeypatch, tmp_path)
    (tmp_path / "watch").touch()
    tap.emit("sense", "test", "hello")
    tap.frame(b"jpeg")
    assert json.loads((tmp_path / "events.jsonl").read_text())["kind"] == "test"
    assert (tmp_path / "frame.jpg").read_bytes() == b"jpeg"
    assert (tmp_path / "events.jsonl").stat().st_mode & 0o777 == 0o600


def test_cap_and_never_raises(monkeypatch, tmp_path):
    tap = load(monkeypatch, tmp_path)
    (tmp_path / "watch").touch()
    tap.emit("sense", "test", "x" * 400)
    assert len(json.loads((tmp_path / "events.jsonl").read_text())["summary"]) == 300
    monkeypatch.setattr(tap, "_watch", lambda: (_ for _ in ()).throw(RuntimeError()))
    tap.emit("sense", "test", "safe")
    tap.frame(b"x")


def test_stream_exits_when_stdout_closes(monkeypatch, tmp_path):
    import mind_stream
    (tmp_path / "events.jsonl").write_text('{"lane":"think"}\n')
    monkeypatch.setenv("MAIPAI_MIND_DIR", str(tmp_path))
    mind_stream.ROOT = str(tmp_path)
    class Closed:
        def write(self, _): raise BrokenPipeError()
        def flush(self): raise BrokenPipeError()
    monkeypatch.setattr(mind_stream.sys, "stdout", Closed())
    monkeypatch.setattr(mind_stream.time, "sleep", lambda _: None)
    mind_stream.main()


def test_old_watch_is_off_and_writes_nothing(monkeypatch, tmp_path):
    import time
    tap = load(monkeypatch, tmp_path)
    watch = tmp_path / "watch"
    watch.touch()
    old = time.time() - 30
    os.utime(watch, (old, old))
    tap.emit("sense", "test", "safe")
    assert list(tmp_path.iterdir()) == [watch]


def test_hook_helpers_emit_valid_events(monkeypatch, tmp_path):
    tap = load(monkeypatch, tmp_path)
    (tmp_path / "watch").touch()
    tap.mode("idle", "test trigger")
    tap.activity("holding", "person picked it up")
    event = json.loads((tmp_path / "events.jsonl").read_text().splitlines()[0])
    assert event["lane"] == "do" and event["kind"] == "mode"
    assert len(event["summary"]) <= 300 and len(event["reason"]) <= 120
