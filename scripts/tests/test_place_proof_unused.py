"""Every place-proof script is used by another file there; a script only its own test imports is dead code."""
import pathlib
import re

FOLDER = pathlib.Path(__file__).resolve().parents[1] / "place-proof"


def test_plan_sc7_every_place_proof_script_is_referenced():
    scripts = [p for p in FOLDER.iterdir() if p.suffix in (".py", ".sh") and not p.name.startswith("test_")]
    unused = []
    for script in scripts:
        if script.name == "sweep.sh":          # the entry point a person runs
            continue
        word = re.compile(rf"\b{re.escape(script.stem)}\b")
        if not any(word.search(other.read_text()) for other in scripts if other != script):
            unused.append(script.name)
    assert not unused, f"nothing uses {unused}; delete it, or call it from sweep.sh"
