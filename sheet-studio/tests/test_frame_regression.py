"""Sheet geometry and numbering tests without a live document or COM server."""

import copy
import unittest
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, patch

import autocad
from stamp import new_stamp, paper_size
from stamp_forms import form_geometry


def objects(*items):
    return SimpleNamespace(Count=len(items), Item=items.__getitem__)


def paper(size=(297, 210), margins=((0, 0), (0, 0)), rotation=0, units=1):
    return SimpleNamespace(Name="Лист", Handle="A1", ModelType=False, PlotRotation=rotation,
                           ConfigName="DWG To PDF.pc3", PaperUnits=units, Block=objects(),
                           GetPaperSize=lambda: size, GetPaperMargins=lambda: margins)


def framed_sheet(doc, *, left=5, top=190, right=292, bottom=5, offset=(0, 0, 0)):
    # The designation below the frame changes the block's bounds but not the border.
    corners = [(left, bottom, 0), (right, bottom, 0), (right, top, 0), (left, top, 0)]
    lines = [SimpleNamespace(ObjectName="AcDbLine", StartPoint=a, EndPoint=b)
             for a, b in zip(corners, corners[1:] + corners[:1])]
    doc.Blocks.Item.return_value = objects(*lines, SimpleNamespace(ObjectName="AcDbText"))
    name = autocad.frame_block_name(297, 210, (left, bottom, 297 - right, 210 - top), "A4", gost=True)
    return SimpleNamespace(ObjectName="AcDbBlockReference", Name=name, InsertionPoint=offset,
                           XScaleFactor=1, YScaleFactor=1, ZScaleFactor=1, Normal=(0, 0, 1),
                           Rotation=0, GetBoundingBox=lambda: ((left + offset[0], bottom - 4 + offset[1], 0),
                                                             (right + offset[0], top + offset[1], 0)))


