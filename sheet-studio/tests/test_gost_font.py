"""Text-style changes in memory without editing an open drawing."""

from contextlib import nullcontext
from types import SimpleNamespace as Record
import unittest
from unittest.mock import Mock, patch

import autocad
import gost_font
import room_area
from stamp import new_stamp
from stamp_forms import form_geometry
from test_bulk import Table, sheet
from test_frame_regression import objects, paper
import test_room_area as rooms
import test_ventilation as ducts
import ventilation


class Styles:
    def __init__(self):
        self.items = {}

    @property
    def Count(self):
        return len(self.items)

    def Item(self, key):
        if isinstance(key, int):
            return list(self.items.values())[key]
        return self.items[key]

    def Add(self, name):
        assert name not in self.items
        item = Record(Name=name, fontFile="", SetFont=Mock(), Delete=Mock())
        self.items[name] = item
        return item


class ExistingStamp(Table):
    def __init__(self, number="01"):
        super().__init__(3, number)
        self.styles = {pos: "Standard" for pos in self.text}
        self.Height = sum(self.heights)
        self.Width = sum(self.widths)

    def GetCellTextStyle(self, row, col):
        return self.styles[row, col]

    def SetCellTextStyle(self, row, col, style):
        self.styles[row, col] = style


class FontTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(gost_font.Path, "is_file", return_value=True))
        self.enterContext(patch.object(gost_font, "_registered", return_value=True))
        self.enterContext(patch.object(autocad, "xyz", side_effect=lambda x,y: (x,y,0)))
        self.enterContext(patch.object(autocad, "cad_call", side_effect=lambda fn, **kw: fn()))
        self.doc = Record(TextStyles=Styles(), ActiveTextStyle="Standard", SetVariable=Mock(),
                          HWND=42, ReadOnly=False, StartUndoMark=Mock(), EndUndoMark=Mock(), Regen=Mock())
        self.fonts = gost_font.DrawingFonts(self.doc)

    def test_exact_file_reuse_collision_and_no_global_changes(self):
        styles = self.doc.TextStyles
        user = styles.Add("CS_GOST_2304_A")
        user.fontFile = "Arial.ttf"
        edited = styles.Add("CS_GOST_2304_A_1")
        edited.fontFile, edited.Width = "gost2304a.ttf", 0.6
        style = self.fonts.for_text("Разраб. № 7, Ø250, 450 м³/ч, м²")
        self.assertEqual(style, "CS_GOST_2304_A_2")
        self.assertTrue(styles.Item(style).fontFile.endswith("GOST2304A.ttf"))
        styles.Item(style).SetFont.assert_called_once_with("GOST 2.304 type A", False, False, 204, 34)
        self.assertEqual(gost_font.DrawingFonts(self.doc).for_locale("de"), style)
        self.assertEqual(styles.Count, 3)
        user.SetFont.assert_not_called()
        self.assertEqual((user.fontFile, edited.Width), ("Arial.ttf", 0.6))
        self.assertEqual(self.doc.ActiveTextStyle, "Standard")
        self.doc.SetVariable.assert_not_called()

    def test_reopened_dwg_with_family_only_and_mismatched_metadata(self):
        for file, family, bold, expected in (
                ("", gost_font.FAMILY, False, gost_font.STYLE),
                ("", "Arial", False, gost_font.STYLE + "_1"),
                (gost_font.FILE, "Arial", False, gost_font.STYLE + "_1"),
                (gost_font.FILE, gost_font.FAMILY, True, gost_font.STYLE + "_1"),
                ("D:/Other/GOST2304A.ttf", gost_font.FAMILY, False, gost_font.STYLE + "_1")):
            with self.subTest(file=file, family=family, bold=bold):
                doc = Record(TextStyles=Styles())
                style = doc.TextStyles.Add(gost_font.STYLE)
                style.fontFile = file
                style.GetFont = lambda: (family, bold, False, 204, 34)
                self.assertEqual(gost_font.DrawingFonts(doc).for_locale(), expected)
                style.SetFont.assert_not_called()

    def test_missing_and_failed_font_have_no_side_effect_on_user_styles(self):
        with patch.object(gost_font.Path, "is_file", return_value=False):
            self.assertIsNone(self.fonts.for_locale())
            self.assertEqual(self.doc.TextStyles.Count, 0)
        style = Record(fontFile="", SetFont=Mock(side_effect=RuntimeError), Delete=Mock())
        self.doc.TextStyles.Add = Mock(return_value=style)
        with self.assertRaises(RuntimeError):
            gost_font.DrawingFonts(self.doc).for_locale()
        style.Delete.assert_called_once()
        self.doc.SetVariable.assert_not_called()

    def test_new_stamp_uses_gost_with_fallback_only_for_unsupported_cells(self):
        stamp = new_stamp()
        stamp["fields"]["title"] = "通风"
        geometry = form_geometry(stamp)
        title = next(c for c in geometry["cells"] if c.get("key") == "title")
        table = Mock(Height=sum(geometry["heights"]), Width=sum(geometry["widths"]))
        layout = Mock()
        layout.Block.AddTable.return_value = table
        with patch.object(autocad, "title_style", return_value=autocad.TABLE_STYLE):
            autocad.make_table(self.doc, layout, stamp, 200, 10)
        table.SetTextStyle.assert_called_once_with(7, gost_font.STYLE)
        table.SetCellTextStyle.assert_called_once_with(title["r"], title["c"], "CS_CN_FANGSONG")
        self.assertEqual(self.fonts.for_text("বাংলা"), "CS_NIRMALA_UI")
        self.assertEqual(self.fonts.for_text("مخطط"), "CS_ARIAL")

    def test_existing_same_text_stamp_gets_style_without_rewriting_any_signature(self):
        stamp = new_stamp()
        stamp["people"][0]["signature"] = "АБ"
        table = ExistingStamp()
        autocad.set_stamp_cells(table, stamp)
        table.writes.clear()
        before = table.text.copy()
        autocad.fill_existing_stamp(table, stamp, doc=self.doc)
        self.assertEqual(set(table.styles.values()), {gost_font.STYLE})
        self.assertFalse(table.writes)
        self.assertEqual(table.text, before)
        table.SetCellTextStyle = Mock()
        autocad.fill_existing_stamp(table, stamp, doc=self.doc)
        table.SetCellTextStyle.assert_not_called()

    def test_full_and_bulk_failure_restore_cell_data_and_font(self):
        table = ExistingStamp()
        before = table.text.copy()
        old_styles = table.styles.copy()

        def fail_once(t):
            t.after_write = None
            raise RuntimeError("rejected")

        table.after_write = fail_once
        with self.assertRaises(RuntimeError):
            autocad.fill_existing_stamp(table, new_stamp(), doc=self.doc)
        self.assertEqual((table.text,table.styles), (before,old_styles))
        plans = [(table, autocad._bulk_size(table), [(0, 0, before[0, 0], "2")])]
        self.doc.Regen.side_effect = RuntimeError("rejected")
        with self.assertRaises(autocad.CadError):
            autocad._bulk_write(self.doc, plans, "42")
        self.assertEqual((table.text,table.styles), (before,old_styles))
        self.doc.Regen.side_effect = None
        autocad._bulk_write(self.doc, plans, "42")
        self.assertEqual((table.text[0,0],table.styles[0,0]), ("2", gost_font.STYLE))

    def test_renumber_and_legacy_attributes(self):
        table = ExistingStamp()
        changes = autocad.stamp_number_changes({"A":sheet("A", table)}, ["A"], 6, fonts=self.fonts)
        for setter, args, _, value in changes:
            setter(*args, value)
        self.assertEqual(sum(name == gost_font.STYLE for name in table.styles.values()), 2)
        attrs = [Record(TagString=k, TextString="", StyleName="Standard", MTextAttribute=False)
                 for k in (*autocad.ATTRS, "ROLE1", "PERSON1", "DATE1")]
        block = Record(GetAttributes=lambda:attrs, Update=Mock())
        autocad.fill_eplisp(block, new_stamp(), doc=self.doc)
        self.assertEqual({a.StyleName for a in attrs}, {gost_font.STYLE})
        self.assertTrue(autocad.EPS_FRAME.fullmatch("EPSHEET_3_A4_CSG_2"))

    def test_numbered_frame_and_conflicting_definition(self):
        bounds = (20, 10, 5, 5)
        root = autocad.frame_block_name(210, 297, bounds, "A4", gost=True) + "_" + gost_font.STYLE
        caption = Record(ObjectName="AcDbText", StyleName="Standard")
        volume = Record(ObjectName="AcDbAttributeDefinition", TagString="VOLUME_NUMBER", StyleName=gost_font.STYLE)
        blocks = {root + "_VOLUME":objects(caption, volume)}
        created = Mock()
        created.AddText.return_value.GetBoundingBox.return_value = ((100, 2), (121, 4))
        self.doc.Blocks = Record(Item=blocks.__getitem__, Add=Mock(return_value=created))
        layout = Mock()
        autocad.add_frame(self.doc, layout, 210, 297, bounds, "A4", gost=True, numbered=True)
        self.assertEqual(self.doc.Blocks.Add.call_args.args[1], root + "_D1_VOLUME")
        self.assertEqual(created.AddText.return_value.StyleName, gost_font.STYLE)
        self.assertEqual(created.AddAttribute.return_value.StyleName, gost_font.STYLE)
        self.assertEqual(caption.StyleName, "Standard")
        blocks[root + "_D1_VOLUME"] = objects(Record(ObjectName="AcDbText", StyleName=gost_font.STYLE), volume)
        autocad.add_frame(self.doc, layout, 210, 297, bounds, "A4", gost=True, numbered=True)
        self.doc.Blocks.Add.assert_called_once()

    def test_register_uses_all_three_row_types(self):
        layout = paper((297, 420))
        layout.TabOrder = 0
        layout.Block = objects()
        table = Mock(ObjectID=22, GetBoundingBox=lambda: ((20, 360), (205, 400)))
        layout.Block.AddTable = Mock(return_value=table)
        self.doc.Layouts, self.doc.ActiveLayout = [layout], layout
        with patch.object(autocad, "document", return_value=nullcontext(self.doc)), \
                patch.object(autocad, "register_rows", return_value=[dict(name="План", number="1", stamp=True)]):
            autocad.insert_register("42", "42:A1")
        table.SetTextStyle.assert_called_once_with(7, gost_font.STYLE)

    def test_room_and_duct_labels(self):
        for case in (rooms.RoomAreaTests(), ducts.VentilationTests()):
            with self.subTest(case=type(case).__name__):
                case.setUp()
                try:
                    case.doc.TextStyles = self.doc.TextStyles
                    if isinstance(case, rooms.RoomAreaTests):
                        room_area.insert(case.prepare())
                    else:
                        ventilation.draw(case.request())
                    self.assertEqual(case.created[-1].StyleName, gost_font.STYLE)
                finally:
                    case.doCleanups()


