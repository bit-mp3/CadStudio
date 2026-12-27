"""Transient dynamic dispatch failures observed when starting AutoCAD 2027."""

import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import autocad as cad


class Missing(Exception):
    hresult = cad.OBJECT_NOT_RUNNING


class WindowConnection(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(sys.modules, {"pywintypes": SimpleNamespace(com_error=Missing)}))
        self.pause = self.enterContext(patch.object(cad.time, "sleep"))
        self.enterContext(patch.object(cad, "OWNER_PID", 30))
        self.enterContext(patch.object(cad, "_last_progid", None))
        self.enterContext(patch.object(cad, "CAD_HOST", "autocad"))

    def test_temporary_hwnd_failure_reads_same_instance_then_checks_process(self):
        for name in ("AutoCAD.Application", "AutoCAD.Application.26", "AutoCAD.Application.26.0"):
            with self.subTest(name=name):
                reads = Mock(side_effect=[AttributeError(name + ".HWND"), 42])
                app = type("App", (), {"HWND": property(lambda _: reads())})()
                find = Mock(return_value=app)
                pid = Mock(return_value=30)
                self.assertIs(cad._find_application(find, pid, Missing), app)
                self.assertEqual(reads.call_count, 2)
                find.assert_called_once_with("AutoCAD.Application")
                pid.assert_called_once_with(42)

    def test_permanent_failure_stops_as_busy_without_attaching_elsewhere(self):
        reads = Mock(side_effect=AttributeError("AutoCAD.Application.HWND"))
        app = type("App", (), {"HWND": property(lambda _: reads())})()
        find = Mock(return_value=app)
        pid = Mock()
        with self.assertRaises(cad.CadBusy):
            cad._find_application(find, pid, Missing)
        self.assertEqual(reads.call_count, 5)
        self.assertEqual(self.pause.call_count, 4)
        find.assert_called_once()
        pid.assert_not_called()
        self.assertIsNone(cad._last_progid)

    def test_window_recovered_in_another_process_is_still_refused(self):
        reads = Mock(side_effect=[AttributeError("AutoCAD.Application.HWND"), 57])
        app = type("App", (), {"HWND": property(lambda _: reads())})()
        def find(name):
            if name == "AutoCAD.Application":
                return app
            raise Missing()
        with self.assertRaisesRegex(cad.CadError, "другом экземпляре"):
            cad._find_application(find, lambda hwnd: 31, Missing)
        self.assertEqual(reads.call_count, 2)
        self.assertIsNone(cad._last_progid)

    def test_unrelated_failures_and_writes_are_not_repeated(self):
        for func, message in ((cad.cad_read, "AutoCAD.Application.Unknown"),
                              (cad.cad_read, "Unrelated.Application.HWND"),
                              (cad.cad_call, "AutoCAD.Application.HWND")):
            with self.subTest(message=message):
                operation = Mock(side_effect=AttributeError(message))
                with self.assertRaises(AttributeError):
                    func(operation)
                operation.assert_called_once()
        self.pause.assert_not_called()
