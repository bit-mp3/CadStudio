from contextlib import nullcontext
from io import BytesIO
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace as Obj
import unittest
from unittest.mock import patch,Mock
from zipfile import ZipFile

import autocad
import network_cad
import network_store
import network_model
import server
import vent_axon
import workspace
from test_axon_selection import model


class NetworkTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store=server.Storage(Path(self.temp.name))
        self.app=server.Studio(self.store,"http://127.0.0.1:12")
        self.axis=Obj(ObjectName="AcDbLine",Handle="AB",OwnerID=42,Layer="0",StartPoint=[0,0,0],EndPoint=[2500,0,0])
        self.doc=model([self.axis])
        self.doc.Name="План.dwg"
        self.doc.FullName=r"C:\test\План.dwg"
        self.doc.HandleToObject=lambda handle:self.axis
        self.doc.GetVariable={"CVPORT":2,"INSUNITS":4,"CMDNAMES":"","FINGERPRINTGUID":"guid"}.__getitem__
        self.doc.ActiveLayer=Obj(Name="Layer",Lock=False,LayerOn=True,Plottable=True)
        self.doc.ReadOnly=False
        self.doc.StartUndoMark=Mock()
        self.doc.EndUndoMark=Mock()
        self.doc.Regen=Mock()
        opening=patch.object(autocad,"document",side_effect=lambda:nullcontext(self.doc))
        opening.start()
        self.addCleanup(opening.stop)

    def call(self,action,**kw):
        return self.app.networks.request(self.app,action,kw)

    def dwg(self):
        return self.call("open",origin="selection",document="96")

    def test_roundtrip_bound_autosave_and_conflicts(self):
        first=self.dwg()
        second=self.dwg()
        settings={"flow":175,"system":"П1"}
        self.assertTrue(first["bound"])
        self.assertEqual(self.call("solve",token=first["token"],rev=0,settings=settings,save=True)["rev"],1)
        with self.assertRaises(workspace.Conflict):
            self.call("solve",token=second["token"],rev=0,settings={"flow":20},save=True)
        later=self.dwg()
        self.assertEqual(later["settings"],settings)
        self.assertEqual(later["rev"],1)
        self.assertEqual(later["result"]["flow"],175)
        self.doc.FullName=r"C:\else\План.dwg"
        self.assertFalse(self.dwg()["restored"])
        self.doc.FullName=r"C:\test\План.dwg"
        self.axis.StartPoint,self.axis.EndPoint=self.axis.EndPoint,self.axis.StartPoint
        self.assertTrue(self.dwg()["restored"])
        self.axis.EndPoint[0]+=1
        self.assertFalse(self.dwg()["restored"])

    def test_copy_contains_no_cad_identity_or_write_access(self):
        data=self.dwg()
        raw=dict(token=data["token"],settings=data["settings"],digest=data["result"]["digest"])
        result=self.call("copy",**raw)
        self.assertEqual(set(result),{"format","paths","anchors","settings"})
        self.assertNotIn("План.dwg",json.dumps(result,ensure_ascii=False))
        reopened=self.call("open",origin="manual",model=json.loads(json.dumps(result)))
        self.assertFalse(reopened["bound"])
        self.assertEqual(reopened["result"],data["result"])
        with self.assertRaises(autocad.CadError):
            self.call("insert",token=reopened["token"],settings={},digest=reopened["result"]["digest"],confirm=True)

    def test_no_access_by_caller_supplied_paths(self):
        with self.assertRaises(ValueError):
            self.call("xlsx",token="../../path",kind="spec")
        with self.assertRaises(ValueError):
            self.call("open",origin="manual",model={"format":"fake"})
        data=self.call("open")
        with self.assertRaises(autocad.CadError):
            self.call("insert",token=data["token"],settings={},digest="bad",confirm=True)
        self.doc.StartUndoMark.assert_not_called()

    def test_revalidate_both_before_and_after_interactive_pick(self):
        data=self.dwg()
        raw=dict(token=data["token"],settings={},digest=data["result"]["digest"],confirm=True,rev=0)
        def change(doc):
            self.axis.EndPoint[0]+=1
            return (0.,0.,0.)
        with patch.object(network_cad,"pick",side_effect=change), self.assertRaises(autocad.CadError):
            self.call("insert",**raw)
        self.doc.StartUndoMark.assert_not_called()
        with patch.object(network_cad,"pick") as pick,self.assertRaises(autocad.CadError):
            self.call("insert",**raw)
        pick.assert_not_called()

    def test_read_only_unplottable_and_changed_owner(self):
        data=self.dwg()
        raw=dict(token=data["token"],settings={},digest=data["result"]["digest"],confirm=True,rev=0)
        for obj,attr,invalid in ((self.doc,"ReadOnly",True),(self.doc.ActiveLayer,"Plottable",False),
                                  (self.axis,"OwnerID",34),(self.doc,"HWND",199)):
            with patch.object(obj,attr,invalid),self.assertRaises(autocad.CadError):
                self.call("insert",**raw)
        self.doc.StartUndoMark.assert_not_called()

    def test_inserts_verified_table_and_removes_partial_output(self):
        data=self.dwg()
        count=len(data["result"]["spec"])
        raw=dict(token=data["token"],settings={},digest=data["result"]["digest"],confirm=True,rev=0)
        cells={}
        table=Mock(Rows=count+2,Columns=6,Handle="20",Visible=True)
        table.SetText.side_effect=lambda r,c,text:cells.__setitem__((r,c),text)
        table.GetText.side_effect=lambda r,c:cells[r,c]
        self.doc.ModelSpace.AddTable=Mock(return_value=table)
        with patch.object(network_cad,"pick",return_value=(0.,1.,0.)),patch.object(network_cad,"DrawingFonts"), \
                patch.object(autocad,"array",side_effect=tuple):
            self.assertEqual(self.call("insert",**raw),dict(count=count,handle="20"))
            self.assertEqual(cells[2,1],"Воздуховод")
            table.Delete.assert_not_called()
            table.SetText.side_effect=RuntimeError("test")
            with self.assertRaises(autocad.CadError):
                self.call("insert",**raw)
            table.Delete.assert_called_once()
            self.assertEqual(self.doc.StartUndoMark.call_count,2)
            self.assertEqual(self.doc.EndUndoMark.call_count,2)

    def test_numeric_exports_and_stale_review(self):
        data=self.call("open")
        raw=dict(token=data["token"],settings={},digest=data["result"]["digest"])
        for kind in ("report","spec"):
            with ZipFile(BytesIO(self.call("xlsx",kind=kind,**raw))) as z:
                xml=z.read("xl/worksheets/sheet1.xml")
                self.assertIn(b't="n"',xml)
                self.assertNotIn(b"<f>",xml)
                if kind=="report":
                    self.assertIn("Не задано",xml.decode())
                    self.assertIn("Невязка",z.read("xl/worksheets/sheet2.xml").decode())
                    self.assertIn("Потери на расчётной ветви",z.read("xl/worksheets/sheet3.xml").decode())
        raw["settings"]["flow"]=400
        with self.assertRaises(autocad.CadError):
            self.call("xlsx",kind="report",**raw)

    def test_handoff_previous_selection_pinned_even_without_pickfirst(self):
        source=network_cad.capture({"document":"96"},self.app.key)
        self.doc.PickfirstSelectionSet.Count=0
        data=self.call("open",origin="selection",document="96",last=source)
        self.assertAlmostEqual(data["result"]["length"],2.5)
        source["geometry"]="tampered"
        with self.assertRaises(autocad.CadError):
            self.call("open",origin="selection",document="96",last=source)

    def test_last_trace_without_json_can_restore_physical_axis(self):
        source=vent_axon._prior_axes(self.doc,"96",["AB"])
        data=self.call("open",origin="selection",document="96",last=dict(source,origin="last"))
        self.assertAlmostEqual(data["result"]["length"],2.5)
        self.call("solve",token=data["token"],rev=0,settings={"flow":200},save=True)
        self.assertEqual(self.dwg()["result"]["flow"],200)

    def test_guide_lengths_start_at_actual_block_face(self):
        from test_guide_axes import model as guides
        doc,block,selected=guides()
        doc.Name,doc.FullName=self.doc.Name,self.doc.FullName
        self.doc=doc
        data=self.dwg()
        self.assertAlmostEqual(data["result"]["length"],.95+1.14+.905)
        self.assertEqual(sum(r["quantity"] for r in data["result"]["spec"] if r["name"]=="Переход"),0)
        self.assertEqual(data["result"]["topology"]["fixedRoot"],True)
        cp=self.call("copy",token=data["token"],settings={},digest=data["result"]["digest"])
        again=self.call("open",origin="manual",model=json.loads(json.dumps(cp)))
        self.assertEqual(again["result"],data["result"])
        with self.assertRaises(ValueError):
            self.call("solve",token=data["token"],rev=0,settings={"root":"N1"})

    def test_units_required(self):
        get=self.doc.GetVariable
        self.doc.GetVariable=lambda name:0 if name=="INSUNITS" else get(name)
        with self.assertRaisesRegex(autocad.CadError,"INSUNITS"):
            self.dwg()

    def test_newer_revision_while_picking_aborts_without_output(self):
        old=self.dwg()
        new=self.dwg()
        raw=dict(token=old["token"],settings={},digest=old["result"]["digest"],confirm=True,rev=0)
        def write_elsewhere(doc):
            self.call("solve",token=new["token"],rev=0,settings={"flow":250},save=True)
            return (0.,0.,0.)
        with patch.object(network_cad,"pick",side_effect=write_elsewhere) as pick, \
                patch.object(network_cad,"add_table") as table:
            with self.assertRaises(workspace.Conflict):
                self.call("insert",**raw)
            with self.assertRaises(workspace.Conflict):
                self.call("insert",**raw)
            pick.assert_called_once()
            table.assert_not_called()

    def test_reject_foreign_parameters_even_if_inactive(self):
        for settings in ({"other":1},{"size":{"shape":"auto","width":{"foo":18}}},
                         {"parts":{"1":{"system":"x","component":1,"flow":-1}}},
                         {"parts":{"1":{"component":1,"flows":{"no":100}}}},
                         {"parts":{"0":{"component":0}}},{"component":0,"parts":{"foo":{}}}):
            with self.subTest(settings=settings),self.assertRaises(ValueError):
                network_model.solve({"origin":"example","example":"reference"},settings)
        with self.assertRaises(ValueError):
            network_model.solve({"origin":"manual","paths":[[[0,0,0],[1000,0,0]]],
                                 "anchorPoints":[[100,0,0],[500,0,0]]},{})
