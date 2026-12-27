from base64 import b64encode
from io import BytesIO
from types import SimpleNamespace as Obj
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

import autocad
import sheet_excel as xl
import sheet_register as register
import sheet_release as release
import test_bulk


def encoded(content):
    return b64encode(content).decode()


def modify(content, transform):
    buf = BytesIO()
    with ZipFile(BytesIO(content)) as old, ZipFile(buf, "w") as new:
        for path in old.namelist():
            new.writestr(path, transform(path, old.read(path)))
    return buf.getvalue()


def setup(test):
    base = test_bulk.BulkTests()
    base.setUp()
    test.addCleanup(base.doCleanups)
    doc = base.doc
    doc.FullName = r"C:\projects\Книга.dwg"
    doc.Application = Obj(ActiveDocument=doc, Documents=[doc])
    doc.GetVariable = lambda name: ""
    for i, layout in enumerate(doc.Layouts[:-1]):
        layout.GetPaperSize = lambda: (420, 297)
        layout.PaperUnits = 1
        layout.PlotRotation = 0
        layout.ConfigName = "DWG To PDF.pc3"
        for item in autocad.entities(layout.Block):
            if not hasattr(item, "Handle"):
                item.Handle = f"{i+16:X}"
    return doc


def request(data, rows):
    return {"document":data["document"], "layoutTarget":data["layoutTarget"],
            "sheets":[{k: row[k] for k in ("id", "revision")} for row in rows]}


class Excel(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(id="f"*64, revision="a"*64, fields={"title":"=A1&<текст>\n_x0031_", "number":"002"},
                          editable=["title", "number"], drawing="One.dwg", layout="Лист", paper="A4")]
        self.file = xl.export(self.rows)

    def test_literal_text_and_leading_zero(self):
        row, = xl.read(encoded(self.file))
        self.assertEqual(row["number"], "002")
        self.assertEqual(row["title"], self.rows[0]["fields"]["title"])

    def test_reject_broken_duplicate_and_formula(self):
        for bad in (b"", b"xlsx", xl.export(self.rows*2),
                    modify(self.file, lambda _, x: x.replace(b"CadStudio.ID", b"Key")),
                    modify(self.file, lambda _, x: x.replace(b"</c>", b"<f>D4</f></c>")),
                    modify(self.file, lambda _, x: x.replace(b"<worksheet ", b"<!DOCTYPE x><worksheet ")),
                    modify(self.file, lambda _, x: x.replace(b'r="M2"', b'r="L2"'))):
            with self.assertRaises(ValueError):
                xl.read(encoded(bad))

    def test_reject_macros(self):
        data = BytesIO(self.file)
        with ZipFile(data, "a") as z:
            z.writestr("xl/vbaProject.bin", "blocked")
        with self.assertRaises(ValueError):
            xl.read(encoded(data.getvalue()))

    def test_require_visible_matching_sheet_relationship(self):
        wrong = modify(self.file, lambda path, x: x.replace(b"worksheets/sheet1.xml", b"worksheets/sheet2.xml")
                       if path.endswith(".rels") else x)
        with self.assertRaises(ValueError):
            xl.read(encoded(wrong))


