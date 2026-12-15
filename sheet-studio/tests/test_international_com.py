"""Locale, anchor and print contracts with in-memory AutoCAD stand-ins."""

from contextlib import nullcontext
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import autocad
from drawing import TERMS
from stamp import ANSI_PAPER, new_stamp
from stamp_forms import FORM_FIELDS
from test_bulk import Table, sheet
from test_frame_regression import objects, paper


def settings(locale="en", profile="iso", form=7):
    stamp = dict(new_stamp(), form=form, standard={"ru": "gost", "us": "ansi"}.get(profile, "iso"),
                 drawing_locale=locale, drawing_profile=profile, format="ANSI A" if profile == "us" else "A4",
                 bottom_margin=5 if profile in ("ru", "cn") else 10)
    stamp["fields"].update(number="03", total="12", title="Plan", code="HVAC-04",
                           issued="2026-04-03", document_type="Layout")
    stamp["people"][0].update(role=TERMS[locale]["Разработал"], name="Smith")
    return stamp


def translated_table(stamp):
    table = Table(stamp["form"], "03")
    autocad.set_stamp_cells(table, stamp)
    table.writes.clear()
    table.Height = sum(table.heights)
    table.Width = sum(table.widths)
    return table


class InternationalStampTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(autocad, "xyz", side_effect=lambda x, y: (x, y, 0)))
        self.enterContext(patch.object(autocad, "cad_call", side_effect=lambda fn, **kw: fn()))
        self.enterContext(patch.object(autocad, "array", side_effect=tuple))

    def test_inheritance_and_bulk_use_target_language_only_for_stock_roles(self):
        src = settings("ru", "ru", 3)
        src["people"][1].update(role="Автор ОВ", name="Иванов")
        draft = settings()
        following = autocad.stamp_for_next_sheet(draft, src)
        self.assertEqual(following["people"][0]["role"], "Designed by")
        self.assertEqual(following["people"][0]["name"], "Smith")
        self.assertEqual(following["people"][1], src["people"][1])
        self.assertEqual(src["people"][0]["role"], "Разработал")
        target = translated_table(settings("fr"))
        changes = autocad._bulk_changes(target, 7, src, ())
        self.assertFalse(any(c == 0 and text == "Разработал" for _, c, _, text in changes))
        self.assertTrue(any(c == 0 and text == "Автор ОВ" for _, c, _, text in changes))

    def test_roundtrip_all_stamp_grids_in_all_drawing_languages(self):
        for locale in TERMS:
            for form in range(3, 9):
                with self.subTest(locale=locale, form=form):
                    stamp = settings(locale, form=form)
                    t = translated_table(stamp)
                    autocad._check_stamp_shape(t)
                    result = autocad.read_stamp_contents(t, "table")
                    self.assertEqual((result["drawing_locale"], result["form"]), (locale, form))
                    self.assertEqual(result["fields"]["number"], "03")
                    for key in FORM_FIELDS.get(form, ("title", "code", "total")):
                        self.assertEqual(result["fields"][key], stamp["fields"][key])
                    if form != 6:
                        self.assertEqual(result["people"][0], stamp["people"][0])
                    if form == 7:
                        self.assertEqual(t.GetText(10, 8), locale.upper())

    def test_renumber_mixed_languages_and_sheet_index(self):
        french = translated_table(settings("fr", "ru", 4))
        chinese = translated_table(settings("zh", "cn", 8))
        german = translated_table(settings("de", "ru", 4))
        layouts = {key: sheet(key, table) for key, table in zip("ABC", [french, chinese, german])}
        doc = SimpleNamespace(Layouts=list(layouts.values()))
        self.assertEqual([r["number"] for r in autocad.register_rows(doc)], ["03"] * 3)
        for setter, args, _, value in autocad.stamp_number_changes(layouts, ["C", "A", "B"], 8):
            setter(*args, value)
        self.assertEqual(french.GetText(7, 7), "Feuille 9")
        self.assertEqual(french.GetText(7, 9), "Feuilles 3")
        self.assertEqual(german.GetText(7, 7), "Blatt 8")
        self.assertEqual([r["number"] for r in autocad.register_rows(doc)], ["9", "10", "8"])

    def test_changed_legacy_grid_must_not_look_like_form_7(self):
        table = Table(3, "03")
        table.Columns = 12
        with self.assertRaises(autocad.CadError):
            autocad.stamp_number_changes({"A": sheet("A", table)}, ["A"], 2)
        self.assertFalse(table.writes)

    def test_anchors_and_reserved_space_follow_real_dimensions(self):
        for stamp, expected, bottom, height in ((settings(), 200, 10, 66), (settings("zh", "cn", 8), 205, 5, 56)):
            with self.subTest(form=stamp["form"]):
                layout = paper((210, 297))
                bounds = autocad.frame_bounds(layout, 210, 297, stamp=stamp)
                self.assertEqual(bounds[0], expected - 180)
                anchor = autocad.stamp_anchor(None, layout, stamp, dict(width=210, height=297), None)
                self.assertEqual(anchor, (expected, bottom))
                t = translated_table(stamp)
                t.GetBoundingBox = lambda: ((expected-180, bottom), (expected, bottom+height))
                self.assertTrue(autocad.stamp_matches(t, stamp, *anchor))
                autocad.fill_at_corner(t, stamp, *anchor)
                self.assertFalse(t.writes)
                with self.assertRaises(autocad.CadError):
                    autocad.frame_bounds(layout, 209, 297, stamp=stamp)

    def test_localized_new_layout(self):
        stamp = settings("fr")
        doc = Mock()
        doc.Layouts.Item.side_effect = KeyError
        with patch.object(autocad, "configure_pdf_layout"):
            autocad.new_layout(doc, stamp, None, frame_only=True)
        doc.Layouts.Add.assert_called_once_with("Feuille A4")

    def test_font_styles_are_local_optional_and_never_redefined(self):
        doc = Mock()
        styles = doc.TextStyles
        with patch("gost_font._registered", return_value=True), patch.dict(autocad.os.environ, {"WINDIR": "Windows"}), patch.object(autocad.Path, "is_file") as installed:
            installed.return_value = False
            self.assertIsNone(autocad._drawing_text_style(doc, settings("zh")))
            installed.return_value = True
            styles.Item.return_value.FontFile = "gost.shx"
            self.assertIsNone(autocad._drawing_text_style(doc, settings("zh")))
            styles.Item.return_value.SetFont.assert_not_called()
            styles.Add.assert_not_called()
            styles.Item.side_effect = KeyError
            styles.Count = 0
            self.assertEqual(autocad._drawing_text_style(doc, settings("zh")), "CS_CN_FANGSONG")
            styles.Add.return_value.SetFont.assert_called_once_with("FangSong", False, False, 134, 34)
            styles.Add.return_value.SetFont.side_effect = RuntimeError
            self.assertIsNone(autocad._drawing_text_style(doc, settings("bn")))
            styles.Add.return_value.Delete.assert_called_once_with()
        doc.SetVariable.assert_not_called()

    def test_ansi_media_in_inches_keeps_model_coordinates_and_pdf_window_in_mm(self):
        for name, (width, height) in ANSI_PAPER.items():
            direct = f"ANSI_full_bleed_{name[-1]}_({width/25.4:.2f}_x_{height/25.4:.2f}_Inches)"
            for rotate, (a, b) in enumerate(((width, height), (height, width))):
                with self.subTest(name=name, rotate=rotate):
                    layout = Mock()
                    layout.GetCanonicalMediaNames.return_value = [
                        direct.replace("full_bleed", "standard"), "Invalid_full_bleed_(.._x_12_IN)", direct]
                    autocad.configure_pdf_layout(layout, a, b)
                    self.assertEqual(layout.CanonicalMediaName, direct)
                    self.assertEqual(layout.PlotRotation, rotate)
                    self.assertEqual(layout.PaperUnits, 1)
                    self.assertEqual(autocad.frame_caption(a, b), name)
                    layout.SetWindowToPlot.assert_called_once_with((0., 0.), (a, b))
                    layout.SetCustomScale.assert_called_once_with(1., 1.)

    def test_create_table_180_mm_and_reject_overflow(self):
        stamp = settings("fr")
        doc = Mock()
        layout = paper((210, 297))
        table = Mock(Height=66, Width=180)
        layout.Block.AddTable = Mock(return_value=table)
        with patch.object(autocad, "title_style", return_value="SHEET_STUDIO_TITLE"):
            autocad.make_table(doc, layout, stamp, 200, 10)
            layout.Block.AddTable.assert_called_once_with((20, 76, 0), 11, 12, 5., 10.)
            self.assertEqual(table.InsertionPoint, (20, 76, 0))
            table.SetText.assert_any_call(9, 9, "Feuille")
            table.Width = 182
            with self.assertRaises(autocad.CadError):
                autocad.make_table(doc, layout, stamp, 200, 10)
        table.Delete.assert_called_once()

    def test_register_uses_same_drawing_language_and_stamp_width(self):
        stamp = settings("de")
        current = translated_table(stamp)
        current.GetBoundingBox = lambda: ((20, 10), (200, 76))
        layout = paper((210, 297))
        layout.TabOrder = 0
        layout.Block = objects(current)
        table = Mock(ObjectID=22, GetBoundingBox=lambda: ((20, 260), (200, 287)))
        layout.Block.AddTable = Mock(return_value=table)
        current.ObjectID = 5
        doc = Mock(HWND=111, ReadOnly=False, ActiveLayout=layout, Layouts=[layout])
        with patch.object(autocad, "document", return_value=nullcontext(doc)):
            self.assertEqual(autocad.insert_register("111", "111:A1", stamp=stamp), 1)
        table.SetColumnWidth.assert_any_call(1, 126)
        for pos, key in enumerate(("Лист", "Наименование", "Примечание")):
            table.SetText.assert_any_call(1, pos, TERMS["de"][key])
        table.SetText.assert_any_call(0, 0, TERMS["de"]["Ведомость чертежей"])
        table.SetText.assert_any_call(2, 0, "03")

    def test_frame_caption_profile_and_language_are_part_of_the_definition(self):
        for profile, lang, size, weight, suffix in (
                ("ru", "ru", (210, 297), 50, ""), ("ru", "de", (210, 297), 50, "_PRU_LDE"),
                ("iso", "en", (210, 297), 70, "_PISO_LEN"), ("cn", "zh", (420, 594), 70, "_PCN_LZH"),
                ("br", "pt", (841, 1189), 100, "_PBR_LPT"), ("us", "en", (215.9, 279.4), 70, "_PUS_LEN")):
            with self.subTest(profile=profile, lang=lang):
                stamp = settings(lang, profile)
                doc = Mock()
                doc.Blocks.Item.side_effect = KeyError
                block = doc.Blocks.Add.return_value
                block.AddText.return_value.GetBoundingBox.return_value = ((100, 2), (121, 4))
                layout = Mock()
                caption = autocad.frame_caption(*size)
                autocad.add_frame(doc, layout, *size, (20, 10, 5, 5), caption, gost=profile == "ru",
                                  numbered=True, stamp=stamp)
                self.assertTrue(doc.Blocks.Add.call_args.args[1].endswith(caption.replace(" ", "_") + suffix + "_VOLUME"))
                self.assertEqual(block.AddLine.return_value.Lineweight, weight)
                self.assertEqual(block.AddAttribute.call_args.args[2], TERMS[lang]["Номер в томе"])
                label = block.AddText.call_args.args[0]
                self.assertEqual(label, ("Формат А4" if lang == "ru" else "Format A4") if profile == "ru" else caption)

    def test_profile_change_preserves_volume_but_does_not_reuse_wrong_caption(self):
        layout = Mock()
        doc = Mock()
        previous = Mock(Layer=None)
        bounds = (20, 10, 5, 5)
        old = autocad.frame_block_name(210, 297, bounds, "A4", gost=True, stamp=settings("en", "ru", 3)) + "_VOLUME"
        previous.GetAttributes.return_value = [SimpleNamespace(TagString="VOLUME_NUMBER", TextString="008")]
        replacement = Mock()
        replacement.GetAttributes.return_value = [SimpleNamespace(TagString="VOLUME_NUMBER", TextString="")]
        with patch.object(autocad, "add_frame", return_value=(replacement, None)) as add:
            frame, _, caption, changed = autocad.prepare_frame(
                doc, layout, 210, 297, bounds, previous, old,
                caption_settings=None, gost=True, separate=False, stamp=settings("ru", "ru", 3))
        self.assertTrue(changed)
        self.assertEqual(caption, "A4")
        self.assertTrue(add.call_args.kwargs["numbered"])
        self.assertEqual(frame.GetAttributes()[0].TextString, "008")
        previous.Delete.assert_not_called()


if __name__ == "__main__":
    unittest.main()
