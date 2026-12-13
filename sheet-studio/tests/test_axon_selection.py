import math
import unittest
from types import SimpleNamespace as Record
from unittest.mock import Mock

from autocad import CadError
import axon_selection
import tgv_layers
import tgv_style
import vent_symbols
import ventilation


def entities(shape, target=None):
    objects = []
    layers = target or (tgv_layers.OUTLINE, tgv_layers.AXIS, tgv_layers.SHADOW)
    for kind, attrs, layer, weight in tgv_style.records(shape,layers):
        item = Record(ObjectName="AcDb"+kind,OwnerID=42,Handle=f"{len(objects)+1:X}",Layer=layer)
        item.Lineweight = weight
        item.Color, item.Linetype, item.LinetypeScale = tgv_style.appearance(shape, layers, kind, weight)
        if kind=="Line":
            item.StartPoint,item.EndPoint = attrs
        elif kind=="Arc":
            item.Center,item.Radius,item.StartAngle,item.EndAngle = attrs
            item.Normal=(0,0,1)
        objects.append(item)
    return objects


def model(picked, block=None):
    definition = Record(Count=len(block or []), Origin=(0,0,0), IsXRef=False,
                        Item=(block or []).__getitem__)
    return Record(HWND=96, ModelSpace=Record(ObjectID=42),
                  GetVariable={"CVPORT":2,"INSUNITS":4}.__getitem__,
                  PickfirstSelectionSet=Record(Count=len(picked),Item=picked.__getitem__),
                  Blocks=Record(Item=lambda _:definition))


def make_block(kind="assembly",mirror=False):
    shape=vent_symbols.symbol(dict(style="tgv",kind=kind,mirror=mirror,shadow="auto"))
    ref=Record(ObjectName="AcDbBlockReference",OwnerID=42,Layer="0",Handle="7DE",
               Name="CST_OV_"+kind.upper()+"_ABC",Normal=(0,0,1),Rotation=math.pi/2,
               XScaleFactor=2.,YScaleFactor=2.,InsertionPoint=(1600,2200,120))
    return ref,model([ref],entities(shape))


