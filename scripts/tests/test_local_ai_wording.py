"""Current decisions distinguish unreleased AI options from the MaiPai Agent."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_local_ai_decisions_use_current_names():
    for relative in (
        "docs/decisions/0005-name-the-parts-and-hold-the-full-release.md",
        "docs/design/decisions.md",
    ):
        text = (ROOT / relative).read_text()
        assert "MaiPai Local" not in text, relative
        assert "Not available yet" in text, relative
        assert "release-approval.txt" in text, relative
