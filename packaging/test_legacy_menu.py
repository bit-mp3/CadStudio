"""Compatibility checks for the menu files produced from the release sources."""
import json
from pathlib import Path
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

import legacy_menu


SOURCE = Path(__file__).resolve().parents[1] / "sheet-studio" / "AutoCAD"
SOURCE_LISP = SOURCE / "CadStudio.lsp"
SOURCE_CUIX = SOURCE / "CadStudio.cuix"
COMMANDS = {item["command"] for item in json.loads((SOURCE / "commands.json").read_text("utf8"))}


def inspect_lisp(text):
    """Check forms (ignoring comments, strings and escapes), including generated macros."""
    depth = 0
    for line in text.splitlines():
        code = re.sub(r'"(?:\\.|[^"\\])*"|;.*', "", line)
        if '"' in code:
            raise AssertionError(f"Unclosed string: {line}")
        for token in code:
            if token == "(":
                depth += 1
            elif token == ")":
                depth -= 1
            if depth < 0:
                raise AssertionError(f"Unexpected closing parenthesis: {line}")
    if depth:
        raise AssertionError(f"Unclosed forms: {depth}")


class LegacyMenuTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.bundle = Path(scratch.name) / "Тест меню" / "Contents"
        self.legacy = self.bundle / "legacy"
        legacy_menu.build(SOURCE, self.legacy)
        self.source = (self.legacy / "CadStudio.lsp").read_text("cp1251")
        self.start = (self.legacy / "Start.lsp").read_text("cp1251")

    def test_mbcs_uses_the_pre_unicode_file_api(self):
        original = SOURCE_LISP.read_text("utf-8-sig")
        self.assertIn('Выберите образец для поиска по типу и слою', self.source)
        self.assertIn('Площадь, м2', self.source)
        self.assertIn('диам. ', self.source)
        self.assertIn('(open path mode)', self.source)
        self.assertNotIn('"LISPSYS"', self.source)
        self.assertNotIn('(open path mode "utf8")', self.source)
        self.assertIn('products-v1-1251.tsv', self.source)
        self.assertNotIn('products-v1.tsv', self.source)
        self.assertIn('products-v1.tsv', original)
        for script in (self.source, self.start):
            inspect_lisp(script)
            self.assertNotIn("@BASE@", script)
            self.assertIn('ProgramW6432', script)
            self.assertNotIn("\ufffd", script)
        self.assertTrue(self.source.startswith(";;;"))
        self.assertTrue(self.start.startswith(";;;"))

    def test_older_commands_and_bridge(self):
        self.assertIn('(< (atof (getvar "ACADVER")) 20.0)', self.source)
        self.assertIn("legacy/Bridge.lsp", self.source)
        for tool in ("PALETTE", "BOOK", "STAMP", "FRAMES"):
            self.assertIn("(defun c:CADSTUDIO" + tool + " ", self.source)
        self.assertIn('(>= (atof (getvar "ACADVER")) 18.1)', self.source)
        self.assertIn('(sssetfirst nil selection)', self.source)
        self.assertGreater(self.source.count("(command-s "), 0)
        self.assertEqual(self.source.count("(command-s "), self.source.count("18.2) (vl-cmdf "))
        self.assertNotIn("(defun command-s", self.source)
        self.assertIn('(if (>= version 18.0)', self.start)
        self.assertIn('(cadstudio-open nil)', self.start)
        self.assertIn("(vla-Load groups file)", self.start)
        self.assertIn("(vl-catch-all-apply 'cadlegacy:menu (list menu))", self.start)
        for symbol in ("setvar", "setenv", "SECURELOAD", "TRUSTEDPATHS", "acaddoc.lsp"):
            self.assertNotIn(symbol, self.start)

    def test_legacy_cuix_and_macros(self):
        with zipfile.ZipFile(self.legacy / "CadStudio.cuix") as z:
            self.assertIsNone(z.testzip())
            menu = ET.fromstring(z.read("MenuGroup.cui"))
            ribbon = ET.fromstring(z.read("RibbonRoot.cui"))
        self.assertEqual(ribbon.find(".//RibbonTabSource").get("Text"), "Чертежи")
        for element in (menu, ribbon):
            for tag in ("Revision", "ModifiedRev"):
                for revision in element.iter(tag):
                    self.assertEqual((revision.get("MajorVersion"), revision.get("MinorVersion")), ("18", "0"))
        commands = {m.findtext("CLICommand"): m.findtext("Command") for m in menu.iter("Macro")}
        self.assertEqual(set(commands), COMMANDS)
        self.assertEqual(len(commands), 73)
        self.assertEqual({e.get("UID") for e in menu.iter("MenuMacro")},
                         {e.get("MenuMacroID") for e in ribbon.iter("RibbonCommandButton")})
        for name, macro in commands.items():
            self.assertLessEqual(len(macro), 255)
            if name in ("CSTCALC", "CSTDWGBASE"):
                continue
            self.assertIn("ProgramW6432", macro)
            self.assertIn("/Contents/legacy/CadStudio.lsp", macro)
            self.assertNotIn("/Contents/CadStudio.lsp", macro)
            self.assertTrue(macro.startswith("^C^C"))
            for expression in macro[4:].split(";"):
                inspect_lisp(expression)
        self.assertTrue(commands["CSTSELSIM"].endswith(";CSTSELSIM;"))
        self.assertTrue(commands["CADSTUDIOOPEN"].endswith(";CADSTUDIOPALETTE;"))
        self.assertTrue(commands["CSTSHEETSTAMP"].endswith(";CADSTUDIOSTAMP;"))

    def test_newer_cuix_keeps_all_content_except_revisions(self):
        for major, minor in [(24, 0), (24, 1), (24, 2), (24, 3), (25, 0), (25, 1)]:
            with self.subTest(version=(major, minor)):
                dest = self.bundle / f"R{major}.{minor}" / "CadStudio.cuix"
                legacy_menu.adapt_cuix(SOURCE_CUIX, dest, major, minor)
                with zipfile.ZipFile(SOURCE_CUIX) as src, zipfile.ZipFile(dest) as out:
                    self.assertEqual(src.namelist(), out.namelist())
                    for part in src.namelist():
                        if part not in {"MenuGroup.cui", "RibbonRoot.cui"}:
                            self.assertEqual(src.read(part), out.read(part))
                            continue
                        expected = ET.fromstring(src.read(part))
                        for item in expected.iter():
                            if item.tag in ("Revision", "ModifiedRev"):
                                item.attrib.update(MajorVersion=str(major), MinorVersion=str(minor))
                        self.assertEqual(ET.tostring(expected), ET.tostring(ET.fromstring(out.read(part))))

    def test_never_overwrite_modern_sources(self):
        with self.assertRaises(ValueError):
            legacy_menu.build(SOURCE, SOURCE)
        with self.assertRaises(ValueError):
            legacy_menu.adapt_cuix(SOURCE_CUIX, SOURCE_CUIX, 24, 0)


if __name__ == "__main__":
    unittest.main()
