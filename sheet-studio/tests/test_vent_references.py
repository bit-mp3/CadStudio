"""Per-outlet references, including nested inserts and atomic failures."""

import math
import unittest
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, patch

import autocad
import tgv_layers
import vent_commands
import ventilation
from test_tgv_layers import Table
from test_vent_blocks import definition
from test_ventilation import axis


class Space:
    def __init__(self):
        self.items = []
        self.Origin = (0, 0, 0)
        self.IsXRef = False
        self.ObjectID = 42
        self.Delete = Mock()
        self.InsertBlock = Mock(side_effect=self.insert)

    @property
    def Count(self):
        return len(self.items)

    def Item(self, index):
        return self.items[index]

    def _add(self, kind, **values):
        item = SimpleNamespace(ObjectName="AcDb" + kind, Visible=True, Normal=(0, 0, 1),
                               Delete=Mock(), **values)
        self.items.append(item)
        return item

    def AddLine(self, start, end):
        return self._add("Line", StartPoint=start, EndPoint=end)

    def AddArc(self, center, radius, start, end):
        return self._add("Arc", Center=center, Radius=radius, StartAngle=start, EndAngle=end)

    def AddCircle(self, center, radius):
        return self._add("Circle", Center=center, Radius=radius)

    def insert(self, point, name, sx, sy, sz, angle):
        return self._add("BlockReference", InsertionPoint=point, Name=name, XScaleFactor=sx,
                         YScaleFactor=sy, ZScaleFactor=sz, Rotation=angle)


