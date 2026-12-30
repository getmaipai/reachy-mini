"""Doc prose: no leftover placeholder instructions."""
import pathlib
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]


class NoPlaceholders(unittest.TestCase):
    def test_plan_dc6_no_placeholder_text(self):
        text = (REPO / "VERIFY.md").read_text()
        self.assertNotIn("name the files here", text)


if __name__ == "__main__":
    unittest.main()
