"""Docstring paths: what the expression package's own docstrings name must still be there."""
import ast
import pathlib
import re

REPO = pathlib.Path(__file__).resolve().parents[2]
HOST = REPO / "host"
EXPRESSION = HOST / "maipai_body" / "expression"


def module_docstring(path):
    """The leading docstring of a python file."""
    return ast.get_docstring(ast.parse(path.read_text()))


def cited_paths(text):
    """Every double-backticked token in a docstring that reads as a path with a folder in it."""
    return [token.strip() for token in re.findall(r"``([^`]+)``", text) if "/" in token]


def missing_paths(text):
    """The cited paths that name nothing in the repo, read from either root."""
    found = []
    for token in cited_paths(text):
        target = token.rstrip("/")
        if not any((root / target).exists() for root in (REPO, HOST)):
            found.append(token)
    return found


def test_plan_hb12_expression_docstrings_not_stale():
    init_doc = module_docstring(EXPRESSION / "__init__.py")
    envelope_doc = module_docstring(EXPRESSION / "envelope.py")

    stale_init = missing_paths(init_doc)
    assert not stale_init, "expression/__init__.py cites paths that are gone: " + str(stale_init)
    stale_envelope = missing_paths(envelope_doc)
    gone = str(stale_envelope)
    assert not stale_envelope, "expression/envelope.py cites paths that are gone: " + gone

    # The package sits in the body package, beside the optional packages it hands work to.
    assert "maipai_body/expression" in init_doc
    assert "maipai_packages" in init_doc

    # The settings store this robot serves is here already, so the envelope says where it lives.
    assert (HOST / "maipai_body" / "settings_page.py").is_file()
    assert "maipai_body/settings_page.py" in envelope_doc


test_expression_docstrings_not_stale = test_plan_hb12_expression_docstrings_not_stale

def test_plan_hp12_no_missing_design_doc_pointers():
    files = ["maipai_packages/web_search/search.py", "maipai_packages/pantry/__init__.py", "maipai_packages/language_coach/__init__.py",
             "maipai_packages/interpreter/__init__.py", "scripts/measure_expr01.py"]
    for name in files:
        text = (HOST / name).read_text()
        gone = [p for p in re.findall(r"\b(?:docs|body)/[\w./-]*\w", text) if not any((root / p).exists() for root in (REPO, HOST))]
        assert not gone, f"{name} points at paths that are gone: {gone}"
        assert "M-R2" not in (ast.get_docstring(ast.parse(text)) or ""), f"{name} names a plan item nobody can look up"
