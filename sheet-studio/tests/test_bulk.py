"""Exercise the bulk stamp transaction against in-memory ActiveX stand-ins."""
import copy
from contextlib import nullcontext
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import autocad
from stamp import new_stamp, validate
from stamp_forms import form_geometry


class Table:
    ObjectName = "AcDbTable"
    StyleName = autocad.TABLE_STYLE
    RegenerateTableSuppressed = False
    Layer = "0"

    def __init__(self, form, number):
        source = new_stamp()
        source["form"] = form
        source["fields"].update(title=f"План {number}", number=number, total="09", stage="П",
                                organization="Проект", code="ВК", object="Дом", section="Том 1")
        source["revisions"][0] = ["1", "3", "7", "123", "И", "11.26"]
        for index, person in enumerate(source["people"]):
            person.update(name=f"Прежний {index}", signature="Р", date="10.26")
        grid = form_geometry(source)
        self.heights = list(grid["heights"])
        self.widths = list(grid["widths"])
        self.Rows, self.Columns = len(self.heights), len(self.widths)
        self.text = {(c["r"], c["c"]): c["text"] for c in grid["cells"]}
        self.writes = []
        self.after_write = None

    def GetText(self, row, col):
        return self.text[row, col]

    def SetText(self, row, col, value):
        self.writes.append((row, col))
        self.text[row, col] = value
        if self.after_write:
            self.after_write(self)

    def GetColumnWidth(self, col):
        return self.widths[col]

    def SetColumnWidth(self, col, width):
        self.widths[col] = width

    def GetRowHeight(self, row):
        return self.heights[row]

    def SetRowHeight(self, row, height):
        self.heights[row] = height

    def Update(self):
        pass


def sheet(handle, *items):
    return SimpleNamespace(Handle=handle, Name=f"Лист {handle}", TabOrder=ord(handle), ModelType=False,
                           Block=SimpleNamespace(Count=len(items), Item=items.__getitem__))