class SelectionTests(unittest.TestCase):
    def test_plain_assembly_uses_only_verified_template_geometry(self):
        ref,_ = make_block()
        ref.Rotation,ref.XScaleFactor,ref.YScaleFactor,ref.InsertionPoint = 0.,1.,1.,(0.,0.,0.)
        for mirror in (True, False):
            for name in ("0",tgv_layers.SUPPLY):
                ref.Layer = name
                plain = vent_symbols.symbol(dict(kind="assembly",mirror=mirror,
                                                 boxWidth=501,boxDepth=383,duct=90,terminal=230))
                items = entities(plain, tgv_layers.Target(name,name,name,"Continuous"))
                doc = model([ref],items)
                data = axon_selection.read(doc,"96")
                sign = -1 if mirror else 1
                self.assertEqual(data["count"],4)
                self.assertLess(math.dist(data["paths"][0][0],(-655.5*sign,441.,0.)),1e-8)
                self.assertLess(math.dist(data["paths"][1][0],(700.5*sign,-576.,0.)),1e-8)
                items[7].StartPoint = (110.,10.,0.)
                with self.assertRaisesRegex(CadError,"изменён"):
                    axon_selection.read(doc,"96")

    def test_grouped_block_selection_with_mixed_layers_and_legacy_block(self):
        ref, old = make_block("assembly")
        shape = vent_symbols.symbol(dict(style="tgv",kind="pair",shadow="left"))
        name = tgv_layers.SUPPLY
        target = tgv_layers.Target(name,name,name,tgv_layers.LOCAL_TYPE)
        pair = entities(shape, target)
        second = Record(**{**vars(ref), "Name":"CST_OV_PAIR_012", "Layer":name, "Handle":"7E0",
                           "InsertionPoint":(6600,2200,120), "Rotation":0., "XScaleFactor":-2.})
        third = Record(**{**vars(second), "Layer":tgv_layers.EXHAUST, "Handle":"7E1",
                          "InsertionPoint":(11600,2200,120)})
        refs = [ref, second, third]
        doc = model(refs, pair)
        defs = {ref.Name:old.Blocks.Item(ref.Name), second.Name:doc.Blocks.Item(second.Name)}
        doc.Blocks.Item = Mock(side_effect=defs.__getitem__)
        data = axon_selection.read(doc,"96")
        self.assertEqual(doc.Blocks.Item.call_count, 2)
        self.assertEqual(data["source"], "blocks")
        self.assertIsNone(data["anchorPoint"])
        self.assertEqual(data["anchorPoints"], [r.InsertionPoint for r in refs])
        self.assertEqual(data["pathGroups"], [2,1,1])
        self.assertEqual(data["blockAir"], [None,"supply","exhaust"])
        self.assertNotIn("air", data)
        self.assertEqual(len(data["paths"]), 4)
        refs.reverse()
        self.assertEqual(axon_selection.read(doc,"96",data["handles"]), data)
        second.InsertionPoint = (7550,2200,120)
        self.assertNotEqual(axon_selection.read(doc,"96",data["handles"])["geometry"], data["geometry"])

    def test_multiple_plans_remove_every_transverse_mark_but_keep_the_duct(self):
        picked = []
        layer = tgv_layers.EXHAUST
        for i in range(3):
            route = [(3200*i,0,0),(3200*i+1800,0,0)]
            shape = tgv_style.plan([("A",None,route)], dict(width=75,tgv=dict(
                ends="none",unit=True,thin=bool(i%2))))
            target = tgv_layers.Target(layer,layer,layer,tgv_layers.AXIS_TYPE)
            for item in entities(shape, target if i else None):
                item.Handle=f"{len(picked)+1:X}"
                picked.append(item)
        data = axon_selection.read(model(picked),"96")
        self.assertEqual(data["count"],3)
        self.assertEqual(data["air"],"exhaust")
        self.assertEqual(data["anchorPoints"],[(900,0,0),(4100,0,0),(7300,0,0)])
        self.assertEqual(data["length"],5400.)

    def test_new_and_legacy_plans_return_equal_geometry_without_relying_on_guide_layer(self):
        routes = [[(-536,367,0),(-536,0,0),(577,0,0),(577,-1345,0)],
                  [(577,-478,0),(366,-478,0)]]
        shape = tgv_style.plan([("A",None,path) for path in routes],
                              dict(width=75,tgv=dict(ends="both",unit=True,shadow="auto")))
        original = axon_selection.read(model(entities(shape)), "96")
        name = tgv_layers.SUPPLY
        picked = entities(shape,tgv_layers.Target(name,name,name,tgv_layers.LOCAL_TYPE))
        picked.append(Record(Layer=name,ObjectName="AcDbPolyline",OwnerID=42,Handle="FF"))
        data = axon_selection.read(model(picked),"96")
        self.assertEqual(data["air"],"supply")
        for key in ("paths","length","anchorPoint","count"):
            self.assertEqual(data[key],original[key])
        picked[0].Layer = tgv_layers.EXHAUST
        with self.assertRaisesRegex(CadError,"вытяжку"):
            axon_selection.read(model(picked),"96")

    def test_axes_snapshot_identity_and_selection_order(self):
        selection=[Record(Handle=str(i),OwnerID=42,ObjectName="AcDbLine",
                          StartPoint=(i*100,0,0),EndPoint=((i+1)*100,0,0)) for i in range(3)]
        doc=model(selection)
        raw=axon_selection.read(doc,"96")
        self.assertEqual(raw["source"],"axes")
        self.assertIsNone(raw["anchorPoint"])
        self.assertEqual(raw["geometry"],ventilation._snapshot(doc,"96")[0]["geometry"])
        selection.reverse()
        self.assertEqual(axon_selection.read(doc,"96",raw["handles"]),raw)
        with self.assertRaises(CadError):
            axon_selection.read(doc,"96",["0","1","F"])

    def test_three_outlets_rotated_block_uniform_scale_and_elevation(self):
        ref,doc=make_block()
        raw=axon_selection.read(doc,"96")
        self.assertEqual(raw["source"],"block")
        self.assertEqual(raw["anchorPoint"],ref.InsertionPoint)
        self.assertEqual(len(raw["paths"]),2)
        trunk,branch=raw["paths"]
        self.assertLess(math.dist(trunk[0],(866,1128,120)),1e-6)
        self.assertLess(math.dist(trunk[-1],(4288,3354,120)),1e-6)
        self.assertLess(math.dist(branch[-1],(2556,2932,120)),1e-6)
        self.assertTrue(all(pt[2]==120 for path in raw["paths"] for pt in path))
        self.assertAlmostEqual(raw["length"],2*(367+1113+1344+211))
        ref.InsertionPoint=(1601,2200,120)
        self.assertNotEqual(axon_selection.read(doc,"96",raw["handles"])["geometry"],raw["geometry"])
        ref.YScaleFactor=3
        with self.assertRaises(CadError):
            axon_selection.read(doc,"96")

    def test_mirrored_pair_and_invalid_reference(self):
        ref,doc=make_block("pair",mirror=True)
        paths=axon_selection.read(doc,"96")["paths"]
        self.assertEqual(len(paths),1)
        self.assertLess(math.dist(paths[0][0],(2450,3312,120)),1e-6)
        self.assertLess(math.dist(paths[0][-1],(950,922,120)),1e-6)
        ref.Name="Desk"
        with self.assertRaises(CadError):
            axon_selection.read(doc,"96")

    def test_complete_plan_ignores_outlines_shading_and_transverse_mark(self):
        routes = [[(-536,367,0),(-536,0,0),(577,0,0),(577,-1345,0)],
                  [(577,-478,0),(366,-478,0)]]
        shape=tgv_style.plan([("A",None,path) for path in routes],
                             dict(width=75,tgv=dict(ends="both",unit=True,shadow="auto")))
        picked=entities(shape)
        doc=model(picked)
        raw=axon_selection.read(doc,"96")
        self.assertEqual(raw["source"],"plan")
        self.assertEqual(raw["count"],4)
        self.assertLess(math.dist(raw["anchorPoint"],(20.5,0,0)),1e-6)
        for path,restored in zip(routes,raw["paths"],strict=True):
            for p,q in zip(path,restored,strict=True):
                self.assertLess(math.dist(p,q),1e-6)
        picked.reverse()
        self.assertEqual(axon_selection.read(doc,"96",raw["handles"]),raw)
        missing=next(obj for obj in picked if obj.Layer==tgv_layers.AXIS
                     and obj.ObjectName=="AcDbLine" and obj.StartPoint==routes[0][0])
        picked.remove(missing)
        with self.assertRaises(CadError):
            axon_selection.read(model(picked),"96")

    def test_arbitrary_angle_and_bad_selection(self):
        path=[(0,0,300),(450,300,300),(700,800,300)]
        shape=tgv_style.plan([("A",None,path)],dict(width=75))
        picked=entities(shape)
        result=axon_selection.read(model(picked),"96")
        self.assertIsNone(result["anchorPoint"])
        for a,b in zip(result["paths"][0],path,strict=True):
            self.assertLess(math.dist(a,b),1e-6)
        for bad in ([],[i for i in picked if i.Layer==tgv_layers.OUTLINE],
                    [make_block()[0],picked[0]]):
            with self.assertRaises(CadError):
                axon_selection.read(model(bad),"96")