class StampPlacementTests(unittest.TestCase):
    def setUp(self):
        self.layout = paper()
        self.doc = Mock(HWND=123, Name="ОВ.dwg", ActiveLayout=self.layout, ReadOnly=False)
        self.stamp = new_stamp()
        self.enterContext(patch.object(autocad, "document", return_value=nullcontext(self.doc)))
        self.enterContext(patch.object(autocad, "cad_call", side_effect=lambda op, **kw: op()))
        self.create = self.enterContext(patch.object(autocad, "make_table"))

    def place(self):
        return autocad.apply(self.stamp, "current", "123:A1", "123", content="stamp")

    def test_landscape_a4_existing_tabular_border_accepts_stamp_without_second_opt_in(self):
        self.layout.Block = objects(framed_sheet(self.doc))
        self.assertFalse(self.stamp["tabular_a4"])
        self.place()
        self.create.assert_called_once_with(self.doc, self.layout, self.stamp, 292, 5)

    def test_landscape_a4_without_frame_anchors_stamp_with_or_without_opt_in(self):
        for enabled in (False, True):
            with self.subTest(tabular=enabled):
                self.stamp["tabular_a4"] = enabled
                self.create.reset_mock()
                self.place()
                self.create.assert_called_once_with(self.doc, self.layout, self.stamp, 292, 5)

    def test_landscape_a4_default_editor_can_insert_without_opt_in(self):
        self.assertFalse(self.stamp["tabular_a4"])
        with patch.object(autocad, "add_frame", return_value=(Mock(), Mock())):
            autocad.apply(self.stamp, "current", "123:A1", "123")
        self.create.assert_called_once_with(self.doc, self.layout, self.stamp, 292, 5)

    def test_landscape_a4_standalone_stamp_uses_printable_corner_with_wide_margins(self):
        self.layout.ConfigName = "Office printer"
        self.layout.GetPaperMargins = lambda: ((19.5, 12), (19.5, 12))
        with patch.object(autocad, "configure_pdf_layout") as configure:
            self.place()
        configure.assert_not_called()
        self.assertEqual(self.layout.ConfigName, "Office printer")
        # Paper space starts at the lower left of the 258 x 186 mm printable area.
        self.create.assert_called_once_with(self.doc, self.layout, self.stamp, 258, 0)

    def test_existing_left_binding_frame_uses_its_own_lower_right_corner(self):
        frame = framed_sheet(self.doc, left=20, top=205, right=287, bottom=10)
        self.layout.Block = objects(frame)
        with patch.object(autocad, "add_frame") as add:
            self.place()
        add.assert_not_called()
        self.create.assert_called_once_with(self.doc, self.layout, self.stamp, 287, 10)

    def test_stamp_does_not_follow_frame_outside_physical_paper(self):
        for offset in ((6, 0, 0), (0, -6, 0), (-21, 0, 0), (0, 6, 0)):
            self.layout.Block = objects(framed_sheet(self.doc, left=20, top=205, offset=offset))
            with self.subTest(offset=offset), self.assertRaises(autocad.CadError):
                self.place()
        self.create.assert_not_called()

    def test_existing_border_is_checked_relative_to_printable_origin(self):
        self.layout.GetPaperMargins = lambda: ((7, 2), (0, 0))
        self.layout.Block = objects(framed_sheet(self.doc, left=20, top=205))
        with self.assertRaises(autocad.CadError):
            self.place()  # The right edge is at 292 + 7 mm on 297 mm paper.
        self.create.assert_not_called()
        self.layout.Block = objects(framed_sheet(self.doc, left=20, top=205, offset=(-7, -2, 0)))
        self.place()
        self.create.assert_called_once_with(self.doc, self.layout, self.stamp, 285, 3)

    def test_another_table_above_actual_stamp_does_not_intersect(self):
        self.layout.GetPaperSize = lambda: (420, 297)
        for form, height in ((3, 55), (4, 55), (5, 40), (6, 15)):
            with self.subTest(form=form):
                self.stamp["form"] = form
                bottom = 5 + height + .5
                self.layout.Block = objects(SimpleNamespace(
                    ObjectName="AcDbTable", StyleName="Standard",
                    GetBoundingBox=lambda: ((290, bottom, 0), (320, bottom + 30, 0))))
                self.create.reset_mock()
                self.place()
                self.create.assert_called_once_with(self.doc, self.layout, self.stamp, 415, 5)

    def test_intersecting_table_still_blocks_even_short_stamp(self):
        self.layout.GetPaperSize = lambda: (420, 297)
        self.stamp["form"] = 6
        self.layout.Block = objects(SimpleNamespace(
            ObjectName="AcDbTable", StyleName="Standard",
            GetBoundingBox=lambda: ((290, 19, 0), (320, 55, 0))))
        with self.assertRaisesRegex(autocad.CadError, "таблица"):
            self.place()
        self.create.assert_not_called()

    def test_device_margins_repaired_once_before_combined_insertion(self):
        self.layout.GetPaperMargins = lambda: ((10, 7), (10, 7))
        backup = self.doc.PlotConfigurations.Add.return_value
        self.layout.CopyFrom = Mock()

        def setup(layout, width, height):
            self.assertEqual((width, height), (297, 210))
            layout.GetPaperMargins = lambda: ((0, 0), (0, 0))

        with patch.object(autocad, "configure_pdf_layout", side_effect=setup) as pdf, \
                patch.object(autocad, "add_frame", return_value=(Mock(), Mock())) as add:
            result = autocad.apply(self.stamp, "current", "123:A1", "123", content="frame_stamp")
        pdf.assert_called_once()
        self.assertEqual(add.call_args.args[4:6], ((5, 5, 5, 20), "A4"))
        self.assertTrue(result["pageSetupRepaired"])
        self.create.assert_called_once_with(self.doc, self.layout, self.stamp, 292, 5)
        backup.CopyFrom.assert_called_once_with(self.layout)
        backup.Delete.assert_called_once()
        self.layout.CopyFrom.assert_not_called()

    def test_failed_stamp_after_margin_repair_restores_layout_and_discards_new_frame(self):
        self.layout.GetPaperMargins = lambda: ((12, 8), (12, 8))
        self.layout.CopyFrom = Mock()
        self.create.side_effect = autocad.CadError("Переполнение")
        frame, definition = Mock(), Mock()
        with patch.object(autocad, "configure_pdf_layout", side_effect=lambda *args: setattr(
                self.layout, "GetPaperMargins", lambda: ((0, 0), (0, 0)))), \
                patch.object(autocad, "add_frame", return_value=(frame, definition)), \
                self.assertRaisesRegex(autocad.CadError, "Переполнение"):
            autocad.apply(self.stamp, "current", "123:A1", "123", content="frame_stamp")
        frame.Delete.assert_called_once()
        definition.Delete.assert_called_once()
        backup = self.doc.PlotConfigurations.Add.return_value
        self.layout.CopyFrom.assert_called_once_with(backup)
        backup.Delete.assert_called_once()
        self.doc.EndUndoMark.assert_called_once()


