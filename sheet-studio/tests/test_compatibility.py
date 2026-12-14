from contextlib import nullcontext
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import autocad


class Inactive(Exception):
    hresult = autocad.OBJECT_NOT_RUNNING


class VersionRouting(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(autocad, "OWNER_PID", 30))
        self.enterContext(patch.object(autocad, "_last_progid", None))
        self.enterContext(patch.object(autocad, "cad_read", lambda op: op()))

    def test_selects_instance_that_started_editor(self):
        def running(name):
            if name == "AutoCAD.Application":
                return SimpleNamespace(HWND=1)
            if name == "AutoCAD.Application.20.1":
                return SimpleNamespace(HWND=3)
            raise Inactive()
        self.assertEqual(autocad._find_application(running, lambda h: h * 10, Inactive).HWND, 3)
        self.assertEqual(autocad._last_progid, "AutoCAD.Application.20.1")

    def test_other_instance_is_rejected(self):
        with self.assertRaisesRegex(autocad.CadError, "другом экземпляре"):
            autocad._find_application(lambda _: SimpleNamespace(HWND=1), lambda _: 15, Inactive)

    def test_no_running_instance(self):
        with self.assertRaisesRegex(autocad.CadError, "Открой AutoCAD"):
            autocad._find_application(Mock(side_effect=Inactive()), lambda _: 30, Inactive)

    def test_no_duplicate_command_after_com_failure(self):
        doc = SimpleNamespace(SendCommand=Mock(), PostCommand=Mock(side_effect=AttributeError("COM error")))
        with self.assertRaises(AttributeError):
            autocad.post_command(doc, "CSTCALC\n")
        doc.SendCommand.assert_not_called()

    def test_legacy_dispatch_in_next_document(self):
        for version in ("17.0", "18.0s", "19.1", "23.1"):
            doc = SimpleNamespace(HWND=11, Application=SimpleNamespace(Version=version), SendCommand=Mock())
            with patch.object(autocad, "document", side_effect=lambda: nullcontext(doc)):
                for command in ("CSTSELSIM", "CSTSHEETSTAMP", "CSTTABLES", "CSTNUMBERCOPY"):
                    autocad.run_command(command, "11")
                    action = doc.SendCommand.call_args.args[0]
                    self.assertIn("legacy/", action)
                    self.assertIn("ProgramW6432", action)
                    self.assertEqual(action.count("("), action.count(")"))
                    self.assertTrue(action.endswith("\n"))
                self.assertEqual(doc.SendCommand.call_count, 4)

    def test_unicode_dispatch(self):
        doc = SimpleNamespace(HWND=11, Application=SimpleNamespace(Version="24.0"), PostCommand=Mock())
        with patch.object(autocad, "document", side_effect=lambda: nullcontext(doc)):
            autocad.run_command("CSTSHEETSTAMP", "11")
            doc.PostCommand.assert_called_once_with("CADSTUDIOSTAMP\n")
            autocad.run_command("CSTSELSIM", "11")
            doc.PostCommand.assert_called_with("_.SELECTSIMILAR\n")
