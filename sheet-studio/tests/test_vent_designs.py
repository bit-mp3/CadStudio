import math
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import autocad
import axon_selection
import tgv_style
import vent_commands
import ventilation
from test_axon_selection import entities, make_block, model
from vent_symbols import symbol


PROFILES = {
    "plain": ("unit", "shaft", "end", "assembly"),
    "tgv": ("unit", "shaft", "end", "wall", "pair", "assembly"),
}
SIZES = dict(boxWidth=501, boxDepth=383, wallWidth=147, wallLength=613,
             terminal=230, duct=90)


def variants(**options):
    return [symbol(dict(options, design=i)) for i in range(5)]


def bounds(lines):
    axes = list(zip(*(p for line in lines for p in line)))
    return tuple((min(components), max(components)) for components in axes)


class VentDesignTests(unittest.TestCase):
    def test_strict_design_id(self):
        for value in (True, False, 2.0, "4", None, [], {}, -1, 5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                symbol(dict(kind="unit", design=value))

    def test_default_and_four_alternatives_preserve_bounds_and_connections(self):
        for style, kinds in PROFILES.items():
            for kind in kinds:
                for size in ({}, SIZES):
                    for angle, mirror in ((0, False), (90, True), (180, False), (270, True)):
                        opts = dict(size, style=style, kind=kind, angle=angle, mirror=mirror)
                        with self.subTest(**opts):
                            base = symbol(opts)
                            shapes = variants(**opts)
                            self.assertEqual(shapes[0], base)
                            # Comparing undirected segments ignores changes of order only.
                            self.assertEqual(len({frozenset(map(frozenset, s["lines"]))
                                                  for s in shapes}), 5)
                            original = base["lines"]
                            for shape in shapes:
                                self.assertEqual({**shape, "lines": original}, base)
                                lines = shape["lines"]
                                self.assertEqual(bounds(lines), bounds(original))
                                self.assertTrue(all(a != b for a,b in lines))
                                if kind in ("pair", "assembly", "unit", "shaft"):
                                    self.assertEqual(lines[:4], original[:4])
                                    split = len(lines) - len(original[6:])
                                    self.assertEqual(lines[split:], original[6:])
                                    self.assertEqual(bounds(lines[:split]), bounds(original[:4]))
                                if kind == "wall":
                                    self.assertEqual(lines[:7], original)
                                    self.assertEqual(bounds(lines[:4] + lines[7:]),
                                                     bounds(original[:4]))

    def test_mirror_and_reverse_outlet_remain_visible(self):
        for kind in PROFILES["tgv"]:
            for design, shape in enumerate(variants(kind=kind, style="tgv", **SIZES)):
                opts = dict(SIZES, kind=kind, style="tgv", design=design)
                with self.subTest(**opts):
                    # The strokes on the ducts use a fixed plan angle. Check the
                    # mirrored unit here, and route invariance in the test above.
                    count = len(symbol(dict(opts, kind="unit"))["lines"]) if kind in (
                        "pair", "assembly") else len(shape["lines"])
                    mirrored = symbol(dict(opts, mirror=True))["lines"][:count]
                    reflected = [tuple((-x,y,z) for x,y,z in edge) for edge in shape["lines"][:count]]
                    self.assertEqual(set(map(frozenset, mirrored)),
                                     set(map(frozenset, reflected)))
                    if kind in ("wall", "end"):
                        flipped = symbol(dict(opts, reverseEnds=[0]))
                        self.assertEqual(flipped["grilles"], shape["grilles"])
                        self.assertNotEqual(set(map(frozenset, flipped["lines"])),
                                            set(map(frozenset, shape["lines"])))

    def test_preview_segments_reach_block_definition_without_extra_layers(self):
        self.enterContext(patch.object(autocad, "array", side_effect=tuple))
        self.enterContext(patch.object(autocad, "get_item", return_value=None))
        layers = ("V", "Axis")
        for style, kinds in PROFILES.items():
            for kind in kinds:
                names = set()
                for design, shape in enumerate(variants(style=style, kind=kind, thin=True)):
                    with self.subTest(kind=kind, style=style, design=design):
                        records = list(tgv_style.records(shape, layers))
                        block = Mock(Count=len(records))
                        doc = SimpleNamespace(Blocks=Mock(Add=Mock(return_value=block)))
                        name, created = vent_commands._define(doc, shape, 4, layers)
                        self.assertIs(created, block)
                        self.assertEqual(doc.Blocks.Add.call_args.args[0], (0,0,0))
                        self.assertEqual([call.args for call in block.AddLine.call_args_list],
                                         shape["lines"] + shape.get("axes", []))
                        self.assertTrue(all(layer in layers for _,_,layer,_ in records))
                        names.add(name)
                self.assertEqual(len(names), 5)

    def test_route_reader_recovers_same_axes_and_rejects_modified_templates(self):
        for style, kind in (("tgv", "pair"), ("tgv", "assembly"), ("plain", "assembly")):
            for mirror in (False, True):
                ref, _ = make_block(kind)
                for design, shape in enumerate(variants(style=style, kind=kind, mirror=mirror, **SIZES)):
                    with self.subTest(style=style, kind=kind, design=design, mirror=mirror):
                        objects = entities(shape)
                        doc = model([ref], objects)
                        paths = axon_selection.read(doc, "96")["paths"]
                        if design == 0:
                            baseline = paths
                        self.assertEqual(paths, baseline)
                        if style == "plain":
                            objects[4].StartPoint = (20, 2, 0)
                            with self.assertRaises(autocad.CadError):
                                axon_selection.read(doc, "96")

    def test_outlet_designs_are_independent_of_body_and_mirroring(self):
        for kind in ("pair", "assembly"):
            for mirror in (False, True):
                settings = dict(kind=kind, style="tgv", angle=90, design=4, mirror=mirror,
                                reverseEnds=[0], shadow="auto")
                base = symbol(settings)
                self.assertEqual(symbol(dict(settings, endDesigns={"1": 0})), base)
                ref, _ = make_block(kind)
                original = axon_selection.read(model([ref], entities(base)), "96")["paths"]
                for designs in ({"0": 1, "1": 3}, {"0": 2, str(len(base["grilles"])-1): 4}):
                    with self.subTest(kind=kind, mirror=mirror, designs=designs):
                        shape = symbol(dict(settings, endDesigns=designs))
                        self.assertEqual({**shape, "lines": base["lines"]}, base)
                        self.assertEqual(bounds(shape["lines"]), bounds(base["lines"]))
                        paths = axon_selection.read(model([ref], entities(shape)), "96")["paths"]
                        self.assertEqual(paths, original)
                        # Transform every separate symbol onto its actual outlet.
                        for i, (start, end) in enumerate(shape["grilles"]):
                            x, y, z = start
                            depth = math.dist(start, end)
                            dx, dy = (end[0]-x)/depth, (end[1]-y)/depth
                            def project(u, v, _):
                                return (x + dy*u + dx*v, y - dx*u + dy*v, z)
                            terminal = symbol(dict(kind="end", style="tgv", mirror=mirror,
                                                   design=designs.get(str(i), 0),
                                                   reverseEnds=[0] if i == 0 else []))
                            for a,b in terminal["lines"]:
                                p, q = project(*a), project(*b)
                                self.assertTrue(any(math.dist(p,c)<1e-6 and math.dist(q,d)<1e-6
                                                    for c,d in shape["lines"]))

    def test_narrow_outlet_keeps_both_walls_connected(self):
        for width in (100, 150, 200):
            for design in range(5):
                for reverse in ([], [0]):
                    raw = dict(width=width, paths=[[[0,0,50],[1000,0,50]]],
                               tgv=dict(terminal=200, reverseEnds=reverse, endDesigns={"0": design}))
                    drawing = ventilation.preview(raw)
                    lines = drawing["lines"]
                    face = [(a,b) for a,b in lines if a[0] == b[0] == 1000]
                    self.assertEqual(len(face), 1)
                    for y in (-width/2, width/2):
                        self.assertTrue(any((1000,y,50) in segment for segment in lines))
                        self.assertLessEqual(min(p[1] for p in face[0]), y)
                        self.assertGreaterEqual(max(p[1] for p in face[0]), y)

    def test_stale_or_invalid_outlet_designs_rejected(self):
        for designs in (None, [], False, {"-1": 2}, {"1": 2}, {"0": 5}, {"0": -1},
                        {"0": True}, {"0": 1.0}, {"0": "4"}, {"00": 4}, {0: 1}, {"": 0}):
            with self.subTest(designs=designs), self.assertRaises(autocad.CadError):
                ventilation.preview(dict(width=75, paths=[[[0,0,0],[1000,0,0]]],
                                         tgv=dict(endDesigns=designs)))
        with self.assertRaises(ValueError):
            symbol(dict(kind="pair", style="tgv", endDesigns={"2": 1}))

    def test_external_outlets_keep_their_own_ports_offsets_and_positive_scale(self):
        blocks = {"2": dict(name="Анемостат", handle="a5", document="11", scale=1.5, angle=10),
                  "1": dict(name="Выход", handle="AC", document="11", scale=2, angle=-30)}
        for mirror in (False, True):
            for angle in (0, 90, 180, 270):
                settings = dict(kind="assembly", style="tgv", mirror=mirror, angle=angle, design=3,
                                endDesigns={"0": 2, "2": 4}, reverseEnds=[1], shadow="auto")
                base = symbol(settings)
                shape = symbol(dict(settings, endBlocks=blocks))
                refs = shape.pop("blockRefs")
                self.assertEqual(refs, [
                    dict(index=1, name="Выход", handle="AC", document="11",
                         point=base["grilles"][1][0], scale=2, angle=60),
                    dict(index=2, name="Анемостат", handle="A5", document="11",
                         point=base["grilles"][2][0], scale=1.5, angle=10 if mirror else 190)])
                # Only a four-line standard grille and an eight-line louvred
                # grille go away. All in-duct marks and the first end stay.
                self.assertEqual(len(shape["lines"]), len(base["lines"]) - 12)
                self.assertTrue(set(shape["lines"]).issubset(base["lines"]))
                self.assertEqual({**shape, "lines": base["lines"]}, base)

    def test_external_outlets_use_real_face_and_angle_on_diagonal_routes(self):
        block = dict(name="Решётка", document="11", handle="BA", angle=-60, scale=.5,
                     index=17, point=[0,0,0], extra="ignored")
        raw = dict(width=75, paths=[[[0,0,25],[1000,1000,25]]],
                   tgv=dict(ends="both", endBlocks={"1": block}))
        with patch.object(autocad, "document") as document:
            shape = ventilation.preview(raw)
            document.assert_not_called()
        self.assertEqual(shape["blockRefs"], [
            dict(index=1, name="Решётка", document="11", handle="BA",
                 scale=.5, point=(1000,1000,25), angle=345)])
        self.assertEqual(shape["grilles"][1][0], shape["blockRefs"][0]["point"])
        raw["tgv"]["reverseEnds"] = [1]
        self.assertEqual(ventilation.preview(raw)["blockRefs"][0]["angle"], 165)

    def test_external_outlets_reject_invalid_settings_before_any_cad_access(self):
        block = dict(name="Выход", document="11", handle="AB", angle=0, scale=1)
        invalid = [None, [], {"0": None}, {"0": False}, {"0": {}}, {"2": block}, {"00": block}]
        invalid.extend({"0": dict(block, **change)} for change in (
            dict(name="*Model_Space"), dict(name='a"\n(unknown)'), dict(handle="0"),
            dict(handle="GG"), dict(scale=True), dict(scale=.001), dict(angle=361),
            dict(angle=float("nan")), dict(document=None), dict(document="11\n")))
        with patch.object(autocad, "document") as document:
            for item in invalid:
                with self.subTest(item=item), self.assertRaises(ValueError):
                    symbol(dict(kind="pair", style="tgv", endBlocks=item))
            document.assert_not_called()
