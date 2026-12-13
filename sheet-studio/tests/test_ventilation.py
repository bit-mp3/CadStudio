"""Straight duct placement in a fake model space. No AutoCAD process required."""
import math
import unittest
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, patch

import autocad
import ventilation
import tgv_layers
from test_tgv_layers import Table


def axis(handle="AB", start=(0, 0, 10), end=(1000, 0, 10)):
    return SimpleNamespace(Handle=handle, ObjectName="AcDbLine", OwnerID=42, StartPoint=start, EndPoint=end)


def polyline(handle="C1", vertices=(0, 0, 1500, 0, 1500, 1000), elevation=8):
    return SimpleNamespace(Handle=handle, ObjectName="AcDbPolyline", OwnerID=42, Closed=False,
                           Normal=(0, 0, 1), Coordinates=vertices, Elevation=elevation,
                           GetBulge=Mock(return_value=0))


class VentilationTests(unittest.TestCase):
    def setUp(self):
        self.axes = [axis()]
        self.created = []
        self.variables = {"INSUNITS": 4, "CVPORT": 2}
        self.space = SimpleNamespace(ObjectID=42, AddLine=Mock(side_effect=self.add_line),
                                     AddArc=Mock(side_effect=self.add_arc),
                                     AddText=Mock(side_effect=self.add_text))
        self.active = SimpleNamespace(HWND=230)
        self.doc = SimpleNamespace(
            ModelSpace=self.space, ReadOnly=False, HWND=230, GetVariable=self.variables.__getitem__, Layers=Table(),
            Application=SimpleNamespace(ActiveDocument=self.active), ActiveLayer=SimpleNamespace(Lock=False),
            StartUndoMark=Mock(), EndUndoMark=Mock(), Regen=Mock())
        self.select(self.axes)
        self.enterContext(patch.object(autocad, "document", side_effect=lambda: nullcontext(self.doc)))
        self.enterContext(patch.object(autocad, "array", side_effect=tuple))

    def select(self, items):
        self.doc.PickfirstSelectionSet = SimpleNamespace(Count=len(items), Item=items.__getitem__)

    def add_line(self, start, end):
        entity = SimpleNamespace(StartPoint=start, EndPoint=end, Delete=Mock())
        self.created.append(entity)
        return entity

    def add_arc(self, center, radius, start, end):
        entity = SimpleNamespace(Center=center, Radius=radius, StartAngle=start, EndAngle=end, Delete=Mock())
        self.created.append(entity)
        return entity

    def add_text(self, text, point, height):
        entity = SimpleNamespace(TextString=text, InsertionPoint=point, Height=height, Delete=Mock(), Update=Mock())
        self.created.append(entity)
        return entity

    def request(self, **params):
        return {**ventilation.context("230"), "mode": "both", "shape": "round", "width": 250,
                "height": 0, "flow": 800.0, "system": "П1", "textHeight": 35, **params}

    def rejected(self, action):
        with self.assertRaises(autocad.CadError):
            action()
        self.doc.StartUndoMark.assert_not_called()
        self.assertFalse(self.created)

    def test_round_both_nonzero_elevation_and_undo(self):
        original = vars(self.axes[0]).copy()
        context = self.request()
        self.assertEqual((context["count"], context["length"], context["handles"]), (1, 1000, ["AB"]))
        self.assertTrue(context["geometry"])
        result = ventilation.draw(context)
        self.assertEqual(result, {"created": 3, "count": 1, "length": 1000, "label": "П1  Ø250  800 м³/ч"})
        first, second, text = self.created
        self.assertEqual({e.Layer for e in self.created}, {tgv_layers.EXHAUST})
        self.assertEqual(set(self.doc.Layers.items),{tgv_layers.EXHAUST,tgv_layers.SUPPLY})
        self.assertEqual({first.StartPoint, second.StartPoint}, {(0, -125, 10), (0, 125, 10)})
        self.assertEqual({first.EndPoint, second.EndPoint}, {(1000, -125, 10), (1000, 125, 10)})
        self.assertEqual(text.Alignment, 13)
        self.assertEqual(text.Height, 35)
        self.assertAlmostEqual(text.Rotation, 0)
        self.assertEqual(text.TextAlignmentPoint[::2], (500, 10))
        self.assertGreater(text.TextAlignmentPoint[1], 125)
        self.assertEqual(text.TextString, result["label"])
        self.assertEqual(vars(self.axes[0]), original)
        self.doc.StartUndoMark.assert_called_once_with()
        self.doc.EndUndoMark.assert_called_once_with()

    def test_reversed_diagonal_and_vertical_readable_labels(self):
        self.select([axis("AA", (300, 400, 0), (0, 0, 0)), axis("B", (50, 900, 2), (50, 100, 2))])
        result = ventilation.draw(self.request(shape="rect", width=400, height=200, mode="label", flow=45.5))
        self.assertEqual(result["length"], 1300)
        self.assertEqual(result["created"], 2)
        self.assertEqual(result["label"], "П1  400×200  45,5 м³/ч")
        self.space.AddLine.assert_not_called()
        first, second = self.created
        self.assertAlmostEqual(first.Rotation, math.atan2(4, 3))
        x, y, z = first.TextAlignmentPoint
        self.assertAlmostEqual((x - 150) * .6 + (y - 200) * .8, 0)
        self.assertGreater((y - 200) * .6 - (x - 150) * .8, 200)
        self.assertEqual(z, 0)
        self.assertAlmostEqual(second.Rotation, math.pi / 2)
        self.assertLess(second.TextAlignmentPoint[0], -150)

    def test_infer_supply_from_guide_but_allow_override(self):
        self.axes[0].Layer = tgv_layers.SUPPLY.lower()
        request = self.request()
        self.assertEqual(request["air"], "supply")
        ventilation.draw(request)
        self.assertEqual({obj.Layer for obj in self.created}, {tgv_layers.SUPPLY})
        self.created.clear()
        ventilation.draw(dict(request, air="exhaust"))
        self.assertEqual({obj.Layer for obj in self.created}, {tgv_layers.EXHAUST})
        self.assertEqual(self.axes[0].Layer, tgv_layers.SUPPLY.lower())

    def test_outline_preserves_selection_order_independence_and_uses_width(self):
        self.variables["INSUNITS"] = 0
        axes = [axis("A"), axis("B", (0, 0, 7), (300, -400, 7))]
        self.select(axes)
        raw = self.request(mode="outline", shape="rect", width=400, height=150)
        self.select(axes[::-1])
        result = ventilation.draw(raw)
        self.assertEqual((result["created"], result["count"], result["length"]), (4, 2, 1500))
        self.space.AddText.assert_not_called()
        for line in self.created:
            x, y, z = line.StartPoint
            self.assertAlmostEqual(math.hypot(x, y), 200)
            if z == 7:
                self.assertAlmostEqual(x * 300 - y * 400, 0)
                self.assertEqual(line.EndPoint, (x + 300, y - 400, 7))

    def test_changed_geometry_same_handles_and_length_is_rejected(self):
        request = self.request()
        self.axes[0].StartPoint, self.axes[0].EndPoint = (1, 1, 10), (1001, 1, 10)
        self.rejected(lambda: ventilation.draw(request))
        self.select([axis("B")])
        self.rejected(lambda: ventilation.draw(request))

    def test_selection_validation(self):
        circle = axis()
        circle.ObjectName = "AcDbCircle"
        other = axis("BB")
        other.OwnerID = 55
        for items in ([], [circle], [axis(), other], [axis(), axis()], [axis(end=(0, 0, 10))],
                      [axis(end=(1000, 0, 11))], [axis(end=(float("nan"), 1, 10))],
                      [axis(str(i)) for i in range(201)]):
            self.select(items)
            self.rejected(lambda: ventilation.context("230"))
        self.select([axis(str(i)) for i in range(200)])
        self.assertEqual(ventilation.context("230")["count"], 200)

    def test_drawing_and_unit_guards(self):
        request = self.request()
        self.rejected(lambda: ventilation.context("231"))
        for variable, value in [("INSUNITS", 1), ("INSUNITS", 6), ("CVPORT", 1)]:
            with patch.dict(self.variables, {variable: value}):
                self.rejected(lambda: ventilation.context("230"))
                self.rejected(lambda: ventilation.draw(request))
        self.doc.ReadOnly = True
        self.rejected(lambda: ventilation.draw(request))
        self.doc.ReadOnly = False
        self.doc.ActiveLayer.Lock = True
        self.rejected(lambda: ventilation.draw(request))

    def test_invalid_parameters(self):
        request = self.request()
        for key, values in {
            "air": ["supply ", "other", None],
            "mode": ["", "erase"], "shape": ["oval", None], "width": [True, 0, -1, 25.5],
            "height": [10, False], "flow": [0, -1, float("inf")], "textHeight": [0, float("nan")],
            "system": ["", "   ", "А" * 33, "П1\nВ2", "%%C", "%<obj>%"],
            "document": ["", "251", None], "geometry": [None, "", 4],
            "handles": [[], ["A", "A"], "AB", [1]],
        }.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    self.rejected(lambda: ventilation.draw({**request, key: value}))
        self.rejected(lambda: ventilation.draw({**request, "shape": "rect"}))

    def test_rollback_on_partial_create(self):
        self.space.AddText.side_effect = RuntimeError("COM error")
        with self.assertRaises(autocad.CadError):
            ventilation.draw(self.request())
        self.assertEqual(len(self.created), 2)
        for item in self.created:
            item.Delete.assert_called_once_with()
        self.doc.EndUndoMark.assert_called_once_with()

    def test_refused_read_or_undo_start_writes_nothing(self):
        with patch.object(self.doc.PickfirstSelectionSet, "Item", side_effect=RuntimeError("busy")):
            self.rejected(lambda: ventilation.context("230"))
        self.doc.StartUndoMark.side_effect = RuntimeError("busy")
        with self.assertRaises(autocad.CadError):
            ventilation.draw(self.request())
        self.assertFalse(self.created)
        self.doc.EndUndoMark.assert_not_called()

    def test_moved_axis_during_creation_is_not_changed_back(self):
        self.doc.Regen.side_effect = lambda _: setattr(self.axes[0], "EndPoint", (900, 0, 10))
        with self.assertRaises(autocad.CadError):
            ventilation.draw(self.request())
        self.assertEqual(self.axes[0].EndPoint, (900, 0, 10))
        for item in self.created:
            item.Delete.assert_called_once_with()
        self.doc.EndUndoMark.assert_called_once_with()

    def test_rollback_on_document_switch_during_regen(self):
        self.doc.Regen.side_effect = lambda _: setattr(self.active, "HWND", 300)
        with self.assertRaises(autocad.CadError):
            ventilation.draw(self.request())
        for item in self.created:
            item.Delete.assert_called_once_with()
        self.doc.EndUndoMark.assert_called_once_with()

    def test_rollback_reports_partial_failure_and_continues(self):
        def fail(_):
            self.created[1].Delete.side_effect = RuntimeError("cannot remove")
            raise RuntimeError("COM error")

        self.doc.Regen.side_effect = fail
        with self.assertRaisesRegex(autocad.CadError, "откат"):
            ventilation.draw(self.request())
        for item in self.created:
            item.Delete.assert_called_once_with()
        self.doc.EndUndoMark.assert_called_once_with()

    def test_polyline_bend_and_one_label_at_longest_run(self):
        path = polyline()
        self.select([path])
        request = self.request(air="supply")
        self.assertEqual((request["count"], request["routes"], request["length"]), (2, 1, 2500))
        result = ventilation.draw(request)
        self.assertEqual({o.Layer for o in self.created}, {tgv_layers.SUPPLY})
        self.assertEqual((result["count"], result["routes"], result["bends"], result["created"]), (2, 1, 1, 7))
        self.assertAlmostEqual(result["length"], 2000 + 125 * math.pi)
        self.assertEqual(sorted(x.Radius for x in self.created if hasattr(x, "Radius")), [125, 375])
        self.assertEqual(self.space.AddText.call_count, 1)
        self.assertAlmostEqual(self.created[-1].TextAlignmentPoint[0], 625)
        self.assertGreater(self.created[-1].TextAlignmentPoint[1], 125)
        self.assertEqual(self.created[-1].TextAlignmentPoint[2], 8)
        self.assertEqual(path.Coordinates, (0, 0, 1500, 0, 1500, 1000))

    def test_label_only_custom_radius_mixed_with_straight_axis(self):
        self.select([polyline(), axis()])
        result = ventilation.draw(self.request(mode="label", radius=350))
        self.assertEqual((result["count"], result["routes"], result["created"]), (3, 2, 2))
        self.assertAlmostEqual(result["length"], 2800 + 175 * math.pi)
        self.assertAlmostEqual(self.created[0].TextAlignmentPoint[0], 575)
        self.space.AddArc.assert_not_called()
        self.space.AddLine.assert_not_called()

    def test_outline_without_flow_or_labels(self):
        self.select([polyline()])
        request = self.request(flow=None, mode="outline")
        for mode in ("label", "both"):
            self.rejected(lambda: ventilation.draw({**request, "mode": mode}))
        del request["system"], request["textHeight"]
        result = ventilation.draw(request)
        self.assertEqual(result["created"], 6)
        self.assertEqual(result["label"], "")
        self.space.AddText.assert_not_called()

    def test_invalid_polyline_prevents_read(self):
        for fields in ({"Closed": True}, {"Normal": (0, 0, -1)}, {"Normal": (0, 1, 0)},
                       {"Coordinates": (0, 0, 0, 0)}, {"Coordinates": (0, 0, 1)},
                       {"Elevation": float("inf")}, {"GetBulge": lambda i: 0.1 if i == 1 else 0}):
            route = polyline()
            vars(route).update(fields)
            self.select([route])
            with self.subTest(fields=fields):
                self.rejected(lambda: ventilation.context("230"))

    def test_changed_polyline_interior_vertex_or_elevation_rejects_draw(self):
        for fields in ({"Coordinates": (0, 0, 0, 1000, 1500, 1000)}, {"Elevation": 25},
                       {"GetBulge": lambda i: -0.25}):
            route = polyline()
            self.select([route])
            request = self.request()
            vars(route).update(fields)
            self.rejected(lambda: ventilation.draw(request))

    def test_maximum_is_total_links_not_number_of_routes(self):
        route = polyline(vertices=tuple(v for x in range(201) for v in (x, 0)))
        self.select([route])
        self.assertEqual(ventilation.context("230")["count"], 200)
        self.select([axis(), route])
        self.rejected(lambda: ventilation.context("230"))

    def test_bad_radius_and_short_link_prevent_even_first_line(self):
        self.select([axis(), polyline()])
        for radius in (100, 125, -1, 2000):
            self.rejected(lambda: ventilation.draw(self.request(radius=radius)))

    def test_arc_failure_rolls_back_wall_lines(self):
        self.select([polyline()])
        self.space.AddArc.side_effect = RuntimeError("arc creation failed")
        with self.assertRaises(autocad.CadError):
            ventilation.draw(self.request())
        self.assertTrue(self.created)
        for obj in self.created:
            obj.Delete.assert_called_once_with()
        self.doc.EndUndoMark.assert_called_once_with()

    def test_disabled_target_layer_prevents_writes(self):
        request = self.request()
        self.doc.ActiveLayer.LayerOn = False
        self.rejected(lambda: ventilation.draw(request))
        self.doc.ActiveLayer.LayerOn = True
        self.doc.ActiveLayer.Freeze = True
        self.rejected(lambda: ventilation.draw(request))

    def test_layer_change_during_polyline_rolls_back_every_new_object(self):
        self.doc.ActiveLayer.Name = "ОВ"
        self.select([polyline()])
        self.doc.Regen.side_effect = lambda _: setattr(self.doc.ActiveLayer, "Name", "ВК")
        with self.assertRaisesRegex(autocad.CadError, "слой"):
            ventilation.draw(self.request())
        self.assertEqual(len(self.created), 7)
        for obj in self.created:
            obj.Delete.assert_called_once_with()
        self.doc.EndUndoMark.assert_called_once_with()
