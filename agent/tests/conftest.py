"""Offline tests for the MaiPai Agent: stub the two robot-only libraries so agent_service imports on any computer."""
import os
import pathlib
import sys
import types

AGENT_DIR = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AGENT_DIR))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

for name in ("serial", "reachy_eyes"):
    if name not in sys.modules:
        mod = types.ModuleType(name)
        mod.Serial = object
        sys.modules[name] = mod

os.environ.setdefault("HOME", str(AGENT_DIR))
