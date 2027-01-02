"""The pages a visitor opens first must look like the phone itself."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ("index", "tour", "decision", "family")


class SameDesign(unittest.TestCase):
    def test_pages_use_the_phone_s_own_files(self):
        for name in ("style.css", "people.js", "ease.js"):
            with self.subTest(name):
                self.assertEqual((ROOT / "web" / name).read_bytes(), (ROOT / "docs" / name).read_bytes(),
                                 f"copy web/{name} over docs/{name}")

    def test_every_page_has_the_same_settings_and_styles(self):
        for page in PAGES:
            with self.subTest(page):
                html = (ROOT / "docs" / f"{page}.html").read_text("utf-8")
                for needed in ('href="style.css"', 'src="ease.js"', 'id="ease"', 'class="skip"'):
                    self.assertIn(needed, html)

    def test_no_second_look_creeps_back(self):
        for path in [*(ROOT / "docs").glob("*.css"), *(ROOT / "web").glob("*.css"),
                     *(ROOT / "docs" / f"{page}.html" for page in PAGES)]:
            with self.subTest(path.name):
                text = path.read_text("utf-8").lower()
                self.assertIsNone(re.search(r"georgia|text-transform:\s*uppercase|font-style:\s*italic", text))


if __name__ == "__main__":
    unittest.main()
