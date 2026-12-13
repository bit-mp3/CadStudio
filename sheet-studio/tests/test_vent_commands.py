import math
import unittest
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, patch

import autocad
import tgv_layers
from test_tgv_layers import Table
import ventilation
import vent_commands
from vent_symbols import symbol


class VentNodeTests(unittest.TestCase):
    def setUp(self):
        self.variables = dict(CVPORT=2, INSUNITS=4, ANGBASE=0, ANGDIR=0,
                              UCSXDIR=(1, 0, 0), UCSYDIR=(0, 1, 0))
        self.raw = dict(action="insert", document="479", kind="assembly")
        self.block = Mock(Count=56)
        layers = Table()
        layers.add(tgv_layers.EXHAUST).Handle = "A077"
        layers.add(tgv_layers.SUPPLY).Handle = "DB35"
        self.doc = SimpleNamespace(HWND=479, ReadOnly=False, Layers=layers, Linetypes=Table(),
                                   ActiveLayer=SimpleNamespace(Lock=False),
                                   PostCommand=Mock(), GetVariable=self.variables.__getitem__,
                                   Blocks=Mock(Add=Mock(return_value=self.block)))
        self.enterContext(patch.object(autocad, "array", side_effect=tuple))
        self.enterContext(patch.object(autocad, "document", side_effect=lambda: nullcontext(self.doc)))
        self.enterContext(patch.object(autocad, "get_item", return_value=None))

    def test_reference_has_ports_elbows_and_open_tee(self):
        data = symbol(self.raw)
        self.assertEqual(len(data["lines"]), 52)
        self.assertEqual(len(data["arcs"]), 4)
        self.assertIn(((-200, -150, 0), (-200, 150, 0)), data["lines"])
        self.assertEqual({a[1] for a in data["arcs"]}, {37.5, 112.5})
        self.assertTrue(all(math.isclose((b-a) % math.tau, math.pi / 2) for _, _, a, b in data["arcs"]))
        # The branch points towards -X. Only the far wall is continuous.
        self.assertIn(((342.5, -442.5, 0), (537.5, -442.5, 0)), data["lines"])
        self.assertNotIn(((537.5, -442.5, 0), (537.5, -517.5, 0)), data["lines"])

    def test_mirror_preserves_sweeps_and_length(self):
        a, b = symbol(self.raw), symbol(dict(self.raw, mirror=True))
        for (c1, r1, a1, b1), (c2, r2, a2, b2) in zip(a["arcs"], b["arcs"]):
            self.assertEqual((-c1[0], *c1[1:]), c2)
            self.assertEqual(r1, r2)
            self.assertAlmostEqual((b1-a1) % math.tau, (b2-a2) % math.tau)
        for (p, q), (u, v) in zip(a["lines"], b["lines"]):
            self.assertEqual(((-p[0], *p[1:]), (-q[0], *q[1:])), (u, v))

    def test_variants(self):
        for kind, count in (("unit", 6), ("shaft", 6), ("end", 4)):
            data = symbol({"kind": kind, "boxWidth": 550, "boxDepth": 600, "angle": 180})
            self.assertEqual(len(data["lines"]), count)
            self.assertEqual(data["arcs"], [])
            self.assertEqual(data["angle"], 180)

    def test_controlled_command_only(self):
        for changes in (dict(angle="90\n_Erase"), dict(kind="command"), dict(duct=0),
                        dict(duct=350), dict(mirror="false"), dict(boxWidth=True),
                        dict(action="arbitrary"), dict(terminal=500), dict(document="123")):
            with self.assertRaises((ValueError, autocad.CadError)):
                vent_commands.start(dict(self.raw, **changes))
        self.doc.Blocks.Add.assert_not_called()
        self.doc.PostCommand.assert_not_called()

    def test_insert_requests_a_point_at_one_to_one(self):
        self.variables["ANGBASE"] = math.pi / 2
        vent_commands.start(dict(self.raw, angle=180))
        command = self.doc.PostCommand.call_args.args[0]
        self.assertRegex(command, r'"CST_OV_ASSEMBLY_[0-9A-F]{16}"')
        self.assertIn('(command "_.-INSERT" b "_Scale" 1 "_Rotate" "90d" pause)', command)
        self.assertIn('(handent "A077")', command)
        self.assertNotIn("CLAYER", command)
        self.assertEqual(self.block.AddLine.return_value.Layer, tgv_layers.EXHAUST)
        self.assertEqual(self.block.AddArc.return_value.Layer, tgv_layers.EXHAUST)
        self.assertEqual(self.block.AddLine.call_count, 52)
        self.assertEqual(self.block.AddArc.call_count, 4)
        self.block.Delete.assert_not_called()

    def test_bad_plane_or_busy_layer_prevents_command(self):
        self.variables["UCSYDIR"] = (0, 0, 1)
        with self.assertRaisesRegex(autocad.CadError, "ПСК"):
            vent_commands.start(self.raw)
        self.doc.Blocks.Add.assert_not_called()
        self.variables["UCSYDIR"] = (0, 1, 0)
        self.doc.ActiveLayer.Lock = True
        with self.assertRaises(autocad.CadError):
            vent_commands.start(dict(self.raw, action="path"))
        self.doc.PostCommand.assert_not_called()
        self.doc.ActiveLayer.Lock = False
        vent_commands.start(dict(self.raw, action="path"))
        command = self.doc.PostCommand.call_args.args[0]
        self.assertIn('(command "_.PLINE")', command)
        self.assertIn('(handent "A077")', command)
        self.assertNotIn('CLAYER', command)
        self.assertIn('LWPOLYLINE', command)

    def test_opt_in_guides_do_not_change_active_layer_or_touch_printing_layers(self):
        target = self.doc.Layers.add(tgv_layers.GUIDES)
        target.Handle = "AB12"
        request = dict(self.raw, action="path", guides=True)
        with self.assertRaises(autocad.CadError):
            vent_commands.start(request)
        self.doc.PostCommand.assert_not_called()
        target.Plottable = target.LayerOn = False
        vent_commands.start(request)
        self.assertTrue(target.LayerOn)
        command = self.doc.PostCommand.call_args.args[0]
        self.assertIn('(handent "AB12")', command)
        self.assertNotIn('CLAYER', command)
        self.doc.ActiveLayer.Name = "0"
        self.doc.Regen = Mock()
        self.assertFalse(vent_commands.start(dict(request,action="toggle-guides"))["visible"])
        self.doc.PostCommand.side_effect = RuntimeError()
        with self.assertRaises(autocad.CadError):
            vent_commands.start(request)
        self.assertFalse(target.LayerOn)

    def test_new_guide_layer_has_no_plotting(self):
        added = []
        layer = tgv_layers.guide_layer(self.doc, added)
        self.assertEqual(added, [layer])
        self.assertEqual(layer.Name, "Вентиляция - Оси")
        self.assertFalse(layer.Plottable)
        self.assertIs(layer, tgv_layers.guide_layer(self.doc))

    def test_supply_and_exhaust_have_separate_plain_definitions_and_reference_layers(self):
        names = set()
        for air, handle in (("supply","DB35"), ("exhaust","A077")):
            vent_commands.start(dict(self.raw, air=air))
            command = self.doc.PostCommand.call_args.args[0]
            self.assertIn(f'(handent "{handle}")', command)
            self.assertIn('(not (eq n p))',command)
            self.assertIn('(= b (cdr (assoc 2 d)))',command)
            self.assertTrue(command.isascii())
            self.assertEqual(command.count("\n"),1)
            self.assertEqual(self.block.AddLine.return_value.Layer,tgv_layers.system(air))
            names.add(self.doc.Blocks.Add.call_args.args[1])
        self.assertEqual(len(names), 2)

    def test_placement_never_interpolates_raw_names_or_commands(self):
        name = "CST_OV_PAIR_0000000000AA0000"
        for args in (("ZZ",), ('12")',),("01", "not a block", "0"),
                     ("01", name, "90\n_Erase"), ("01", name+"\n", "90")):
            with self.assertRaises(autocad.CadError):
                vent_commands._placement(*args)
        for action in ("insert","path"):
            with self.assertRaises(autocad.CadError):
                vent_commands.start(dict(self.raw, action=action,air="supply\n"))
        self.doc.PostCommand.assert_not_called()
        self.doc.Blocks.Add.assert_not_called()

    def test_error_before_post_drops_only_new_definition(self):
        self.block.AddArc.side_effect = RuntimeError("cad")
        with self.assertRaises(autocad.CadError):
            vent_commands.start(self.raw)
        self.doc.PostCommand.assert_not_called()
        self.block.Delete.assert_called_once_with()

    def test_geometry_edited_with_same_count(self):
        data = symbol({"kind": "unit"})
        lines = [SimpleNamespace(Layer="0", Visible=True, ObjectName="AcDbLine",
                                 StartPoint=a, EndPoint=b) for a, b in data["lines"]]
        block = SimpleNamespace(Item=lines.__getitem__, Count=6, IsXRef=False, Units=4, Origin=(0, 0, 0))
        self.assertTrue(vent_commands._matches(block, data, 4))
        lines[2].StartPoint = (20, 40, 0)
        self.assertFalse(vent_commands._matches(block, data, 4))

    def test_reversed_duplicate_axes_rejected(self):
        axis = ((0, 0, 0), (100, 0, 0))
        with self.assertRaisesRegex(autocad.CadError, "совпадают"):
            ventilation._plan([("A", "AcDbPolyline", axis), ("B", "AcDbLine", axis[::-1])], 75, None)

