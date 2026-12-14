"""Compatibility of the printed captions with the AutoLISP line reader."""
from pathlib import Path
import re
import unittest

from drawing import TERMS
from languages import CODES


ROOT = Path(__file__).resolve().parents[1]


class DrawingHeaders(unittest.TestCase):
    def test_dictionary_can_be_read_by_cadlang(self):
        # cadlang:dictionary reads one literal per UTF-8 line. JSON escape
        # sequences or minification would silently restore Russian headings.
        path = ROOT / "drawing-terms.json"
        self.assertLessEqual(path.stat().st_size, 524288)
        code = None
        parsed = {}
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip(" \t,")
            group = re.fullmatch(r'"([a-z]{2})": [{]', line)
            if group:
                code = group[1]
                self.assertNotIn(code, parsed)
                parsed[code] = {}
            elif line == "}":
                code = None
            elif code:
                self.assertLess(len(line), 256)
                self.assertNotIn("%<", line)
                pair = re.fullmatch(r'"([^"\\]+)": "([^"\\]+)"', line)
                self.assertIsNotNone(pair, line)
                self.assertNotIn(pair[1], parsed[code])
                parsed[code][pair[1]] = pair[2]
        self.assertEqual(parsed, TERMS)
        self.assertCountEqual(parsed, CODES)
        for code, terms in parsed.items():
            with self.subTest(code=code):
                self.assertEqual(terms.keys(), TERMS["ru"].keys())
                for value in terms.values():
                    self.assertTrue(value.strip())
                    if code != "ru":
                        self.assertNotRegex(value, "[А-Яа-яЁё]")

    def test_packaged_commands_use_the_same_table_headings(self):
        bundle = (ROOT / "AutoCAD/CadStudio.lsp").read_text(encoding="utf-8-sig")
        for name in ("CadOffice.lsp", "CadProducts.lsp", "CadRegisters.lsp", "../eplisp-spds.lsp"):
            with self.subTest(name=name):
                source = (ROOT / name).read_text(encoding="utf-8-sig").strip()
                if name.startswith("../"):
                    section = source[source.index("(defun esp:table"):].split("\n(defun ", 1)[0].strip()
                    source = re.sub(r"\b(eps|esp):", r"cadstudio-\1:", section)
                self.assertIn("(cadlang:headers ", source)
                self.assertTrue(source in bundle, f"Rebuild CadStudio.lsp from {name}")
        parser = bundle.split("(defun cadlang:code ", 1)[1].split("(defun ", 1)[0]
        self.assertCountEqual(re.findall(r'"([a-z]{2})"', parser), CODES)

    def test_built_in_schedule_labels_have_translations(self):
        # A missing key forces cadlang:headers to fall back for the entire table.
        labels = {
            "Спецификация", "Спецификация оборудования, изделий и материалов",
            "Спецификация изделий", "Спецификация оборудования и материалов",
            "Экспликация помещений", "Ведомость рабочих чертежей", "Ведомость спецификаций",
            "Ведомость ссылочных документов", "Таблица", "Графа", "Площадь, м²", "Категория",
            "Номер", "Наименование помещения", "Лист", "Наименование", "Примечание",
            "Поз.", "Обозначение", "Кол.", "Масса ед., кг", "Наименование и техническая характеристика",
            "Тип, марка, обозначение документа, опросного листа", "Код продукции", "Поставщик",
            "Ед. изм.", "Масса 1 ед., кг", "Код", "Марка",
        }
        for code, terms in TERMS.items():
            with self.subTest(code=code):
                self.assertFalse(labels - terms.keys())
