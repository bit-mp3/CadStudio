"""Host routing and platform boundaries. The companion DWG test is in packaging/check-nanocad.py."""
from contextlib import nullcontext
from pathlib import Path
import tempfile
from types import SimpleNamespace as Record
import unittest
from unittest.mock import patch,Mock
import sys

import autocad
import geometry_tools
import server
import sheet_release
import nano_pick


class Missing(Exception):
    hresult=autocad.OBJECT_NOT_RUNNING


class NanoHost(unittest.TestCase):
    def setUp(self):
        for key,value in dict(CAD_HOST="nanocad",OWNER_PID=35,_last_nano=None,
                              _last_progid="AutoCAD.Application.24.0",cad_read=lambda fn:fn()).items():
            self.enterContext(patch.object(autocad,key,value))

    def test_explicit_host_and_cache_dont_leak(self):
        def active(name):
            if name=="nanoCAD.Application":
                return Record(HWND=7)
            if name=="AutoCAD.Application.24.0":
                return Record(HWND=6)
            raise Missing()
        spy=Mock(side_effect=active)
        def resolve():
            return autocad._find_application(spy,lambda h:35,Missing).HWND
        self.assertEqual(resolve(),7)
        self.assertEqual(resolve(),7)
        self.assertEqual([x.args[0] for x in spy.call_args_list],
                         ["nanoCAD.Application.25.0","nanoCAD.Application","nanoCAD.Application"])
        autocad.CAD_HOST="autocad"
        self.assertEqual(resolve(),6)
        self.assertEqual(spy.call_args.args[0],"AutoCAD.Application.24.0")

    def test_no_owner_or_wrong_owner(self):
        spy=Mock(return_value=Record(HWND=7))
        with self.assertRaisesRegex(autocad.CadError,"nanoCAD"):
            autocad._find_application(spy,lambda _:30,Missing)
        self.assertEqual(spy.call_count,2)
        spy.reset_mock()
        autocad.OWNER_PID=None
        with self.assertRaises(autocad.CadError):
            autocad._find_application(spy,lambda _:35,Missing)
        spy.assert_not_called()
        autocad.CAD_HOST="invalid"
        with self.assertRaises(autocad.CadError):
            autocad._find_application(spy,lambda _:35,Missing)
        spy.assert_not_called()

    def test_active_handle_and_pid_required(self):
        for handle,pid in ((0,35),(71,35),(70,36)):
            with self.assertRaises(autocad.CadError):
                autocad.check_document(Record(ActiveDocument=Record(HWND=70)),Record(HWND=handle),lambda _:pid)
        autocad.check_document(Record(ActiveDocument=Record(HWND=70)),Record(HWND=70),lambda _:35)

    def test_no_post_command_selection_lisp_or_keyboard(self):
        doc=Mock()
        self.assertIsNone(autocad.native_sets(doc))
        with self.assertRaises(autocad.CadError):
            autocad.post_command(doc,"CSTCALC")
        with self.assertRaises(autocad.CadError):
            autocad.run_command("CSTCALC",123)
        with self.assertRaises(autocad.CadBusy):
            autocad.cancel_command("123")
        group=Mock()
        with self.assertRaises(autocad.CadError):
            geometry_tools.select_preserving_pickfirst(doc,group,5)
        doc.SendCommand.assert_not_called()
        doc.PostCommand.assert_not_called()
        group.Select.assert_not_called()

    def test_untitled_path_is_not_a_persistent_identity(self):
        doc=Record(Name="Blank.dwg",HWND=18,FullName=r"C:\qa\Blank.dwg",
                   GetVariable=lambda name:0 if name=="DWGTITLED" else None)
        unsaved=sheet_release.identity(doc,"session")
        doc.HWND=19
        self.assertNotEqual(sheet_release.identity(doc,"session"),unsaved)
        doc.GetVariable=lambda name:1 if name=="DWGTITLED" else None
        saved=sheet_release.identity(doc,"session")
        doc.HWND=20
        self.assertEqual(sheet_release.identity(doc,"different"),saved)

    def test_allowed_catalog_html_and_routes(self):
        favorites=server.favorite_keys()
        self.assertIn("duct:heat",favorites)
        self.assertNotIn("CADSTUDIOOPEN",favorites)
        self.assertNotIn("CSTSHEETPDF",favorites)
        self.assertEqual(favorites,{*server.NANO_COMMANDS,*("duct:"+k for k in server.NANO_TOOLS)})
        self.assertIn(b"/nano.js",server.utility_page("test","heat"))
        with patch.object(autocad,"CAD_HOST","autocad"):
            self.assertNotIn(b"/nano.js",server.utility_page("test","heat"))
        for path in server.NANO_EXCLUDED:
            handler=Mock(path=path)
            handler.server.app.state={}
            server.Handler.do_POST(handler)
            handler._post.assert_not_called()
            self.assertEqual(handler.send_json.call_args.args[1],409)

    def test_nano_service_uses_owner_and_separate_storage(self):
        app=self.enterContext(patch.object(server,"LocalApp")).return_value
        watch=self.enterContext(patch.object(server,"watch_owner"))
        tray=self.enterContext(patch.object(server.threading,"Thread"))
        alive=self.enterContext(patch.object(server,"live_cad",return_value=True))
        store=self.enterContext(patch.object(server,"Storage"))
        self.enterContext(patch.object(server,"Studio"))
        self.enterContext(patch("builtins.print"))
        self.enterContext(patch.object(sys,"argv",["server.py","--host-cad","nanocad",
                                               "--data","test-folder","--owner-pid","35"]))
        server.main()
        store.assert_called_once_with(Path("test-folder")/"nanoCAD")
        watch.assert_called_once_with(app,35)
        tray.assert_not_called()
        alive.assert_called_once_with(35,"ncad.exe")
        health=Mock(path="/health")
        server.Handler.do_GET(health)
        reply=health.send_json.call_args.args[0]
        self.assertEqual(reply["cadHost"],"nanocad")
        for flag in ("stampRibbon","cadCancel","interactivePath","externalBlocks"):
            self.assertFalse(reply[flag])
        alive.return_value=False
        with self.assertRaises(SystemExit),patch.object(sys,"stderr"):
            server.main()
        self.assertEqual(store.call_count,1)

    def test_nano_media_and_no_pc3_fallback(self):
        self.assertEqual(autocad.nano_media(420,297),"ISO A3_L")
        self.assertEqual(autocad.nano_media(210,297),"ISO A4")
        layout=Record(ConfigName="Manual",GetPlotDeviceNames=lambda:["DWG To PDF.pc3"])
        with self.assertRaises(autocad.CadError):
            autocad.configure_pdf_layout(layout,420,297)
        self.assertEqual(layout.ConfigName,"Manual")


