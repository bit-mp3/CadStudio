"""Network geometry in millimetres. No COM or GUI."""
import math
import unittest

import tgv_path


def route(*xy, z=0):
    return [(x, y, z) for x, y in xy]


class TgvPathTests(unittest.TestCase):
    def test_explicit_block_center_cuts_both_walls_at_the_faces_without_fill(self):
        import tgv_style
        axes = [("1", None, route((-1150, 0), (1340, 0))),
                ("2", None, route((760, 0), (760, -905)))]
        raw = dict(width=110, radius=85, tgv=dict(unit=True, unitPoint=[0, 0, 0],
                   ends="both", terminal=200, shadow="auto", depth=21))
        shape = tgv_style.plan(axes, raw)
        self.assertEqual(shape["units"], [((0, 0, 0), (1, 0, 0))])
        for y in (-55, 55):
            self.assertIn(((-1150, y, 0), (-200, y, 0)), shape["lines"])
            self.assertIn(((200, y, 0), (705, y, 0)) if y < 0 else
                          ((200, y, 0), (1340, y, 0)), shape["lines"])
        self.assertNotIn("shadows", shape)

    def test_fixed_unit_never_moves_to_another_span_on_invalid_input(self):
        import tgv_style
        axes = [("1", None, route((0, 0), (1800, 0))),
                ("2", None, route((600, 0), (600, -900)))]
        for point in ([600, 0, 0], [1, 0, 0], [1190, 1, 0], [1190, 0, 1],
                      [1190, 0], [True, 0, 0], [None, 0, 0]):
            with self.subTest(point=point), self.assertRaises(tgv_style.CadError):
                tgv_style.plan(axes, dict(width=110, tgv=dict(unit=True, unitPoint=point)))

    def test_reference_layout_tee_seams_terminals_and_unit(self):
        routes = [route((-535, 367), (-535, 0), (575, 0), (575, -1343)),
                  route((575, -480), (342.5, -480))]
        result = tgv_path.build(routes, 75, unit=True, ends="both")
        self.assertEqual((result["tees"], result["bends"]), (1, 2))
        self.assertEqual(result["circles"], [((537.5, -480, 0), 37.5)])
        self.assertEqual(result["units"], [((20, 0, 0), (1, 0, 0))])
        self.assertEqual(len(result["arcs"]), 4)
        self.assertEqual(len(result["axis_arcs"]), 2)
        self.assertEqual(len(result["axes"]), 4)
        self.assertEqual(len(result["labels"]), 2)
        self.assertEqual(len(result["lines"]), 21)
        self.assertAlmostEqual(result["length"], 367 + 1110 + 1343 + 232.5 - 4 * 75 + 75 * math.pi)
        self.assertEqual(len(result["ends"]), 3)
        self.assertIn(((342.5, -480, 0), (-1, 0, 0), 157.5), result["ends"])
        self.assertIn(((-535, 367, 0), (0, 1, 0), 292), result["ends"])
        self.assertIn(((575, -1343, 0), (0, -1, 0), 825.5), result["ends"])
        self.assertIn(((575, -480, 0), (342.5, -480, 0)), result["axes"])
        self.assertIn(((-460, 0, 0), (500, 0, 0)), result["axes"])
        for y in (-37.5, 37.5):
            self.assertIn(((-460, y, 0), (-180, y, 0)), result["lines"])
            self.assertIn(((220, y, 0), (500, y, 0)), result["lines"])
        for y in (-442.5, -517.5):
            self.assertIn(((537.5, y, 0), (342.5, y, 0)), result["lines"])
        def contains(a, b):
            return any(math.dist(a, p) < 1e-7 and math.dist(b, q) < 1e-7 for p, q in result["lines"])

        self.assertTrue(contains((537.5, -75, 0), (537.5, -442.5, 0)))
        self.assertIn(((537.5, -517.5, 0), (537.5, -1343, 0)), result["lines"])
        self.assertTrue(contains((612.5, -75, 0), (612.5, -1343, 0)))

    def test_bend_seams_match_axis_and_wall_arcs(self):
        for side in (-1, 1):
            result = tgv_path.build([route((0, 0), (1000, 0), (1000, side * 500), z=12)],
                                    100, radius=175, ends="none")
            self.assertEqual(result["ends"], [])
            self.assertEqual(len(result["lines"]), 9)
            center, radius, first, last = result["axis_arcs"][0]
            self.assertEqual(center, (825, side * 175, 12))
            self.assertEqual(radius, 175)
            sweep = (last - first) % math.tau
            self.assertAlmostEqual(sweep, math.pi / 2)
            seams = [(a, b) for a, b in result["lines"] if abs(math.dist(a, b) - 100) < 1e-6]
            self.assertEqual(len(seams), 5)
            for i in range(5):
                angle = first + i * sweep / 4
                p = (center[0] + 175 * math.cos(angle), center[1] + 175 * math.sin(angle), 12)
                self.assertEqual(sum(math.dist(p, tuple((x+y)/2 for x, y in zip(a, b))) < 1e-6
                                     for a, b in seams), 1)

    def test_branch_from_either_direction_and_either_side(self):
        for side in (-1, 1):
            for reverse in (True, False):
                branch = route((500, 0), (500, side * 600))
                if reverse:
                    branch.reverse()
                result = tgv_path.build([branch, route((0, 0), (1000, 0))], 100, ends="both")
                self.assertEqual(result["tees"], 1)
                self.assertEqual(result["circles"], [((500, 50 * side, 0), 50)])
                self.assertIn(((0, side * 50, 0), (450, side * 50, 0)), result["lines"])
                self.assertIn(((550, side * 50, 0), (1000, side * 50, 0)), result["lines"])
                self.assertIn(((500, side * 600, 0), (0, side, 0), 500), result["ends"])
                self.assertEqual(len(result["ends"]), 3)

    def test_separate_elevations_and_ordinary_crossing_are_not_tees(self):
        result = tgv_path.build([route((0, 0), (2000, 0)), route((1000, 0), (1000, 500), z=35),
                                 route((400, -500), (400, 500))], 100)
        self.assertEqual((result["tees"], result["circles"], len(result["ends"])), (0, [], 3))

    def test_short_straights_markers_and_exact_clearance(self):
        source = [route((0, 0), (0, 180), z=6)]
        for mode, expected in (("start", [((0, 0, 6), (0, -1, 0), 180)]),
                               ("end", [((0, 180, 6), (0, 1, 0), 180)]), ("none", [])):
            self.assertEqual(tgv_path.build(source, 100, ends=mode)["ends"], expected)
        self.assertEqual([available for _, _, available in tgv_path.build(source, 100, ends="both")["ends"]],
                         [90, 90])

    def test_unit_chooses_longest_free_span_and_does_not_cut_tee(self):
        result = tgv_path.build([route((0, 0), (1800, 0)), route((800, 0), (800, 600))],
                                100, ends="none", unit=True)
        self.assertEqual(result["units"], [((1325, 0, 0), (1, 0, 0))])
        self.assertIn(((0, -50, 0), (1125, -50, 0)), result["lines"])
        self.assertIn(((850, 50, 0), (1125, 50, 0)), result["lines"])
        self.assertEqual(result["axes"][0], ((0, 0, 0), (1800, 0, 0)))

    def test_unit_stays_centered_when_terminal_clearance_is_sufficient(self):
        source = [route((0, 0), (1000, 0))]
        result = tgv_path.build(source, 100, unit=True)
        self.assertEqual(result["units"], [((500, 0, 0), (1, 0, 0))])
        self.assertEqual(result["ends"][0][2], 300)
        result = tgv_path.build([route((0, 0), (500, 0))], 100, unit=True, ends="both")
        self.assertEqual([x[2] for x in result["ends"]], [50, 50])

    def test_terminal_requires_positive_free_length(self):
        routes = [route((0, 0), (1000, 0)), route((500, 0), (500, 100))]
        for short in (95, 100):
            routes[-1] = route((500, 0), (500, short))
            with self.assertRaises(ValueError):
                tgv_path.build(routes, 100)
        with self.assertRaises(ValueError):
            tgv_path.build([route((0, 0), (400, 0))], 100, unit=True)
        self.assertEqual(tgv_path.build([route((0, 0), (400, 0))], 100, unit=True, ends="none")["ends"], [])

    def test_oblique_perpendicular_branch(self):
        result = tgv_path.build([route((0, 0), (1200, 1600)), route((600, 800), (200, 1100))],
                                100, unit=True, ends="both")
        self.assertEqual(result["circles"], [((560, 830, 0), 50)])
        self.assertEqual(result["tees"], 1)
        self.assertEqual(len(result["units"]), 1)
        self.assertAlmostEqual(math.hypot(*result["units"][0][1]), 1)
        self.assertTrue(all(abs(math.hypot(*v) - 1) < 1e-8 for _, v, _ in result["ends"]))

    def test_validation(self):
        straight = [route((0, 0), (1000, 0))]
        for routes, options in [([], {}), (None, {}), (straight, {"ends": "all"}),
                                (straight, {"terminal": 0}), (straight, {"unit": "yes"}),
                                (straight, {"radius": 40}), ([route((0, 0), (250, 0))], {"unit": True}),
                                (straight + [route((25, 0), (25, 600))], {}),
                                (straight + [route((500, 0), (500, 600)), route((570, 0), (570, 700))], {})]:
            with self.subTest(routes=routes, options=options), self.assertRaises(ValueError):
                tgv_path.build(routes, 100, **options)


