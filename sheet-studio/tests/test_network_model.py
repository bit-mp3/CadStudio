import math
import unittest
import network_model as n


class GeometryTests(unittest.TestCase):
    def test_supply_branches_are_not_a_continuous_elbow(self):
        net=n.tree([[[0,0,0],[1000,0,0]],[[0,0,0],[0,1000,0]]],root="N1")
        result=n.air(net,{})
        items=[p["name"] for p in result["spec"]]
        self.assertIn("Узел подключения",items)
        self.assertNotIn("Отвод",items)
        self.assertTrue(any("разветвления" in s for s in result["warnings"]))

    def test_tee_breaks_trunk_and_adds_flows(self):
        net=n.tree([[[0,0,0],[3000,0,0]],[[1500,0,0],[1500,1500,0]]])
        self.assertEqual(len(net.edges),3)
        self.assertEqual(net.total_flow({v:100 for v in net.terminals})[net.root],200)
        result=n.air(net,{"flow":"100,5"})
        self.assertEqual([r["flow"] for r in result["segments"]],[201,100.5,100.5])
        self.assertEqual(result["length"],4.5)
        self.assertEqual(sum(r["quantity"] for r in result["spec"] if r["name"]=="Тройник"),1)

    def test_crossing_is_not_a_tee_even_if_3d_projection_overlaps(self):
        for z in (0,20):
            graph=n.tree([[[0,0,0],[1000,0,0]],[[500,-500,z],[500,500,z]]])
            self.assertEqual(graph.components,[1,1])

    def test_anchor_on_axis_splits_pipe(self):
        net=n.tree([[[0,0,0],[5000,0,0]]], anchors=[[2000,0,0]])
        self.assertEqual(net.root,"N2")
        self.assertEqual(net.terminals,["N1","N3"])
        with self.assertRaises(ValueError):
            n.tree([[[0,0,0],[5000,0,0]]], anchors=[[2500,0,1]])

    def test_vertical_and_diagonal_lengths(self):
        net=n.tree([[[0,0,0],[0,3000,4000],[0,3000,5500]]])
        result=n.air(net,{})
        self.assertEqual(result["length"],6.5)
        self.assertAlmostEqual(net.bend("N2"),36.86989765)

    def test_bad_geometry_rejected(self):
        for paths in ([[[0,0,0],[0,0,0]]],[[[0,0,0],[2,0,0],[0,0,0]]],
                      [[[0,0,0],[3,0,0]],[[1,0,0],[2,0,0]]],
                      [[[0,0,0],[2,0,0],[1,1,0],[0,0,0]]],
                      [[[0,0,0],[float("inf"),2,3]]], [[[0,0,0],[True,1,0]]],
                      [[(i,0,0) for i in range(202)]],[],{}):
            with self.assertRaises(ValueError):
                n.tree(paths)

    def test_stable_topology_reordered_geometry(self):
        a,b = n.tree(n.EXAMPLE),n.tree(n.EXAMPLE[::-1])
        self.assertEqual(a.info(),b.info())
        self.assertEqual(a.edges,b.edges)

    def test_actual_reference_has_nine_independent_systems(self):
        for i in range(9):
            result=n.solve({"origin":"example","example":"reference"},{"component":i})
            self.assertEqual(len(result["topology"]["components"]),9)
            self.assertEqual(result["topology"]["component"],i)
            self.assertAlmostEqual(result["flow"],sum(e["flow"] for e in result["ends"]))


class AirTests(unittest.TestCase):
    def setUp(self):
        self.air=n.tree([[[0,0,0],[10000,0,0]]])

    def test_colebrook_and_laminar(self):
        self.assertAlmostEqual(n.coefficient(1000,.005)[0],.064)
        self.assertEqual(n.coefficient(3000,0)[1],"transition")
        self.assertAlmostEqual(n.coefficient(100000,.0002)[0],.0190054352,8)
        f,_=n.coefficient(40000,.0004)
        self.assertAlmostEqual(1/math.sqrt(f),-2*math.log10(.0004/3.7+2.51/(40000*math.sqrt(f))),9)

    def test_round_pressure_against_independent_darcy_values(self):
        # Q=0.1 m3/s, D=200 mm, A=pi/100, v=10/pi, zeta=1.5.
        result=n.air(self.air,dict(flow=360,size=dict(shape="round",width=200),
                                   zeta={"N1-N2":"1,5"},devices={"N2":15}))
        row,=result["segments"]
        self.assertAlmostEqual(row["velocity"],10/math.pi)
        self.assertAlmostEqual(row["dynamic"],60/math.pi**2)
        self.assertAlmostEqual(row["local"],90/math.pi**2)
        self.assertAlmostEqual(result["pressure"],15+row["linear"]+row["local"])
        self.assertAlmostEqual(row["surface"],2*math.pi)
        self.assertEqual(result["missing"],0)
        self.assertFalse(row["over"])

    def test_rectangular_and_limit(self):
        result=n.air(self.air,dict(flow=720,size=dict(shape="rect",width=200,height=100),limit=3))
        row,=result["segments"]
        self.assertAlmostEqual(row["dh"],400/3)
        self.assertAlmostEqual(row["velocity"],10)
        self.assertTrue(row["over"])
        self.assertEqual(result["missing"],1)
        self.assertAlmostEqual(result["surface"],6)

    def test_automatic_selects_first_passing_diameter(self):
        result=n.air(self.air,dict(flow=360,limit=4))
        row,=result["segments"]
        self.assertEqual(row["size"],"Ø180")
        self.assertLessEqual(row["velocity"],4.)
        self.assertGreater(.1/(math.pi*.16**2/4),4.)

    def test_local_losses_and_device_change_the_critical_route(self):
        network=n.tree(n.EXAMPLE)
        baseline=n.air(network,{})
        branch=min(baseline["ends"],key=lambda e:e["pressure"])
        revised=n.air(network,{"devices":{branch["id"]:500}})
        self.assertEqual(revised["critical"],branch["id"])
        self.assertAlmostEqual(revised["pressure"],branch["pressure"]+500)
        self.assertAlmostEqual(min(e["balance"] for e in revised["ends"]),0)
        self.assertTrue(all(e["balance"]>=0 for e in revised["ends"]))

    def test_root_changes_keep_per_segment_sizes(self):
        fixed={"N1-N2":{"shape":"round","width":250}}
        result=n.air(n.tree([[[0,0,0],[10000,0,0]]],root="N2"),dict(sizes=fixed))
        self.assertEqual(result["segments"][0]["size"],"Ø250")
        self.assertEqual(result["segments"][0]["end"],"N1")

    def test_digest_changes_and_bad_parameters(self):
        self.assertNotEqual(n.solve({},{})["digest"], n.solve({},dict(flow=130))["digest"])
        for bad in ({"limit":0},{"flow":math.nan},{"flow":"1e8"},{"density":True},{"system":"\n"},
                    {"flows":{"unknown":33}},{"sizes":[]},{"size":{"shape":"rect"}},{"component":False},
                    {"zeta":{"N1-N2":-1}},{"root":"N325"}):
            with self.assertRaises(ValueError, msg=bad):
                n.solve({},bad)
