"""`python -m maipai_body.cli` must define every helper before it runs main()."""

from __future__ import annotations

import ast
from pathlib import Path

from maipai_body import cli


def test_the_main_guard_is_the_last_statement_in_the_module():
    tree = ast.parse(Path(cli.__file__).read_text())
    last = tree.body[-1]
    assert isinstance(last, ast.If) and "__main__" in ast.unparse(last.test), (
        "cli.py runs main() before the functions below the guard exist, so "
        "`python -m maipai_body.cli check` fails with NameError. Move the guard to the end."
    )
