"""Exercise the editor startup without opening AutoCAD, the real tray or a port."""

import ctypes
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import MagicMock, Mock, patch

import server


class TrayStartupTests(unittest.TestCase):
    def setUp(self):
        self.contents = Path("Program Files/CadStudio.bundle/Contents").absolute()
        self.owner = MagicMock()
        self.owner.__int__.return_value = 123456
        self.api = Mock(error=PermissionError)
        self.api.OpenProcess.return_value = self.owner
        self.events = Mock(WAIT_TIMEOUT=258)
        self.events.WaitForSingleObject.return_value = 258
        constants = Mock(PROCESS_QUERY_LIMITED_INFORMATION=0x1000, SYNCHRONIZE=0x100000)
        modules = {"win32api": self.api, "win32event": self.events, "win32con": constants}
        self.start(patch.dict(sys.modules, modules))
        self.start(patch.object(server, "ROOT", self.contents / "app"))
        self.start(patch.object(sys, "executable", str(self.contents / "runtime/pythonw.exe")))
        self.exists = self.start(patch.object(Path, "is_file", return_value=True))
        self.start(patch.object(subprocess, "CREATE_NO_WINDOW", 0x08000000, create=True))
        self.spawn = self.start(patch.object(subprocess, "Popen"))
        kernel = self.start(patch.object(ctypes, "WinDLL", create=True)).return_value
        self.query = kernel.QueryFullProcessImageNameW
        self.image = "C:/Program Files/AutoCAD 2027/ACAD.EXE"
        self.query.side_effect = self.read_image

    def start(self, patcher):
        self.addCleanup(patcher.stop)
        return patcher.start()

    def read_image(self, handle, flags, buffer, length):
        self.assertEqual(handle, int(self.owner))
        buffer.value = self.image
        return 1

    def test_only_live_autocad_starts_background_tray(self):
        server.start_packaged_tray(123)
        self.api.OpenProcess.assert_called_once_with(0x101000, False, 123)
        self.events.WaitForSingleObject.assert_called_once_with(self.owner, 0)
        self.owner.Close.assert_called_once_with()
        tray = self.contents / "tray/CadStudio.Tray.exe"
        self.spawn.assert_called_once_with(
            [str(tray), "--tray"], cwd=str(tray.parent), creationflags=0x08000000,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.spawn.return_value.wait.assert_not_called()

    def test_skip_missing_owner_tray_and_development_runtime(self):
        for pid in (None, 0, -1):
            server.start_packaged_tray(pid)
        with patch.object(server, "ROOT", self.contents / "sheet-studio"):
            server.start_packaged_tray(123)
        with patch.object(sys, "executable", str(self.contents / "runtime/python.exe")):
            server.start_packaged_tray(123)
        self.exists.return_value = False
        server.start_packaged_tray(123)
        self.api.OpenProcess.assert_not_called()
        self.spawn.assert_not_called()

    def test_skip_test_owner_exited_process_and_failed_query(self):
        for name in ("python.exe", "accoreconsole.exe", "fakeacad.exe", "acad.exe.bak"):
            self.image = "C:/Test/" + name
            server.start_packaged_tray(123)
        self.image = "C:/AutoCAD/acad.exe"
        self.events.WaitForSingleObject.return_value = 0
        server.start_packaged_tray(123)
        self.events.WaitForSingleObject.return_value = 258
        self.query.side_effect = None
        self.query.return_value = 0
        server.start_packaged_tray(123)
        self.assertEqual(self.owner.Close.call_count, 6)
        self.api.OpenProcess.side_effect = PermissionError
        server.start_packaged_tray(123)
        self.spawn.assert_not_called()

    def test_launch_failure_is_optional(self):
        self.spawn.side_effect = OSError("file unavailable")
        server.start_packaged_tray(123)
        self.spawn.assert_called_once()

    def test_service_starts_worker_only_with_owner_and_reports_version(self):
        self.start(patch.object(server.autocad, "OWNER_PID", None))
        app = self.start(patch.object(server, "LocalApp")).return_value
        self.start(patch.object(server, "Storage"))
        self.start(patch.object(server, "Studio"))
        self.start(patch("builtins.print"))
        watch = self.start(patch.object(server, "watch_owner"))
        thread = self.start(patch.object(server.threading, "Thread"))
        with patch.object(sys, "argv", ["server.py"]):
            server.main()
        thread.assert_not_called()
        watch.assert_not_called()
        with patch.object(sys, "argv", ["server.py", "--port", "8766", "--owner-pid", "123"]):
            server.main()
        watch.assert_called_once_with(app, 123)
        thread.assert_called_once_with(target=server.start_packaged_tray, args=(123,),
                                      name="CadStudioTray", daemon=True)
        thread.return_value.start.assert_called_once()
        self.assertEqual(app.serve_forever.call_count, 2)
        handler = Mock(path="/health")
        server.Handler.do_GET(handler)
        health = handler.send_json.call_args.args[0]
        self.assertEqual((health["version"], health["ownerPid"]), ("1.8.1", 123))
