import math
import unittest

import tgv_style
import vent_symbols


class ShadedMarkTests(unittest.TestCase):
    def assert_marks(self, data, count):
        rings = [(c, r) for c, r in data["circles"] if r > 20]
        curves = data["arcs"][2*data["bends"]:]
        self.assertEqual(len(rings), count)
        self.assertEqual(len(curves), count)
        for (c, r), (o, radius, a, b) in zip(rings, curves):
            sweep = (b-a) % math.tau
            self.assertLess(sweep, math.pi)
            for i in range(11):
                angle = a+sweep*i/10
                p = (o[0]+radius*math.cos(angle), o[1]+radius*math.sin(angle), o[2])
                self.assertLessEqual(math.dist(c,p), r+1e-6)
                if i in (0,10):
                    self.assertAlmostEqual(math.dist(c,p), r)

    def test_short_leg_and_long_tee_match_three_outlets(self):
        for mirror in (False, True):
            for angle in (0,90,180,270):
                data = vent_symbols.symbol(dict(style="tgv",kind="assembly",mirror=mirror,
                                                angle=angle,shadow="auto"))
                self.assert_marks(dict(data,bends=2),3)
        paths = [[(0,0,0),(0,1600,0)],[(0,800,0),(720,800,0)]]
        self.assert_marks(tgv_style._path(paths,140,None,"end",200,False,dict(shadow="auto")),2)

    def test_flip_keeps_faces_and_reverses_round_shadow(self):
        def route(**settings):
            return tgv_style._path([[(0,0,10),(335,0,10)]],160,None,"end",200,False,
                                   dict(shadow="auto",**settings))
        normal,other=route(),route(flips=[0])
        self.assert_marks(normal,1)
        self.assertEqual(normal["circles"],other["circles"])
        self.assertNotEqual(normal["arcs"],other["arcs"])
