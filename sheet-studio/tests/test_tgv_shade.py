"""Side-specific duct shadows, independent of AutoCAD and its display settings."""

import math
import unittest

import tgv_path
import tgv_shade


def build(*routes, z=0, **kwargs):
    axes = [[(x, y, z) for x, y in path] for path in routes]
    return tgv_path.build(axes, 100, ends="none", **kwargs)


def box(face):
    x, y, _ = zip(*face)
    return min(x), min(y), max(x), max(y)


class ShadeTests(unittest.TestCase):
    def assert_convex(self, faces, z):
        for face in faces:
            self.assertEqual(len(face), 4)
            for i, (x, y, h) in enumerate(face):
                self.assertEqual(h, z)
                u, v, _ = face[(i+1) % 4]
                a, b, _ = face[(i+2) % 4]
                self.assertGreater((u-x)*(b-y) - (v-y)*(a-x), 0)

    def test_sides_rotation_and_reversal(self):
        line = [(0, 0), (600, 0)]
        for points, side, expected in [
                (line, "left", (0, 50, 600, 62)),
                (line[::-1], "left", (0, -62, 600, -50)),
                (line, "right", (0, -62, 600, -50)),
                (line, "auto", (0, -62, 600, -50)),
                (line[::-1], "auto", (0, -62, 600, -50)),
                ([(0, 0), (0, 600)], "left", (-62, 0, -50, 600))]:
            faces = tgv_shade.strips(build(points, z=155), 100, side, 12)
            self.assert_convex(faces, 155)
            self.assertEqual([box(face) for face in faces], [expected])

    def test_automatic_separation_and_local_override(self):
        data = build([(0, 150), (600, 150)], [(0, -150), (600, -150)])
        self.assertEqual([box(f) for f in tgv_shade.strips(data, 100, "auto", 12)],
                         [(0, 200, 600, 212), (0, -212, 600, -200)])
        self.assertEqual([box(f) for f in tgv_shade.strips(data, 100, "auto", 12, [0])],
                         [(0, 88, 600, 100), (0, -212, 600, -200)])

    def test_tee_uses_real_wall_intervals_without_double_coverage(self):
        main = [(0, 0), (600, 0)]
        for branch in [[(300, 0), (300, 500)], [(300, 500), (300, 0)]]:
            data = build(main, branch)
            faces = tgv_shade.strips(data, 100, "left", 12)
            self.assert_convex(faces, 0)
            self.assertEqual([box(f) for f in faces[:2]], [(0, 50, 250, 62), (350, 50, 600, 62)])
            self.assertEqual(box(faces[-1])[1::2], (62, 500))
            auto = tgv_shade.strips(data, 100, "auto", 12)
            self.assertEqual(box(auto[0]), (0, -62, 600, -50))
            self.assertEqual(box(auto[1])[1::2], (50, 500))

    def test_no_shadow_across_unit_or_at_caps(self):
        data = build([(0, 0), (1200, 0)], unit=True)
        faces = tgv_shade.strips(data, 100, "right", 18)
        self.assertEqual([box(f) for f in faces], [(0, -68, 400, -50), (800, -68, 1200, -50)])
        preset = build([(-200, 0), (-1200, 0)], [(200, 0), (1200, 0)])
        faces = tgv_shade.strips(preset, 100, "left", 18)
        self.assertEqual([box(f) for f in faces], [(-1200, -68, -200, -50), (200, 50, 1200, 68)])

    def test_auto_follows_exterior_of_both_bend_directions(self):
        for turn in (1, -1):
            data = build([(0, 0), (1000, 0), (1000, turn*600)], z=-20)
            center = data["axis_arcs"][0][0]
            faces = tgv_shade.strips(data, 100, "auto", 12)
            self.assert_convex(faces, -20)
            self.assertLessEqual(len(faces), 12)
            for face in faces[2:]:
                for pt in face:
                    self.assertGreaterEqual(math.dist(pt, center), 150-1e-6)
            for straight, arc in ((faces[0], faces[2]), (faces[1], faces[-1])):
                self.assertEqual(sum(min(math.dist(p, q) for q in straight) < 1e-6 for p in arc), 2)

    def test_inner_tight_radius_and_switch_clear_channel(self):
        data = build([(0, 0), (600, 0), (600, 500)], radius=55)
        center = data["axis_arcs"][0][0]
        for flips in ([], [0], [1]):
            faces = tgv_shade.strips(data, 100, "left", 18, flips)
            self.assert_convex(faces, 0)
            for face in faces[2:]:
                distances = [math.dist(pt, center) for pt in face]
                self.assertGreater(min(distances), 0)
                self.assertTrue(max(distances) < 5+1e-6 or min(distances) > 105-1e-6)

    def test_invalid_settings(self):
        data = build([(0, 0), (1200, 0)])
        for side, depth, flips in [("bad", 10, []), ("auto", None, []),
                                   ("auto", True, []), ("left", math.nan, []),
                                   ("left", 51, []), ("left", 10, [-1]),
                                   ("right", 10, [False]), ("auto", 10, [1])]:
            with self.assertRaises(ValueError):
                tgv_shade.strips(data, 100, side, depth, flips)
