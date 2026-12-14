"""Geometry-only tests for the centreline audit. No AutoCAD process required."""

import math
import unittest
from unittest.mock import patch

import vent_rules as rules


def line(handle, *points, z=0., system="supply"):
    return dict(handle=handle, system=system, points=[[x, y, z] for x, y in points])


def scan(*paths, walls=(), anchors=(), tolerance=10, open_ends=False):
    return rules.analyze(paths, walls, anchors, tolerance, open_ends)


class JointTests(unittest.TestCase):
    def setUp(self):
        self.trunk = line("A", (0, 0), (1000, 0))

    def test_pair_gap_once_in_either_direction(self):
        for other in (line("B", (1010, 0), (2000, 0)), line("B", (2000, 0), (1010, 0))):
            gap, = scan(self.trunk, other)
            self.assertEqual(gap, dict(kind="gap", point=[1000, 0, 0], other=[1010, 0, 0],
                                       handles=["A", "B"], distance=10, system="supply"))
            self.assertEqual(scan(self.trunk, other, tolerance=9), [])
            self.assertCountEqual([v["kind"] for v in scan(other, self.trunk, open_ends=True)],
                                  ["gap", "open", "open"])

    def test_branch_on_trunk_and_five_mm_short(self):
        self.assertEqual(scan(self.trunk, line("B", (500, 300), (500, 0))), [])
        gap, = scan(self.trunk, line("B", (500, 300), (500, 5)))
        self.assertEqual(gap["point"], [500, 5, 0])
        self.assertEqual(gap["other"], [500, 0, 0])
        self.assertEqual(gap["distance"], 5.)

    def test_connected_end_wins_over_nearby_candidate(self):
        # The endpoint and the nearby second main do not form a missing branch.
        branch = line("B", (500, 300), (500, 0))
        second = line("C", (50, -5), (950, -5))
        self.assertEqual(scan(second, self.trunk, branch), [])
        equipment = dict(point=(500., 0., 0.), system="supply", handle="P")
        self.assertEqual(scan(second, branch, anchors=[equipment]), [])
        equipment["point"] = (500., -2., 0.)
        issue, = scan(second, branch, anchors=[equipment])
        self.assertEqual(issue["distance"], 2.)
        self.assertEqual(issue["handles"], ["B", "P"])

    def test_independent_systems_and_adjacent_parallel_pipes(self):
        for other in (line("B", (0, 1), (1000, 1)), line("B", (1001, 1), (1300, 1)),
                      line("B", (50, 0), (2000, 0), system="exhaust"),
                      line("B", (1002, 0), (2000, 0), system="exhaust"),
                      line("B", (1100, 0), (1000, 0), z=30, system="exhaust")):
            with self.subTest(other=other):
                self.assertEqual(scan(self.trunk, other), [])
        self.assertEqual(scan(self.trunk, anchors=[dict(point=[1001, 0, 0], system="other")]), [])

    def test_height_only_when_ends_coincide_in_plan(self):
        high = line("B", (1000, 0), (2000, 0), z=2750)
        issue, = scan(self.trunk, high)
        self.assertEqual(issue["kind"], "height")
        self.assertEqual(issue["distance"], 2750.)
        self.assertEqual(issue["other"], [1000, 0, 2750])
        self.assertEqual(scan(self.trunk, line("C", (500, 0), (500, 50), z=300)), [])
        self.assertEqual(scan(self.trunk, line("D", (1008, 0), (1500, 0), z=300)), [])

    def test_tips_are_optional_and_ports_may_share_the_parent_handle(self):
        self.assertEqual(scan(self.trunk), [])
        ports = [dict(system="supply", point=(1000, 0, 1e-8), handle="A")]
        issue, = scan(self.trunk, anchors=ports, open_ends=True)
        self.assertEqual(issue["kind"], "open")
        self.assertEqual(issue["point"], [0, 0, 0])
        self.assertEqual(issue["handles"], ["A"])

    def test_existing_tightly_sampled_bend_and_polyline_vertices(self):
        points = [(1000+50*math.sin(i*math.pi/200), 50-50*math.cos(i*math.pi/200))
                  for i in range(101)]
        arc = line("X", *points)
        span = line("Y", (1050, 50), (1050, 100), (1050, 250))
        self.assertEqual(scan(self.trunk, arc, span, tolerance=100), [])
        ends = scan(self.trunk, arc, span, tolerance=100, open_ends=True)
        self.assertEqual([i["point"] for i in ends], [[0, 0, 0], [1050, 250, 0]])

    def test_no_spurious_gap_when_close_to_own_chords(self):
        arc = line("X", *((math.cos(i/25)*10, math.sin(i/25)*10) for i in range(40)))
        self.assertEqual(scan(arc, tolerance=100), [])

    def test_tip_can_fall_short_of_a_distant_edge_of_its_own_polyline(self):
        points = [(0, 0), (1000, 0), (1000, 500), (500, 500), (500, 10)]
        for sequence in (points, points[::-1]):
            gap, = scan(line("A", *sequence), tolerance=20)
            self.assertEqual(gap, dict(kind="gap", point=[500, 10, 0], other=[500, 0, 0],
                                       handles=["A"], distance=10, system="supply"))
        self.assertEqual(scan(line("A", *points[:-1], (500, 0))), [])

    def test_branch_touching_arc_between_sampled_vertices(self):
        def radial(r, angle=math.pi/7):
            return r*math.cos(angle), r*math.sin(angle)

        arc = line("A", *(radial(500, math.pi*i/80) for i in range(41)))
        branch = line("B", radial(750), radial(500))
        gap, = scan(arc, branch)
        self.assertAlmostEqual(gap["distance"], 0.09441276)
        arc["arcEdges"] = list(range(40))
        self.assertEqual(scan(arc, branch), [])
        gap, = scan(arc, line("B", radial(750), radial(505)))
        self.assertAlmostEqual(gap["distance"], 5., delta=rules.ARC_SAGITTA)
        # A true gap beyond the end of the arc does not get the chord tolerance.
        endpoint, = scan(arc, line("E", (500, -250), (500, -.05)))
        self.assertAlmostEqual(endpoint["distance"], .05)

    def test_sagitta_applies_to_chords_only_in_a_mixed_polyline(self):
        mixed = line("A", (0, 0), (500, 0), (510, 1), (519, 4))
        mixed["arcEdges"] = [1, 2]
        gap, = scan(mixed, line("B", (250, 100), (250, .05)))
        self.assertAlmostEqual(gap["distance"], .05)

    def test_own_curve_is_not_a_gap_to_its_next_samples(self):
        pts = [(12*math.cos(i/10), 12*math.sin(i/10)) for i in range(61)]
        arc = line("A", *pts)
        arc["arcEdges"] = list(range(60))
        self.assertEqual(scan(arc, tolerance=20), [])

    def test_diagonal_gap_far_from_origin(self):
        offset = 1e8
        a = line("A", (offset-300, -400), (offset, 0))
        b = line("B", (offset+3, 4), (offset+300, 400))
        gap, = scan(a, b, tolerance=5)
        self.assertAlmostEqual(gap["distance"], 5.)


