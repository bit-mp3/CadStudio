"""Selection, label geometry and rollback without modifying any live CAD drawing."""
from contextlib import nullcontext
import json
import random
from types import SimpleNamespace as Record
import unittest
from unittest.mock import Mock, patch

import autocad
from autocad import CadError
import room_area as room


BOX = [(0,0),(4000,0),(4000,3000),(0,3000)]
INSIDE = [(100,100),(3900,100),(3900,2900),(100,2900)]
GRID = [[(-1000,0),(5000,0)],[(4000,-500),(4000,3500)],
        [(5000,3000),(-1000,3000)],[(0,-500),(0,3500)]]


def lines(segments):
    return [Record(ObjectName="AcDbLine",Handle=f"{i+1:X}",OwnerID=42,
                   StartPoint=(*a,0),EndPoint=(*b,0)) for i,(a,b) in enumerate(segments)]


def poly(points=BOX, handle="A0", layer=room.ROOM_LAYER):
    return Record(ObjectName="AcDbPolyline",Handle=handle,OwnerID=42,Layer=layer,
                  Coordinates=tuple(v for p in points for v in p),Closed=True,
                  Normal=(0,0,1),GetBulge=lambda i:0.,Elevation=0.)


def annotation(point=(200,170,0)):
    return Record(ObjectName="AcDbText",Handle="AC",OwnerID=42,Layer="СПДС_ПЛОЩАДИ",
                  TextString="999,00",InsertionPoint=point,Alignment=0)


