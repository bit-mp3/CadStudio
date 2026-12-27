"""Keep the translated GitHub pages, screenshots and command lists in sync."""

from hashlib import sha256
from pathlib import Path
import re
from runpy import run_path
import unittest
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
IMAGES = DOCS / "images"
LANGUAGES = run_path(str(ROOT / "sheet-studio" / "languages.py"))["COLUMNS"]
COMMANDS = re.compile(r"\b(?:CADSTUDIO|CST)[A-Z]+\b")
LINK = re.compile(r'\]\(([^)]+)\)|\bsrc="([^"]+)"')


def translated(code, prefix=""):
    return (DOCS / "i18n" / f"{prefix}{code}.md").read_text(encoding="utf-8-sig")


class LocalizedDocs(unittest.TestCase):
    def test_links_and_language(self):
        for code in LANGUAGES:
            for prefix in ("", "commands-"):
                with self.subTest(language=code, page=prefix or "guide"):
                    page = translated(code, prefix)
                    # Only the navigation link to the original page is in Russian.
                    self.assertNotRegex(page.replace("[Русский](", "[RU]("), r"[А-Яа-яЁё]")
                    self.assertEqual('<div dir="rtl">' in page, code in ("ar", "ur"))
                    self.assertEqual(page.count("<div "), page.count("</div>"))
                    for other in LANGUAGES:
                        if other != code:
                            self.assertIn(f"](./{prefix}{other}.md)", page)
                    for markdown, html in LINK.findall(page):
                        url = urlsplit(markdown or html)
                        if not url.scheme and url.path:
                            file = (DOCS / "i18n" / unquote(url.path)).resolve()
                            self.assertIn(ROOT, file.parents)
                            self.assertTrue(file.is_file(), str(file))

    def test_illustrations(self):
        originals = {p.name: sha256(p.read_bytes()).digest() for p in IMAGES.glob("*.png")}
        self.assertIn("model.png", originals)
        for code in LANGUAGES:
            with self.subTest(language=code):
                guide = translated(code)
                refs = [md or tag for md, tag in LINK.findall(guide)
                        if (md or tag).endswith(".png")]
                self.assertCountEqual(refs, [f"../images/{code}/{name}" for name in originals])
                self.assertNotIn("![](", guide)
                for img in re.findall(r"<img [^>]+>", guide):
                    self.assertRegex(img, r'alt="[^"]+"')
                for name, digest in originals.items():
                    data = (IMAGES / code / name).read_bytes()
                    self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"), name)
                    self.assertNotEqual(sha256(data).digest(), digest, name)

    def test_command_reference_and_pdf(self):
        source = (DOCS / "commands.md").read_text(encoding="utf-8-sig")
        expected = set(COMMANDS.findall(source))
        self.assertTrue({"CADSTUDIOISSUE", "CSTSHEETBOOK"} <= expected)
        for code in LANGUAGES:
            with self.subTest(language=code):
                guide = translated(code)
                commands = translated(code, "commands-")
                self.assertEqual(set(COMMANDS.findall(commands)), expected)
                self.assertIn(f"](./commands-{code}.md)", guide)
                self.assertIn(f"](./{code}.md)", commands)
                self.assertRegex(guide, rf"/releases/download/v([\d.]+)/CadStudio-\1-Guide-{code.upper()}\.pdf\)")


if __name__ == "__main__":
    unittest.main()
