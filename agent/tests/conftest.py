"""Offline tests for the MaiPai Agent: stub the two robot-only libraries so agent_service imports on any computer."""
import os
import pathlib
import sys
import tempfile
import threading
import types

import pytest

AGENT_DIR = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AGENT_DIR))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import run_guard  # noqa: E402

run_guard.start()

# The shared host package is installed on the robot by install.sh. Off the robot, take it from the host environment.
try:
    import maipai_bot_host  # noqa: F401
except ImportError:
    sys.path.extend(str(p) for p in (AGENT_DIR.parent / "host" / ".venv" / "lib").glob("python*/site-packages"))

for name in ("serial", "reachy_eyes"):
    if name not in sys.modules:
        mod = types.ModuleType(name)
        mod.Serial = object
        sys.modules[name] = mod

os.environ.setdefault("HOME", str(AGENT_DIR))

# The speaker lease, the handled flag and the player's pid file are shared /tmp paths on the robot. Tests get their own,
# or two test runs on one computer silence each other. Set before any kit module is imported, because they read these once.
_OWN = tempfile.mkdtemp(prefix="maipai-tests-")
SHARED_PATHS = {"AGENT_SPEAKER_LEASE": "speaker.json", "AGENT_HANDLING_FLAG": "handled", "AGENT_SOUND_PID": "aplay.pid", "AGENT_MOOD_FILE": "mood.json"}
for _key, _name in SHARED_PATHS.items():
    os.environ[_key] = os.path.join(_OWN, _name)


@pytest.fixture(autouse=True)
def own_shared_files(tmp_path, monkeypatch):
    """And one set per test for the processes a test starts, so a client left by one test cannot hold the next one's speaker."""
    for key, name in SHARED_PATHS.items():
        monkeypatch.setenv(key, str(tmp_path / name))


@pytest.fixture(autouse=True)
def cancelled_retries(monkeypatch):
    """A refused motor enable is sent again seconds later on a timer. Cancel it with the test that made it: it would post into the next one."""
    timers = []
    kit = sys.modules.get("agent_service")
    if kit is not None:
        def later(seconds, call):
            timer = threading.Timer(seconds, call)
            timer.daemon = True
            timers.append(timer)
            timer.start()

        monkeypatch.setattr(kit, "_later", later)
    yield timers
    for timer in timers:
        timer.cancel()

