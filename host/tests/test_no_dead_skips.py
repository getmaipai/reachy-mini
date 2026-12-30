"""A test that skips on this machine must still point at real code: an entry point that was never written turns the whole test into decoration.

Every subprocess launch in host/tests is read with ast. A ``-m`` target has to resolve to an importable module, so a renamed or missing entry point fails here
instead of hiding behind a skip note nobody reads."""

from __future__ import annotations

import ast
import importlib.util
from pathlib import Path

HOST = Path(__file__).resolve().parents[1]
LAUNCHERS = {"Popen", "run", "check_call", "check_output"}


def _words(call: ast.Call) -> list[str]:
    """The string literals inside one launch call, in source order."""
    return [node.value for node in ast.walk(call) if isinstance(node, ast.Constant) and isinstance(node.value, str)]


def test_plan_td9_no_test_runs_a_missing_module() -> None:
    paths = sorted((HOST / "tests").glob("*.py"))
    missing: list[str] = []
    for path in paths:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
            if name not in LAUNCHERS:
                continue
            words = _words(node)
            for index, word in enumerate(words):
                if word != "-m" or index + 1 >= len(words):
                    continue
                module = words[index + 1]
                try:
                    spec = importlib.util.find_spec(module)
                except (ImportError, ValueError, TypeError):
                    spec = None
                if spec is None:
                    missing.append(f"{path.name}:{node.lineno} starts -m {module}, which does not exist")
    assert len(paths) >= 20, f"only {len(paths)} test files found: the scan lost most of host/tests"
    assert not missing, "these launches would die before they proved anything:\n" + "\n".join(missing)