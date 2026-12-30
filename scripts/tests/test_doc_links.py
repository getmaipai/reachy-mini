"""Doc links: relative markdown links must point at files that exist."""
import pathlib
import re
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]


def markdown_links(text):
    """Every markdown link target in a document, one per link."""
    for match in re.finditer(r"\]\(([^)]+)\)", text):
        target = match.group(1).strip()
        if target.startswith(("http://", "https://", "mailto:")):
            continue
        if target.startswith("#"):
            continue
        yield target


class ThirdPartyLinks(unittest.TestCase):
    def test_plan_dc1_third_party_links_resolve(self):
        text = (REPO / "THIRD-PARTY.md").read_text()
        for target in markdown_links(text):
            if "://" in target:
                continue
            path = (REPO / target.split("#", 1)[0]).resolve()
            self.assertTrue(path.is_file(), f"broken link in THIRD-PARTY.md: {target}")


class LocalAiLinks(unittest.TestCase):
    def test_plan_dc2_local_ai_links_resolve(self):
        names = (
            "docs/dev/local-ai/design-reachy-mini-2026-09-27.md",
            "docs/dev/local-ai/research-minicpm5-reachy-mini-2026-09-27.md",
        )
        for name in names:
            text = (REPO / name).read_text()
            for target in markdown_links(text):
                if target.startswith(("http://", "https://")):
                    continue
                if target.startswith("#"):
                    continue
                path = (REPO / name).parent / target.split("#", 1)[0]
                self.assertTrue(
                    path.resolve().is_file(), f"broken link in {name}: {target}"
                )


class CommonsPointers(unittest.TestCase):
    def test_plan_dc7_commons_doc_pointers_name_commons(self):
        names = (
            "docs/site/README.md",
            "docs/dev/stock-robot/rebuild-guide.md",
        )
        for name in names:
            text = (REPO / name).read_text()
            self.assertIn("getmaipai/.github", text, f"{name} must say the org standards docs live in the getmaipai/.github repo")


if __name__ == "__main__":
    unittest.main()
