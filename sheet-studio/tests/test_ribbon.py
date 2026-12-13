"""Verify the exact CUIx and LISP shipped together, including nested buttons."""

import json
import re
import unittest
import xml.etree.ElementTree as ET
import zipfile

import build_ribbon as builder
from ribbon_map import ITEMS


class RibbonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        release = builder.ROOT / "AutoCAD"
        with zipfile.ZipFile(release / "CadStudio.cuix") as archive:
            cls.menu = ET.fromstring(archive.read("MenuGroup.cui"))
            cls.ribbon = ET.fromstring(archive.read("RibbonRoot.cui"))
        cls.panels = cls.ribbon.find("RibbonPanelSourceCollection")
        cls.macros = {m.get("UID"): m.find("Macro") for m in cls.menu.iter("MenuMacro")}
        cls.lisp = (release / "CadStudio.lsp").read_text(encoding="utf-8-sig")
        cls.catalog = json.loads((release / "commands.json").read_text(encoding="utf-8"))

    def test_tab_order_and_sizes(self):
        tab, = self.ribbon.iter("RibbonTabSource")
        self.assertEqual(self.menu.get("Name"), "CADSTUDIO")
        self.assertEqual(tab.get("Text"), "Чертежи")
        self.assertEqual([ref.get("PanelId") for ref in tab.findall("RibbonPanelSourceReference")],
                         [p.get("UID") for p in self.panels])
        self.assertEqual([p.get("Text") for p in self.panels],
                         ["Аннотации", "Оформление", "Редактирование", "Утилиты",
                          "Сведения и Расчеты", "Изделия", "Чертежи"])
        sizes = []
        for panel in self.panels:
            row = panel.find("RibbonRow")
            large = [n for n in row if n.get("ButtonStyle")]
            self.assertTrue(all(b.get("ButtonStyle") == "LargeWithText" for b in large))
            grid = row.findall("RibbonRowPanel/RibbonRow")
            icons = [[b for b in line if b.get("ButtonStyle")] for line in grid]
            self.assertTrue(all(b.get("ButtonStyle") == "SmallWithoutText" for line in icons for b in line))
            sizes.append((len(large), list(map(len, icons))))
        self.assertEqual(sizes, [(3, [3, 2]), (2, [3, 1]), (2, [3, 1]), (4, [3]),
                                 (2, [2]), (3, [2]), (1, [2, 2])])

    def test_dropdown_order_and_default_action(self):
        splits = list(self.ribbon.iter("RibbonSplitButton"))
        self.assertTrue(all(x.get("Behavior") == "SplitNoFollow" for x in splits))
        groups = [[self.macros[b.get("MenuMacroID")].findtext("CLICommand")
                   for b in s.findall("RibbonCommandButton")] for s in splits]
        self.assertIn(["CSTSHEETFRAME", "CSTSHEETSTAMP", "CADSTUDIOBOOK", "CSTSHEETNUMBER"], groups)
        self.assertIn(["CSTMULTICOPY", "CSTMULTISCALE", "CSTMULTIROTATE",
                       "CSTMULTIMIRROR", "CSTMULTIOFFSET"], groups)
        self.assertEqual(len(next(g for g in groups if g[0] == "CSTPLINE3D")), 14)

    def test_every_button_has_a_unique_local_action(self):
        self.assertEqual(len(ITEMS), 73)
        refs = [b.get("MenuMacroID") for b in self.ribbon.iter("RibbonCommandButton")]
        self.assertCountEqual(refs, list(self.macros))
        self.assertCountEqual([row["command"] for row in self.catalog], list(ITEMS))
        self.assertCountEqual([m.findtext("CLICommand") for m in self.macros.values()], list(ITEMS))
        exports = builder.EXPORT.findall(self.lisp)
        self.assertCountEqual(exports, list(set(ITEMS) - {"CADSTUDIOBOOK"}))
        self.assertIn(f'(setq *cadstudio-version* "{builder.LISP_VERSION}")', self.lisp)
        for macro in self.macros.values():
            key = macro.findtext("CLICommand")
            action = macro.findtext("Command")
            self.assertEqual(action, builder.macro_command(key))
            self.assertNotIn("modplus", action.lower())
            self.assertTrue(action.startswith("^C^C"))
            self.assertIn(key, set(exports) | set(builder.NATIVE_ROUTES) | builder.PICKERS)
            self.assertTrue(macro.find("SmallImage").get("Name").startswith("RCDATA_16_"))
            self.assertTrue(macro.find("LargeImage").get("Name").startswith("RCDATA_32_"))

    def test_generated_lisp_is_complete(self):
        # Ignore comments and strings while checking the assembled file.
        level = 0
        for token in re.findall(r'(?m);[^\n]*|"(?:\\.|[^"\\])*"|[()"]', self.lisp):
            self.assertNotEqual(token, '"')
            level += int(token == "(") - int(token == ")")
            self.assertGreaterEqual(level, 0)
        self.assertEqual(level, 0)
        regular = self.lisp.split("(defun cadedit:regular-block ", 1)[1].split("(defun ", 1)[0]
        self.assertIn("(if (and", regular)
        self.assertIn('(not (assoc -3 (entget entity \'("*"))))', regular)
        self.assertTrue(regular.strip().endswith("obj))"))

    def test_ribbon_dialogs_have_matching_handlers(self):
        dispatcher = self.lisp.split("(defun cstui:launch ", 1)[1]
        self.assertCountEqual(re.findall(r'\(= name "([A-Z]+)"\)', dispatcher), builder.PICKERS)
        for key in builder.PICKERS:
            action = self.macros["CADSTUDIO_" + key + "_MACRO"].findtext("Command")
            self.assertTrue(action.endswith(f'(cstui:launch "{key}");'))
        self.assertIn('(cadreg:run cstui:mode)', dispatcher)
        self.assertIn('(cadstudio-open "book")', dispatcher)
        self.assertEqual(builder.macro_command("CSTSHEETNUMBER"), "^C^CCADSTUDIOBOOK;")
        self.assertNotEqual(builder.macro_command("CSTSHEETNUMBER"), builder.macro_command("CADSTUDIOBOOK"))
        for fn in ["cstui:manager", "cstui:notes", "cstui:choose", "cadreg:run", "cadcatalog:open"]:
            self.assertEqual(self.lisp.count("(defun " + fn + " "), 1)

    def test_custom_references_resolve_and_do_not_shadow_each_other(self):
        source = re.sub(r'(?m);[^\n]*|"(?:\\.|[^"\\])*"', "", self.lisp.lower())
        identifiers = re.findall(r'\(defun\s+([^\s()]+)', source)
        ids = [name for name in identifiers if name != "*error*"]
        self.assertCountEqual(ids, set(ids))
        custom = re.findall(r"(?:\(|')((?:cad[a-z0-9-]*|cstui):[a-z0-9-]+)(?=[\s()])", source)
        self.assertGreater(len(custom), 250)
        self.assertFalse(set(custom) - set(ids))

    def test_local_menu_does_not_change_trust_or_depend_on_old_bundle(self):
        source = builder.ROOT / "AutoCAD" / "local" / "CadStudio.lsp"
        for key in ITEMS:
            action = builder.macro_command(key, source)
            self.assertNotIn("SECURELOAD", action.upper())
            self.assertNotIn("TRUSTEDPATHS", action.upper())
            if key in builder.NATIVE_ROUTES or key in builder.BUILTINS:
                self.assertEqual(action, builder.macro_command(key))
            elif key == "CADSTUDIOBOOK":
                self.assertIn('(cadstudio-open "book")', action)
                self.assertIn('(cstui:launch "CADSTUDIOBOOK")', action)
            else:
                self.assertIn(f'(load "{source.as_posix()}")', action)
                self.assertNotIn("ProgramFiles", action)
                self.assertIn("ProgramFiles", builder.macro_command(key))
        with self.assertRaises(ValueError):
            builder.macro_command("CSTDIMBREAK", source.with_name("bad;macro.lsp"))
