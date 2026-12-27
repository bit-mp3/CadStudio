"""Draft storage and multi-window concurrency. No connection to user drawings."""
from contextlib import nullcontext
import copy
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch, Mock

from server import Storage
import workspace
import server


def drawing(path=r"c:\a\план.dwg", doc="42", guid="abc"):
    return dict(document=doc, drawing="план.dwg", path=path, guid=guid)


def draft(area="21,"):
    return {"profile":"custom", "sets":{
        key:dict(floors="3", index=0, rows=[dict(area=area, rooms="2", stove="gas", bath="1",
                                                  wc="1", sources=["a"*64], boost=False)])
        for key in workspace.PROFILES}}


class DraftTests(unittest.TestCase):
    def setUp(self):
        path = self.enterContext(tempfile.TemporaryDirectory())
        self.store = Storage(Path(path))
        self.ws = workspace.Workspace(self.store)

    def test_isolation_across_drawings_and_restart(self):
        a = self.ws.open(drawing())
        b = self.ws.open(drawing(r"c:\b\план.dwg", "2"))
        self.ws.save(dict(a, data=draft()))
        self.assertIsNone(self.ws.open(None)["data"])
        self.assertIsNone(self.ws.open(drawing(r"c:\b\план.dwg", "2"))["data"])
        self.ws.save(dict(b, data=draft("50")))
        restarted = workspace.Workspace(self.store)
        self.assertEqual(restarted.open(drawing(doc="80"))["data"], draft())
        self.assertIsNone(restarted.open(drawing(guid="replacement"))["data"])
        self.assertEqual(restarted.open(drawing(r"c:\b\план.dwg", "15"))["data"], draft("50"))

    def test_favorites_survive_restart_and_edits_from_other_windows(self):
        allowed = server.favorite_keys()
        other = workspace.Workspace(self.store)
        command = "CSTSHEETSTAMP"
        self.assertEqual(self.ws.favorites(allowed), [])
        self.ws.favorites(allowed, dict(command=command, active=True))
        other.favorites(allowed, dict(command="duct:balance", active=True))
        self.ws.favorites(allowed, dict(command=command, active=True))
        self.assertEqual(other.favorites(allowed), [command, "duct:balance"])
        self.assertEqual(self.ws.favorites(allowed-{command}), ["duct:balance"])
        other.favorites(allowed, dict(command=command, active=False))
        self.assertEqual(workspace.Workspace(self.store).favorites(allowed), ["duct:balance"])

    def test_invalid_favorites_are_rejected(self):
        allowed = server.favorite_keys()
        for item in ({}, {"command":"CADSTUDIOOPEN","active":True}, {"command":"CSTSHEETSTAMP","active":1},
                     {"command":"duct:unknown","active":True},{"command":[],"active":True},
                     {"command":"CSTSHEETSTAMP","active":True,"path":"a"}):
            with self.assertRaises(ValueError):
                self.ws.favorites(allowed, item)
        self.assertEqual(self.ws.favorites(allowed), [])

    def test_incomplete_values_and_retry_after_lost_response(self):
        saved = self.ws.open(None)
        data = draft("")
        data["sets"]["pdf"]["floors"] = ""
        for _ in range(2):
            self.assertEqual(self.ws.save(dict(saved, data=data)), {"revision":1})
        self.assertEqual(self.ws.open(None)["data"], data)

    def test_concurrent_windows_do_not_overwrite(self):
        other = workspace.Workspace(self.store)
        first = self.ws.open(drawing())
        second = other.open(drawing())
        self.ws.save(dict(first, data=draft()))
        with self.assertRaises(workspace.Conflict):
            other.save(dict(second, data=draft("60")))
        self.assertEqual(other.open(drawing())["data"], draft())

    def test_first_save_and_save_as_preserve_independent_copies(self):
        a = self.ws.open(drawing(""))
        self.ws.save(dict(a, data=draft("55")))
        b = self.ws.open(drawing(), a["binding"])
        self.assertEqual(b["data"], draft("55"))
        self.assertIsNone(self.ws.open(drawing("", guid="another"))["data"])
        new_name = drawing(r"c:\b\new.dwg")
        c = self.ws.open(new_name, b["binding"])
        self.assertEqual(c["data"], draft("55"))
        self.ws.save(dict(c, data=draft("33")))
        self.assertEqual(self.ws.open(drawing(), c["binding"])["data"], draft("55"))
        self.assertEqual(self.ws.open(new_name, b["binding"])["data"], draft("33"))

    def test_no_guid_new_document_is_session_scoped(self):
        ref = drawing("", guid="")
        a = self.ws.open(ref)
        self.ws.save(dict(a, data=draft()))
        self.assertEqual(self.ws.open(ref)["data"], draft())
        self.assertIsNone(workspace.Workspace(self.store).open(ref)["data"])

    def test_first_save_after_reopening_and_manual_recovery(self):
        source = self.ws.open(drawing(""))
        self.ws.save(dict(source, data=draft("42")))
        ws = workspace.Workspace(self.store)
        saved = ws.open(drawing(doc="25"))
        self.assertEqual(saved["data"], draft("42"))
        other = ws.open(drawing("c:/another.dwg", doc="88", guid="xyz"))
        recent = ws.recent(other["binding"])
        self.assertEqual(len(recent), 2)
        recovered = ws.recent(other["binding"], recent[0]["id"])["data"]
        row = recovered["sets"]["custom"]["rows"][0]
        self.assertEqual((row["area"], row["sources"]), ("42", []))
        self.assertEqual(ws.open(drawing(doc="25"))["data"], draft("42"))

    def test_only_server_issued_binding_and_structured_data(self):
        slot = self.ws.open(None)
        for key in ("../stamp", "", 0, None):
            with self.assertRaises(ValueError):
                self.ws.save(dict(slot, binding=key, data=draft()))
        for key,val in (("sources", ["x.lsp"]), ("area", 3), ("bad", 1), ("boost", 1),
                        ("stove", "oil"), ("type", "=20"), ("sources", ["11"]*31)):
            bad = draft()
            bad["sets"]["custom"]["rows"][0][key] = val
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.ws.save(dict(slot, data=bad))
        self.assertIsNone(self.ws.open(None)["data"])

    def test_full_capacity(self):
        data = draft()
        for profile in data["sets"].values():
            row = profile["rows"][0]
            row["sources"] = [f"{i:064x}" for i in range(30)]
            profile["rows"] = [copy.deepcopy(row) for _ in range(100)]
            profile["index"] = 99
        self.ws.save(dict(self.ws.open(drawing()), data=data))
        self.assertEqual(self.ws.open(drawing())["data"], data)

    def test_bad_db_and_io_fail_safely(self):
        slot = self.ws.open(drawing())
        with patch("workspace.sqlite3.connect", side_effect=OSError("disk")):
            with self.assertRaisesRegex(ValueError, "диске"):
                self.ws.save(dict(slot, data=draft()))
        self.ws.save(dict(slot, data=draft()))
        with workspace.database(self.store.path) as db:
            db.execute("UPDATE drafts SET data='{'")
        with self.assertRaisesRegex(ValueError, "прочитать"):
            self.ws.open(drawing())
        with self.assertRaisesRegex(ValueError, "прочитать"):
            self.ws.save(dict(slot, revision=1, data=draft()))

    def test_drawing_lookup_is_normalized_and_rechecked(self):
        doc = SimpleNamespace(HWND=42, Name="План.dwg", FullName=r"C:\A\План.dwg",
                              GetVariable=lambda name: {"DWGTITLED":1,"FINGERPRINTGUID":
                                  "{12345678-2222-3333-4444-123456789000}"}[name])
        doc.Application = SimpleNamespace(ActiveDocument=doc)
        with patch.object(workspace.autocad, "document", return_value=nullcontext(doc)):
            ref = workspace.active_drawing()
            self.assertEqual(ref["path"], drawing()["path"])
            self.assertEqual(ref["guid"], "12345678222233334444123456789000")
            doc.Application.ActiveDocument = SimpleNamespace(HWND=55)
            with self.assertRaises(workspace.autocad.CadBusy):
                workspace.active_drawing()

    def test_measurement_from_another_dwg_is_not_mixed_in(self):
        slot = self.ws.open(drawing())
        capture = Mock(return_value={"area":15, "handles":[f"{i:X}" for i in range(1024)]})
        with patch("workspace.active_drawing", return_value=drawing(doc="88", guid="new")):
            with self.assertRaises(ValueError):
                self.ws.area(slot, capture)
        capture.assert_not_called()
        with patch("workspace.active_drawing", return_value=drawing()):
            result = self.ws.area(slot, capture)
            self.assertEqual(result["area"], 15)
            self.assertEqual(len(result["source"]), 64)
            capture.return_value["handles"].reverse()
            self.assertEqual(result["source"], self.ws.area(slot, capture)["source"])
