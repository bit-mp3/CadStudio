"""Editable duct guides with two block faces and a sanitary tee."""
from contextlib import nullcontext
import json
from types import SimpleNamespace as Record
import unittest
from unittest.mock import patch, Mock

import autocad
from autocad import CadError
import axon_selection
import tgv_layers
import vent_axon
import ventilation


def model(count=1):
    refs, selected = {}, []
    for i in range(count):
        x = i*4500
        h = f"{i+256:X}"
        refs[h] = Record(OwnerID=42, ObjectName="AcDbBlockReference", Handle=h,
                         Name=("CST_OV_PAIR_" if i else "CST_OV_ASSEMBLY_")+"A7B3",
                         Normal=(0,0,1), Rotation=0., XScaleFactor=1., YScaleFactor=1.,
                         InsertionPoint=(x,0,0), Layer=tgv_layers.EXHAUST)
        paths = [(-1,(x-200,0,x-1150,0)),(1,(x+200,0,x+1340,0))]
        if not i:
            paths.append((0,(760,0,760,-905)))
        for side,points in paths:
            selected.append(Record(
                Handle=f"{len(selected)+1:X}", ObjectName="AcDbPolyline", OwnerID=42,
                Layer="Вентиляция - Оси", Normal=(0,0,1), Closed=False,
                Coordinates=points, Elevation=0., GetBulge=lambda i:0,
                GetXData=lambda app,h=h,side=side: ((1001,1005,1070),(app,h,side))))
    doc = Record(HWND=96, ModelSpace=Record(ObjectID=42),
                 GetVariable={"CVPORT":2,"INSUNITS":4}.__getitem__,
                 PickfirstSelectionSet=Record(Count=len(selected),Item=selected.__getitem__),
                 HandleToObject=refs.__getitem__)
    return doc, refs["100"], selected


