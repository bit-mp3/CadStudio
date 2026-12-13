"""Offline contract checks. The DCL dialog itself requires AutoCAD."""

import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "CadCatalog.lsp").read_text(encoding="utf-8")
PRODUCTS = (ROOT / "CadProducts.lsp").read_text(encoding="utf-8")


def section(name):
    return SOURCE.split("(defun cadcatalog:" + name + " ", 1)[1].split("\n(defun ", 1)[0]


class CatalogTests(unittest.TestCase):
    def test_module(self):
        self.assertFalse(SOURCE.startswith("\ufeff"))
        self.assertNotRegex(SOURCE, r"\(defun c:|\((?:eval|read|load|command|startapp|vl-file-delete)(?=\s|\))")
        level = 0
        for token in re.findall(r';[^\n]*|"(?:\\.|[^"\\])*"|[()"]', SOURCE):
            self.assertNotEqual(token, '"')
            level += int(token == "(") - int(token == ")")
            self.assertGreaterEqual(level, 0)
        self.assertEqual(level, 0)
        names = re.findall(r"\(defun (cad(?:catalog|prod):[\w-]+) ", SOURCE + PRODUCTS)
        self.assertEqual(len(names), len(set(names)))
        self.assertFalse(set(re.findall(r"[('](cad(?:catalog|prod):[\w-]+)", SOURCE)) - set(names))

    def test_dialog_callbacks(self):
        static = section("dialog").split("(foreach line", 1)[1].split("(write-line", 1)[0]
        dcl = "\n".join(map(json.loads, re.findall(r'"(?:\\.|[^"\\])*"', static)))
        self.assertEqual(dcl.count("{"), dcl.count("}"))
        keys = re.findall(r'key = "(\w+)";', dcl)
        self.assertEqual(len(keys), len(set(keys)))
        callbacks = set(re.findall(r'\(action_tile "(\w+)"', SOURCE))
        self.assertEqual(callbacks, {"file", "pick", "save", "insert", "cancel", "items", "filter"})
        self.assertTrue(callbacks.issubset(keys))
        for field in ("pos", "title", "mark", "unit", "mass"):
            self.assertRegex(dcl, rf'key = "{field}";[^}}]*edit_limit = 60;')
        self.assertIn('(new_dialog "cadcatalog" dialog)', SOURCE)
        self.assertIn("cadcatalog : dialog", dcl)
        self.assertIn("(unload_dialog dialog)", SOURCE)

    def test_insert_contract(self):
        self.assertIn("(defun cadprod:insert (source point factor angle data /", PRODUCTS)
        self.assertIn("(list pos title mark unit mass)", PRODUCTS)
        self.assertEqual(re.findall(r"\(nth (\d+) item\)", section("pick")), ["0", "1", "2", "5", "6"])
        for routine in ["show", "accept"]:
            self.assertIn('("pos" "title" "mark" "unit" "mass")', section(routine))
        self.assertIn("(cadprod:run 'cadprod:insert (list src (trans point 1 0) 1.0 0.0 (cddr card)))", SOURCE)
        self.assertIn('(getkword', section("source"))
        self.assertIn('(findfile src)', section("source"))

    def test_storage(self):
        self.assertIn('(getenv "LOCALAPPDATA")', section("path"))
        self.assertIn('(cadcatalog:file path "a")', section("save"))
        self.assertIn('(equal card (car (cadcatalog:read path)))', section("save"))
        self.assertIn('(cadcatalog:valid (setq card (cadcatalog:split s)))', section("read"))
        self.assertIn('(strcat s "\\t" field)', section("line"))
        self.assertIn('(vl-string-search "\\t" s)', section("split"))
        self.assertIn('(= (length card) 7)', section("valid"))
        for char in "tnr":
            self.assertIn(f'(not (vl-string-search "\\{char}" s))', section("valid"))

    def test_choice_dialog(self):
        source = (ROOT / "CadChoices.lsp").read_text(encoding="utf-8")
        self.assertIn("(defun cstui:choose (title pairs /", source)
        self.assertIn("(<= 1 (length pairs) 8)", source)
        self.assertIn("(cstui:label title)", source)
        self.assertIn("(cstui:label (cadr pair))", source)
        self.assertIn('(strcat "(done_dialog " (itoa i) ")")', source)
        self.assertIn('(action_tile "cancel" "(done_dialog 0)")', source)
        self.assertIn('(car (nth (1- code) pairs))\n            "Cancel"', source)
        self.assertIn("(if (not (vl-catch-all-error-p result)) result)", source)
        self.assertIn("(vl-catch-all-apply 'unload_dialog (list cstui:id))", source)
        self.assertNotIn("vl-file-delete", source)


if __name__ == "__main__":
    unittest.main()