class PaperGeometryTests(unittest.TestCase):
    def test_format_dimensions_and_label_are_independent_of_sheet_order(self):
        for settings, active, expected, caption in (
            ({"format": "A4"}, None, (210, 297), "A4"),
            ({"format": "A4"}, "landscape", (297, 210), "A4"),
            ({"format": "A3", "orientation": "portrait"}, "landscape", (297, 420), "A3"),
            ({"format": "A3", "multiple": 3}, "landscape", (891, 420), "A3×3"),
            ({"standard": "iso", "format": "B3"}, "portrait", (353, 500), "B3"),
            ({"standard": "manual", "custom_width": 682, "custom_height": 303},
             "portrait", (682, 303), "682 × 303"),
        ):
            with self.subTest(settings=settings, active=active):
                stamp = {**new_stamp(), **settings}
                self.assertEqual(paper_size(stamp, active), expected)
                self.assertEqual(autocad.frame_caption(*expected, stamp), caption)
                self.assertEqual(autocad.frame_caption(*expected), caption)

    def test_rotated_asymmetric_printable_origin_keeps_absolute_stamp_corner(self):
        for rotation, margins in enumerate(((1, 2, 3, 4), (2, 3, 4, 1),
                                            (3, 4, 1, 2), (4, 1, 2, 3))):
            for units in (0, 1):
                with self.subTest(rotation=rotation, units=units):
                    unit = 1 if units else 25.4
                    layout = paper((210 / unit, 297 / unit),
                                   ((1 / unit, 2 / unit), (3 / unit, 4 / unit)), rotation, units)
                    for actual, expected in zip(autocad.paper_margins(layout), margins):
                        self.assertAlmostEqual(actual, expected)
                    width, height = autocad.dimensions(layout)
                    self.assertEqual((width, height), (297, 210) if rotation % 2 else (210, 297))
                    info = {"width": width, "height": height}
                    anchor = autocad.stamp_anchor(None, layout, new_stamp(), info, None)
                    self.assertAlmostEqual(anchor[0] + margins[0], width - 5)
                    self.assertAlmostEqual(anchor[1] + margins[1], 5)

    def test_all_forms_fit_portrait_a4_and_use_the_correct_bottom_margin(self):
        for form, height in ((3, 55), (4, 55), (5, 40), (6, 15)):
            with self.subTest(form=form):
                stamp = {**new_stamp(), "form": form, "bottom_margin": 10}
                geometry = form_geometry(stamp)
                self.assertEqual((sum(geometry["widths"]), sum(geometry["heights"])), (185, height))
                anchor = autocad.stamp_anchor(None, paper((210, 297)), stamp,
                                              {"width": 210, "height": 297}, None)
                self.assertEqual(anchor, (205, 10))
                self.assertEqual(anchor[0] - sum(geometry["widths"]), 20)
                # The same paper can be valid for a frame but too narrow for a stamp.
                self.assertEqual(autocad.frame_bounds(paper(), 148, 210, include_stamp=False), (20, 5, 5, 5))
                with self.assertRaises(autocad.CadError):
                    autocad.stamp_anchor(None, paper((148, 210)), stamp, {"width": 148, "height": 210}, None)

    def test_pdf_prefers_exact_full_bleed_and_rotates_reverse_size_only_if_needed(self):
        direct = "ISO_full_bleed_A4_(297.00_x_210.00_MM)"
        reverse = "ISO_full_bleed_A4_(210.00_x_297.00_MM)"
        for media, chosen, rotation in (([reverse, direct], direct, 0), ([reverse], reverse, 1)):
            with self.subTest(media=media):
                layout = Mock()
                layout.GetCanonicalMediaNames.return_value = ["ISO_A4_(297.00_x_210.00_MM)", *media]
                with patch.object(autocad, "cad_call", side_effect=lambda op, **kw: op()), \
                        patch.object(autocad, "array", side_effect=tuple):
                    autocad.configure_pdf_layout(layout, 297, 210)
                self.assertEqual(layout.CanonicalMediaName, chosen)
                self.assertEqual(layout.PlotRotation, rotation)
                layout.SetCustomScale.assert_called_once_with(1., 1.)
                layout.SetWindowToPlot.assert_called_once_with((0., 0.), (297., 210.))


