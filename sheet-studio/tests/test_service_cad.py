from contextlib import nullcontext
from io import BytesIO
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace as Obj
import unittest
from unittest.mock import Mock,patch
from zipfile import ZipFile

import autocad
import network_model as n
import server
import service_cad as cad
import service_shape
import workspace


class Database:
    def __init__(self):
        self.items=[]
        self.names={}
        self.spaces=[]
        self.sequence=300
        self.fail=False

    def item(self,**kw):
        self.sequence+=1
        item=Obj(Handle=f"{self.sequence:X}",Layer="0",OwnerID=42,Visible=True,removed=False,**kw)
        item.Delete=Mock(side_effect=lambda:setattr(item,"removed",True))
        def tag(codes,values):
            if self.fail:
                raise RuntimeError("geometry tag failure")
            item.tag=(codes,values)
        item.SetXData=tag
        item.GetXData=lambda app:getattr(item,"tag",(None,None))
        self.items.append(item)
        return item

    def collection(self,add):
        def create(*args):
            obj=add(*args)
            self.names[args[-1]]=obj
            return obj
        return Obj(Item=lambda name:self.names[name],Add=create)

    def space(self,block=False):
        space=self.item(Count=0,ObjectID=43 if block else 42)
        self.spaces.append(space)
        def new(kind,**kwargs):
            space.Count+=1
            return self.item(ObjectName="AcDb"+kind,**kwargs)
        space.AddLine=lambda a,b:new("Line",StartPoint=a,EndPoint=b)
        space.AddCircle=lambda a,r:new("Circle",Center=a,Radius=r)
        space.AddText=lambda t,a,h:new("Text",TextString=t,InsertionPoint=a,Height=h)
        space.InsertBlock=lambda p,name,x,y,z,angle:new("BlockReference",Name=name,InsertionPoint=p,
                              XScaleFactor=x,YScaleFactor=y,ZScaleFactor=z,Rotation=angle,Normal=[0,0,1])
        return space

    def doc(self,axes):
        ms=self.space()
        selected=[ms.AddLine(a,b) for a,b in axes]
        doc=Obj(Name="Тест.dwg",FullName=r"C:\qa\Тест.dwg",HWND=42,ReadOnly=False,ModelSpace=ms,
                ActiveLayer=Obj(Name="ВК",Plottable=True,Lock=False,LayerOn=True),
                Blocks=self.collection(lambda *args:self.space(True)),
                RegisteredApplications=self.collection(lambda name:self.item(Name=name)),
                StartUndoMark=Mock(),EndUndoMark=Mock(),Regen=Mock())
        doc.vars={"INSUNITS":4,"CVPORT":2,"CMDNAMES":"","FINGERPRINTGUID":"test"}
        doc.GetVariable=doc.vars.__getitem__
        doc.HandleToObject=lambda handle:next(o for o in self.items if o.Handle==handle and not o.removed)
        self.doc=doc
        self.selected=selected
        self.select(selected)
        return doc

    def select(self,items):
        self.doc.PickfirstSelectionSet=Obj(Count=len(items),Item=items.__getitem__)


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store=server.Storage(Path(self.temp.name))
        self.app=server.Studio(self.store,"http://127.0.0.1:12")
        self.db=Database()
        self.doc=self.db.doc([((0,0,0),(0,0,3200)),((0,0,3200),(3000,0,3200)),
                              ((1500,0,3200),(1500,2500,3200))])
        self.enterContext(patch.object(autocad,"document",side_effect=lambda:nullcontext(self.doc)))
        self.enterContext(patch.object(cad,"DrawingFonts"))
        self.enterContext(patch.object(autocad,"array",side_effect=tuple))

    def call(self,action,**kw):
        return self.app.networks.request(self.app,action,kw)

    def read(self,medium="water"):
        return self.call("open",medium=medium,origin="selection",document="42")

    def raw(self,data):
        return dict(token=data["token"],rev=data["rev"],settings=data["settings"],digest=data["result"]["digest"])

    def test_examples_manual_copy_and_xlsx(self):
        for medium in ("water","drain"):
            example=self.call("open",origin="example",medium=medium)
            self.assertEqual(len(example["views"]),2)
            self.assertGreater(len(example["views"]["axon"]["entities"]),20)
            data=self.call("copy",**self.raw(example))
            restored=self.call("open",medium=medium,origin="manual",model=json.loads(json.dumps(data)))
            self.assertEqual(restored["result"]["digest"],example["result"]["digest"])
            with self.assertRaises(autocad.CadError):
                self.call("insert",**self.raw(restored),kind="markers",confirm=True)
            with self.assertRaises(ValueError):
                self.call("open",medium="air",origin="manual",model=data)
            for kind in ("report","spec"):
                raw=self.call("xlsx",**self.raw(example),kind=kind)
                with ZipFile(BytesIO(raw)) as z:
                    rows=[f for f in z.namelist() if f.startswith("xl/worksheets/")]
                    self.assertEqual(len(rows),1 if kind=="spec" else 5 if medium=="water" else 4)
                    for name in rows:
                        self.assertIn(b't="n"',z.read(name))
                        self.assertNotIn(b"<f>",z.read(name))

    def test_fixtures_are_bound_to_actual_selection_and_importable(self):
        data=self.read()
        options=data["settings"]
        node=data["result"]["ends"][0]["id"]
        options["fixtures"][node]={"kind":"basin","flow":.16,"count":3}
        options["pipes"][data["result"]["segments"][0]["id"]]={"d":32,"zeta":2}
        data.update(self.call("solve",**self.raw(data),save=True))
        result=self.call("insert",**self.raw(data),kind="markers",confirm=True)
        self.assertEqual(result["count"],3)
        markers=[self.doc.HandleToObject(h) for h in result["handles"]]
        self.assertEqual(cad.read_tag(markers[0])["role"],"riser")
        self.assertEqual(cad.read_tag(markers[1])["count"],3)
        self.db.select([*self.db.selected,*markers])
        linked=self.read()
        self.assertTrue(linked["markers"])
        self.assertTrue(linked["restored"])
        self.assertEqual(linked["result"]["segments"][0]["zeta"],2)
        self.assertEqual(linked["result"]["segments"][0]["diameter"],32)
        self.assertEqual(linked["result"]["flow"],data["result"]["flow"])
        with self.assertRaises(autocad.CadError):
            self.read("drain")
        self.db.select([*self.db.selected,*markers,markers[1]])
        with self.assertRaises(autocad.CadError):
            self.read()
        self.db.select([*self.db.selected,*markers])
        markers[1].InsertionPoint=[1,1,1]
        with self.assertRaises(autocad.CadError):
            self.read()

    def test_plan_and_axon_are_verified_blocks_and_axes_are_3d(self):
        data=self.read("drain")
        self.db.select([])
        for kind in ("plan","axon","axes"):
            with patch.object(cad,"pick",return_value=[350,400,0]) as pick:
                info=self.call("insert",**self.raw(data),kind=kind,confirm=True)
            first=self.doc.HandleToObject(info["handles"][0])
            self.assertEqual(first.Layer,"ВК")
            if kind=="axes":
                self.assertEqual(info["count"],4)
                self.assertAlmostEqual(first.EndPoint[2]-first.StartPoint[2],3200)
                self.assertEqual(cad.read_tag(first)["role"],"axis")
                pick.assert_not_called()
            else:
                self.assertEqual(tuple(first.InsertionPoint),(350,400,0))
                self.assertEqual(self.db.names[first.Name].Count,len(data["views"][kind]["entities"]))
                self.assertEqual(cad.read_tag(first)["kind"],kind)
        self.assertEqual(self.doc.StartUndoMark.call_count,3)
        self.assertEqual(self.doc.EndUndoMark.call_count,3)

    def test_mid_pick_edit_prevents_writes(self):
        data=self.read()
        def edit(doc):
            self.db.selected[-1].EndPoint=(0,0,1)
            return [10,10,0]
        with patch.object(cad,"pick",side_effect=edit),self.assertRaises(autocad.CadError):
            self.call("insert",**self.raw(data),kind="plan",confirm=True)
        self.doc.StartUndoMark.assert_not_called()

    def test_invert_lines_preserve_junctions_across_different_diameters(self):
        data=self.read("drain")
        for seg,d in zip(data["result"]["segments"],(160,125,75,90)):
            data["settings"]["pipes"][seg["id"]]={"d":d}
        data.update(self.call("solve",**self.raw(data),save=True))
        info=self.call("insert",**self.raw(data),kind="axes",confirm=True)
        axes=[self.doc.HandleToObject(h) for h in info["handles"]]
        self.db.select(axes)
        later=self.read("drain")
        self.assertTrue(later["result"]["design"]["invert"])
        self.assertEqual(later["result"]["design"]["mode"],"check")
        self.assertEqual(later["result"]["topology"]["components"],[4])
        a,b=data["result"]["segments"],later["result"]["segments"]
        for old,new in zip(a,b):
            for name in ("diameter","invertIn","invertOut","flow"):
                self.assertAlmostEqual(old[name],new[name])
        copy=self.call("copy",**self.raw(later))
        self.assertTrue(copy["invert"])
        backup=self.call("open",origin="manual",medium="drain",model=copy)
        self.assertEqual(backup["result"]["digest"],later["result"]["digest"])
        self.db.select([*axes,self.db.selected[0]])
        with self.assertRaisesRegex(autocad.CadError,"лотков"):
            self.read("drain")

    def test_revision_and_original_drawing_guard(self):
        data=self.read()
        self.call("solve",token=data["token"],rev=0,settings=dict(data["settings"],flow=.4),save=True)
        with self.assertRaises(workspace.Conflict):
            self.call("insert",**self.raw(data),kind="axes",confirm=True)
        self.assertTrue(self.read()["restored"])
        self.assertFalse(self.read("drain")["restored"])
        self.doc.vars["INSUNITS"]=0
        with self.assertRaisesRegex(autocad.CadError,"INSUNITS"):
            self.read()
        self.doc.StartUndoMark.assert_not_called()

    def test_rollback_of_all_new_objects_on_failure(self):
        data=self.read()
        for kind in ("markers","axes","axon"):
            before=len(self.db.items)
            self.db.fail=True
            with patch.object(cad,"pick",return_value=[1,2,3]),self.assertRaises(autocad.CadError):
                self.call("insert",**self.raw(data),kind=kind,confirm=True)
            self.assertGreater(len(self.db.items),before)
            self.assertTrue(all(o.removed for o in self.db.items[before:]))
            self.assertFalse(any(o.removed for o in self.db.selected))
        self.assertEqual(self.doc.StartUndoMark.call_count,self.doc.EndUndoMark.call_count)

    def test_3d_paths_and_bulges(self):
        item=Obj(ObjectName="AcDb3dPolyline",Closed=False,Coordinates=[1,2,3,4,5,6])
        self.assertEqual(cad.axis(item),[(1,2,3),(4,5,6)])
        item.Type=1
        with self.assertRaises(autocad.CadError):
            cad.axis(item)
        item=Obj(ObjectName="AcDbPolyline",Closed=False,Coordinates=[0,0,20,20],
                 Normal=(0,0,1),Elevation=1,GetBulge=lambda i:0)
        self.assertEqual(cad.axis(item),[(0,0,1),(20,20,1)])
        item.GetBulge=lambda i:.1
        with self.assertRaises(autocad.CadError):
            cad.axis(item)

    def test_symbols_have_no_degenerate_primitives(self):
        for kind in ("sink","wc","dish","washer","rain","tap","drain","shower","basin","radiator","custom","riser"):
            values=service_shape.symbol(kind,[0,0,0],120)
            self.assertTrue(all(v.get("radius",1)>0 and v.get("b")!=v["a"] for v in values))
        self.assertNotEqual(n.digest(self.read()["views"]["plan"]),n.digest(self.read()["views"]["axon"]))