class IntersectionTests(unittest.TestCase):
    def test_reversed_duplicate_with_multiple_links_has_one_summary(self):
        a = line("A", (0, 0), (200, 0), (200, 300))
        b = line("B", (200, 300), (200, 0), (80, 0), (0, 0))
        issue, = scan(a, b)
        self.assertEqual(issue["kind"], "overlap")
        self.assertEqual(issue["handles"], ["A", "B"])
        self.assertAlmostEqual(issue["distance"], 500.)

    def test_disjoint_overlaps_in_one_pair_have_distinct_locations(self):
        main = line("A", (0, 0), (600, 0))
        detour = line("B", (0, 0), (100, 0), (100, 200), (450, 200), (450, 0), (600, 0))
        for paths in ((main, detour), (detour, main)):
            first, second = scan(*paths)
            self.assertEqual((first["distance"], second["distance"]), (100, 150))
            self.assertEqual((first["point"][0], second["point"][0]), (50, 525))

    def test_short_partial_overlap_in_same_block(self):
        a = line("A", (0, 0), (100, 0))
        b = line("A", (101, 0), (90, 0))
        issue, = scan(a, b)
        self.assertEqual(issue["handles"], ["A"])
        self.assertEqual(issue["point"], [95, 0, 0])
        self.assertEqual(issue["distance"], 10.)
        self.assertFalse(scan(a, line("B", (103, 0), (90, 0), z=20)))

    def test_endpoint_touch_cross_and_double_back(self):
        a = line("A", (0, 0), (100, 0))
        self.assertFalse(scan(a, line("B", (100, 0), (200, 0))))
        self.assertFalse(scan(a, line("B", (50, -100), (50, 100))))
        issue, = scan(line("C", (0, 0), (300, 0), (100, 0)))
        self.assertEqual(issue["distance"], 200.)

    def test_wall_in_plan_with_different_elevation(self):
        path = line("D", (-10, -10), (10, 10), z=3100)
        wall = line("W", (-10, 10), (10, -10), system="wall")
        hit, = scan(path, walls=[wall])
        self.assertEqual(hit["kind"], "wall")
        self.assertEqual(hit["handles"], ["D", "W"])
        for x, y in zip(hit["point"], (0, 0, 3100)):
            self.assertAlmostEqual(x, y)

    def test_vertex_on_wall_crosses_once_but_touching_is_allowed(self):
        wall = line("W", (0, -50), (0, 0), (0, 50))
        for path in (line("D", (0, 0), (100, 0)), line("D", (50, -30), (0, 0), (50, 30)),
                     line("D", (-10, 50), (10, 50)), line("D", (0, -5), (0, 5))):
            self.assertEqual(scan(path, walls=[wall]), [])
        hit, = scan(line("D", (-10, 0), (0, 0), (10, 0)), walls=[wall])
        self.assertEqual(hit["kind"], "wall")
        self.assertEqual(hit["point"], [0, 0, 0])

    def test_split_axes_cross_wall_from_distinct_references(self):
        hit, = scan(line("D", (-10, 0), (0, 0)), line("E", (0, 0), (10, 0)),
                    walls=[line("W", (0, -10), (0, 10))])
        self.assertEqual(hit["handles"], ["D", "E", "W"])

    def test_long_polyline_crosses_rectangle_twice(self):
        box = line("W", (0, 0), (50, 0), (50, 50), (0, 50), (0, 0))
        hits = scan(line("A", (-20, 25), (70, 25)), walls=[box])
        self.assertEqual(len(hits), 2)
        self.assertCountEqual([i["point"] for i in hits], [[0, 25, 0], [50, 25, 0]])


