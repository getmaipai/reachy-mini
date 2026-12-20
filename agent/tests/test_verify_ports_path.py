"""The root helper loads rules only from /home/pollen/maipai-kit (a link to maipai-agent); a rules file named by the other path is refused.

Seen 2026-12-20: scripts/verify-robot-ports.sh passed ~/maipai-agent/ports-test.rules and failed with "nft-load only reads files in
/home/pollen/maipai-kit", so the ports could never be confirmed and the rules lifted after 180 s.
"""
import pathlib
import re

SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "verify-robot-ports.sh"


def test_every_rules_file_given_to_the_helper_goes_through_the_kit_link():
    loads = re.findall(r"nft-load (\S+)", SCRIPT.read_text())
    assert loads, "the script no longer loads rules, so this check has nothing to guard"
    wrong = [path for path in loads if "maipai-kit" not in path]
    assert not wrong, f"the root helper refuses {wrong}: use ~/maipai-kit/<file>"
