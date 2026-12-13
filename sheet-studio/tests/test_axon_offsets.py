"""Transfer lines measured in the nine-riser TGV example."""

import unittest

import vent_axon


def offsets(shape):
    return [(a, b) for a, b in shape["axes"] if abs(a[1]-b[1]) < 1e-6]


class ReferenceOffsets(unittest.TestCase):
    def test_six_storeys_and_two_horizontal_transfers_on_three_risers(self):
        shape = vent_axon.preview(dict(origin="reference"))
        horizontal = offsets(shape)
        self.assertEqual(len(horizontal), 36)
        self.assertEqual(len(shape["axes"]) - len(horizontal), 45)
        for i, sign in ((0, 1), (5, 1), (8, -1)):
            x = shape["anchors"][i][0]
            local = [(sign*(a[0]-x), sign*(b[0]-x), a[1]) for a,b in horizontal
                     if max(abs(a[0]-x),abs(b[0]-x)) < 1300]
            self.assertEqual(len(local), 12)
            for floor in range(6):
                y = floor*4100 + (1009 if floor >= 3 else 0)
                for values in ((375,1203.1788,y),(-442.6202,-779.0165,y+117.3797)):
                    self.assertTrue(any(max(abs(a-b) for a,b in zip(row,values)) < .001 for row in local))
            drops = sorted(sign*(a[0]-x) for a,b in shape["lines"]
                           if abs(a[0]-x)<1300 and abs(a[0]-b[0])<.001 and
                           abs(a[1]-b[1]-2800)<.001 and -1000<a[1]<200)
            self.assertEqual([round(s,3) for s in drops], [-779.017,421.826,889.223])

    def test_reference_manual_projection_and_custom_drops(self):
        def draw(**opts):
            return vent_axon.preview(dict(origin="reference", options=dict(floors=1, **opts)))
        auto = draw()
        custom = draw(drops=[1950]+[2800]*23)
        self.assertEqual(len(offsets(auto)),6)
        self.assertEqual(auto["ports"], custom["ports"])
        self.assertEqual(auto["grillePoints"][1:], custom["grillePoints"][1:])
        self.assertAlmostEqual(custom["grillePoints"][0][1] - auto["grillePoints"][0][1], 850)
        self.assertEqual(draw(lead=9000)["stats"]["outlets"], 24)
        self.assertEqual(draw(drop=0)["stats"]["outlets"], 24)
        for options in (dict(direction="right"),dict(direction="left"),dict(ends="none"),
                        dict(riser=False)):
            self.assertFalse(offsets(draw(**options)))
