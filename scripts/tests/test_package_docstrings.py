"""Package help and simulator instructions reference paths present in this checkout."""
import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_package_docstrings_have_existing_design_references():
    for name in ("pantry", "language_coach", "interpreter"):
        path = ROOT / "host/maipai_packages" / name / "__init__.py"
        doc = ast.get_docstring(ast.parse(path.read_text()))
        for reference in re.findall(r"docs/[\w/.-]+\.md", doc):
            assert (ROOT / reference).is_file(), (name, reference)


def test_expression_measurement_uses_current_working_directory():
    path = ROOT / "host/scripts/measure_expr01.py"
    doc = ast.get_docstring(ast.parse(path.read_text()))
    assert "from body/" not in doc
    assert "from host/" in doc
    assert (ROOT / "host/scripts/measure_expr01.py").is_file()