class Release(unittest.TestCase):
    def setUp(self):
        self.doc = setup(self)
        self.app = Obj(key="fake-key")
        self.data = self.action("list")
        self.rows = self.data["rows"][:3]
        self.raw = request(self.data, self.rows)

    def action(self, action, **raw):
        return release.perform(self.app, action, raw)

    def file(self, updates):
        rows = self.action("export", **self.raw)
        values = xl.read(encoded(rows))
        for i, fields in updates.items():
            values[i].update(fields)
        return encoded(xl.workbook(xl.COLS, [(row, []) for row in reversed(values)]))

    def test_fields_conflicts_layout_and_duplicate_number(self):
        a,b,c,d,e,f = self.data["rows"]
        self.assertTrue(a["pdf"])
        self.assertEqual(a["paper"], "A3")
        self.assertIn("Количество листов не совпадает", a["notes"])
        self.assertEqual(e["errors"], ["Нет штампа"])
        self.assertIn("Несколько штампов", f["errors"])
        b["fields"]["number"] = "1"
        b["fields"]["stage"] = "Р"
        release.issues([a,b])
        self.assertIn("Номер повторяется", a["errors"])
        self.assertIn("Разные стадии", b["notes"])
        self.assertNotIn("projects", str(a))

    def test_open_project_same_names_separate_ids(self):
        second = Obj(**vars(self.doc))
        second.HWND = 82
        second.FullName = r"C:\other\Книга.dwg"
        self.doc.Application.Documents.append(second)
        data = self.action("list", all=True)
        self.assertEqual(len(set(r["id"] for r in data["rows"])), 12)
        with self.assertRaisesRegex(ValueError, "активный"):
            self.action("export", all=True, **request(data, data["rows"]))
        second.FullName = self.doc.FullName
        with self.assertRaisesRegex(autocad.CadError, "копии"):
            self.action("list", all=True)

    def test_distinguish_gaps_custom_numbers_and_uncertain_viewports(self):
        self.rows[1]["fields"]["number"] = "04"
        release.issues(self.rows)
        self.assertIn("Пропуск в нумерации", self.rows[2]["notes"])
        self.rows[1]["fields"]["number"] = "А-4"
        release.issues(self.rows)
        self.assertNotIn("Пропуск в нумерации", self.rows[2]["notes"])
        layout = self.doc.Layouts[0]
        items = [layout.Block.Item(0), Obj(ObjectName="AcDbViewport", DisplayLocked=False)]
        layout.Block = Obj(Count=len(items), Item=items.__getitem__)
        self.assertTrue(self.action("list")["rows"][0]["viewportUnknown"])

    def test_field_formula_locked_and_multi_content_are_protected(self):
        raw = dict(self.raw, file=self.file({0: {"title": "Изменить"}}))
        item = self.doc.Layouts[0].Block.Item(0)
        for fail in ("GetFieldId","GetHasFormula","IsContentEditable","GetContentType","GetTextString"):
            for name, ordinary, protected in (("GetFieldId",0,876), ("GetHasFormula",False,True),
                    ("IsContentEditable",True,False), ("GetContentType",1,2), ("IsEmpty", False, False),
                    ("GetTextString", "", "Second")):
                setattr(item, name, Mock(return_value=protected if name==fail else ordinary))
            with self.assertRaises(autocad.CadError):
                self.action("preview", **raw)
        self.doc.StartUndoMark.assert_not_called()

    def test_changed_plot_window_breaks_review(self):
        sheet = self.doc.Layouts[0]
        sheet.PlotType, sheet.PlotOrigin, sheet.StyleSheet = 4, (0,0), "Mono.ctb"
        sheet.PlotWithLineweights, sheet.UseStandardScale = True, False
        sheet.GetWindowToPlot = lambda: ((0,0), (420,297))
        sheet.GetCustomScale = lambda: (1,1)
        data = self.action("list")
        raw = request(data, data["rows"][:1])
        sheet.GetWindowToPlot = lambda: ((10,0),(420,297))
        self.assertIn("Проверьте масштаб и окно печати", self.action("list")["rows"][0]["notes"])
        with self.assertRaises(autocad.CadError):
            self.action("export", **raw)

    def test_sort_and_import_preserves_other_cells(self):
        before = self.doc.Layouts[1].Block.Item(0)
        old = dict(before.text)
        self.raw["file"] = self.file({0: {"code": ""}, 1: {"number": "004", "title": "План\nЗал"}})
        plan = self.action("preview", **self.raw)
        self.assertEqual(len(plan["changes"]), 2)
        self.assertEqual(plan["count"], 1)
        self.assertEqual(before.text, old)
        with self.assertRaises(autocad.CadError):
            self.action("import", **self.raw, review=plan["review"])
        self.action("import", **self.raw, review=plan["review"], confirm=True)
        after = self.action("list")["rows"]
        self.assertEqual(after[1]["fields"]["number"], "004")
        self.assertEqual(after[1]["fields"]["title"], "План\nЗал")
        self.assertEqual(after[0]["fields"]["code"], "ВК")
        self.assertEqual(len(before.writes), 2)
        self.doc.StartUndoMark.assert_called_once()
        self.doc.EndUndoMark.assert_called_once()

    def test_clearing_needs_explicit_confirmation(self):
        raw = dict(self.raw, file=self.file({0: {"title": ""}}), skipEmpty=False)
        plan = self.action("preview", **raw)
        raw.update(review=plan["review"], confirm=True)
        with self.assertRaisesRegex(autocad.CadError, "очистку"):
            self.action("import", **raw)
        self.action("import", **raw, clear=True)
        self.assertIn("Нет наименования", self.action("list")["rows"][0]["errors"])

    def test_stale_review_and_bad_cell_rejected_before_undo(self):
        for change in ({"object": "x"*161}, {"title":"Привет\tтест"}, {"paper":"A4"},
                       {"id":"a"*64}, {"revision":"1"*64}, {"layout": "Другой"}):
            with self.assertRaises((autocad.CadError, ValueError)):
                self.action("preview", file=self.file({0:change}), **self.raw)
        raw = dict(self.raw, file=self.file({0: {"title": "Правка"}}))
        plan = self.action("preview", **raw)
        self.doc.Layouts[0].Name = "Лист П"
        with self.assertRaises(autocad.CadError):
            self.action("import", **raw, review=plan["review"], confirm=True)
        self.doc.StartUndoMark.assert_not_called()

    def test_duplicate_selection_and_changed_document(self):
        with self.assertRaises(autocad.CadError):
            self.action("export", **request(self.data, self.rows*2))
        with self.assertRaises(autocad.CadError):
            self.action("list", document="9999")

    def test_locate_only_verified_layout(self):
        raw = request(self.data, self.rows[1:2])
        result = self.action("locate", **raw)
        self.assertEqual(self.doc.ActiveLayout.Name, result["layout"])

    def switching_document(self, *, changed=False, busy=False):
        class Rejected(Exception):
            hresult = -2147418111
        self.enterContext(patch.dict("sys.modules", {"pywintypes":Obj(com_error=Rejected)}))
        self.enterContext(patch.object(autocad.time, "sleep"))
        row = self.rows[1]
        layout = self.doc.Layouts[1]
        attempts = Mock(side_effect=[Rejected(), layout] if busy else [layout])
        writes = []
        class Drawing:
            @property
            def ActiveLayout(self):
                return attempts()
            @ActiveLayout.setter
            def ActiveLayout(self, value):
                writes.append(value)
                if changed:
                    self.Application.ActiveDocument = Obj(HWND=9876)
        drawing = Drawing()
        drawing.HWND, drawing.Application = self.doc.HWND, self.doc.Application
        drawing.GetVariable = self.doc.GetVariable
        items = {row["id"]:(drawing, layout, None)}
        self.enterContext(patch.object(release,"inventory",return_value=(self.data, items)))
        return request(self.data, [row]), layout, writes, attempts

    def test_locate_retries_only_read_after_switching_layout(self):
        raw, layout, writes, reads = self.switching_document(busy=True)
        self.assertEqual(self.action("locate", **raw), {"layout":layout.Name})
        self.assertEqual(writes, [layout])
        self.assertEqual(reads.call_count, 2)

    def test_locate_reports_document_change_after_switching(self):
        raw, layout, writes, reads = self.switching_document(changed=True)
        with self.assertRaises(autocad.CadError):
            self.action("locate", **raw)
        self.assertEqual(writes, [layout])

    def test_register_reorder_old_notes_and_guard(self):
        self.data["rows"] = self.rows.copy()
        preview = register.prepare(self.data, self.raw)
        old = preview["rows"]
        old[0]["note"] = "См. раздел 3"
        link = dict(id="1C", rows=old, layout=self.data["layout"], damaged=False)
        self.assertTrue(register.matches(link, self.rows))
        self.data["registers"].append(link)
        self.data["rows"].reverse()
        reordered = register.prepare(self.data, self.raw)
        self.assertTrue(reordered["changed"])
        self.assertEqual(reordered["rows"][-1]["note"], "См. раздел 3")
        self.data["rows"].pop()
        with self.assertRaisesRegex(autocad.CadError, "примечание"):
            register.prepare(self.data, self.raw)
        link["damaged"] = True
        with self.assertRaisesRegex(autocad.CadError, "вручную"):
            register.prepare(self.data, self.raw)

    def test_link_checks_titles_and_allows_free_notes(self):
        vals = [("Ведомость", "", ""), ("Номер", "Наименование", "Примечание"), ["1", "План", ""]]
        table = Obj(Handle="2A", Rows=3, Columns=3, GetText=lambda r,c: vals[r][c])
        table.SetXData = lambda codes, values: setattr(table, "data", (codes, values))
        table.GetXData = lambda app: table.data
        self.doc.RegisteredApplications = Mock()
        register.attach(self.doc, table, [dict(handle="A", number="1", name="План", note="")])
        vals[2][2] = "выдано"
        self.assertFalse(register.inspect(table)["damaged"])
        vals[2][1] = "Другое"
        self.assertTrue(register.inspect(table)["damaged"])

    def test_detect_mixed_frame_and_locked_layer(self):
        layout = self.doc.Layouts[0]
        table = layout.Block.Item(0)
        table.Layer = "Locked"
        items = [table, Obj(ObjectName="AcDbBlockReference", Name="SHEET_STUDIO_FRAME_A3"),
                 Obj(ObjectName="AcDbViewport", Number=2, DisplayLocked=False)]
        layout.Block = Obj(Count=len(items), Item=items.__getitem__)
        row = self.action("list")["rows"][0]
        self.assertFalse(row["editable"])
        self.assertEqual(row["frames"], 1)
        self.assertEqual(row["unlocked"], 1)
