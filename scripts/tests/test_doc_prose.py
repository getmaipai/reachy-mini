"""Doc prose: no leftover placeholder instructions."""
import pathlib
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]


class NoPlaceholders(unittest.TestCase):
    def test_plan_dc6_no_placeholder_text(self):
        text = (REPO / "VERIFY.md").read_text()
        self.assertNotIn("name the files here", text)


class NoLocalProduct(unittest.TestCase):
    def test_plan_dc4_no_maipai_local_product_name(self):
        files = [REPO / "docs/decisions/0005-name-the-parts-and-hold-the-full-release.md", REPO / "docs/design/decisions.md",
                 *sorted((REPO / "host/maipai_body").rglob("*.py"))]
        named = [p.relative_to(REPO).as_posix() for p in files if "MaiPai Local" in p.read_text()]
        self.assertEqual(named, [])


if __name__ == "__main__":
    unittest.main()
