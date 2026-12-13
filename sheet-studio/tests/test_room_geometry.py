import json
import math
import unittest

from room_geometry import measure, _covered


BOX = [(0, 0), (4000, 0), (4000, 3000), (0, 3000)]
AXES = [(-100, -100), (4100, -100), (4100, 3100), (-100, 3100)]
CORNER = [(0, 0), (4000, 0), (4000, 1000), (1000, 1000), (1000, 4000), (0, 4000)]


class RoomGeometryTests(unittest.TestCase):
    def test_course_facades_stay_on_inner_face(self):
        for mode,source in (("inside",BOX),("axes",AXES)):
            for sides,area in [([],13.44),([0],13.02),([0,3],12.71),([0,1,2,3],12)]:
                shape=measure(source,mode,200,exterior=sides)
                self.assertEqual((shape["inside"],shape["thermal"],shape["axes"]),(12,area,13.44))
        widths=[500,200,100,300]
        shape=measure(BOX,thickness=widths,exterior=[0,3])
        self.assertAlmostEqual(shape["thermal"],4.1*3.05)
        self.assertEqual(measure(shape["axesPath"],"axes",widths,exterior=[0,3])["thermalPath"],
                         shape["thermalPath"])
        self.assertEqual(measure(BOX[::-1],thickness=200,exterior=[1,2])["thermal"],12.71)

    def test_course_recess_and_invalid_edges(self):
        for sides in ([0], [1,3], [0,1,5]):
            shape=measure(CORNER,thickness=200,exterior=sides)
            self.assertLess(shape["inside"],shape["thermal"])
            self.assertLess(shape["thermal"],shape["axes"])
        self.assertFalse(_covered([(0,0),(4000,0),(0,4000)],CORNER))
        recess=[(0,0),(4000,0),(4000,3000),(2050,3000),(2050,2200),
                (1950,2200),(1950,3000),(0,3000)]
        result=measure(recess,thickness=200,exterior=[2,3,4,5,6])
        self.assertEqual(result["thermal"],12.94)
        self.assertIsNone(result["axes"])
        for sides in ([4],[-1],[True],[0,0],"0",{}):
            with self.assertRaises(ValueError):
                measure(BOX,thickness=200,exterior=sides)
        with self.assertRaises(ValueError):
            measure(BOX,"pair",other=AXES,exterior=[0])
        with self.assertRaises(ValueError):
            measure(BOX,exterior=[])

    def test_unknown_wall_does_not_invent_an_area(self):
        for mode, missing in (("inside", "axes"), ("axes", "inside")):
            result = measure(BOX + [BOX[0]], mode)
            self.assertEqual(result[mode], 12)
            self.assertIsNone(result[missing])
            self.assertEqual(result[missing + "Path"], [])
            self.assertEqual(result[mode + "Path"], list(map(list, BOX)))
            self.assertEqual(result["point"], [2000, 1500])
            self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)

    def test_wall_shift_in_both_directions_and_windings(self):
        for winding in (1, -1):
            for mode, source in (("inside", BOX), ("axes", AXES)):
                data = measure(source[::winding], mode, 200)
                self.assertEqual(data["insidePath"], list(map(list, BOX[::winding])))
                self.assertEqual(data["axesPath"], list(map(list, AXES[::winding])))
                self.assertEqual((data["inside"], data["axes"]), (12., 13.44))
                self.assertEqual(data["point"], [2000, 1500])

    def test_wall_thickness_by_original_edge(self):
        walls = [200, 400, 300, 100]
        result = measure(BOX, "inside", walls)
        enlarged = [[-50, -100], [4200, -100], [4200, 3150], [-50, 3150]]
        self.assertEqual(result["axesPath"], enlarged)
        self.assertEqual(result["axes"], 4.25 * 3.25)
        self.assertEqual(measure(enlarged, "axes", walls)["insidePath"], result["insidePath"])

    def test_l_shaped_room_has_label_inside(self):
        result = measure(CORNER, thickness=200)
        self.assertEqual(result["inside"], 7)
        self.assertAlmostEqual(result["axes"], 4.2 ** 2 - 3 ** 2)
        x, y = result["point"]
        self.assertTrue(0 < x < 4000 and 0 < y < 4000 and min(x, y) < 1000)
        self.assertEqual(measure(result["axesPath"], "axes", 200)["insidePath"],
                         result["insidePath"])

    def test_triangle_and_rotated_room_far_from_origin(self):
        triangle = [(0, 0), (3000, 0), (0, 4000)]
        result = measure(triangle, "axes", 200)
        self.assertAlmostEqual(result["inside"], 6 * 0.9 ** 2)
        self.assertAlmostEqual(result["axes"], 6)
        far = [(1e11 + .6*x - .8*y, -1e11 + .8*x + .6*y) for x, y in BOX]
        result = measure(far, "inside", 200)
        self.assertAlmostEqual(result["inside"], 12)
        self.assertAlmostEqual(result["axes"], 13.44)
        self.assertLess(math.dist(result["point"], (1e11, -1e11 + 2500)), .001)

    def test_collinear_segments_and_explicit_closure(self):
        split = [AXES[0], (-50, -100), *AXES[1:], AXES[0]]
        result = measure(split, "axes", [200] * 5)
        self.assertEqual(result["inside"], 12)
        with self.assertRaises(ValueError):
            measure(split, "axes", [100, 200, 200, 200, 200])

    def test_pair_uses_actual_boundaries_independently_of_order(self):
        outer = [(-20, -40), (4190, -50), (4450, 3060), (-100, 3400)]
        for first, second in ((BOX, outer), (outer, BOX)):
            paired = measure(first, "pair", other=second)
            self.assertEqual(paired["axes"], measure(outer)["inside"])
            self.assertEqual(paired["inside"], 12)
            self.assertEqual(paired["point"], [2000, 1500])

    def test_disjoint_touching_crossing_or_equal_pairs(self):
        for bad in ([(x + 5000, y) for x, y in BOX], [(x + 500, y) for x, y in BOX],
                    BOX, [(0, 200), (30, 200), (100, 100)], None):
            with self.subTest(other=bad), self.assertRaises(ValueError):
                measure(BOX, "pair", other=bad)
        # All three vertices are inside, but the hypotenuse exits the L.
        with self.assertRaises(ValueError):
            measure(CORNER, "pair", other=[(500, 500), (3500, 500), (500, 3500)])

    def test_too_thick_walls_or_disappearing_niche(self):
        for thickness in (3000, 3100, 5000):
            with self.assertRaises(ValueError):
                measure(BOX, "axes", thickness)
        notch = [(0, 0), (4000, 0), (4000, 4000), (2000, 4000),
                 (2000, 1000), (1900, 1000), (1900, 4000), (0, 4000)]
        with self.assertRaises(ValueError):
            measure(notch, "inside", 200)

    def test_bad_geometry_and_inputs(self):
        for bad in (None, [], BOX[:2], [(0, 0), (10, 0), (100, 0)],
                    [BOX[0], BOX[1], BOX[3], BOX[2]], [*BOX, (2000, 0)],
                    [BOX[0], BOX[1], (1000, 0), *BOX[2:]], [BOX[0], *BOX],
                    [*BOX, (math.nan, 0)], [*BOX, (True, 1)], [*BOX, (1, 2, 3)]):
            with self.subTest(points=bad), self.assertRaises(ValueError):
                measure(bad)
        for width in (-20, math.inf, None, "200", [100]*3, [0, 100, 100, 100], True):
            with self.subTest(width=width), self.assertRaises(ValueError):
                measure(BOX, thickness=width)
        with self.assertRaises(ValueError):
            measure(BOX, "other")