class JoinTests(unittest.TestCase):
    def test_join_perpendicular_ends_creates_one_bend_without_a_tee(self):
        routes = [route((0, 0), (1000, 0)), route((1000, 0), (1000, 600))]
        joined = tgv_path.join_routes(routes)
        self.assertEqual(joined, [route((0, 0), (1000, 0), (1000, 600))])
        result = tgv_path.build(joined, 100, ends="both")
        self.assertEqual((result["tees"], result["bends"], len(result["ends"])), (0, 1, 2))
        self.assertEqual([len(x) for x in routes], [2, 2])

    def test_middle_segment_direction_is_preserved_in_a_mixed_chain(self):
        routes = [route((1000, 0), (500, 0)), route((0, 500), (0, 0), (500, 0)),
                  route((1000, 0), (2000, 0)), route((3000, 500), (4000, 500))]
        self.assertEqual(tgv_path.join_routes(routes),
                         [route((2000, 0), (1000, 0), (500, 0), (0, 0), (0, 500)), routes[-1]])

    def test_three_endpoints_form_a_through_run_with_a_tee(self):
        branch = route((500, 600), (500, 0))
        left, right = route((500, 0), (0, 0)), route((500, 0), (1500, 0))
        for items in ([branch, left, right], [right, branch, left], [left[::-1], right[::-1], branch[::-1]]):
            combined = tgv_path.join_routes(items)
            self.assertEqual(len(combined), 2)
            result = tgv_path.build(combined, 100, ends="both")
            self.assertEqual((result["tees"], result["bends"], len(result["ends"])), (1, 0, 3))
            self.assertEqual(result["circles"], [((500, 50, 0), 50)])

    def test_same_xy_different_z_stays_separate(self):
        routes = [route((0, 0), (500, 0)), route((500, 0), (500, 600), z=10)]
        self.assertEqual(tgv_path.join_routes(routes), routes)

    def test_closed_loops_duplicates_and_ambiguous_stars_rejected(self):
        a = route((0, 0), (500, 0))
        b = route((500, 0), (500, 500))
        for items in ([a, a[::-1]], [a, a], [a, b, route((0, 0), (500, 500))],
                      [route((0, 0), (500, 0), (500, 500), (0, 0))], [a, b, route((500, 0), (600, -100))],
                      [a, b, route((500, 0), (1000, 0)), route((500, 0), (500, -500))]):
            with self.subTest(items=items), self.assertRaises(ValueError):
                tgv_path.join_routes(items)