class LimitTests(unittest.TestCase):
    def test_invalid_parameters_and_degenerate_axes_are_not_silently_successful(self):
        sample = line("A", (0, 0), (1, 0))
        for bad in (0, 100.1, True, float("nan"), "1", None, 2**1030):
            with self.subTest(tolerance=bad), self.assertRaises(ValueError):
                scan(sample, tolerance=bad)
        for bad in (line("A", (0, 0), (0, 0)), line("A", (0, 0), (0, float("nan"))),
                    {}, dict(handle="A", system="supply", points=[[0, 0], [1, 0]])):
            with self.assertRaises(ValueError):
                scan(bad)
        for bad in ([1], [-1], [True], [.2], [0, 0], "0", None):
            with self.subTest(arcEdges=bad), self.assertRaises(ValueError):
                scan(dict(sample, arcEdges=bad))
        with self.assertRaises(ValueError):
            scan()
        with self.assertRaises(ValueError):
            scan(sample, open_ends=1)

    def test_budget_exhaustion_fails_explicitly(self):
        a = line("A", (0, 0), (100, 0))
        for name in ("MAX_CHECKS", "MAX_ISSUES", "MAX_SEGMENTS", "MAX_ANCHORS"):
            with self.subTest(limit=name), patch.object(rules, name, 0), self.assertRaisesRegex(ValueError, "не завершена"):
                scan(a, anchors=[dict(system="supply", point=(0, 0, 0))], open_ends=True)

    def test_spatial_search_scales_to_3000_nearby_segments(self):
        paths = [line(str(i), (0, i*25), (1000, i*25)) for i in range(3000)]
        self.assertEqual(scan(*paths, tolerance=100), [])
