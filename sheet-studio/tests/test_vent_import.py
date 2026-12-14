from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
import re
import unittest
from unittest.mock import Mock, patch

import autocad
import vent_blocks
import vent_import


class ImportDrawing(unittest.TestCase):
    def setUp(self):
        self.variables = dict(ACADVER="26.0s", LISPSYS=1, CVPORT=2, INSUNITS=4,
                              UCSXDIR=(0, 1, 0), UCSYDIR=(-1, 0, 0))
        self.doc = SimpleNamespace(HWND=42, ReadOnly=False, ActiveLayer=SimpleNamespace(Lock=False),
                                   PostCommand=Mock(), GetVariable=self.variables.__getitem__)
        self.enterContext(patch.object(autocad, "document", side_effect=lambda: nullcontext(self.doc)))
        self.options = dict(document="42", scale=1, angle=90, air="supply")

    def test_only_approved_numeric_arguments_are_sent(self):
        self.assertEqual(vent_import.start(self.options), dict(started=True, action="import"))
        command = self.doc.PostCommand.call_args.args[0]
        self.assertIn('(cstvi:run "42" 1 1 90)', command)
        self.assertTrue(command.isascii() and command.endswith("\n"))
        self.assertIn("vent_import.lsp", command)
        self.assertEqual(command.count("("), command.count(")"))
        self.assertNotIn("CLAYER", command)
        self.assertLessEqual(len(command), 255)

    def test_wrong_document_plane_or_layer(self):
        with self.assertRaises(autocad.CadError):
            vent_import.start(dict(self.options, document="13"))
        self.variables["UCSYDIR"] = (0, 0, 1)
        with self.assertRaisesRegex(autocad.CadError, "ПСК"):
            vent_import.start(self.options)
        self.variables["UCSYDIR"] = (-1, 0, 0)
        self.doc.ActiveLayer.Lock = True
        with self.assertRaises(autocad.CadError):
            vent_import.start(self.options)
        self.doc.PostCommand.assert_not_called()

    def test_does_not_accept_paths_or_code(self):
        for changes in (dict(path="C:/foo.dwg"), dict(source="foo"), dict(angle="1)\n"),
                        dict(document="42\n"), dict(scale="1"), dict(scale=0), dict(scale=101),
                        dict(scale=float("inf")), dict(angle=float("nan")), dict(angle=True), dict(air="x")):
            with self.subTest(changes=changes), self.assertRaises(autocad.CadError):
                vent_import.start(dict(self.options, **changes))
        self.doc.PostCommand.assert_not_called()

    def test_fallback_command_for_old_release(self):
        self.variables["ACADVER"] = "18.0s"
        del self.variables["LISPSYS"]
        del self.doc.PostCommand
        self.doc.SendCommand = Mock()
        vent_import.start(dict(self.options, angle=-90, air="exhaust", scale=.5))
        self.assertIn('(cstvi:run "42" 0 0.5 270)', self.doc.SendCommand.call_args.args[0])
        self.assertIn("/Contents/legacy/vent_import.lsp", self.doc.SendCommand.call_args.args[0])

    def test_selects_lisp_encoding_by_runtime(self):
        for version in ("24.0s", "26.0s"):
            for mode, folder in ((0, "legacy"), (1, "app"), (2, "app")):
                with self.subTest(version=version, mode=mode):
                    self.variables.update(ACADVER=version, LISPSYS=mode)
                    vent_import.start(self.options)
                    self.assertIn(f"/Contents/{folder}/vent_import.lsp", self.doc.PostCommand.call_args.args[0])

    def test_imported_name_must_survive_block_picker_filters(self):
        text = Path(vent_import.__file__).with_suffix(".lsp").read_text("utf8")
        for prefix in vent_blocks._PRIVATE[1:]:
            self.assertIn(prefix, text)
        for extension in ("DWG", "DXF", "DWT"):
            self.assertIn("*`." + extension, text)
        self.assertIn("(cstvi:named (setq name (vl-filename-base path)))", text)

    def test_lisp_inputs_and_rollback(self):
        text = Path(vent_import.__file__).with_suffix(".lsp").read_text("utf8")
        text.encode("cp1251")
        self.assertIn('(getfiled ', text)
        self.assertIn('"dwg" 128)', text)
        self.assertIn('(tblsearch "BLOCK"', text)
        self.assertIn('(vla-get-IsXRef', text)
        self.assertIn('(trans point 1 0)', text)
        self.assertIn('(vla-InsertBlock ', text)
        self.assertIn("'vla-Delete", text)
        start = text[text.index("(defun cstvi:run "):]
        self.assertLess(start.index("(cstvi:available doc target)"), start.index("(vla-StartUndoMark doc)"))
        self.assertLess(text.index("(cons obj cstvi:created)"), text.index("(vla-put-Color obj"))
        self.assertIn("(cstvi:rollback doc)", text)
        self.assertNotIn("PurgeAll", text)
        self.assertNotRegex(text, r"\((?:command|read|eval|setvar|startapp)\b")
        code = re.sub(r'"(?:\\.|[^"\\])*"|;[^\n]*', '', text)
        self.assertEqual(code.count("("), code.count(")"))