class NextSheetTests(unittest.TestCase):
    def test_first_sheet_and_number_width_boundaries(self):
        draft = new_stamp()
        self.assertEqual(autocad.stamp_for_next_sheet(draft, None)["fields"]["number"], "1")
        draft["fields"]["number"] = "007"
        self.assertEqual(autocad.stamp_for_next_sheet(draft, None)["fields"]["number"], "007")
        previous = new_stamp()
        for old, expected in (("009", "010"), ("99", "100"), ("00000009", "00000010")):
            with self.subTest(old=old):
                previous["fields"]["number"] = old
                self.assertEqual(autocad.stamp_for_next_sheet(draft, previous)["fields"]["number"], expected)
        for bad in ("", "00", "12А", "-1", "99999999"):
            with self.subTest(bad=bad), self.assertRaises(autocad.CadError):
                previous["fields"]["number"] = bad
                autocad.stamp_for_next_sheet(draft, previous)

    def test_new_sheet_keeps_own_title_revisions_and_hidden_signer(self):
        draft = new_stamp()
        draft["form"] = 5
        draft["fields"].update(title="Разрез", object="Мой объект", code="ОВ", total="12")
        draft["people"][3]["name"] = "Скрытый"
        previous = new_stamp()
        previous["fields"].update(title="План", number="02", total="99", stage="Р", object="Другой")
        previous["revisions"][0][0] = "1"
        previous["people"][3]["name"] = "Другой"
        previous["people"][4]["name"] = "Петров"
        original = copy.deepcopy((draft, previous))
        result = autocad.stamp_for_next_sheet(draft, previous)
        self.assertEqual(result["fields"], {**draft["fields"], "number": "03", "stage": "Р"})
        self.assertEqual(result["people"][3]["name"], "Скрытый")
        self.assertEqual(result["people"][4]["name"], "Петров")
        self.assertEqual(result["revisions"], draft["revisions"])
        result["people"][4]["name"] = "Правка"
        self.assertEqual((draft, previous), original)

    def test_preceding_stamp_uses_tab_order_and_never_looks_forward(self):
        model = SimpleNamespace(ModelType=True)
        first, active, last = (SimpleNamespace(ModelType=False, TabOrder=n) for n in (1, 2, 3))
        doc = SimpleNamespace(Layouts=[last, first, model, active])

        def lookup(layout):
            return (None, "") if layout is active else (layout.TabOrder, "table")

        with patch.object(autocad, "stamp_object", side_effect=lookup), \
                patch.object(autocad, "read_stamp_contents", side_effect=lambda item, *a, **k: item):
            self.assertEqual(autocad.preceding_stamp(doc, model), 3)
            self.assertEqual(autocad.preceding_stamp(doc, active), 1)
            self.assertEqual(autocad.preceding_stamp(doc, last), 3)

    def test_renumbering_obeys_selected_order_and_preserves_form_labels(self):
        layouts, tables = {}, {}
        for handle, form in (("AA", 3), ("BB", 4), ("CC", 5), ("DD", 6)):
            geometry = form_geometry({**new_stamp(), "form": form})
            table = Mock(ObjectName="AcDbTable", StyleName=autocad.TABLE_STYLE,
                         Rows=len(geometry["heights"]), Columns=len(geometry["widths"]))
            tables[handle] = table
            layouts[handle] = SimpleNamespace(Block=objects(table))
        layouts["EE"] = SimpleNamespace(Block=objects())
        changes = autocad.stamp_number_changes(layouts, ["DD", "BB", "AA"], 9)
        for setter, args, _, value in changes:
            setter(*args, value)
        self.assertEqual(len(changes), 5)
        tables["DD"].SetText.assert_called_once_with(2, 7, "9")
        for handle, values in (("BB", ["Лист 10", "Листов 4"]), ("AA", ["11", "4"])):
            self.assertEqual([call.args[-1] for call in tables[handle].SetText.call_args_list], values)
        tables["CC"].SetText.assert_not_called()

    def test_volume_numbering_checks_all_sheets_before_writing(self):
        attr = SimpleNamespace(TagString="VOLUME_NUMBER", TextString="07")
        frame = SimpleNamespace(ObjectName="AcDbBlockReference", Name=autocad.FRAME_PREFIX + "A4_VOLUME",
                                GetAttributes=lambda: [attr])
        first, missing = paper(), paper()
        first.Block = objects(frame)
        missing.Handle = "A2"
        doc = Mock(HWND=123, ReadOnly=False, Layouts=[first, missing])
        with patch.object(autocad, "document", return_value=nullcontext(doc)), self.assertRaises(autocad.CadError):
            autocad.renumber(["A1", "A2"], 3, "123", kind="volume")
        self.assertEqual(attr.TextString, "07")
        doc.StartUndoMark.assert_not_called()

    def test_new_layout_only_moves_viewport_when_pair_is_unambiguous(self):
        sheet = paper()
        paper_view = SimpleNamespace(ObjectName="AcDbViewport", Handle="FF")
        model_view = SimpleNamespace(ObjectName="AcDbViewport", Handle="100")
        line = SimpleNamespace(ObjectName="AcDbLine")
        sheet.Block = objects(model_view, line, paper_view)
        self.assertIs(autocad.new_layout_viewport(sheet), model_view)
        for items in ((paper_view,), (line,), (paper_view, model_view, model_view)):
            sheet.Block = objects(*items)
            self.assertIsNone(autocad.new_layout_viewport(sheet))