class GuideTests(unittest.TestCase):
    def plain(self):
        doc, ref, items = model()
        for item in items:
            item.GetXData = lambda app:(None,None)
        ref.Name = "CST_OV_UNIT_3B4A"
        corners = [(-200,-150,0),(200,-150,0),(200,150,0),(-200,150,0)]
        edges = [Record(StartPoint=a, EndPoint=b) for a,b in zip(corners,corners[1:]+corners[:1])]
        doc.Blocks = Record(Item=lambda name: Record(Item=edges.__getitem__,Origin=(0,0,0),IsXRef=False))
        group = Record(Count=1, Item=[ref].__getitem__,Select=Mock(),Delete=Mock())
        doc.SelectionSets = Record(Add=Mock(return_value=group))
        self.enterContext(patch.dict("sys.modules",pythoncom=Record(VT_I2=2, VT_VARIANT=12),
                                     pywintypes=Record(com_error=RuntimeError)))
        self.enterContext(patch.object(autocad,"array",side_effect=lambda values,t: values))
        return doc,group,edges

    def test_native_inference_for_single_pair_and_tee(self):
        doc,group,_ = self.plain()
        for count in (1,2,3):
            doc.PickfirstSelectionSet.Count=count
            result = axon_selection.read(doc,"96")
            self.assertEqual(result["anchorPoint"],(0,0,0))
            self.assertEqual(len(result["paths"]),1+(count==3))
            self.assertEqual(result["paths"][0][0],(0,0,0) if count==1 else (-1150,0,0))
        self.assertEqual(group.Delete.call_count,3)
        group.Select.assert_called_with(5,None,None,(0,2,8),
            ("INSERT","CST_OV_UNIT_*",",".join(tgv_layers.SYSTEMS.values())))

    def test_wrong_or_absent_insert_is_not_inferred(self):
        doc,group,edges = self.plain()
        edges[0].StartPoint=(-200,-149,0)
        self.assertIsNone(axon_selection.read(doc,"96")["anchorPoint"])
        group.Count=0
        self.assertIsNone(axon_selection.read(doc,"96")["anchorPoint"])
        group.Select.side_effect=RuntimeError()
        doc.ModelSpace.Item=Mock()
        with self.assertRaises(CadError):
            axon_selection.read(doc,"96")
        doc.ModelSpace.Item.assert_not_called()
        self.assertEqual(group.Delete.call_count,3)

    def test_plan_and_last_trace_share_ports_without_extending_plan_contours(self):
        doc, ref, items = model()
        objects = {o.Handle:o for o in [*items, ref]}
        doc.HandleToObject = objects.__getitem__
        with patch.object(ventilation, "_document", return_value=nullcontext(doc)):
            data = json.loads(json.dumps(ventilation.context("96", preview=True)))
            self.assertEqual(len(data["paths"]), 3)
            self.assertEqual(len(data["axon"]["paths"]), 2)
            self.assertEqual(data["paths"][0][0],[-200,0,0])
            self.assertEqual(data["paths"][1][0],[200,0,0])
            raw = dict(base=data["axon"],document="96",origin="last",options=dict(
                       group=True,ends="both",floors=16,pitch=4100,drop=2800,spreadDrops=True))
            doc.PickfirstSelectionSet.Count = 0
            preview = vent_axon.preview(raw)
            self.assertEqual(preview["stats"]["outlets"],48)
            self.assertEqual(vent_axon._view(raw,doc)["digest"],preview["digest"])
            ref.InsertionPoint = (0,10,0)
            with self.assertRaises(CadError):
                vent_axon._view(raw,doc)

    def test_plan_refuses_moved_unit_even_when_polylines_stayed_still(self):
        doc, group, _ = self.plain()
        with patch.object(ventilation, "_document", return_value=nullcontext(doc)), \
                patch.object(ventilation, "_layer", side_effect=AssertionError("drawing started")):
            data = ventilation.context("96", preview=True)
            self.assertIn("axon", data)
            del data["axon"], data["paths"]
            req = dict(data, style="tgv", mode="outline", shape="round", width=75, height=0)
            with self.assertRaisesRegex(CadError, "300 мм"):
                ventilation.draw(dict(req, width=350))
            with self.assertRaisesRegex(CadError, "уже стоит"):
                ventilation.draw(dict(req, tgv={"ends":"both"}))
            group.Item(0).InsertionPoint = (0,10,0)
            with self.assertRaisesRegex(CadError, "вентблок"):
                ventilation.draw(req)

    def test_multi_riser_insert_rechecks_sources_and_changed_block(self):
        doc, ref, items = model(13)
        base = json.loads(json.dumps(axon_selection.read(doc,"96")))
        self.assertEqual(len(base["anchorPoints"]),13)
        self.assertEqual(base["paths"][:2],[[[-1150,0,0],[1340,0,0]],[[760,0,0],[760,-905,0]]])
        self.assertEqual(base["air"],"exhaust")
        raw = dict(base=base,document="96",origin="selection",options=dict(
            group=True,floors=16,pitch=3100,drop=2200,lead=170,head=2200))
        shape = vent_axon.preview(raw)
        raw["digest"] = shape["digest"]
        self.assertEqual(shape["stats"]["outlets"],432)
        self.assertEqual(shape["stats"]["risers"],13)
        items.reverse()
        with patch.object(ventilation,"_document",return_value=nullcontext(doc)), \
                patch.object(vent_axon.vent_commands,"queue_shape") as queue:
            self.assertTrue(vent_axon.insert(raw)["started"])
            ref.InsertionPoint = (5,0,0)
            with self.assertRaises(CadError):
                vent_axon.insert(raw)
            self.assertEqual(queue.call_count,1)

    def test_one_side_begins_at_riser_and_orphan_tee_is_refused(self):
        doc, ref, items = model()
        doc.PickfirstSelectionSet.Count = 1
        result = axon_selection.read(doc,"96")
        self.assertEqual(result["anchorPoint"],ref.InsertionPoint)
        self.assertEqual(tuple(result["paths"][0]),((0,0,0),(-1150,0,0)))
        items.reverse()
        with self.assertRaises(CadError):
            axon_selection.read(doc,"96")

    def test_dangling_and_wrong_block_geometry_are_refused(self):
        for key,value in (("Name","CST_OV_AXON_A"),("OwnerID",17),("Rotation",1.5),
                         ("XScaleFactor",2.),("ObjectName","AcDbLine")):
            doc, ref, _ = model()
            setattr(ref,key,value)
            with self.subTest(key=key), self.assertRaises(CadError):
                axon_selection.read(doc,"96")
        doc, _, items = model()
        items[0].Coordinates = (-200,0,-170,0)
        with self.assertRaises(CadError):
            axon_selection.read(doc,"96")
        doc.HandleToObject = {}.__getitem__
        with self.assertRaises(CadError):
            axon_selection.read(doc,"96")

    def test_without_metadata_guides_remain_unlinked(self):
        doc, _, items = model()
        for item in items:
            item.GetXData = lambda app:(None,None)
        result = axon_selection.read(doc,"96")
        self.assertIsNone(result["anchorPoint"])
        self.assertEqual(len(result["paths"]),3)

    def test_other_layers_ignore_all_hints(self):
        doc, _, items = model()
        for item in items:
            item.Layer = "0"
        self.assertIsNone(axon_selection.read(doc,"96")["anchorPoint"])