class RoomAreaTests(unittest.TestCase):
    def setUp(self):
        self.created = []
        self.boxes = []
        self.space = Record(ObjectID=42, AddText=Mock(side_effect=self.create))
        layer = Record(Name=room.ROOM_LAYER,Freeze=False,LayerOn=False)
        self.doc = Record(HWND=96,GetVariable={"CVPORT":2,"INSUNITS":4}.__getitem__,
                          ModelSpace=self.space,Layers=Record(Item=Mock(return_value=layer)),
                          ReadOnly=False,ActiveLayer=Record(Name="Площади",Lock=False),
                          StartUndoMark=Mock(),EndUndoMark=Mock())
        self.enterContext(patch.object(autocad, "array", side_effect=tuple))
        self.enterContext(patch.object(autocad, "document", side_effect=lambda:nullcontext(self.doc)))
        self.pick([poly()])

    def create(self, label, point, height):
        obj = Record(TextString=label,Height=height,Update=Mock(),Delete=Mock())
        x,y,z = point
        low,high = self.boxes.pop(0) if self.boxes else ((x-600,y-70,z),(x+600,y+70,z))
        obj.GetBoundingBox = Mock(return_value=(low,high))
        self.created.append(obj)
        return obj

    def pick(self, picked, model=None):
        self.doc.PickfirstSelectionSet = Record(Count=len(picked),Item=picked.__getitem__)
        self.space.Count = len(model or picked)
        self.space.Item = Mock(side_effect=(model or picked).__getitem__)

    def prepare(self, **kw):
        raw = dict(base=room.capture("96"),document="96",**kw)
        raw = json.loads(json.dumps(raw))
        raw["digest"] = room.preview(raw)["digest"]
        return raw

    def test_course_placement_and_facade_check(self):
        raw=self.prepare(exterior=[0,3],thickness=200,target="heatPair")
        self.assertEqual(room.preview(raw)["rows"],["Внутри  12,00 м²","Теплопотери  12,71 м²"])
        with self.assertRaises(CadError):
            room.insert(dict(raw,exterior=[0]))
        self.assertEqual(room.insert(raw)["created"],2)

    def test_grid_trim_and_inside_edges_in_any_order(self):
        edges = list(zip(INSIDE,INSIDE[1:]+INSIDE[:1]))
        rng = random.Random(4200)
        for _ in range(24):
            parts = [piece[::rng.choice((-1,1))] for piece in GRID+edges]
            rng.shuffle(parts)
            self.pick(lines(parts))
            raw = self.prepare(target="both")
            self.assertEqual(raw["base"]["suggestedMode"],"pair")
            result = room.preview(raw)
            self.assertEqual((result["axes"],result["inside"]),(12,10.64))
            self.assertEqual(result["rows"],["Внутри  10,64 м²","По осям  12,00 м²"])

    def test_trimmed_grid_vs_plain_closed_loop(self):
        self.pick(lines(GRID))
        raw = self.prepare(thickness=200)
        self.assertEqual(raw["base"]["suggestedMode"],"axes")
        self.assertEqual(room.preview(raw)["rows"],["12,00 м²"])
        self.pick(lines(list(zip(BOX,BOX[1:]+BOX[:1]))))
        self.assertEqual(room.capture("96")["suggestedMode"],"inside")
        self.pick(lines(GRID[:3]))
        with self.assertRaises(CadError):
            room.capture("96")

    def test_text_picks_measured_boundary_without_relying_on_its_content(self):
        text,edge = annotation(),poly()
        self.pick([text],[poly(layer="Стены"),edge,text])
        raw = self.prepare()
        self.assertEqual(raw["base"]["boundaryHandle"],edge.Handle)
        self.assertEqual(raw["base"]["handles"],[text.Handle])
        self.assertEqual(room.insert(raw)["rows"],["12,00 м²"])
        self.assertEqual(self.created[0].TextString,"%%u12,00 м²%%u")
        self.assertEqual(self.created[0].TextAlignmentPoint,(2000,1500,0))
        self.assertFalse(self.doc.Layers.Item.return_value.LayerOn)

    def test_aligned_text_mtext_and_ambiguous_boundaries(self):
        text = annotation((-100,0,0))
        text.Alignment,text.TextAlignmentPoint = 10,(500,700,0)
        self.pick([text],[text,poly()])
        self.assertEqual(room.capture("96")["textPoint"],[500,700,0])
        text.ObjectName = "AcDbMText"
        text.InsertionPoint = (1500,2200,0)
        self.assertEqual(room.capture("96")["textPoint"],[1500,2200,0])
        self.pick([text],[text,poly(),poly(INSIDE,"B1")])
        with self.assertRaisesRegex(CadError,"несколько"):
            room.capture("96")
        self.pick([text],[text,poly([(0,0),(4000,0),(4000,1000),(1000,1000),(1000,3000),(0,3000)])])
        with self.assertRaisesRegex(CadError,"нет чистовой"):
            room.capture("96")

    def test_missing_layer_never_scans_model(self):
        self.doc.Layers.Item.side_effect = KeyError
        self.pick([annotation()],[poly()])
        with self.assertRaisesRegex(CadError,"Нет слоя"):
            room.capture("96")
        self.space.Item.assert_not_called()

    def test_native_selection_is_filtered_disposable_and_has_hidden_layer_fallback(self):
        chosen = poly()
        other = poly(handle="AE")
        other.OwnerID = 57
        group = Record(Count=2, Item=[other,chosen].__getitem__,Select=Mock(),Delete=Mock())
        self.doc.SelectionSets = Record(Add=Mock(return_value=group))
        self.pick([annotation()],[chosen])
        com = Record(Missing=object(),VT_I2=2,VT_VARIANT=12)
        with patch.dict("sys.modules",pythoncom=com,pywintypes=Record(com_error=RuntimeError)), \
                patch.object(autocad, "array", side_effect=lambda values,t: values):
            self.assertEqual(room.capture("96")["boundaryHandle"],chosen.Handle)
            group.Select.assert_called_once_with(5,None,None,(0,8),("LWPOLYLINE",room.ROOM_LAYER))
            self.space.Item.assert_not_called()
            group.Delete.assert_called_once_with()
            group.Select.side_effect = TypeError("Select unavailable")
            self.assertEqual(room.capture("96")["boundaryHandle"],chosen.Handle)
            self.space.Item.assert_called_once_with(0)
            self.assertEqual(group.Delete.call_count,2)

    def test_changed_text_or_boundary_blocks_write(self):
        text,edge = annotation(),poly()
        self.pick([text],[edge,text])
        raw = self.prepare()
        text.InsertionPoint = (300,300,0)
        with self.assertRaisesRegex(CadError,"изменились"):
            room.insert(raw)
        raw = self.prepare()
        edge.Coordinates = poly(INSIDE).Coordinates
        with self.assertRaisesRegex(CadError,"изменились"):
            room.insert(raw)
        self.doc.StartUndoMark.assert_not_called()
        self.space.AddText.assert_not_called()

    def test_insert_two_centered_rows_and_rounding(self):
        self.assertEqual(room.format_area(1.235,2),"1,24")
        raw = self.prepare(target="both",thickness=200)
        result = room.insert(raw)
        self.assertEqual(result["created"],2)
        self.assertEqual(result["rows"],["Внутри  12,00 м²","По осям  13,44 м²"])
        self.assertEqual(self.created[0].TextAlignmentPoint,(2000.,1615.625,0.))
        self.assertEqual(self.created[1].TextAlignmentPoint,(2000.,1384.375,0.))
        for text in self.created:
            text.GetBoundingBox.assert_called_once_with()
            text.Delete.assert_not_called()
        self.doc.EndUndoMark.assert_called_once_with()

    def test_preflight_bad_digest_or_oversize_never_starts_undo(self):
        with self.assertRaisesRegex(CadError,"высоту текста"):
            room.insert(self.prepare(height=1250,target="both",thickness=200))
        with self.assertRaisesRegex(CadError,"Обнови"):
            room.insert(dict(self.prepare(),digest="stale"))
        self.doc.StartUndoMark.assert_not_called()
        self.space.AddText.assert_not_called()

    def test_actual_font_metrics_can_reject_second_row_and_rollback_both(self):
        self.boxes = [((100,1590,0),(3300,1700,0)),((-10,1250,0),(3300,1400,0))]
        with self.assertRaisesRegex(CadError,"высоту текста"):
            room.insert(self.prepare(target="both",thickness=200))
        self.assertEqual(len(self.created),2)
        for text in self.created:
            text.Delete.assert_called_once_with()
        self.doc.EndUndoMark.assert_called_once_with()

    def test_all_four_label_corners_inside_but_center_crosses_a_niche(self):
        ring = [(0,0),(4000,0),(4000,3000),(2400,3000),
                (2400,1000),(1600,1000),(1600,3000),(0,3000)]
        with self.assertRaisesRegex(CadError,"высоту текста"):
            room._check_box(ring,(800,1100),(3000,1300))
