"""Pure geometry tests for open ducts, including signed turns and offsets."""
import math
import unittest

from duct_path import build


def points(*xy):
    return [(x, y, 15) for x, y in xy]


class DuctPathTests(unittest.TestCase):
    def test_straight_and_collinear_points(self):
        source = points((0, 0), (300, 400), (600, 800))
        original = source.copy()
        result = build(source, 100)
        self.assertEqual(source, original)
        self.assertEqual(result["lines"], [((-40, 30, 15), (560, 830, 15)),
                                           ((40, -30, 15), (640, 770, 15))])
        self.assertEqual(result["label"], (source[0], source[-1]))
        self.assertEqual(result["arcs"], [])
        self.assertEqual(result["bends"], 0)
        self.assertAlmostEqual(result["length"], 1000)

    def test_right_and_left_bends_are_short_ccw_arcs(self):
        for side in (-1, 1):
            route = points((0, 0), (1000, 0), (1000, side * 600))
            result = build(route, 200)
            self.assertEqual(len(result["lines"]), 4)
            self.assertEqual(result["bends"], 1)
            self.assertEqual(len(result["arcs"]), 2)
            self.assertAlmostEqual(result["length"], 1200 + math.pi * 100)
            self.assertAlmostEqual(result["label"][1][0], 800)
            self.assertEqual(sorted(arc[1] for arc in result["arcs"]), [100, 300])
            for center, _, first, last in result["arcs"]:
                self.assertAlmostEqual(center[0], 800)
                self.assertAlmostEqual(center[1], side * 200)
                self.assertEqual(center[2], 15)
                self.assertAlmostEqual((last - first) % math.tau, math.pi / 2)
                self.assertAlmostEqual(first, 1.5 * math.pi if side > 0 else 0)
            self.assert_tangencies(result)

    def assert_tangencies(self, result):
        for center, radius, first, last in result["arcs"]:
            for angle in (first, last):
                radial = math.cos(angle), math.sin(angle)
                point = center[0] + radius * radial[0], center[1] + radius * radial[1], center[2]
                matching = [(a, b) for a, b in result["lines"] if min(math.dist(a, point), math.dist(b, point)) < 1e-6]
                self.assertEqual(len(matching), 1)
                a, b = matching[0]
                self.assertAlmostEqual((b[0] - a[0]) * radial[0] + (b[1] - a[1]) * radial[1], 0)

    def test_oblique_reverse_and_double_trim(self):
        route = points((-1500, 0), (0, 0), (500, 500), (2500, 500))
        for pts in (route, route[::-1]):
            result = build(pts, 120, 250)
            trim = 250 * math.tan(math.pi / 8)
            self.assertAlmostEqual(result["length"], 3500 + math.sqrt(2) * 500 - trim * 4 + 125 * math.pi)
            self.assertAlmostEqual(math.dist(*result["label"]), 2000 - trim)
            self.assertEqual((len(result["lines"]), len(result["arcs"]), result["bends"]), (6, 4, 2))
            self.assert_tangencies(result)

    def test_obtuse_turn(self):
        result = build(points((-1200, 0), (0, 0), (-1000, 1000)), 100, 220)
        self.assertAlmostEqual(result["length"], 1200 + math.sqrt(2) * 1000
                               - 440 * math.tan(3 * math.pi / 8) + 220 * 3 * math.pi / 4)
        self.assert_tangencies(result)

    def test_invalid_parameters(self):
        good = points((0, 0), (1000, 0))
        for width, radius in [(0, None), (-1, 2), (200, 100), (200, 40), (200, 0), (True, None),
                              (float("inf"), None), (100, float("nan")), (None, None)]:
            with self.subTest(width=width, radius=radius), self.assertRaises(ValueError):
                build(good, width, radius)
        for route in [None, [], good[:1], [(0, 0), (1, 2)], [(0, 0, 0), (1, 2, 1)],
                      points((0, 0), (0, 0)), points((0, 0), (0, float("inf"))),
                      points((0, 0), (2000, 0), (1000, 0)), points((0, 0), (1000, 0), (1000, 1000), (0, 0))]:
            with self.subTest(route=route), self.assertRaises(ValueError):
                build(route, 200)

    def test_too_short_for_a_single_or_two_bends(self):
        for route in [points((0, 0), (50, 0), (50, 1200)), points((0, 0), (1000, 0), (1000, 150), (1800, 150))]:
            with self.assertRaises(ValueError):
                build(route, 100)

    def test_axis_crossing_and_self_contacts(self):
        for route in [points((0, 0), (2000, 0), (2000, 1000), (1000, 1000), (1000, -1000)),
                      points((0, 0), (2000, 0), (2000, 1000), (1000, 1000), (1000, 0)),
                      points((0, 0), (2000, 0), (2000, 1000), (1000, 1000), (1000, 40))]:
            with self.subTest(route=route), self.assertRaises(ValueError):
                build(route, 100)

    def test_overlapping_nonadjacent_walls_and_safe_parallel_legs(self):
        for gap in (90, 100, 101):
            route = points((0, 0), (2000, 0), (2000, 1500), (-1000, 1500), (-1000, gap), (500, gap))
            if gap > 100:
                self.assert_tangencies(build(route, 100))
            else:
                with self.assertRaises(ValueError):
                    build(route, 100)
