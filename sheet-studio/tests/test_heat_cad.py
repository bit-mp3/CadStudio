from contextlib import nullcontext
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import autocad
import heat_cad
import heat_model
import room_area
import server
import service_cad
import workspace
from test_service_cad import Database


class Heating(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store=server.Storage(Path(self.temp.name))
        self.app=server.Studio(self.store,"http://127.0.0.1:12")
        self.db=Database()
        self.doc=self.db.doc([])
        self.boundaries=[self.db.item(ObjectName="AcDbPolyline",Coordinates=sum(room["path"],[]),
                                        Closed=True,Elevation=3000,Normal=(0,0,1),GetBulge=lambda i:0.)
                         for room in heat_model.EXAMPLE]
        self.db.select(self.boundaries[::-1])
        self.enterContext(patch.object(autocad,"document",side_effect=lambda:nullcontext(self.doc)))
        self.enterContext(patch.object(heat_cad,"DrawingFonts"))
        self.enterContext(patch.object(autocad,"array",side_effect=tuple))

    def call(self,action,**kw):
        return self.app.networks.request(self.app,action,kw)

    def rooms(self,**params):
        return self.call("open",medium="heat",origin="selection",document="42",**params)

    def raw(self,data):
        return dict(token=data["token"],rev=data["rev"],settings=data["settings"],digest=data["result"]["digest"])

    def design(self):
        data=self.rooms()
        self.assertFalse(data["result"]["ready"])
        for room in data["settings"]["rooms"]:
            room["faces"]={"2":dict(outer=True,emit=True)}
        data.update(self.call("solve",**self.raw(data),save=True))
        self.assertTrue(data["result"]["ready"])
        return data

    def test_examples_manual_and_excel(self):
        example=self.call("open",origin="example",medium="heat")
        self.assertEqual(example["result"]["sections"],18)
        data=self.call("copy",**self.raw(example))
        saved=json.loads(json.dumps(data))
        manual=self.call("open",medium="heat",origin="manual",model=saved)
        self.assertEqual(example["result"]["digest"],manual["result"]["digest"])
        self.assertFalse(manual["bound"])
        with self.assertRaises(autocad.CadError):
            self.call("insert",**self.raw(manual),kind="radiators",confirm=True)
        for kind in ("report","spec"):
            data=self.call("xlsx",**self.raw(example),kind=kind)
            with ZipFile(BytesIO(data)) as book:
                sheets=[name for name in book.namelist() if name.startswith("xl/worksheets/")]
                self.assertEqual(len(sheets),6 if kind=="report" else 1)
                for name in sheets:
                    self.assertIn(b't="n"',book.read(name))
                    self.assertNotIn(b"<f>",book.read(name))
        bad=deepcopy(saved)
        bad["handles"]=["A"]
        for obj in ({},bad,dict(saved,settings=None),dict(saved,format="CadStudio.Network.1")):
            with self.assertRaises(ValueError):
                self.call("open",medium="heat",origin="manual",model=obj)

    def test_rectangle_and_untrusted_inputs(self):
        data=self.call("open",origin="rectangle",medium="heat",width=3500,length=5100)
        self.assertAlmostEqual(data["result"]["area"],17.85)
        with self.assertRaises(ValueError):
            self.call("open",origin="rectangle",medium="heat",width=0,length=5000)
        raw=self.raw(data)
        raw["settings"]["medium"]="water"
        with self.assertRaises(ValueError):
            self.call("solve",**raw,save=True)

    def test_pinned_boundaries_and_xdata(self):
        data=self.design()
        self.assertEqual(data["rev"],1)
        self.assertTrue(self.rooms()["restored"])
        self.db.select([])
        result=self.call("insert",**self.raw(data),kind="radiators",confirm=True)
        self.assertEqual(result["count"],2)
        for i,handle in enumerate(result["handles"]):
            obj=self.doc.HandleToObject(handle)
            tag=service_cad.read_tag(obj)
            self.assertEqual((tag["role"],tag["reference"]),("radiator",self.boundaries[i].Handle))
            self.assertEqual(tag["count"],data["result"]["rooms"][i]["sections"])
            self.assertEqual(obj.InsertionPoint[2],3000)
            self.assertEqual(obj.Layer,"ВК")
        self.doc.StartUndoMark.assert_called_once()
        self.doc.EndUndoMark.assert_called_once()
        portable=self.call("copy",**self.raw(data))
        self.assertEqual(set(portable),{"format","rooms","settings"})
        self.assertNotIn("drawingId",json.dumps(portable))
        self.assertFalse(any(b.removed for b in self.boundaries))

    def test_input_validation_precedes_insertion(self):
        data=self.rooms()
        with self.assertRaises(autocad.CadError):
            self.call("insert",**self.raw(data),kind="radiators",confirm=True)
        data=self.design()
        with self.assertRaises(autocad.CadError):
            self.call("insert",**self.raw(data),kind="radiators",confirm=False)
        self.doc.ReadOnly=True
        with self.assertRaises(autocad.CadError):
            self.call("insert",**self.raw(data),kind="radiators",confirm=True)
        self.doc.ReadOnly=False
        self.doc.ActiveLayer.Plottable=False
        with self.assertRaises(autocad.CadError):
            self.call("insert",**self.raw(data),kind="radiators",confirm=True)
        self.doc.StartUndoMark.assert_not_called()

    def test_table_guard_rechecks_after_point(self):
        data=self.design()
        def choose(doc):
            self.boundaries[1].Elevation+=1
            return (0,0,0)
        with patch.object(heat_cad.network_cad,"pick",side_effect=choose):
            with self.assertRaises(autocad.CadError):
                self.call("insert",**self.raw(data),kind="spec",confirm=True)
        self.doc.StartUndoMark.assert_not_called()

    def test_changed_dwg_and_reopen(self):
        data=self.design()
        self.doc.HWND=70
        later=self.call("open",medium="heat",origin="selection",document="70")
        self.assertEqual(later["rev"],1)
        self.assertEqual(later["result"],data["result"])
        self.doc.vars["FINGERPRINTGUID"]="other"
        with self.assertRaises(autocad.CadError):
            self.call("insert",**self.raw(later),kind="radiators",confirm=True)
        self.assertFalse(self.call("open",medium="heat",origin="selection",document="70")["restored"])
        self.doc.StartUndoMark.assert_not_called()

    def test_modified_moved_or_deleted(self):
        data=self.design()
        for attr,value in (("Coordinates",[0,0,5800,0,6000,4000,0,4000]),("Elevation",2000),
                           ("removed",True),("OwnerID",32)):
            item=self.boundaries[0]
            before=getattr(item,attr)
            setattr(item,attr,value)
            with self.assertRaises(autocad.CadError,msg=attr):
                self.call("insert",**self.raw(data),kind="radiators",confirm=True)
            setattr(item,attr,before)
        self.doc.StartUndoMark.assert_not_called()

    def test_parallel_edit_is_not_overwritten(self):
        data=self.design()
        later=self.rooms()
        later["settings"]["nominal"]=220
        self.call("solve",**self.raw(later),save=True)
        with self.assertRaises(workspace.Conflict):
            self.call("solve",**self.raw(data),save=True)
        with self.assertRaises(workspace.Conflict):
            self.call("insert",**self.raw(data),kind="radiators",confirm=True)
        self.doc.StartUndoMark.assert_not_called()

    def test_insert_failure_after_one_reference_rolls_back_both(self):
        data=self.design()
        old=len(self.db.items)
        attach=service_cad.attach
        def fail_second(obj,*args,**kw):
            if args[3]==self.boundaries[1].Handle:
                self.db.fail=True
            return attach(obj,*args,**kw)
        with patch.object(service_cad,"attach",side_effect=fail_second):
            with self.assertRaises(autocad.CadError):
                self.call("insert",**self.raw(data),kind="radiators",confirm=True)
        self.assertEqual(sum(getattr(o,"ObjectName","")=="AcDbBlockReference" for o in self.db.items),2)
        self.assertTrue(all(o.removed for o in self.db.items[old:]))
        self.assertTrue(all(not o.removed for o in self.db.items[:old]))
        self.doc.EndUndoMark.assert_called_once()

    def test_room_area_handoff(self):
        self.db.select(self.boundaries[:1])
        base=room_area._snapshot(self.doc,"42")[0]
        ready=dict(base=base,document="42",mode="axes",thickness=[200]*4,exterior=[1,2],target="thermal")
        ready["digest"]=room_area.preview(ready)["digest"]
        self.db.select([])
        data=self.rooms(last=json.loads(json.dumps(ready)))
        self.assertEqual(data["result"]["rooms"][0]["area"],22.04)
        self.assertEqual(set(data["settings"]["rooms"][0]["faces"]),{"1","2"})
        ready["exterior"]=[0]
        with self.assertRaises(autocad.CadError):
            self.rooms(last=ready)

    def test_document_units(self):
        self.doc.vars["INSUNITS"]=0
        with self.assertRaises(autocad.CadError):
            self.rooms()

    def test_partial_schedule_is_not_a_release(self):
        state=self.call("open",origin="example",medium="heat")
        state["settings"]["rooms"][1]["faces"]["2"]["emit"]=False
        state.update(self.call("solve",**self.raw(state)))
        self.assertFalse(state["result"]["ready"])
        with self.assertRaises(ValueError):
            self.call("xlsx",**self.raw(state),kind="spec")
        with ZipFile(BytesIO(self.call("xlsx",**self.raw(state),kind="report"))) as zipfile:
            self.assertIn("Кабинет",zipfile.read("xl/worksheets/sheet1.xml").decode())
            self.assertIn("Требует уточнений",zipfile.read("xl/worksheets/sheet6.xml").decode())

    def test_measurement_handoff_offers_incoming_geometry_separately(self):
        self.db.select([self.boundaries[0]])
        data=self.design()
        base=room_area._snapshot(self.doc,"42")[0]
        ready=dict(base=base,document="42",mode="axes",thickness=400,exterior=[1,3],target="thermal")
        ready["digest"]=room_area.preview(ready)["digest"]
        second=self.rooms(last=ready)
        self.assertTrue(second["restored"])
        self.assertEqual(second["settings"],data["settings"])
        self.assertEqual(second["measurement"],dict(mode="axes",thickness=400,exterior=[1,3]))
        self.assertEqual(self.rooms()["rev"],1)

    def test_preserve_window_station_when_switching_to_axes(self):
        data=self.call("open",origin="example",medium="heat")
        old=data["result"]["rooms"][0]["radiators"][0]["box"]
        room=data["settings"]["rooms"][0]
        room.update(mode="axes",thickness=[200,400,300,500])
        room["faces"]["2"]["center"]=3000
        update=self.call("solve",**self.raw(data),refit=dict(index=0,mode="inside",thickness=0))
        wall=update["result"]["rooms"][0]["walls"][2]
        self.assertEqual(wall["windows"][0]["center"],2800)
        self.assertEqual(wall["center"],2800)
        fitted=update["result"]["rooms"][0]["radiators"][0]["box"]
        self.assertEqual(sum(p[0] for p in fitted),sum(p[0] for p in old))
        self.assertEqual(update["settings"]["rooms"][0]["faces"]["2"]["center"],2800)
        with self.assertRaises(ValueError):
            self.call("solve",**self.raw(data),refit=dict(index=20,mode="inside",thickness=0))
        with self.assertRaises(ValueError):
            self.call("solve",**self.raw(data),refit=dict(index=True,mode="inside",thickness=0))
