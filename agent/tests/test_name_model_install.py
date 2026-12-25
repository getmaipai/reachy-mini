"""install.sh delivers the name head only from a pinned, hashed source, and skips it until one is pinned."""
import pathlib
import re

SCRIPT = (pathlib.Path(__file__).resolve().parents[1] / "install.sh").read_text()


def test_the_name_model_has_a_url_and_a_hash_pin_passed_to_the_robot():
    assert re.search(r'^NAME_MODEL_URL="', SCRIPT, re.M) and re.search(r'^NAME_MODEL_SUM="', SCRIPT, re.M)
    assert "NAME_MODEL_URL='$NAME_MODEL_URL'" in SCRIPT and "NAME_MODEL_SUM='$NAME_MODEL_SUM'" in SCRIPT


def test_the_name_model_is_fetched_only_when_pinned_and_checked_before_it_is_kept():
    block = SCRIPT[SCRIPT.index('if [ -n "$NAME_MODEL_URL" ]') :]
    block = block[: block.index("\nfi\n") + 4]
    assert "reachy_name.onnx" in block and "sha256sum -c" in block and "rm -f" in block
    assert block.index("sha256sum -c") < block.index("mv ")


def test_a_pinned_hash_is_64_hex_characters():
    sums = re.findall(r'^NAME_MODEL_SUM="([^"]*)"', SCRIPT, re.M)
    assert sums and all(s == "" or re.fullmatch(r"[0-9a-f]{64}", s) for s in sums)