class Selection(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(autocad,"CAD_HOST","nanocad"))
        self.axis=Record(Handle="ABC",ObjectName="AcDbLine",ObjectID=101,OwnerID=42,Layer="0",
                         StartPoint=[0,0,0],EndPoint=[3000,0,0])
        self.other=Record(**dict(vars(self.axis),Handle="ABD",ObjectID=102,EndPoint=[0,4000,0]))
        self.group=Mock(Count=1,Item=lambda i:self.axis)
        self.doc=Record(HWND=7,FullName="C:/Test/Test.dwg",Name="Test.dwg",ModelSpace=Record(ObjectID=42),
                        ActiveLayout=Record(Handle="9F"),SelectionSets=Record(Add=lambda name:self.group),
                        PickfirstSelectionSet=Record(Count=0),GetVariable={"CVPORT":2,"CMDNAMES":"",
                        "INSUNITS":4,"DWGTITLED":1}.__getitem__,ReadOnly=False,
                        HandleToObject={"ABC":self.axis,"ABD":self.other}.__getitem__)
        self.doc.Application=Record(ActiveDocument=self.doc)
        self.enterContext(patch.object(autocad,"document",return_value=nullcontext(self.doc)))
        self.picks=nano_pick.Tickets()

    def test_real_set_deleted_without_erasing_objects(self):
        saved=self.picks.add(nano_pick.on_screen("7"))
        self.assertEqual(saved["count"],1)
        self.assertEqual(autocad.selection(self.doc).Count,0)
        with self.picks.use(saved["ticket"]):
            self.assertIs(autocad.selection(self.doc).Item(0),self.axis)
            with self.picks.use("invalid"),self.assertRaises(autocad.CadError):
                autocad.selection(self.doc)
            self.assertEqual(autocad.selection(self.doc).Count,1)
        self.assertEqual(autocad.selection(self.doc).Count,0)
        self.group.SelectOnScreen.assert_called_once()
        self.group.Delete.assert_called_once()
        self.group.Erase.assert_not_called()

    def test_cancellation_and_changed_document(self):
        self.group.SelectOnScreen.side_effect=RuntimeError()
        with self.assertRaises(autocad.CadError):
            nano_pick.on_screen("7")
        self.group.Delete.assert_called_once()
        self.group.SelectOnScreen.side_effect=lambda:setattr(self.doc,"HWND",8)
        with self.assertRaises(autocad.CadError):
            nano_pick.on_screen("7")
        self.assertEqual(self.group.Delete.call_count,2)
        self.group.Erase.assert_not_called()

    def test_stale_ticket_never_falls_back_to_another_selection(self):
        key=self.picks.add(nano_pick.snapshot(self.doc,self.group))["ticket"]
        for obj,attr,other in ((self.axis,"OwnerID",55),(self.axis,"ObjectID",99),(self.doc,"FullName","b"),
                               (self.doc.ActiveLayout,"Handle","CC"),(self.doc,"HWND",5)):
            with patch.object(obj,attr,other),self.picks.use(key),self.assertRaises(autocad.CadError):
                autocad.selection(self.doc)
        with patch.object(nano_pick.time,"monotonic",return_value=10**14),self.picks.use(key):
            with self.assertRaises(autocad.CadError):
                autocad.selection(self.doc)
        self.assertNotIn(key,self.picks.slots)

    def test_reselection_prevents_network_insert_and_keeps_export(self):
        tmp=self.enterContext(tempfile.TemporaryDirectory())
        app=server.Studio(server.Storage(Path(tmp)),"http://127.0.0.1:8767")
        key=app.nano_picks.add(nano_pick.snapshot(self.doc,self.group))["ticket"]
        other=Record(Count=1,Item=lambda i:self.other)
        key2=app.nano_picks.add(nano_pick.snapshot(self.doc,other))["ticket"]
        with app.nano_picks.use(key):
            data=app.networks.open(app,dict(origin="selection",medium="water",document="7"))
        raw=dict(token=data["token"],rev=data["rev"],settings=data["settings"],digest=data["result"]["digest"],
                 confirm=True,kind="markers")
        with patch("service_cad.insert") as insert:
            for pick in (None,key2,"expired"):
                with app.nano_picks.use(pick):
                    with self.assertRaises(autocad.CadError):
                        app.networks.request(app,"insert",raw)
                    self.assertIn("paths",app.networks.request(app,"copy",raw))
            insert.assert_not_called()
            with app.nano_picks.use(key):
                app.networks.request(app,"insert",raw)
            insert.assert_called_once()
