"""Opt-in, RAM-only diagnostic tap for the Reachy mind view."""
import json
import os
import tempfile
import time

_checked = 0.0
_active = False
_root = None
_watch_was = False
_last_state = {}


def _watch():
    global _checked, _active, _root, _watch_was
    now = time.time()
    if now - _checked >= 1:
        _checked = now
        _root = os.environ.get("MAIPAI_MIND_DIR", "/dev/shm/maipai-mind")
        try:
            _active = now - os.stat(os.path.join(_root, "watch")).st_mtime <= 10
        except OSError:
            _active = False
    if _active and not _watch_was:
        for key, (value, changed, reason) in tuple(_last_state.items()):
            _write("do", key, value, reason=reason, t=changed)
    _watch_was = _active
    return _active


def _write(lane, kind, summary, **extra):
    try:
        os.makedirs(_root, mode=0o700, exist_ok=True)
        os.chmod(_root, 0o700)
        path = os.path.join(_root, "events.jsonl")
        if os.path.exists(path) and os.path.getsize(path) > 256 * 1024:
            with open(path, "rb") as f:
                f.seek(-min(128 * 1024, os.path.getsize(path)), os.SEEK_END)
                tail = f.read().splitlines(keepends=True)
            with open(path, "wb") as f:
                f.writelines(tail[1:])
        row = {"lane": lane, "kind": kind, "summary": str(summary)[:300], "t": extra.pop("t", time.time())}
        extra = {key: value for key, value in extra.items() if value is not None}
        if "reason" in extra: extra["reason"] = str(extra["reason"])[:120]
        row.update(extra)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "a") as f:
            f.write(json.dumps(row, separators=(",", ":")) + "\n")
        os.chmod(path, 0o600)
    except Exception:
        pass


def emit(lane, kind, summary, **extra):
    try:
        if _watch():
            _write(lane, kind, summary, **extra)
    except Exception:
        pass


def tick():
    _watch()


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


def _state(key, value, reason):
    now = time.time()
    prior = _last_state.get(key)
    if prior and prior[0] == value:
        return
    watching = _watch()
    _last_state[key] = (value, now, str(reason)[:120])
    if watching:
        _write("do", key, value, reason=str(reason)[:120], t=now)

def mode(summary, reason):
    if summary not in {"starting", "idle", "listening", "thinking", "speaking", "reconnecting", "sleeping"}: return
    _state("mode", summary, reason)

def activity(summary, reason): _state("body_activity", summary, reason)

# Kinds read in fast loops: the same line again within this many seconds is dropped.
_REPEAT_S = {"face": 0.5, "heard_sound": 0.5, "handling": 5.0}
_said = {}


def event(lane, kind, summary, reason=""):
    """Never raises and never changes the caller. Pass a callable for text that has to be built: it is called only while watched."""
    try:
        if not _watch():
            return
        summary = summary() if callable(summary) else summary
        reason = reason() if callable(reason) else reason
        now = time.monotonic()
        prior = _said.get(kind)
        if kind in _REPEAT_S and prior and prior[0] == summary and now - prior[1] < _REPEAT_S[kind]:
            return
        _said[kind] = (summary, now)
        emit(lane, kind, summary, reason=str(reason)[:120] or None)
    except Exception:
        pass
