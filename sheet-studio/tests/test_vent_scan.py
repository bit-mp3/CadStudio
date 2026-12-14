"""Model-space readback without opening an interactive AutoCAD instance."""

import math
from types import SimpleNamespace as Record
import unittest
from unittest.mock import Mock, patch

import autocad
from autocad import CadError
import tgv_layers
import tgv_style
import vent_rules
import vent_scan
import vent_symbols


AIR = tgv_layers.EXHAUST
GUIDE = tgv_layers.GUIDES
WALL = "Стены [1] #2"
TARGET = tgv_layers.Target(AIR,AIR,AIR,tgv_layers.LOCAL_TYPE)


def collection(items):
    return Record(Count=len(items), Item=items.__getitem__)


def drawing(items=(), picked=(), blocks=None):
    names = {AIR, GUIDE, WALL, "Ссылка|Стены", "0"}
    return Record(HWND=12, ModelSpace=Record(ObjectID=42, **vars(collection(items))),
                  PickfirstSelectionSet=collection(picked),
                  Layers=collection([Record(Name=n) for n in names]), GetVariable=lambda _:2,
                  Blocks=Record(Item=Mock(side_effect=(blocks or {}).__getitem__)))


def line(h, a, b, layer=GUIDE, owner=42):
    return Record(ObjectName="AcDbLine", Handle=h, Layer=layer, OwnerID=owner,
                  StartPoint=a, EndPoint=b, Linetype="ByLayer", Lineweight=-1)


def poly(h, coords, layer=GUIDE, closed=False, bulge=0.):
    return Record(ObjectName="AcDbPolyline", Handle=h, OwnerID=42, Layer=layer,
                  Normal=(0.,0.,1.), Elevation=0., Coordinates=coords, Closed=closed,
                  GetBulge=lambda i: bulge if i==0 else 0.)


def render(data):
    items=[]
    for kind, attrs, layer, weight in tgv_style.records(data,TARGET):
        obj=Record(ObjectName="AcDb"+kind, OwnerID=42, Layer=layer, Handle=f"{len(items)+1:X}",
                   Lineweight=weight,Linetype=tgv_style.appearance(data,TARGET,kind,weight)[1])
        if kind=="Line":
            obj.StartPoint,obj.EndPoint=attrs
        elif kind=="Arc":
            obj.Center,obj.Radius,obj.StartAngle,obj.EndAngle=attrs
            obj.Normal=(0.,0.,1.)
        items.append(obj)
    return items


def check(scan):
    return vent_rules.analyze(scan["paths"],scan["walls"],scan["anchors"],10,True)


