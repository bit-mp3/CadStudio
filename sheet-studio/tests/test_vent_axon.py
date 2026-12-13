"""Preview and insertion must use the same source objects and settings."""
from contextlib import nullcontext
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import autocad
import vent_axon
import vent_commands
import ventilation


class AxonWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.line = SimpleNamespace(Handle="AB", OwnerID=42, ObjectName="AcDbLine",
                                    StartPoint=(0., 0., 0.), EndPoint=(1800., 0., 0.))
        self.doc = SimpleNamespace(
            HWND=96, ModelSpace=SimpleNamespace(ObjectID=42),
            GetVariable={"CVPORT": 2, "INSUNITS": 4}.__getitem__,
            PickfirstSelectionSet=SimpleNamespace(Count=1, Item=[self.line].__getitem__),
            HandleToObject={"AB": self.line}.__getitem__)
        self.enterContext(patch.object(autocad, "document", return_value=nullcontext(self.doc)))
        self.queue = self.enterContext(patch.object(vent_commands, "queue_shape"))

    def prepare(self, origin="selection"):
        selection = (vent_axon.capture("96") if origin == "selection"
                     else ventilation.context("96", preview=True))
        raw = dict(origin=origin, base=json.loads(json.dumps(selection)), document="96",
                   options=dict(direction="auto", drop=2500))
        raw["digest"] = vent_axon.preview(raw)["digest"]
        return raw

    def test_auto_direction_finds_more_space_for_the_drops(self):
        routes = [[[-536,367,0],[-536,0,0],[577,0,0],[577,-1345,0]],
                  [[577,-478,0],[366,-478,0]]]
        plan = dict(origin="selection", base=dict(paths=routes))
        self.assertEqual(vent_axon.preview(plan)["direction"], "left")
        self.assertEqual(vent_axon.preview(dict(origin="example"))["direction"], "right")
        self.assertEqual(vent_axon.preview(dict(plan, options={"direction":"right"}))["direction"], "right")

    def test_reference_includes_all_nine_risers_and_plain_outlets(self):
        shape = vent_axon.preview(dict(origin="reference"))
        self.assertEqual(shape["stats"], dict(floors=6, routes=15, outlets=144, risers=9))
        self.assertEqual(len(shape["anchors"]), 9)
        self.assertEqual(len(shape["ports"]), 24)
        # Three triangle-only symbols per storey have no ellipse.
        self.assertEqual(len(shape["ellipses"]), 126)
        self.assertEqual(shape["direction"], "mixed")

    def test_thirteen_apartments_keep_all_sixteen_storeys_in_one_preview(self):
        anchors = [[i * 4500, 0, 0] for i in range(13)]
        paths = [[[x - 550, 350, 0], [x - 550, 0, 0], [x + 575, 0, 0],
                  [x + 575, -1345, 0]] for x, _, _ in anchors]
        paths.append([[575, -478, 0], [366, -478, 0]])
        data = dict(origin="selection", base=dict(paths=paths, anchorPoints=anchors),
                    options=dict(group=True, floors=16, pitch=3100, drop=2350,
                                 head=2200, lead=170, extraGap=1500, gapAfter=8))
        shape = vent_axon.preview(data)
        self.assertEqual(shape["stats"], dict(floors=16, routes=14, outlets=432, risers=13))
        self.assertEqual(len(shape["anchors"]), 13)
        self.assertEqual(len(shape["grillePoints"]), 27)
        self.assertEqual(len(shape["ellipses"]), 432)

    def test_auto_direction_keeps_offset_branch_clear_of_riser(self):
        paths = [[[-1150, 0, 0], [1340, 0, 0]], [[760, 0, 0], [760, -905, 0]]]
        base = dict(paths=paths, anchorPoint=[0, 0, 0])
        self.assertEqual(vent_axon.preview(dict(origin="selection", base=base))["direction"], "right")

    def test_bryansk_profile_keeps_the_tee_and_the_penultimate_connection(self):
        paths = [[[-1150,0,0],[1340,0,0]],[[760,0,0],[760,-905,0]]]
        base = dict(paths=paths, anchorPoint=[0,0,0])
        opts = dict(floors=16,pitch=4100,drop=2800,lead=200,head=2200,extraGap=1009,
                    gapAfter=8,spreadDrops=True,levelProfile="bryansk")
        shape = vent_axon.preview(dict(origin="selection",base=base,options=opts))
        lengths = [round(a[1]-b[1]) for a,b in shape["lines"]
                   if a[0]==b[0] and a[1]-b[1]>2000]
        self.assertEqual(lengths.count(2800),45)
        self.assertEqual(lengths.count(2500),3)
        self.assertEqual(len([1 for a,b in shape["axes"] if a[1]==b[1]]),16)
        self.assertEqual(len(shape["ellipses"]),48)
        self.assertTrue(all(pt[0]*end[0]>0 for pt,end in zip(shape["ports"],shape["grillePoints"])))

    def test_inserts_previewed_geometry_once(self):
        raw = self.prepare()
        preview = vent_axon.preview(raw)
        result = vent_axon.insert(raw)
        self.assertTrue(result["started"])
        self.assertEqual(result["stats"], preview["stats"])
        self.queue.assert_called_once_with(self.doc, "96", preview, "exhaust")

    def test_supply_placement(self):
        raw = self.prepare()
        raw["air"] = "supply"
        vent_axon.insert(raw)
        self.assertEqual(self.queue.call_args.args[-1], "supply")

    def test_changed_axis_or_selection_blocks_insert(self):
        raw = self.prepare()
        self.line.EndPoint = (1500., 0., 0.)
        with self.assertRaisesRegex(autocad.CadError, "геометрия изменилась"):
            vent_axon.insert(raw)
        self.doc.PickfirstSelectionSet.Count = 0
        with self.assertRaisesRegex(autocad.CadError, "Выдели"):
            vent_axon.insert(raw)
        self.queue.assert_not_called()

    def test_changed_dwg_or_settings_blocks_insert(self):
        raw = self.prepare()
        with self.assertRaisesRegex(autocad.CadError, "чертёж сменился"):
            vent_axon.insert(dict(raw, document="97"))
        with self.assertRaisesRegex(autocad.CadError, "Параметры"):
            vent_axon.insert(dict(raw, digest="stale"))
        raw["options"]["drop"] = 2000
        with self.assertRaisesRegex(autocad.CadError, "Параметры"):
            vent_axon.insert(raw)
        self.queue.assert_not_called()

    def test_last_trace_does_not_need_reselecting_hidden_axes(self):
        raw = self.prepare("last")
        self.doc.PickfirstSelectionSet.Count = 0
        self.line.Layer = "ТГВ - Исходные оси"
        self.assertTrue(vent_axon.insert(raw)["started"])
        self.line.OwnerID = 57
        with self.assertRaisesRegex(autocad.CadError, "исходные оси"):
            vent_axon.insert(raw)
        self.queue.assert_called_once()

    def test_last_trace_rechecks_coordinates_and_rejects_bad_handles(self):
        raw = self.prepare("last")
        self.line.EndPoint = (1700., 0., 0.)
        with self.assertRaisesRegex(autocad.CadError, "геометрия изменилась"):
            vent_axon.insert(raw)
        raw["base"]["handles"] = ["ZZ"]
        with self.assertRaisesRegex(autocad.CadError, "исходное выделение"):
            vent_axon.insert(raw)
        self.queue.assert_not_called()

