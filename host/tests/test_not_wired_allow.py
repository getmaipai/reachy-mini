"""A module nothing at run time reaches is either wired in or named, with a reason, in docs/design/not-wired-allow.txt."""
import ast
import pathlib

REPO = pathlib.Path(__file__).resolve().parents[2]
PACKAGE = REPO / "host" / "maipai_body"
ALLOW = REPO / "docs" / "design" / "not-wired-allow.txt"


def module_name(path):
    return ".".join(path.relative_to(REPO / "host").with_suffix("").parts).removesuffix(".__init__")


def imported(path, name):
    """Every dotted name a file may load: its imports, relative ones resolved, and strings (lazy loads name a module as text)."""
    package = name.split(".") if path.name == "__init__.py" else name.split(".")[:-1]
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                base = ".".join(package[:len(package) - node.level + 1] + ([base] if base else []))
            found |= {base} | {f"{base}.{alias.name}" for alias in node.names}
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            found.add(node.value)
    return found


def unwired():
    """Modules no entry point reaches: the app, the command, the package, a `__main__` block, or a script outside the tests."""
    modules = {module_name(path): path for path in PACKAGE.rglob("*.py")}
    roots = {"maipai_body", "maipai_body.app", "maipai_body.cli"}
    roots |= {name for name, path in modules.items() if 'if __name__ == "__main__"' in path.read_text(encoding="utf-8")}
    for folder in ("host/scripts", "agent", "scripts"):
        for path in (REPO / folder).rglob("*.py"):
            if "tests" not in path.parts and not path.name.startswith("test_"):
                roots |= imported(path, path.stem)
    seen, todo = set(), [name for name in roots if name in modules]
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        parts = name.split(".")
        parents = {".".join(parts[:i]) for i in range(1, len(parts))}           # loading a module runs its packages first
        todo += [other for other in parents | imported(modules[name], name) if other in modules]
    return set(modules) - seen


def listed():
    rows = {}
    for line in ALLOW.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            name, _, reason = line.partition(" ")
            rows[name] = reason.strip()
    return rows


def test_plan_hb8_td2_every_module_is_wired_or_listed():
    rows = listed() if ALLOW.exists() else {}
    missing, stale = sorted(unwired() - set(rows)), sorted(set(rows) - unwired())
    assert not missing, f"nothing runs {missing}; wire it in, delete it, or list it with a reason in {ALLOW.name}"
    assert not stale, f"{stale} are wired in or gone; remove them from {ALLOW.name}"
    assert all(rows.values()), "every row in the allow file needs a reason"


def test_plan_hb9_teach_modules_are_listed():
    """The teach-a-move path is run by the live script, so both of its modules are wired in."""
    gone = unwired()
    for name in ("maipai_body.moves.teach", "maipai_body.moves.service"):
        assert name not in gone, f"{name} should be reached by an entry point, not left dangling"
    rows = listed()
    for name in ("maipai_body.moves.teach", "maipai_body.moves.service"):
        assert name not in rows, f"{name} is wired in, so its row in {ALLOW.name} is stale"


def test_plan_hc7_td7_own_probe_is_listed():
    assert "maipai_body.own_probe" in unwired()
    assert "do not call it yet" in listed()["maipai_body.own_probe"]
    index = (REPO / "docs" / "design" / "index" / "host.md").read_text(encoding="utf-8")
    assert "own_probe.py` (" in index and "Not called yet" in index


def test_plan_hc8_brain_page_is_listed():
    """The hidden page is written down, so nobody takes it for a page people can open."""
    assert any(line.startswith("# Page, not a module:") and "brain_page" in line for line in ALLOW.read_text().splitlines())
