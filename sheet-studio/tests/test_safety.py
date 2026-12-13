"""Run from sheet-studio with python -B -m unittest discover -s tests."""

import copy
import unittest
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, patch

import autocad
import server
from stamp import new_stamp


class PaletteCommandTests(unittest.TestCase):
    def test_dialog_commands_and_native_buttons(self):
        doc = Mock(HWND=123)
        with patch.object(autocad, "document", side_effect=lambda: nullcontext(doc)):
            for key in ("CADSTUDIOBOOK", "CSTTABLES", "CSTNOTES", "CSTPRODUCTINSERT"):
                autocad.run_command(key, "123")
                action = doc.PostCommand.call_args.args[0]
                self.assertIn(f'(cstui:launch "{key}")', action)
                self.assertEqual(action.count("("), action.count(")"))
                self.assertNotIn("^C", action)
            autocad.run_command("CSTSHEETNUMBER", "123")
            doc.PostCommand.assert_called_with("CADSTUDIOBOOK\n")
            autocad.run_command("CSTCALC", "123")
            doc.PostCommand.assert_called_with("_.QUICKCALC\n")

    def test_unknown_command_and_wrong_window_are_rejected(self):
        doc = Mock(HWND=123)
        with patch.object(autocad, "document", side_effect=lambda: nullcontext(doc)):
            for key, hwnd in (("CSTOTHER", "123"), ("CADSTUDIOOPEN", "123"),
                              ("CSTTABLES", "124"), ("CSTTABLES\n", "123")):
                with self.assertRaises(autocad.CadError):
                    autocad.run_command(key, hwnd)
        doc.PostCommand.assert_not_called()


class SaveTests(unittest.TestCase):
    def setUp(self):
        self.storage = Mock()
        self.storage.read.side_effect = lambda name, default: default
        self.studio = server.Studio(self.storage, "http://localhost")
        self.storage.write.side_effect = OSError("disk full")

    def test_failed_write_does_not_consume_revision(self):
        before = copy.deepcopy(self.studio.state)
        edited = dict(copy.deepcopy(before["stamp"]), revision=before["revision"])
        edited["fields"]["title"] = "План"
        with self.assertRaises(ValueError):
            self.studio.save(edited)
        self.assertEqual(self.studio.state, before)
        self.storage.write.side_effect = None
        self.storage.write.reset_mock()
        self.assertEqual(self.studio.save(edited)["revision"], before["revision"] + 1)
        self.storage.write.assert_called_once()

    def test_status_write_failure_is_not_an_insertion_failure(self):
        with patch.object(autocad, "apply", return_value={"layout": "A"}) as apply:
            response = self.studio.apply_to_cad({"mode": "current", "content": "stamp", "document": "1"})
        apply.assert_called_once()
        self.assertEqual(response["layout"], "A")
        self.assertTrue(response["warning"])


class SheetTests(unittest.TestCase):
    def test_editable_signers_can_keep_automatic_sheet_number(self):
        previous = new_stamp()
        previous["fields"].update(object="Объект", number="03", stage="Р")
        previous["people"][0].update(role="ГИП", name="Иванов")
        draft = new_stamp()
        draft["people"][0].update(role="Студент", name="Петров", signature="П.", date="12.26")
        updated = autocad.stamp_for_next_sheet(draft, previous, inherit_people=False)
        self.assertEqual(updated["people"], draft["people"])
        self.assertEqual(updated["fields"]["number"], "04")
        self.assertEqual(updated["fields"]["stage"], "Р")
        self.assertEqual(updated["fields"]["object"], "Объект")
        inherited = autocad.stamp_for_next_sheet(draft, previous)
        self.assertEqual(inherited["people"], previous["people"])
        self.assertEqual(draft["people"][0]["role"], "Студент")

    def test_service_passes_signature_preference_only_with_inheritance(self):
        storage = Mock()
        storage.read.side_effect = lambda name, default: default
        studio = server.Studio(storage, "http://localhost")
        payload = dict(mode="new", content="frame_stamp", document="1", target="1:AB", inheritPeople=False)
        with patch.object(autocad, "apply", return_value={"layout": "A"}) as apply:
            with self.assertRaises(ValueError):
                studio.apply_to_cad(payload)
            apply.assert_not_called()
            studio.apply_to_cad({**payload, "inheritPrevious": True})
            self.assertTrue(apply.call_args.kwargs["inherit_previous"])
            self.assertFalse(apply.call_args.kwargs["inherit_people"])

    def test_changed_layout_stops_register_and_new_sheet(self):
        doc = SimpleNamespace(HWND=1, ReadOnly=False, ActiveLayout=SimpleNamespace(ModelType=False, Handle="B"))
        with patch.object(autocad, "document", return_value=nullcontext(doc)):
            with self.assertRaisesRegex(autocad.CadError, "лист изменился"):
                autocad.insert_register("1", "1:A")
            active = {"model": False, "document": "1", "target": "1:B"}
            with patch.object(autocad, "cad_read", side_effect=lambda read: read()), \
                    patch.object(autocad, "layout_info", return_value=active):
                for content in ("frame", "frame_stamp"):
                    with self.assertRaisesRegex(autocad.CadError, "лист изменился"):
                        autocad.apply(new_stamp(), "new", "1:A", "1", content=content)

    def test_eplisp_paragraphs_only_in_multiline_attributes(self):
        block = Mock()
        block.GetAttributes.return_value = [
            SimpleNamespace(TagString="CODE", TextString=r"OV\P1", MTextAttribute=False),
            SimpleNamespace(TagString="TITLE", TextString=r"План\PЭтаж", MTextAttribute=True),
        ]
        fields = autocad.read_stamp_contents(block, "block")["fields"]
        self.assertEqual(fields, {"code": r"OV\P1", "title": "План\nЭтаж"})

    def test_overflow_restores_previous_text_and_row_sizes(self):
        stamp = new_stamp()
        geometry = autocad.form_geometry(stamp)
        heights = list(geometry["heights"])
        values = {(c["r"], c["c"]): autocad.text_for_cad(c["text"]) for c in geometry["cells"]}
        original = values.copy()
        table = Mock(Rows=len(heights), Columns=len(geometry["widths"]), Height=sum(heights), Width=185)
        table.GetText.side_effect = lambda row, col: values[row, col]
        table.GetRowHeight.side_effect = heights.__getitem__
        table.GetColumnWidth.side_effect = geometry["widths"].__getitem__
        table.SetRowHeight.side_effect = heights.__setitem__

        def set_cell(row, col, value):
            values[row, col] = value
            if len(value) == 40:
                heights[row] += 8

        table.SetText.side_effect = set_cell
        table.Update.side_effect = lambda: setattr(table, "Height", sum(heights))
        stamp["people"][0]["name"] = "А" * 40
        with self.assertRaisesRegex(autocad.CadError, "не помещается"):
            autocad.fill_existing_stamp(table, stamp)
        self.assertEqual(values, original)
        self.assertEqual(heights, list(geometry["heights"]))
        self.assertFalse(table.RegenerateTableSuppressed)
