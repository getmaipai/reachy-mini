"""Active robot instructions and decisions use the MaiPai Agent name."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_plan_dc5_agent_name_in_current_instructions():
    for relative in (
        "AGENTS.md", "CLAUDE.md", "docs/design/decisions.md",
        "docs/decisions/0005-name-the-parts-and-hold-the-full-release.md",
        "docs/decisions/0007-the-robot-runs-the-body-only.md",
    ):
        text = (ROOT / relative).read_text()
        if relative == "AGENTS.md":
            text = text.split("## This robot", 1)[1]
        assert not re.search(r"\bSpark\b", text), relative
        assert "MaiPai Agent" in text, relative