class BulkTests(unittest.TestCase):
    def setUp(self):
        self.a, self.b, self.c = Table(3, "01"), Table(4, "02"), Table(5, "03")
        layouts = [sheet("A", self.a), sheet("B", self.b), sheet("C", self.c),
                   sheet("D", Table(6, "04")), sheet("E"), sheet("F", self.a, self.c)]
        layouts.append(SimpleNamespace(Handle="M", ModelType=True))
        self.doc = SimpleNamespace(Name="Книга.dwg", HWND=81, ActiveLayout=layouts[0], Layouts=layouts,
                                   ReadOnly=False, Layers=SimpleNamespace(Item=lambda name:
                                   SimpleNamespace(Lock=name == "Locked")),
                                   StartUndoMark=Mock(), EndUndoMark=Mock(), Regen=Mock())
        opener = patch.object(autocad, "document", side_effect=lambda: nullcontext(self.doc))
        opener.start()
        self.addCleanup(opener.stop)
        stamp = new_stamp()
        stamp["fields"].update(code="ОВ", stage="Р", title="Нельзя заменять", organization="Новая",
                               number="99", total="100", object="Корпус", section="Том 2")
        for index, person in enumerate(stamp["people"]):
            person.update(role=f"Роль {index}", name=f"Имя {index}", signature="И", date="12.26")
        self.stamp = validate(stamp, stamp["id"])

    def bulk(self, handles, fields=()):
        return autocad.bulk_people(handles, "81", self.stamp, fields=fields)

    def test_metadata_and_shape(self):
        rows = autocad.book_data(self.doc)["rows"]
        self.assertEqual([r["form"] for r in rows], [3, 4, 5, 6, None, None])
        self.assertEqual([r["editable"] for r in rows], [True] * 3 + [False] * 3)
        self.assertEqual(rows[1]["bulkFields"], ["code", "organization", "stage"])
        self.assertEqual(rows[0]["bulkFields"], list(autocad.BULK_FIELDS))
        self.assertEqual(rows[1]["number"], "02")
        self.assertEqual(rows[1]["total"], "09")
        self.assertTrue(all(r["reason"] for r in rows[3:]))
        self.assertTrue(all("volume" in r and "stamp" in r and "handle" in r for r in rows))

    def test_preview_names_and_empty_cells_are_safe_by_default(self):
        self.stamp["people"][0].update(name="Новое", signature="", date="")
        self.stamp["people"][1]["name"] = ""
        args = (["A", "B"], "81", self.stamp)
        plan = autocad.bulk_people(*args, columns=["name"], preview=True)
        self.assertEqual(len(plan["sheets"]), 2)
        self.doc.StartUndoMark.assert_not_called()
        self.assertFalse(self.a.writes or self.b.writes)
        self.assertEqual(plan["sheets"][0]["changes"][0],
                         {"index": 0, "key": "name", "old": "Прежний 0", "new": "Новое"})
        autocad.bulk_people(*args, columns=["name"], review=plan["review"])
        for table in (self.a, self.b):
            self.assertEqual([table.GetText(5, c) for c in (2, 4, 5)], ["Новое", "Р", "10.26"])
            self.assertEqual(table.GetText(6, 2), "Прежний 1")
            self.assertTrue(all(c == 2 for _, c in table.writes))

    def test_changed_sheet_after_review_stops_entire_batch(self):
        args = (["A", "B"], "81", self.stamp)
        plan = autocad.bulk_people(*args, columns=["name"], preview=True)
        self.b.text[5, 2] = "Правка коллеги"
        with self.assertRaisesRegex(autocad.CadError, "устарели"):
            autocad.bulk_people(*args, columns=["name"], review=plan["review"])
        self.assertFalse(self.a.writes or self.b.writes)
        self.doc.StartUndoMark.assert_not_called()

    def test_common_only_and_explicit_clear(self):
        self.stamp["fields"]["code"] = ""
        args = (["A"], "81", self.stamp)
        options = dict(columns=[], fields=["code"])
        plan = autocad.bulk_people(*args, preview=True, **options)
        self.assertEqual(plan["changed"], 0)
        with self.assertRaises(autocad.CadError):
            autocad.bulk_people(*args, **options, skip_empty=False)
        plan = autocad.bulk_people(*args, preview=True, **options, skip_empty=False)
        self.assertEqual(plan["sheets"][0]["changes"], [{"key":"code", "index":None, "old":"ВК", "new":""}])
        autocad.bulk_people(*args, **options, skip_empty=False, review=plan["review"])
        self.assertEqual(len(self.a.writes), 1)

    def test_partial_signer_in_legacy_request_does_not_clear_other_cells(self):
        self.stamp["people"][0].update(name="Иванова", signature="", date="")
        self.bulk(["A"])
        self.assertEqual([self.a.GetText(5, c) for c in (2, 4, 5)], ["Иванова", "Р", "10.26"])

    def test_mixed_forms_and_selected_cells_only(self):
        before = [t.text.copy() for t in (self.a, self.b, self.c)]
        result = self.bulk(["C", "A", "B"], ["code", "stage"])
        self.assertEqual(result, {"count": 3, "handles": ["C", "A", "B"]})
        for i, (table, form) in enumerate(((self.a, 3), (self.b, 4), (self.c, 5))):
            start = 3 if form == 5 else 5
            ids = [0, 1, 2, 4, 5] if form == 5 else range(6)
            allowed = {(r, col) for r in range(start, start + len(ids)) for col in (0, 2, 4, 5)}
            for row, index in enumerate(ids, start):
                self.assertEqual(table.GetText(row, 2), f"Имя {index}")
                self.assertEqual(table.GetText(row, 4), "И")
            for key in ("code", "stage"):
                cell = autocad.table_fields(form)[key]
                allowed.add((cell["r"], cell["c"]))
                self.assertEqual(table.GetText(cell["r"], cell["c"]), self.stamp["fields"][key])
            self.assertEqual(set(table.writes), allowed)
            for cell, old in before[i].items():
                if cell not in allowed:
                    self.assertEqual(table.text[cell], old)
        self.doc.StartUndoMark.assert_called_once_with()
        self.doc.EndUndoMark.assert_called_once_with()
        self.doc.Regen.assert_called_once_with(1)

    def test_form_five_source_leaves_hidden_signer_and_other_sheets_intact(self):
        self.stamp["form"] = 5
        self.stamp["people"][0]["name"] = "А{Б}\nВ"
        self.bulk(["A"])
        self.assertEqual(self.a.GetText(8, 2), "Прежний 3")
        self.assertEqual(self.a.GetText(5, 2), r"А\{Б\}\PВ")
        self.assertFalse(self.b.writes or self.c.writes)
        self.bulk(["A"])
        self.doc.StartUndoMark.assert_called_once_with()

    def test_invalid_inputs_and_unsupported_forms_do_not_write(self):
        for handles, keys in [([], []), (["A", "A"], []), (["A", "a"], []), (["A", "?"], []),
                              (["M"], []), (["A", "D"], []), (["A", "E"], []), (["A", "F"], []),
                              (["A"], ["title"]), (["A"], ["stage", "stage"]), (["A", "B"], ["section"]),
                              (["A", "C"], ["object"]), (["A"], ["total"]), (["A"], ["number"])]:
            with self.subTest(handles=handles, fields=keys), self.assertRaises(autocad.CadError):
                self.bulk(handles, keys)
        with self.assertRaises(autocad.CadError):
            autocad.bulk_people(["A"], "82", self.stamp)
        self.doc.ReadOnly = True
        with self.assertRaises(autocad.CadError):
            self.bulk(["A"])
        self.doc.ReadOnly = False
        self.c.Layer = "Locked"
        with self.assertRaises(autocad.CadError):
            self.bulk(["A", "C"])
        self.doc.StartUndoMark.assert_not_called()
        self.assertFalse(self.a.writes or self.b.writes or self.c.writes)

    def test_wrong_table_geometry_or_block_prevents_batch(self):
        block = SimpleNamespace(ObjectName="AcDbBlockReference", Name="EPSHEET_3_A4", GetAttributes=lambda: [])
        self.doc.Layouts.append(sheet("G", block))
        self.b.Rows = 2
        rows = autocad.book_data(self.doc)["rows"]
        self.assertFalse(rows[1]["editable"])
        self.assertFalse(rows[-1]["editable"])
        for handle in ("B", "G"):
            with self.assertRaises(autocad.CadError):
                self.bulk(["A", handle])
        self.doc.StartUndoMark.assert_not_called()

    def test_failure_after_partial_write_restores_both_sheets_and_sizes(self):
        before = copy.deepcopy([self.a.text, self.b.text])

        def fail_once(table):
            if len(table.writes) == 2:
                table.heights[0] += 1
                table.widths[1] += 2
                raise RuntimeError("COM failed after write")

        self.b.after_write = fail_once
        with self.assertRaisesRegex(autocad.CadError, "отменены"):
            self.bulk(["A", "B", "C"])
        self.assertEqual([self.a.text, self.b.text], before)
        self.assertEqual((self.b.heights[0], self.b.widths[1]), (5, 10))
        self.assertFalse(self.a.RegenerateTableSuppressed or self.b.RegenerateTableSuppressed or self.c.writes)
        self.doc.StartUndoMark.assert_called_once_with()
        self.doc.EndUndoMark.assert_called_once_with()

    def test_detects_concurrent_changes_without_overwriting_them(self):
        old = self.a.text.copy()
        self.a.after_write = lambda table: self.b.text.update({(5, 0): "Другой автор"})
        with self.assertRaisesRegex(autocad.CadError, "изменилось"):
            self.bulk(["A", "B"])
        self.assertEqual(self.a.text, old)
        self.assertEqual(self.b.GetText(5, 0), "Другой автор")
        self.assertFalse(self.b.writes)

    def test_document_switch_during_batch_rolls_back_first_sheet(self):
        active = SimpleNamespace(HWND=81)
        self.doc.Application = SimpleNamespace(ActiveDocument=active)
        before = self.a.text.copy()
        self.a.after_write = lambda table: setattr(active, "HWND", 82)
        with self.assertRaisesRegex(autocad.CadError, "чертёж изменился"):
            self.bulk(["A", "B"])
        self.assertEqual(self.a.text, before)
        self.assertFalse(self.b.writes)
        self.doc.EndUndoMark.assert_called_once_with()

    def test_document_switch_during_last_sheet_rolls_back_before_regen(self):
        active = SimpleNamespace(HWND=81)
        self.doc.Application = SimpleNamespace(ActiveDocument=active)
        old = self.a.text.copy()
        self.a.after_write = lambda table: setattr(active, "HWND", 82)
        with self.assertRaisesRegex(autocad.CadError, "чертёж изменился"):
            self.bulk(["A"])
        self.assertEqual(self.a.text, old)
        self.doc.Regen.assert_not_called()
        self.doc.EndUndoMark.assert_called_once_with()

    def test_document_switch_during_regen_rolls_back_all_sheets(self):
        active = SimpleNamespace(HWND=81)
        self.doc.Application = SimpleNamespace(ActiveDocument=active)
        old = [t.text.copy() for t in (self.a, self.b)]
        self.doc.Regen.side_effect = lambda _: setattr(active, "HWND", 82)
        with self.assertRaisesRegex(autocad.CadError, "чертёж изменился"):
            self.bulk(["A", "B"])
        self.assertEqual([self.a.text, self.b.text], old)
        self.doc.EndUndoMark.assert_called_once_with()

    def test_new_stamp_on_same_sheet_or_different_form_blocks_whole_batch(self):
        self.a.Handle, self.b.Handle = "AE", "BF"
        rows = autocad.book_data(self.doc)["rows"][:2]
        targets = {r["handle"]: {"form": r["form"], "stampHandle": r["stampHandle"]} for r in rows}
        for form, handle in ((4, "C5"), (3, "BF")):
            replacement = Table(form, "02")
            replacement.Handle = handle
            self.doc.Layouts[1] = sheet("B", replacement)
            with self.subTest(form=form, handle=handle), self.assertRaisesRegex(autocad.CadError, "штамп"):
                autocad.bulk_people(["A", "B"], "81", self.stamp, targets=targets)
            self.assertFalse(self.a.writes or replacement.writes)
        self.doc.StartUndoMark.assert_not_called()

    def test_counts_only_sheets_that_needed_an_update(self):
        self.a.Handle, self.b.Handle = "AE", "BF"
        targets = {"A": {"form": 3, "stampHandle": "AE"}, "B": {"form": 4, "stampHandle": "BF"}}
        self.bulk(["A"])
        for expected in [1, 0]:
            result = autocad.bulk_people(["A", "B"], "81", self.stamp, targets=targets)
            self.assertEqual(result, {"count": 2, "handles": ["A", "B"], "changed": expected})
        self.assertEqual(self.doc.StartUndoMark.call_count, 2)

    def test_failed_undo_group_prevents_writes(self):
        self.doc.StartUndoMark.side_effect = RuntimeError("Busy")
        with self.assertRaisesRegex(autocad.CadError, "группу отмены"):
            self.bulk(["A", "B"])
        self.assertFalse(self.a.writes or self.b.writes)
        self.doc.EndUndoMark.assert_not_called()

    def test_refused_restore_is_reported_without_hiding_other_restores(self):
        old_a, old_b = self.a.text.copy(), self.b.text.copy()
        setter = self.b.SetText

        def refuse_one(row, col, value):
            if (row, col) == (5, 0) and value == old_b[5, 0]:
                raise RuntimeError("locked cell")
            setter(row, col, value)

        self.b.SetText = refuse_one
        self.doc.Regen.side_effect = RuntimeError("regeneration failed")
        with self.assertRaisesRegex(autocad.CadError, "подтвердить полный откат"):
            self.bulk(["A", "B"])
        self.assertEqual(self.a.text, old_a)
        self.assertEqual([cell for cell in old_b if self.b.text[cell] != old_b[cell]], [(5, 0)])
        self.assertFalse(self.a.RegenerateTableSuppressed or self.b.RegenerateTableSuppressed)
        self.doc.EndUndoMark.assert_called_once_with()

    def test_rejects_growth_and_regeneration_failure(self):
        old = self.a.text.copy()
        self.a.after_write = lambda table: table.heights.__setitem__(0, 6)
        with self.assertRaisesRegex(autocad.CadError, "не помещается"):
            self.bulk(["A"])
        self.assertEqual(self.a.heights[0], 5)
        self.assertEqual(self.a.text, old)
        self.a.after_write = None
        self.doc.Regen.side_effect = RuntimeError("regeneration failed")
        with self.assertRaisesRegex(autocad.CadError, "отменены"):
            self.bulk(["A"])
        self.assertEqual(self.a.text, old)
        self.assertEqual(self.doc.EndUndoMark.call_count, 2)
