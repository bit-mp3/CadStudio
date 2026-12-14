"""Integration of TGV plans, presets and rendering against an in-memory model."""

import json
import math
import unittest
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, patch

import autocad
import tgv_layers
import tgv_style
import vent_symbols
import ventilation


TRUNK = ((-535, 367, 0), (-535, 0, 0), (575, 0, 0), (575, -1343, 0))
BRANCH = ((575, -480, 0), (342.5, -480, 0))
GUIDES = "ТГВ - Исходные оси"


def axes(*paths):
    return [(str(i), "AcDbLine" if len(p) == 2 else "AcDbPolyline", p)
            for i, p in enumerate(paths)]


def options(**settings):
    return {"style": "tgv", "width": 75, "mode": "outline", "shape": "round", "height": 0,
            "flow": None, "tgv": {"ends": "both", "terminal": 200, **settings}}


class PlanTests(unittest.TestCase):
    def test_mark_flip_and_grille_direction_are_independent(self):
        opts = options(shadow="auto", depth=14)
        paths = axes(TRUNK, BRANCH)
        base = tgv_style.plan(paths, opts)
        changed = tgv_style.plan(paths, options(shadow="auto", depth=14, flips=[2]))
        grille = tgv_style.plan(paths, options(shadow="auto", depth=14, reverseEnds=[0]))
        for value in (base, changed, grille):
            self.assertNotIn("shadows", value)
        self.assertNotEqual(base["arcs"], changed["arcs"])
        self.assertEqual(base["arcs"], grille["arcs"])
        self.assertEqual(base["lines"], changed["lines"])
        self.assertEqual(sum(a!=b for a,b in zip(base["lines"],grille["lines"])),2)
        self.assertEqual(grille["grilles"], base["grilles"])
        self.assertEqual(grille["length"], base["length"])
        self.assertNotIn("shadows", tgv_style.plan(paths, options(shadow="none")))

    def test_terminal_marks_have_plan_angle_at_every_rotation(self):
        for angle in (0,90,180,270):
            for mirror in (True,False):
                shape=vent_symbols.symbol(dict(style="tgv",kind="assembly",mirror=mirror,angle=angle))
                marks=[(a,b) for a,b in shape["lines"] if math.isclose(math.dist(a,b),20)]
                self.assertEqual(len(marks),3)
                for a,b in marks:
                    direction = math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))
                    self.assertAlmostEqual((direction+angle)%180,150)

    def test_mark_indices_and_single_grille(self):
        for opt in (dict(shadow="bad"), 
                    dict(flips=[1,1]), dict(flips=[True]), dict(flips=[5]),
                    dict(reverseEnds=[9]), dict(reverseEnds="1")):
            with self.assertRaises(autocad.CadError):
                raw=options(shadow="auto")
                raw["tgv"].update(opt)
                tgv_style.plan(axes(TRUNK,BRANCH),raw)
        for kind in ("wall","end"):
            opts=dict(style="tgv",kind=kind)
            a=vent_symbols.symbol(opts)
            b=vent_symbols.symbol(dict(opts,reverseEnds=[0]))
            self.assertEqual(a["grilles"],b["grilles"])
            self.assertNotEqual(a["lines"],b["lines"])

    def test_reference_branch_and_equipment(self):
        data = tgv_style.plan(axes(TRUNK, BRANCH), options(unit=True))
        self.assertEqual((data["tees"], data["bends"], len(data["labels"])), (1, 2, 2))
        self.assertAlmostEqual(data["length"], 367 + 1110 + 1343 + 232.5 - 200 + 50*math.pi)
        self.assertEqual(data["units"], [((20, 0, 0), (1, 0, 0))])
        self.assertIn(((20, -150, 0), (20, 150, 0)), data["axes"])
        self.assertIn(((-180, -150, 0), (220, -150, 0)), data["lines"])
        self.assertIn(((537.5, -480, 0), 37.5), data["circles"])
        self.assertCountEqual([p for p, _, _ in data["ends"]], [TRUNK[0], TRUNK[-1], BRANCH[-1]])
        self.assertEqual([len(data[k]) for k in ("arcs", "axis_arcs", "circles")], [4, 2, 6])
        # A short branch must fit its small band between its face and the tee.
        self.assertIn(((457.5, -480, 0), 5), data["circles"])
        short = ((575, -480, 0), (400, -480, 0))
        short_run = tgv_style.plan(axes(TRUNK, short), options())
        self.assertTrue(any(400 < x < 500 and y == -480 and 0 < r < 5
                            for (x, y, _), r in short_run["circles"]))

    def test_split_three_way_junction_has_same_geometry_as_polyline_branch(self):
        a, b, c, d = TRUNK
        tee, outlet = BRANCH
        raw = options(unit=True)
        parts = axes((b, c), (d, tee), (tee, outlet), (tee, c), (b, a))
        self.assertEqual(tgv_style.plan(parts, raw), tgv_style.plan(axes(TRUNK, BRANCH), raw))

    def test_angled_reversed_and_shuffled_lines_join_as_one_route(self):
        a, b, c, d = (0, 0, 12), (400, 300, 12), (100, 700, 12), (900, 1300, 12)
        raw = {**options(ends="end", thin=True), "radius": 75}
        connected = tgv_style.plan(axes((b, c), (d, c), (b, a)), raw)
        self.assertEqual(connected, tgv_style.plan(axes((a, b, c, d)), raw))
        self.assertEqual(connected["bends"], 2)
        self.assertEqual(connected["ends"][0][0], d)
        self.assertEqual(len(connected["ends"]), 1)
        self.assertAlmostEqual(connected["length"], 2000 - 300 + 75*math.pi)
        self.assertTrue(all(p[2] == 12 for segment in connected["lines"] for p in segment))

    def test_preview_uses_same_plan_without_a_document(self):
        raw = options(unit=True, thin=True)
        paths = json.loads(json.dumps([TRUNK, BRANCH]))
        with patch.object(autocad, "document") as document:
            data = ventilation.preview({**raw, "paths": paths})
            document.assert_not_called()
        self.assertEqual(data, tgv_style.plan(axes(TRUNK, BRANCH), raw))
        json.dumps(data, allow_nan=False)

    def test_preview_validates_untrusted_coordinates_and_settings(self):
        raw = {**options(), "paths": [[[0, 0, 0], [1000, 0, 0]]]}
        cases = [{"paths": paths} for paths in (
            None, [], [[[0, 0, 0]]], [[[0, 0, 0], [1, 1]]], [[[None, 0, 0], [1, 1, 0]]],
            [[[0, 0, 0], [1, math.inf, 0]]], [[[0, 0, 0], [1, 1, True]]], raw["paths"]*201)]
        cases += [{"width": True}, {"width": 0}, {"width": 75.5}, {"tgv": []}, {"radius": 37.5},
                  {"radius": math.nan}, {"paths": raw["paths"] + [raw["paths"][0][::-1]]},
                  {"width": 350, "tgv": {"unit": True, "ends": "none"}}]
        cases += [{"tgv": {key: value}} for key, value in (
            ("unit", 1), ("hideGuides", "yes"), ("thin", None), ("ends", "side"),
            ("terminal", 74), ("terminal", 200.5))]
        for i, overrides in enumerate(cases):
            with self.subTest(case=i), self.assertRaises(autocad.CadError):
                ventilation.preview({**raw, **overrides})

    def test_mirrored_assembly_preserves_ccw_arc_sweep_and_tee(self):
        raw = {"kind": "assembly", "style": "tgv", "angle": 90, "thin": True}
        normal = vent_symbols.symbol(raw)
        mirror = vent_symbols.symbol({**raw, "mirror": True})
        self.assertEqual((mirror["style"], mirror["angle"], mirror["thin"]), ("tgv", 90, True))
        self.assertIn(((539.5, -478, 0), 37.5), normal["circles"])
        self.assertIn(((481, -478, 0), 5), normal["circles"])
        self.assertTrue(all(radius == 50 for _, radius, _, _ in normal["axis_arcs"]))

        def reflected(p):
            return (-p[0], p[1], p[2])

        for key in ("lines", "axes"):
            self.assertEqual(len(normal[key]),len(mirror[key]))
            for (a,b), (p,q) in zip(normal[key], mirror[key]):
                if key=="lines" and math.isclose(math.dist(a,b),20):
                    # The 20 mm diagonal mark keeps the same absolute angle.
                    self.assertAlmostEqual(q[0]-p[0], b[0]-a[0])
                    self.assertAlmostEqual(q[1]-p[1], b[1]-a[1])
                    self.assertAlmostEqual(p[0]+q[0], -a[0]-b[0])
                    self.assertAlmostEqual(p[1]+q[1], a[1]+b[1])
                else:
                    self.assertEqual((p,q),(reflected(a),reflected(b)))
        self.assertEqual(mirror["circles"], [(reflected(c), r) for c, r in normal["circles"]])
        for key, count in (("arcs", 4), ("axis_arcs", 2)):
            self.assertEqual(len(mirror[key]), count)
            for (p, r, a, b), (q, s, u, v) in zip(normal[key], mirror[key], strict=True):
                self.assertEqual((q, s), (reflected(p), r))
                self.assertAlmostEqual((v-u) % math.tau, (b-a) % math.tau)
                for src, dst in ((a, v), (b, u)):
                    self.assertAlmostEqual(math.cos(dst), -math.cos(src))
                    self.assertAlmostEqual(math.sin(dst), math.sin(src))

    def test_pair_unit_and_wall_generate_only_their_own_records(self):
        for kind, arc_count, line_count in (("pair", 6, None), ("unit", 0, 8), ("wall", 0, 7)):
            with self.subTest(kind=kind):
                data = vent_symbols.symbol({"kind": kind, "style": "tgv", "angle": 270})
                records = list(tgv_style.records(data, ("outer", "axis")))
                self.assertEqual(sum(r[0] == "Arc" for r in records), arc_count)
                if line_count is not None:
                    self.assertEqual(len(records), line_count)
                self.assertTrue(all(weight == (100 if layer == "outer" else 50)
                                    for _, _, layer, weight in records))
                self.assertEqual(data["angle"], 270)

    def test_preset_rejects_bad_dimensions_and_flags(self):
        for overrides in ({"duct": 0}, {"duct": 301, "terminal": 301}, {"terminal": 301},
                          {"boxDepth": 0}, {"angle": 45}, {"thin": 1}, {"mirror": 0},
                          {"kind": "wall", "wallWidth": False}, {"kind": "wall", "wallLength": -1}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                vent_symbols.symbol({"kind": "assembly", "style": "tgv", **overrides})


class Layers(dict):
    def __iter__(self):
        return iter(self.values())

    def Item(self, name):
        return self[name]

    def Add(self, name):
        if name in self:
            raise AssertionError("Unexpected attempt to recreate a layer")
        layer = SimpleNamespace(Name=name, LayerOn=True, Plottable=True, Lock=False, Freeze=False,
                                Delete=Mock(side_effect=lambda: self.pop(name)))
        self[name] = layer
        return layer


class DrawTests(unittest.TestCase):
    def setUp(self):
        self.layers = Layers()
        self.selected = []
        self.created = []
        # Opposite line directions make the choice of a single terminal observable.
        for i, (start, end) in enumerate(((TRUNK[0], TRUNK[1]), (TRUNK[2], TRUNK[1]))):
            layer = self.layers.Add(f"Source{i}")
            self.selected.append(SimpleNamespace(Handle=f"A{i}", OwnerID=42, ObjectName="AcDbLine",
                                                 StartPoint=start, EndPoint=end, Layer=layer.Name))
        self.originals = [vars(item).copy() for item in self.selected]
        self.space = SimpleNamespace(ObjectID=42)
        for kind in ("Line", "Arc", "Circle", "Text","Solid"):
            setattr(self.space, "Add"+kind, lambda *args, k=kind: self.add(k, args))
        self.doc = SimpleNamespace(
            HWND=230, ReadOnly=False, ModelSpace=self.space, Layers=self.layers,
            Linetypes=SimpleNamespace(Item=lambda name: SimpleNamespace(Name=name)),
            GetVariable={"CVPORT": 2, "INSUNITS": 4}.__getitem__, ActiveLayer=self.layers["Source0"],
            PickfirstSelectionSet=SimpleNamespace(Count=2, Item=self.selected.__getitem__),
            StartUndoMark=Mock(), EndUndoMark=Mock(), Regen=Mock())
        self.enterContext(patch.object(autocad, "document", side_effect=lambda: nullcontext(self.doc)))
        self.enterContext(patch.object(autocad, "array", side_effect=tuple))
        self.raw = {**options(hideGuides=True, thin=True), **ventilation.context("230", preview=True)}

    def add(self, kind, args):
        obj = SimpleNamespace(kind=kind, args=args, Delete=Mock(), Update=Mock())
        self.created.append(obj)
        return obj

    def assert_rolled_back(self):
        self.assertEqual([vars(item) for item in self.selected], self.originals)
        self.assertTrue(self.created)
        for entity in self.created:
            entity.Delete.assert_called_once_with()
        self.assertEqual(set(self.layers.keys()), {"Source0", "Source1"})
        self.doc.StartUndoMark.assert_called_once_with()
        self.doc.EndUndoMark.assert_called_once_with()

    def test_busy_retries_only_the_rejected_instruction(self):
        class Busy(Exception):
            hresult = -2147418111
        original = self.space.AddLine
        calls = 0
        def sometimes_busy(*args):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise Busy()
            return original(*args)
        self.space.AddLine = sometimes_busy
        with patch.dict("sys.modules",pywintypes=SimpleNamespace(com_error=Busy)), patch("autocad.time.sleep"):
            self.test_preview_matches_emitted_geometry_and_never_moves_guides()
        self.assertEqual(calls,1+sum(o.kind=="Line" for o in self.created))

    def test_preview_matches_emitted_geometry_and_never_moves_guides(self):
        data = ventilation.preview(json.loads(json.dumps(self.raw)))
        expected = list(tgv_style.records(data, (tgv_layers.EXHAUST,)*3))
        result = ventilation.draw(self.raw)
        self.assertEqual((result["created"], result["hidden"], result["ends"]), (len(expected), 0, 2))
        self.assertEqual(result["bends"], 1)
        self.assertEqual(result["length"], data["length"])
        self.assertEqual([(obj.kind, obj.args, obj.Layer, obj.Lineweight) for obj in self.created], expected)
        self.assertEqual({obj.Lineweight for obj in self.created}, {20, 9})
        for obj in self.created:
            if obj.Lineweight == 9:
                self.assertEqual((obj.Color, obj.Linetype), (6,tgv_layers.AXIS_TYPE))
                self.assertEqual(obj.LinetypeScale, 10)
            else:
                self.assertEqual((obj.Color, obj.Linetype), (256, "Continuous"))
        self.assertEqual(set(self.layers.keys()), {"Source0","Source1",tgv_layers.EXHAUST,tgv_layers.SUPPLY})
        self.assertEqual([vars(item) for item in self.selected], self.originals)
        self.doc.Regen.assert_called_once_with(1)
        self.doc.EndUndoMark.assert_called_once_with()

    def test_outlet_designs_survive_reordered_selection_and_native_draw(self):
        baseline = ventilation.preview(json.loads(json.dumps(self.raw)))
        self.raw["tgv"].update(endDesigns={"0": 2, "1": 4}, reverseEnds=[1])
        preview = ventilation.preview(json.loads(json.dumps(self.raw)))
        self.assertEqual(preview["grilles"], baseline["grilles"])
        self.assertEqual(len(preview["lines"]), len(baseline["lines"]) + 5)
        self.selected.reverse()
        result = ventilation.draw(self.raw)
        expected = list(tgv_style.records(preview, (tgv_layers.EXHAUST,)*3))
        self.assertEqual(result["created"], len(expected))
        self.assertEqual([(obj.kind, obj.args, obj.Layer, obj.Lineweight) for obj in self.created], expected)

    def test_removed_outlet_fails_before_drawing(self):
        self.raw["tgv"].update(ends="end", endDesigns={"1": 2})
        with self.assertRaises(autocad.CadError):
            ventilation.draw(self.raw)
        self.doc.StartUndoMark.assert_not_called()
        self.assertFalse(self.created)

    def test_joined_lines_get_one_label_and_leave_guides_unchanged(self):
        raw = {**self.raw, **options(hideGuides=False), "mode": "both", "flow": 800,
               "textHeight": 35, "system": "П1"}
        result = ventilation.draw(dict(raw,air="supply"))
        self.assertEqual(result["hidden"], 0)
        self.assertNotIn(GUIDES, self.layers)
        self.assertEqual([vars(item) for item in self.selected], self.originals)
        labels = [obj for obj in self.created if obj.kind == "Text"]
        self.assertEqual(len(labels), 1)
        self.assertEqual(labels[0].args[0], "П1  Ø75  800 м³/ч")
        self.assertEqual(labels[0].Layer, tgv_layers.SUPPLY)
        self.assertEqual({obj.Layer for obj in self.created}, {tgv_layers.SUPPLY})

    def test_preview_and_native_drawing_omit_external_fill(self):
        self.raw["tgv"].update(shadow="auto",depth=12,flips=[1])
        preview=ventilation.preview(json.loads(json.dumps(self.raw)))
        self.selected.reverse()
        result=ventilation.draw(self.raw)
        self.assertNotIn("shadows", preview)
        self.assertNotIn("shadows", result)
        self.assertNotIn(tgv_layers.SHADOW, self.layers)
        self.assertTrue(preview["circles"])
        self.assertTrue(preview["arcs"])
        self.assertFalse(any(o.kind=="Solid" for o in self.created))
        for kind in ("pair", "assembly"):
            for side in ("auto", "left", "right", "none"):
                shape = vent_symbols.symbol(dict(kind=kind, style="tgv", shadow=side, depth=30))
                self.assertNotIn("shadows",shape)
                self.assertNotIn("Solid", [r[0] for r in tgv_style.records(shape, ["a", "b", "c"])])
                self.assertTrue(shape["circles"])

    def test_failed_wall_restores_original_drawing(self):
        self.raw["tgv"].update(shadow="left")
        def fail_second_line(*args):
            if self.created:
                raise RuntimeError("busy")
            return self.add("Line", args)
        self.space.AddLine=fail_second_line
        with self.assertRaises(autocad.CadError):
            ventilation.draw(self.raw)
        self.assertEqual([obj.kind for obj in self.created], ["Line"])
        self.assert_rolled_back()

    def test_regen_failure_restores_both_sources_and_deletes_new_layers(self):
        observed = []

        def fail(_):
            observed.extend(item.Layer for item in self.selected)
            raise RuntimeError("Regen failed")

        self.doc.Regen.side_effect = fail
        with self.assertRaises(autocad.CadError):
            ventilation.draw(self.raw)
        self.assertEqual(observed, ["Source0", "Source1"])
        self.assert_rolled_back()

    def test_locked_source_is_read_only(self):
        self.layers["Source1"].Lock = True
        ventilation.draw(self.raw)
        self.assertTrue(self.layers["Source1"].Lock)
        self.assertEqual([vars(item) for item in self.selected], self.originals)

    def test_document_switch_during_regen_reuses_and_preserves_existing_guide_layer(self):
        existing = self.layers.Add(GUIDES)
        existing.LayerOn = existing.Plottable = False
        self.doc.Regen.side_effect = lambda _: setattr(self.doc, "HWND", 231)
        with self.assertRaisesRegex(autocad.CadError, "Чертёж изменился"):
            ventilation.draw(self.raw)
        self.assertIs(self.layers[GUIDES], existing)
        existing.Delete.assert_not_called()
        self.assertEqual([vars(item) for item in self.selected], self.originals)
        self.assertTrue(self.created)
        self.assertTrue(all(entity.Delete.called for entity in self.created))
        self.doc.EndUndoMark.assert_called_once_with()

    def test_occupied_guide_layer_is_never_reconfigured_or_deleted(self):
        occupied = self.layers.Add(GUIDES)
        ventilation.draw(self.raw)
        self.assertIs(self.layers[GUIDES], occupied)
        occupied.Delete.assert_not_called()
        self.assertTrue(occupied.LayerOn and occupied.Plottable)
        self.assertEqual([vars(item) for item in self.selected], self.originals)
        self.assertTrue(all(not entity.Delete.called for entity in self.created))

    def test_modified_axis_rejected_before_render_even_with_original_preview(self):
        self.selected[0].StartPoint = (20, 30, 0)
        with self.assertRaisesRegex(autocad.CadError, "изменилась"):
            ventilation.draw(self.raw)
        self.doc.StartUndoMark.assert_not_called()
        self.assertFalse(self.created)

    def test_pickfirst_permutation_does_not_reverse_single_terminal(self):
        self.raw["tgv"]["ends"] = "end"
        preview = ventilation.preview(json.loads(json.dumps(self.raw)))
        self.selected.reverse()
        ventilation.draw(self.raw)
        self.assertEqual([obj.args for obj in self.created if obj.kind == "Circle"], preview["circles"])


if __name__ == "__main__":
    unittest.main()