class OutletReferences(unittest.TestCase):
    def setUp(self):
        self.source = definition("Решётка (левая)", "ABA")
        self.other = definition("Клапан", "FF9")
        self.blocks = Table(self.source, self.other)
        self.blocks.Add.side_effect = self.new_block
        layers = Table()
        layers.add(tgv_layers.EXHAUST).Handle = "A077"
        layers.add(tgv_layers.SUPPLY).Handle = "DB35"
        variables = dict(CVPORT=2, INSUNITS=4, ANGBASE=0, ANGDIR=0,
                         UCSXDIR=(1, 0, 0), UCSYDIR=(0, 1, 0))
        self.model = Space()
        self.doc = SimpleNamespace(HWND=230, ReadOnly=False, ModelSpace=self.model,
                                   GetVariable=variables.__getitem__, Layers=layers,
                                   ActiveLayer=SimpleNamespace(Lock=False, Name="0"),
                                   Linetypes=Table(SimpleNamespace(Name=tgv_layers.AXIS_TYPE)),
                                   Blocks=self.blocks, StartUndoMark=Mock(), EndUndoMark=Mock(),
                                   PickfirstSelectionSet=SimpleNamespace(Count=1, Item=[axis()].__getitem__),
                                   PostCommand=Mock(), Regen=Mock())
        self.enterContext(patch.object(autocad, "array", side_effect=tuple))
        self.enterContext(patch.object(autocad, "document", side_effect=lambda: nullcontext(self.doc)))
        self.ends = {"0": dict(document="230", name=self.source.Name, handle="ABA", scale=1.5, angle=30),
                     "1": dict(document="230", name=self.other.Name, handle="FF9", scale=.5, angle=-90)}
        self.raw = dict(ventilation.context("230"), mode="outline", style="tgv", shape="round",
                        air="supply", width=75, height=0, tgv=dict(ends="both", endBlocks=self.ends))
        self.preset = dict(document="230", style="tgv", kind="assembly", action="insert",
                           mirror=True, angle=90, endBlocks=self.ends)

    def new_block(self, point, name):
        self.assembly = Space()
        self.assembly.Name = name
        self.blocks.items[name] = self.assembly
        return self.assembly

    def test_draw_uses_each_native_definition_at_its_own_endpoint(self):
        self.ends["0"]["point"] = (9999, 0, 0)
        result = ventilation.draw(self.raw)
        self.assertEqual(result["created"], self.model.Count)
        self.assertEqual(self.model.InsertBlock.call_count, 2)
        left, right = self.model.items[-2:]
        self.assertEqual((left.Name, left.InsertionPoint), (self.source.Name, (0, 0, 10)))
        self.assertEqual((right.Name, right.InsertionPoint), (self.other.Name, (1000, 0, 10)))
        self.assertAlmostEqual(left.Rotation, math.radians(210))
        self.assertAlmostEqual(right.Rotation, math.radians(270))
        self.assertEqual((left.XScaleFactor, left.YScaleFactor, left.ZScaleFactor), (1.5,)*3)
        self.assertEqual((right.XScaleFactor, right.YScaleFactor, right.ZScaleFactor), (.5,)*3)
        self.assertEqual({left.Layer, right.Layer}, {tgv_layers.SUPPLY})
        self.blocks.Add.assert_not_called()
        self.doc.EndUndoMark.assert_called_once()

    def test_another_document_replaced_handle_xref_and_path_fail_before_edits(self):
        for changes in (dict(document="231"), dict(handle="ABC"), dict(name="../x.dwg"),
                        dict(name="X.DWG"), dict(name="X|Клапан"), dict(scale=0)):
            with self.subTest(changes=changes), patch.dict(self.ends["0"], changes):
                with self.assertRaises((autocad.CadError, ValueError)):
                    ventilation.draw(self.raw)
                with self.assertRaises((autocad.CadError, ValueError)):
                    vent_commands.start(self.preset)
        self.other.IsXRef = True
        with self.assertRaises(autocad.CadError):
            ventilation.draw(self.raw)
        with self.assertRaises(autocad.CadError):
            vent_commands.start(self.preset)
        self.doc.StartUndoMark.assert_not_called()
        self.blocks.Add.assert_not_called()
        self.doc.PostCommand.assert_not_called()

    def test_replacement_during_drawing_aborts_and_removes_all_new_entities(self):
        def replace(*args):
            self.other.Handle = "AA"
            return self.model.insert(*args)

        self.model.InsertBlock.side_effect = replace
        with self.assertRaises(autocad.CadError):
            ventilation.draw(self.raw)
        self.model.InsertBlock.assert_called_once()
        for item in self.model.items:
            item.Delete.assert_called_once()
        self.doc.EndUndoMark.assert_called_once()

    def test_wrong_inserted_scale_rolls_back_the_reference_itself(self):
        def unexpected(*args):
            item = self.model.insert(*args)
            item.YScaleFactor = 10
            return item

        self.model.InsertBlock.side_effect = unexpected
        with self.assertRaises(autocad.CadError):
            ventilation.draw(self.raw)
        self.model.InsertBlock.assert_called_once()
        for item in self.model.items:
            item.Delete.assert_called_once()

    def test_assembly_reuse_and_local_reference_geometry(self):
        vent_commands.start(self.preset)
        original = self.assembly
        first, second = original.items[-2:]
        self.assertEqual((first.Name, first.Layer), (self.source.Name, tgv_layers.EXHAUST))
        self.assertEqual((second.Name, second.Layer), (self.other.Name, tgv_layers.EXHAUST))
        self.assertEqual(first.InsertionPoint, (536, 367, 0))
        self.assertAlmostEqual(first.Rotation, math.radians(120))
        command = self.doc.PostCommand.call_args.args[0]
        self.assertIn('"90d"', command)
        self.assertNotIn(self.source.Name, command)
        self.model.InsertBlock.assert_not_called()
        vent_commands.start(self.preset)
        self.blocks.Add.assert_called_once()
        self.ends["0"]["scale"] = 2
        vent_commands.start(self.preset)
        self.assertNotEqual(original.Name, self.assembly.Name)
        self.assertEqual(self.assembly.items[-2].XScaleFactor, 2)
        self.ends["0"]["scale"] = 1.5
        first.Rotation += .5
        with self.assertRaises(autocad.CadError):
            vent_commands.start(self.preset)
        original.Delete.assert_not_called()
        self.assertEqual(self.doc.PostCommand.call_count, 3)

    def test_failed_nested_insert_removes_new_definition_and_never_posts(self):
        def new_broken_block(*args):
            block = self.new_block(*args)
            block.InsertBlock.side_effect = RuntimeError("failed")
            return block

        self.blocks.Add.side_effect = new_broken_block
        with self.assertRaises(autocad.CadError):
            vent_commands.start(self.preset)
        self.assembly.Delete.assert_called_once()
        self.doc.PostCommand.assert_not_called()
        self.assertIs(self.blocks.Item(self.source.Name), self.source)

    def test_command_failure_does_not_remove_a_reused_assembly(self):
        vent_commands.start(self.preset)
        self.doc.PostCommand.side_effect = RuntimeError("busy")
        with self.assertRaises(autocad.CadError):
            vent_commands.start(self.preset)
        self.assembly.Delete.assert_not_called()
