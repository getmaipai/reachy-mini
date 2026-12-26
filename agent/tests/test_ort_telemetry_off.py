"""onnxruntime phones home to Microsoft about 12 s after its first session unless ORT_DISABLE_TELEMETRY=1 is set before the
import (measured 2026-12-26, see docs/dev/agent/design-lessons.md). Every program that can load a model sets it first."""
import ast
import json
import pathlib
import subprocess
import sys
import textwrap

import pytest

AGENT_DIR = pathlib.Path(__file__).resolve().parents[1]
HOST_SITE = sorted((AGENT_DIR.parent / "host" / ".venv" / "lib").glob("python*/site-packages"))
LOADERS = ("wake_listener", "expression_model", "home_body", "agent_service")
HEAVY = ("onnxruntime", "openwakeword", "maipai_bot_host.speech.onnx_wake", "maipai_bot_host.vision.expression_model", "reachy_mini.vision")

PROBE = textwrap.dedent("""
    import importlib.abc, json, os, sys, types
    os.environ.pop("ORT_DISABLE_TELEMETRY", None)
    sys.path[:0] = {paths!r}
    for name in ("serial", "reachy_eyes"):
        mod = types.ModuleType(name); mod.Serial = object; sys.modules[name] = mod
    seen = []
    class Spy(importlib.abc.MetaPathFinder):
        def find_spec(self, name, path=None, target=None):
            if name.split(".")[0] in ("onnxruntime", "openwakeword"):
                seen.append(os.environ.get("ORT_DISABLE_TELEMETRY"))
            return None
    sys.meta_path.insert(0, Spy())
    try:
        __import__({module!r})
    except Exception as exc:   # a robot-only library missing here is fine; the variable must be set anyway
        pass
    print(json.dumps({{"at_load": seen, "after": os.environ.get("ORT_DISABLE_TELEMETRY")}}))
""")


@pytest.mark.parametrize("module", LOADERS)
def test_a_loader_sets_the_variable_before_onnxruntime_can_load(module):
    paths = [str(AGENT_DIR)] + [str(p) for p in HOST_SITE]
    out = subprocess.run([sys.executable, "-c", PROBE.format(paths=paths, module=module)], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-400:]
    got = json.loads(out.stdout.strip().splitlines()[-1])
    assert got["after"] == "1", f"{module} did not set ORT_DISABLE_TELEMETRY=1; set it at the top of the module, before any import that can load onnxruntime."
    assert all(v == "1" for v in got["at_load"]), f"{module} imported onnxruntime before setting ORT_DISABLE_TELEMETRY=1."


def _first_heavy_import_line(tree):
    lines = []
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module] + [f"{node.module}.{a.name}" for a in node.names]
        if any(n == h or n.startswith(h + ".") for n in names for h in HEAVY):
            lines.append(node.lineno)
    return min(lines) if lines else None


def _sets_variable_line(tree):
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Subscript) and ast.unparse(t) == "os.environ['ORT_DISABLE_TELEMETRY']" for t in node.targets
        ) and isinstance(node.value, ast.Constant) and node.value.value == "1":
            return node.lineno
    return None


def test_no_file_in_agent_imports_a_model_loader_without_setting_the_variable_first():
    bad = []
    for path in sorted(AGENT_DIR.glob("*.py")):
        tree = ast.parse(path.read_text())
        heavy = _first_heavy_import_line(tree)
        if heavy is None:
            continue
        setter = _sets_variable_line(tree)
        if setter is None or setter > heavy:
            bad.append(path.name)
    assert not bad, f"{bad} import onnxruntime, openwakeword or a shared model loader without setting os.environ['ORT_DISABLE_TELEMETRY'] = '1' above it. Add that line at the top."


def test_the_launcher_exports_the_variable():
    assert "export ORT_DISABLE_TELEMETRY=1" in (AGENT_DIR / "run.sh").read_text()
