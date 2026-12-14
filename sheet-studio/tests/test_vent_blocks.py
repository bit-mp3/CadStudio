"""Existing DWG symbol library. All objects are local test doubles."""

import math
import unittest
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, patch

import autocad
import tgv_layers
import vent_blocks as library
from test_tgv_layers import Table


def entity(kind, **values):
    return SimpleNamespace(ObjectName="AcDb" + kind, Visible=True, Normal=(0, 0, 1), **values)


def definition(name, handle="2D9", items=None):
    if items is None:
        items = [entity("Line", StartPoint=(10, 20, 0), EndPoint=(110, 20, 0))]
    return SimpleNamespace(Name=name, Handle=handle, ObjectName="AcDbBlockTableRecord",
                           Count=len(items), IsLayout=False, IsXRef=False,
                           Origin=(10, 20, 0), Item=items.__getitem__)


class BlockLibraryTests(unittest.TestCase):
    def setUp(self):
        self.variables = dict(CVPORT=2, INSUNITS=4, UCSXDIR=(1, 0, 0), UCSYDIR=(0, 1, 0))
        self.raw = dict(document="123", name="Решётка (слева) 100", handle="2D9",
                        angle=-90, scale=1.5, air="supply")
        self.block = definition(self.raw["name"])
        layers = Table()
        layers.add(tgv_layers.EXHAUST).Handle = "A077"
        layers.add(tgv_layers.SUPPLY).Handle = "DB35"
        self.doc = SimpleNamespace(HWND=123, ReadOnly=False, Layers=layers,
                                   ActiveLayer=SimpleNamespace(Lock=False, Name="0"),
                                   PostCommand=Mock(), GetVariable=self.variables.__getitem__,
                                   Blocks=Table(self.block))
        self.enterContext(patch.object(autocad, "document", side_effect=lambda: nullcontext(self.doc)))

    def test_listing_excludes_internal_xref_layout_unreadable_empty_and_invalid(self):
        blocks = [self.block, definition("Анемостат", "ef1"), definition("Пустой", items=[])]
        for attr, value in (("IsLayout", True), ("IsXRef", True), ("ObjectName", "AcDbLine"),
                            ("Handle", "0"), ("Handle", "abc)")):
            b = definition("Скрытый " + str(len(blocks)))
            setattr(b, attr, value)
            blocks.append(b)
        for name in ("*U03", "*Paper_Space", "cst_ov_TEST", "x|A", "A$0$B", "a.DWG",
                     'X"\n(command)', " ", "c:\\x", "", "a" * 256):
            blocks.append(definition(name))
        self.doc.Blocks = Table(*blocks, SimpleNamespace(Name="Сбой"))
        self.assertEqual(library.listing({"document": "123"}), {
            "document": "123", "blocks": [{"name": "Анемостат", "handle": "EF1"},
                                          {"name": self.raw["name"], "handle": "2D9"}]})
        self.doc.PostCommand.assert_not_called()
        self.doc.Layers.Add.assert_not_called()

    def test_preview_uses_block_origin_and_scale_without_editing_dwg(self):
        child = definition("Дочерний", "BB")
        block = definition(self.raw["name"], items=[
            entity("Circle", Center=(10, 20, 0), Radius=4),
            entity("Arc", Center=(10, 20, 0), Radius=10, StartAngle=0, EndAngle=1.5*math.pi),
            entity("BlockReference", InsertionPoint=(30, 20, 0), Rotation=math.pi/2,
                   XScaleFactor=2, YScaleFactor=2, Name=child.Name),
            entity("Polyline", Coordinates=(10, 20, 20, 20, 10, 30), Closed=True,
                   GetBulge=(0, -1, 0).__getitem__)])
        self.doc.Blocks = Table(child, block)
        result = library.preview(self.raw)
        self.assertFalse(result["partial"])
        self.assertEqual(result["angle"], 270)
        self.assertEqual(result["circles"], [((0, 0), 6)])
        self.assertEqual(len(result["arcs"]), 3)
        self.assertTrue(all(0 < b - a <= math.pi for _, _, a, b in result["arcs"]))
        self.assertEqual(len(result["lines"]), 3)
        self.assertAlmostEqual(result["lines"][0][1][0], 30)
        self.assertAlmostEqual(result["lines"][0][1][1], 300)
        self.assertEqual(result["lines"][-1], ((0, 15), (0, 0)))
        self.doc.PostCommand.assert_not_called()
        self.doc.Layers.Add.assert_not_called()

    def test_partial_preview_is_bounded_and_never_mutates_drawing(self):
        self.block.Item = lambda i: entity("Text")
        result = library.preview(self.raw)
        self.assertTrue(result["partial"])
        self.assertFalse(result["lines"] or result["arcs"] or result["circles"])
        self.block.Count = library._MAX_ITEMS * 10
        self.block.Item = lambda i: entity("Line", StartPoint=(10, 20), EndPoint=(30, 20))
        partial = library.preview(self.raw)
        self.assertTrue(partial["partial"])
        self.assertEqual(len(partial["lines"]), library._MAX_ITEMS)
        self.doc.PostCommand.assert_not_called()

    def test_preview_traces_solid_boundary_and_limits_long_bulged_polylines(self):
        solid = entity("Solid", Coordinates=(10, 20, 0, 20, 20, 0, 10, 30, 0, 20, 30, 0))
        many = entity("Polyline", Coordinates=(10, 20, 20, 20, 20, 30),
                      Closed=True, GetBulge=lambda i: 2)
        self.doc.Blocks = Table(definition(self.raw["name"], items=[solid, many]))
        with patch.object(library, "_MAX_EDGES", 7):
            preview = library.preview(self.raw)
        self.assertTrue(preview["partial"])
        self.assertEqual(preview["lines"][1], ((15, 0), (15, 15)))
        self.assertEqual(len(preview["arcs"]), 2)
        self.assertEqual(len(preview["lines"]), 4)

    def test_slow_preview_stops_reading_entities_after_deadline(self):
        self.block.Count = 2
        self.block.Item = Mock(return_value=entity("Line", StartPoint=(10, 20), EndPoint=(30, 20)))
        with patch.object(library.time, "monotonic", side_effect=[0, 0, library._PREVIEW_SECONDS+1]):
            preview = library.preview(self.raw)
        self.assertTrue(preview["partial"])
        self.assertEqual(len(preview["lines"]), 1)
        self.block.Item.assert_called_once_with(0)

    def test_command_uses_handles_converts_to_world_and_preserves_clayer(self):
        self.assertEqual(library.insert(self.raw), {"started": True})
        self.doc.PostCommand.assert_called_once()
        command = self.doc.PostCommand.call_args.args[0]
        self.assertEqual(command.count("("), command.count(")"))
        self.assertEqual(command.count("\n"), 1)
        self.assertTrue(command.isascii())
        for part in ('(handent "2D9")', '(handent "DB35")', '(getpoint)', '(trans p 1 0)',
                     '1.500000', '4.712388', 'vla-InsertBlock', 'vla-get-HWND', 'tblsearch'):
            self.assertIn(part, command)
        self.assertNotIn(self.raw["name"], command)
        self.assertNotIn("CLAYER", command)
        self.assertEqual(self.doc.ActiveLayer.Name, "0")
        self.doc.Layers.Add.assert_not_called()

    def test_stale_selection_invalid_inputs_and_unsafe_layers_never_post(self):
        for key, value in (("handle", "aa"), ("name", "Другой"), ("handle", '1"))\n'),
                           ("document", "124"), ("document", None), ("scale", 0), ("scale", 101),
                           ("scale", True), ("scale", float("nan")), ("angle", float("inf")),
                           ("angle", "1.5"), ("angle", -361), ("air", "wrong")):
            with self.subTest(key=key, value=value), self.assertRaises(autocad.CadError):
                library.insert(dict(self.raw, **{key: value}))
        for obj, attr in ((self.block, "IsXRef"), (self.block, "IsLayout"), (self.doc, "ReadOnly"),
                          (self.doc.ActiveLayer, "Lock"), (self.doc.Layers.Item(tgv_layers.SUPPLY), "Freeze")):
            with patch.object(obj, attr, True), self.assertRaises(autocad.CadError):
                library.insert(self.raw)
        for key, value in (("CVPORT", 1), ("INSUNITS", 1), ("UCSXDIR", (0, 0, 1))):
            with patch.dict(self.variables, {key: value}), self.assertRaises(autocad.CadError):
                library.insert(self.raw)
        self.doc.PostCommand.assert_not_called()
        self.doc.Layers.Add.assert_not_called()

    def test_replacement_during_preparation_aborts_and_discards_only_new_layer(self):
        original = self.doc.Layers.Item(tgv_layers.SUPPLY)
        del self.doc.Layers.items[tgv_layers.EXHAUST]

        def add(name):
            self.block.Handle = "AA"
            layer = self.doc.Layers.add(name)
            layer.Handle = "FF"
            return layer

        self.doc.Layers.Add.side_effect = add
        with self.assertRaises(autocad.CadError):
            library.insert(self.raw)
        original.Delete.assert_not_called()
        self.doc.Layers.Item(tgv_layers.EXHAUST).Delete.assert_called_once()
        self.doc.PostCommand.assert_not_called()

    def test_invalid_handles_do_not_reach_generated_lisp(self):
        for args in (("1\n", "a", "a"), ("1", "a)", "a"), ("1", "a", "a\n"),
                     ("1", "a", "0"), ("1", "a", "a"*17)):
            with self.assertRaises(autocad.CadError):
                library._placement(*args, 1, 0)