class RegionalFonts(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(gost_font.Path, "is_file", return_value=True))
        self.enterContext(patch.object(gost_font, "_registered", return_value=True))
        self.doc = Record(TextStyles=Styles())

    def test_profile_and_script(self):
        for profile, locale, expected in [
            ("iso", "de", "CS_ISO_ISOCPEUR"), ("br", "pt", "CS_ISO_ISOCPEUR"),
            ("ru", "en", gost_font.STYLE), ("us", "en", "CS_US_ROMANS"),
            ("cn", "zh", "CS_CN_FANGSONG"), ("iso", "hi", "CS_NIRMALA_UI"),
            ("iso", "ur", "CS_ARIAL"), ("iso", "ar", "CS_ARIAL"),
            ("iso", "bn", "CS_NIRMALA_UI")]:
            with self.subTest(profile=profile,locale=locale):
                fonts = gost_font.DrawingFonts(self.doc, dict(drawing_profile=profile, drawing_locale=locale))
                self.assertEqual(fonts.for_text("123"), expected)
                self.assertEqual(fonts.for_text("ОВ"), gost_font.STYLE)
                self.assertEqual(fonts.for_text("图纸"), "CS_CN_FANGSONG")
        self.assertEqual(gost_font.DrawingFonts(self.doc, dict(drawing_profile="us")).for_text("Étage 2"), "CS_ARIAL")

    def test_loose_font_is_never_used(self):
        with patch.object(gost_font, "_registered", lambda path: path.name == "arial.ttf"):
            self.assertEqual(gost_font.DrawingFonts(self.doc).for_text("А4"), "CS_ARIAL")

    def test_continue_restoring_styles_after_first_error(self):
        setter = Mock()
        failure = Mock(side_effect=RuntimeError)
        with self.assertRaises(RuntimeError):
            gost_font.restore_styles([(setter, (1,), "ok"), (failure, (2,), "busy")])
        setter.assert_called_once_with(1, "ok")

    def test_snapshot_is_local_to_this_request(self):
        with gost_font.drawing_context(dict(drawing_profile="iso", drawing_locale="es")):
            self.assertEqual(gost_font.DrawingFonts(self.doc).for_text("2"), "CS_ISO_ISOCPEUR")
        self.assertEqual(gost_font.DrawingFonts(self.doc).for_text("2"), gost_font.STYLE)

    def test_fallback_does_not_change_existing_styles(self):
        other = self.doc.TextStyles.Add("CS_CN_SIMHEI")
        other.fontFile = "gost.shx"
        with patch.object(gost_font.Path, "is_file", lambda p: p.name not in ("simfang.ttf", "GOST2304A.ttf")):
            fonts = gost_font.DrawingFonts(self.doc)
            self.assertEqual(fonts.for_text("图纸"), "CS_CN_SIMHEI_1")
            self.assertEqual(fonts.for_text("Лист"), "CS_ARIAL")
            self.assertEqual(other.fontFile, "gost.shx")

if __name__ == "__main__":
    unittest.main()