class ScanTests(unittest.TestCase):
    def test_selected_axes_and_only_explicit_walls(self):
        a=line("A",(0,0,0),(500,0,0),"Трубы")
        b=line("B",(505,0,0),(1200,0,0),"Трубы")
        door=poly("D",(100,-80,140,-80,140,80,100,80),WALL,True)
        doc=drawing([door,a,b],[a,b,door])
        self.assertEqual(vent_scan.wall_layers(doc),["0",WALL])
        scan=vent_scan.capture(doc,"selection",WALL)
        self.assertEqual([x["handle"] for x in scan["paths"]],["A","B"])
        self.assertEqual(scan["walls"][0]["points"][0],scan["walls"][0]["points"][-1])
        self.assertEqual([x["kind"] for x in check(scan)].count("wall"),2)
        self.assertIn("gap",[x["kind"] for x in check(scan)])
        self.assertFalse(vent_scan.capture(doc,"selection")["walls"])
        for layer in (GUIDE,AIR,"Ссылка|Стены","*",None):
            with self.assertRaises(CadError):
                vent_scan.capture(doc,"selection",layer)

    def test_native_selection_is_temporary_and_filters_owner_and_layer(self):
        a=line("A",(0,0,0),(500,0,0))
        w=line("E",(150,-10,0),(150,10,0),WALL)
        paper=line("B",(200,-10,0),(200,10,0),WALL,owner=3)
        doc=drawing([], [a])
        group=collection([a,w,paper])
        group.Delete=Mock()
        group.Select=Mock()
        doc.SelectionSets=Record(Add=Mock(return_value=group))
        with patch.dict("sys.modules",pythoncom=Record(VT_I2=2, VT_VARIANT=12),
                        pywintypes=Record(com_error=RuntimeError)), \
                patch.object(autocad,"array",side_effect=lambda a,t:a):
            data=vent_scan.capture(doc,"selection",WALL)
            self.assertEqual([row["handle"] for row in data["walls"]],["E"])
            self.assertEqual(group.Select.call_args.args[3],(8,))
            self.assertIn(chr(96)+"#",group.Select.call_args.args[4][0])
            group.Delete.assert_called_once_with()
            group.Select.side_effect=RuntimeError("Filter marshalling")
            self.assertFalse(vent_scan.capture(doc,"selection",WALL)["walls"])
            self.assertEqual(group.Delete.call_count,2)

    def test_bulged_polyline_and_arc(self):
        a=poly("A",(0,0,100,0,200,0),bulge=-1)
        b=Record(Handle="B",OwnerID=42,Layer=GUIDE,ObjectName="AcDbArc",Normal=(0,0,1),
                 StartAngle=math.radians(270),EndAngle=0,Center=(200,50,0),Radius=50.)
        data=vent_scan.capture(drawing(picked=[a,b]),"selection")
        pa,pb=[x["points"] for x in data["paths"]]
        self.assertGreater(max(p[1] for p in pa),49.8)
        self.assertLess(math.dist(pa[-1],pb[0]),1e-8)
        self.assertLess(math.dist(pb[-1],(250,50,0)),1e-8)
        self.assertIn(vent_scan._CURVES,data["warnings"])
        self.assertEqual(data["paths"][0]["arcEdges"],list(range(len(pa)-2)))
        self.assertEqual(data["paths"][1]["arcEdges"],list(range(len(pb)-1)))
        self.assertEqual([x["kind"] for x in check(data)],["open","open"])

    def test_presets_include_true_reference_handles_and_all_grille_styles(self):
        for kind in ("pair","assembly"):
            n=2 if kind=="pair" else 3
            for design in range(5):
                with self.subTest(kind=kind,design=design):
                    shape=vent_symbols.symbol(dict(style="tgv",kind=kind,mirror=True,
                               endDesigns={str(i):design for i in range(n)},reverseEnds=[1]))
                    name="CST_OV_"+kind.upper()+"_3A"
                    block=Record(Origin=(0,0,0),IsXRef=False,**vars(collection(render(shape))))
                    ref=Record(ObjectName="AcDbBlockReference",OwnerID=42,Handle="AE",Name=name,
                               Layer=AIR,Normal=(0,0,1),XScaleFactor=-2.,YScaleFactor=2.,
                               Rotation=math.radians(39),InsertionPoint=(4500,2200,40))
                    data=vent_scan.capture(drawing([ref],blocks={name:block}),"network")
                    self.assertEqual({r["handle"] for r in data["paths"]+data["anchors"]},{"AE"})
                    self.assertEqual(len(data["anchors"]),n)
                    self.assertTrue(all(x["point"][2]==40 for x in data["anchors"]))
                    self.assertFalse(check(data))

    def test_real_radial_branch_on_a_chord_has_no_false_gap(self):
        arc=Record(Handle="A",OwnerID=42,Layer=GUIDE,ObjectName="AcDbArc",Normal=(0,0,1),
                   StartAngle=0,EndAngle=math.pi/2,Center=(0,0,0),Radius=500.)
        def point(r):
            return r*math.cos(math.pi/7),r*math.sin(math.pi/7),0.
        branch=line("B",point(750),point(500))
        data=vent_scan.capture(drawing(picked=[arc,branch]),"selection")
        self.assertNotIn("gap",[x["kind"] for x in check(data)])
        branch.EndPoint=point(503)
        data=vent_scan.capture(drawing(picked=[arc,branch]),"selection")
        self.assertIn("gap",[x["kind"] for x in check(data)])

    def test_two_large_grilles_are_not_an_equipment_housing(self):
        for length in (299,300,301):
            shape=tgv_style.plan([("D","AcDbLine",[(0,0,0),(length,0,0)])],
                                  dict(width=100,radius=100,tgv=dict(ends="both",terminal=400,shadow="none")))
            data=vent_scan.capture(drawing(render(shape)),"network")
            self.assertEqual(len(data["paths"]),1)
            self.assertFalse(check(data))

    def test_freehand_ignores_outlines_guides_and_housing_cross(self):
        shape=tgv_style.plan([("D","AcDbLine",[(0,0,0),(2500,0,0)])],
                             {"width":75,"tgv":{"ends":"both","unit":True}})
        axis=line("F",(0,0,0),(2500,0,0))
        items=render(shape)+[axis]
        doc=drawing(items,items)
        data=vent_scan.capture(doc,"network")
        self.assertEqual(len(data["paths"]),1)
        self.assertFalse(check(data))
        sel=vent_scan.capture(doc,"selection")
        self.assertEqual([row["handle"] for row in sel["paths"]],["F"])
        self.assertTrue(sel["warnings"])

    def test_grille_detached_from_axis_uses_the_actual_grille_handle(self):
        shape=tgv_style.plan([("D","AcDbLine",[(0,0,0),(2500,0,0)])],
                             {"width":75,"tgv":{"ends":"both","endDesigns":{"1":4}}})
        items=render(shape)
        axis=next(o for o in items if o.Lineweight==50)
        axis.EndPoint=(2494,0,0)
        data=vent_scan.capture(drawing(items),"network")
        issues=check(data)
        self.assertEqual(len(issues),1)
        self.assertEqual(issues[0]["kind"],"gap")
        self.assertAlmostEqual(issues[0]["distance"],6)
        self.assertEqual(len(issues[0]["handles"]),2)
        self.assertIn(axis.Handle,issues[0]["handles"])

    def test_ports_allow_intentional_connection_and_gap(self):
        unit=vent_symbols.symbol(dict(style="tgv",kind="unit"))
        name="CST_OV_UNIT_30"
        block=Record(Origin=(0,0,0),IsXRef=False,**vars(collection(render(unit))))
        ref=Record(ObjectName="AcDbBlockReference",OwnerID=42,Handle="BD",Name=name,
                   Layer=AIR,Normal=(0,0,1),XScaleFactor=1.,YScaleFactor=1.,
                   Rotation=0.,InsertionPoint=(0,0,0))
        axis=line("FE",(200,0,0),(2200,0,0),AIR)
        axis.Linetype=tgv_layers.LOCAL_TYPE
        axis.Lineweight=50
        doc=drawing([axis,ref],blocks={name:block})
        data=vent_scan.capture(doc,"network")
        self.assertEqual([x["kind"] for x in check(data)],["open"])
        axis.StartPoint=(205,0,0)
        data=vent_scan.capture(doc,"network")
        self.assertIn("gap",[x["kind"] for x in check(data)])

    def test_limits_and_no_axes_are_explicit(self):
        empty=drawing()
        for scope in ("unknown","network","selection"):
            with self.assertRaises(CadError):
                vent_scan.capture(empty,scope)
        closed=poly("A",(0,0,500,0,1000,0),closed=True)
        with self.assertRaises(CadError):
            vent_scan.capture(drawing(picked=[closed]),"selection")
        huge=poly("A",tuple(range(12006)))
        with self.assertRaises(CadError):
            vent_scan.capture(drawing(picked=[huge]),"selection")
        a=line("B",(0,0,0),(1000,0,0))
        data=vent_scan.capture(drawing(picked=[a,closed]),"selection")
        self.assertEqual(len(data["paths"]),1)
        self.assertTrue(data["warnings"])
