"""Opt-in, RAM-only diagnostic tap for the Reachy mind view."""
import json
import os
import tempfile
import time

_checked = 0.0
_active = False
_root = None


def _watch():
    global _checked, _active, _root
    now = time.monotonic()
    if now - _checked >= 1:
        _checked = now
        _root = os.environ.get("MAIPAI_MIND_DIR", "/dev/shm/maipai-mind")
        try:
            _active = now - os.stat(os.path.join(_root, "watch")).st_mtime <= 10
        except OSError:
            _active = False
    return _active


def emit(lane, kind, summary, **extra):
    try:
        if not _watch():
            return
        os.makedirs(_root, mode=0o700, exist_ok=True)
        os.chmod(_root, 0o700)
        path = os.path.join(_root, "events.jsonl")
        if os.path.exists(path) and os.path.getsize(path) > 256 * 1024:
            with open(path, "rb") as f:
                f.seek(-min(128 * 1024, os.path.getsize(path)), os.SEEK_END)
                tail = f.read().splitlines(keepends=True)
            with open(path, "wb") as f:
                f.writelines(tail[1:])
        row = {"lane": lane, "kind": kind, "summary": str(summary)[:300], "t": time.time()}
        row.update(extra)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "a") as f:
            f.write(json.dumps(row, separators=(",", ":")) + "\n")
        os.chmod(path, 0o600)
    except Exception:
        pass


def frame(jpeg):
    try:
        if not _watch() or not jpeg:
            return
        os.makedirs(_root, mode=0o700, exist_ok=True)
        fd, temp = tempfile.mkstemp(prefix="frame-", dir=_root)
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as f:
                f.write(jpeg)
            os.replace(temp, os.path.join(_root, "frame.jpg"))
        finally:
            try: os.unlink(temp)
            except OSError: pass
    except Exception:
        pass
