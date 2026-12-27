import math
import unittest

import pipe_model as p
import pumps


def line(end=(10000,0,0),start=(0,0,0)):
    return dict(origin="manual",paths=[[start,end]],anchorPoints=[start])


class Water(unittest.TestCase):
    def solve(self,**options):
        return p.solve(line(),options,"water")

    def test_one_round_pipe_matches_poiseuille_and_local_pressure(self):
        r=self.solve(flow=.001,series="20",viscosity=1,density=1000,roughness=0,free=8,equipment=2,
                     supply=5,reserve=10,pipes={"N1-N2":{"zeta":3.5}})
        row,=r["segments"]
        self.assertEqual(row["regime"],"laminar")
        self.assertAlmostEqual(row["linear"],128*.001*10*1e-6/(math.pi*.02**4),9)
        self.assertAlmostEqual(row["local"],3.5*500*(1e-6/(math.pi*.01**2))**2,10)
        self.assertAlmostEqual(r["head"],(5+row["loss"]/(1000*p.G))*1.1)
        self.assertAlmostEqual(r["pump"]["flow"],.0036)
        self.assertEqual(r["missing"],0)

    def test_static_head_not_added_to_return(self):
        source=line((0,0,20000))
        hot=p.solve(source,dict(system="Т3",free=3),"water")
        circ=p.solve(source,dict(system="Т4",free=3),"water")
        self.assertEqual(hot["vertical"],20)
        self.assertFalse(hot["reverse"])
        self.assertTrue(circ["reverse"])
        self.assertAlmostEqual(hot["head"]-circ["head"],20)
        self.assertEqual(circ["pump"]["items"],[])
        self.assertFalse(circ["pump"]["source"])
        automatic=p.solve(source,dict(system="Т4",supply=20),"water")
        self.assertAlmostEqual(automatic["head"],automatic["segments"][0]["headLoss"])
        self.assertEqual(automatic["ends"][0]["free"],0)

    def test_critical_path_includes_free_head_and_counts(self):
        data={"origin":"manual","paths":[[[0,0,0],[1000,0,0],[2000,0,0]],[[1000,0,0],[1000,4000,0]]]}
        r=p.solve(data,dict(flow=.2,fixtures={"N4":{"kind":"wc","flow":.1,"count":3,"free":35}}),"water")
        self.assertEqual(r["critical"],"N4")
        self.assertAlmostEqual(r["flow"],.5)
        self.assertAlmostEqual(r["segments"][0]["flow"],.5)
        self.assertEqual(next(row["quantity"] for row in r["spec"] if row["name"]=="Унитаз"),3)
        self.assertGreater(next(v["balance"] for v in r["ends"] if v["id"]=="N3"),0)
        self.assertTrue(all(row["critical"]==(row["id"] in ("N1-N2","N2-N4")) for row in r["segments"]))

    def test_supply_already_sufficient(self):
        r=self.solve(supply=80)
        self.assertEqual(r["head"],0)
        self.assertTrue(all(row["status"]=="off" for row in r["pump"]["items"]))

    def test_missing_and_explicit_zero(self):
        self.assertEqual(self.solve()["missing"],1)
        self.assertEqual(self.solve(pipes={"N1-N2":{"zeta":0}})["missing"],0)

    def test_root_tee_is_not_two_fittings_in_series(self):
        data=dict(paths=[[[0,0,0],[1000,0,0]],[[0,0,0],[0,1000,0]]])
        settings=dict(flow=.15,root="N1",pipes={"N1-N2":{"d":40},"N1-N3":{"d":50}})
        result=p.solve(data,settings,"water")
        parts=[item for item in result["spec"] if item["unit"]!="м"]
        self.assertEqual([(t["name"],t["size"]) for t in parts],[("Узел подключения","Ø40 / Ø50")])
        self.assertTrue(any("разветвления" in s for s in result["warnings"]))

    def test_diameter_rounds_up_or_signals_limit(self):
        r=self.solve(flow=.3,limit=1,series="25 15 20")
        self.assertEqual(r["segments"][0]["diameter"],20)
        self.assertTrue(self.solve(flow=.7,series="12")["segments"][0]["issues"])
        self.assertTrue(self.solve(pipes={"N1-N2":{"d":8}})["segments"][0]["issues"])

    def test_invalid_supply(self):
        for options in (dict(flow=0),dict(limit=False),dict(system="К1"),dict(root="X"),dict(series="25 25"),
                        dict(series=""),dict(roughness=30,series="5"),dict(fixtures={"N2":{"count":1.2}}),
                        dict(fixtures={"N2":{"kind":"rain"}}),dict(pipes={"N1-N2":{"slope":1}}),
                        dict(system="Т4",fixtures={"N2":{"kind":"basin"}}),dict(tag="x\n"),
                        dict(pipes={"N2-N3":{}}),dict(fixtures={"N1":{}}),dict(material={}),dict(parts={"0":{}})):
            with self.subTest(options=options),self.assertRaises(ValueError):
                self.solve(**options)

    def test_multi_network_and_example(self):
        source=dict(origin="manual",paths=[[[0,0,0],[400,0,0]],[[0,100,0],[200,100,0]]])
        self.assertAlmostEqual(p.solve(source,dict(component=1,parts={"0":{"component":0,"flow":.8}}),"water")["length"],.2)
        with self.assertRaises(ValueError):
            p.solve(source,dict(component=1,parts={"0":{"component":0,"flow":-1}}),"water")
        for medium,q in (("water",.52),("drain",2.3)):
            source=p.example(medium)
            result=p.solve(source,p.start(medium,source),medium)
            self.assertAlmostEqual(result["flow"],q)
            self.assertEqual(len(result["ends"]),3)
            self.assertEqual(len(result["segments"]),9)


class Gravity(unittest.TestCase):
    def test_limit_manning_to_gentle_slopes(self):
        source=line((2,0,3000))
        r=p.solve(source,dict(flow=15,mode="check"),"drain")
        row=r["segments"][0]
        self.assertEqual(row["slope"],1500)
        self.assertTrue(row["issues"])
        self.assertIsNone(row["velocity"])
        self.assertIsNone(row["capacity"])
        self.assertGreater(r["pending"],0)

    def test_component_default_direction_and_mode_are_local(self):
        source=dict(origin="selection",paths=[[[0,0,0],[1000,0,0]],[[0,1000,20],[1000,1000,0]]],
                    anchorPoints=[[0,0,0]])
        self.assertEqual(p.solve(source,{},"drain")["design"]["mode"],"design")
        other=p.solve(source,dict(component=1),"drain")
        self.assertEqual(other["design"]["mode"],"check")
        self.assertAlmostEqual(other["segments"][0]["slope"],.02)

    def test_actual_bends_follow_designed_gradients(self):
        source=dict(origin="manual",paths=[[(0,0,0),(1000,0,0),(2000,0,0)]])
        r=p.solve(source,dict(series="100",pipes={"N2-N3":{"slope":.08}}),"drain")
        self.assertTrue(any(row["name"]=="Отвод" and "3.4°" in row["size"] for row in r["spec"]))

    def test_half_full_independent_check(self):
        q,v=p.circular(.1,.5,.02,.013)
        self.assertAlmostEqual(v,(.1/4)**(2/3)*math.sqrt(.02)/.013)
        self.assertAlmostEqual(q,math.pi*.1**2/8*v*1000)
        maximum,fill,speed=p.normal_depth(.1,q,.02,.013,.7)
        self.assertGreater(maximum,q)
        self.assertAlmostEqual(fill,.5)
        self.assertAlmostEqual(speed,v)
        self.assertEqual(p.normal_depth(.1,q*2,.02,.013,.5)[1:],(None,None))

    def test_design_levels_track_invert_and_lengths(self):
        r=p.solve(line(),dict(originZ=-2,series="100",slope=.02),"drain")
        section=r["segments"][0]
        self.assertAlmostEqual(section["invertIn"],-1.8)
        self.assertAlmostEqual(section["invertOut"],-2)
        self.assertAlmostEqual(section["z1"],-1.75)
        self.assertAlmostEqual(section["length"],math.hypot(10,.2))
        self.assertEqual(r["outlet"],-2)
        self.assertEqual(r["problems"],0)
        self.assertTrue(r["reverse"])

    def test_incoming_slope_uses_plan_length_unchanged(self):
        for z,blocked in ((-200,True),(0,True),(200,False)):
            r=p.solve(line((6000,8000,z)),dict(mode="check",series="100",originZ=-1.05),"drain")
            row=r["segments"][0]
            self.assertAlmostEqual(row["slope"],z/10000)
            self.assertAlmostEqual(row["invertOut"],-1.10)
            self.assertEqual(row["blocked"],blocked)
            self.assertEqual(r["problems"],int(blocked))
            if blocked:self.assertIsNone(row["velocity"])

    def test_per_segment_slope_and_diameter(self):
        source=dict(origin="manual",paths=[[(0,0,0),(1000,0,0),(2000,0,0)]])
        r=p.solve(source,dict(pipes={"N2-N3":{"slope":.035,"d":160}},slope=.01),"drain")
        self.assertEqual([x["diameter"] for x in r["segments"]],[160,160])
        self.assertAlmostEqual(r["ends"][0]["z"],.045)
        r=p.solve(source,dict(pipes={"N2-N3":{"d":160},"N1-N2":{"d":100}}),"drain")
        self.assertTrue(r["segments"][0]["blocked"])

    def test_riser_is_not_an_open_channel(self):
        for height in (2500,-2500):
            r=p.solve(line((0,0,height)),{},"drain")
            self.assertEqual(r["pending"],1)
            row=r["segments"][0]
            self.assertEqual(row["blocked"],height<0)
            for key in ("capacity","depth","velocity","slope"):
                self.assertIsNone(row[key])
        self.assertFalse(p.solve(line((0,0,3000)),dict(pipes={"N1-N2":{"d":90}}),"drain")["pending"])

    def test_insufficient_capacity_and_invalid_parameters(self):
        r=p.solve(line(),dict(series="32",flow=500),"drain")
        self.assertTrue(r["segments"][0]["blocked"])
        self.assertIsNone(r["segments"][0]["depth"])
        for options in (dict(slope=-1),dict(depth=.95),dict(manning=0),dict(mode="bad"),dict(system="В1"),
                        dict(flow=math.nan),dict(pipes={"N1-N2":{"zeta":0}})):
            with self.subTest(options=options),self.assertRaises(ValueError):
                p.solve(line(),options,"drain")


class PumpTests(unittest.TestCase):
    def test_published_values_and_no_extrapolation(self):
        curve=pumps.REFERENCE["Pedrollo 3CRm 80"]
        self.assertEqual(pumps.head(curve,1.8),31)
        self.assertAlmostEqual(pumps.head(curve,2.1),29)
        self.assertIsNone(pumps.head(curve,0))
        self.assertIsNone(pumps.head(curve,5))
        r=pumps.select(1.8,25,allow_reference=True)
        self.assertEqual(r["items"][0]["name"],"Pedrollo 3CRm 80")
        self.assertTrue(r["source"].startswith("https://www.pedrollo.com/"))

    def test_custom_with_commas_and_excel_tabs(self):
        r=pumps.select(.8,20,"Марка;Q;H\nX;1;18\nX;0,2;32\nY\t0\t10\nY\t1\t3",allow_reference=True)
        self.assertTrue(r["custom"])
        self.assertFalse(r["source"])
        self.assertAlmostEqual(r["items"][0]["head"],21.5)
        self.assertEqual(r["items"][1]["status"],"low")
        for bad in ("","bad","X;1;20","X;1;3\nX;1;4","X;1;0\nX;2;-1",{}, "x"*24001,
                    "Модель;Q л/с;H кПа\nPump;0;30\nPump;2;20"):
            with self.subTest(bad=str(bad)[:12]),self.assertRaises(ValueError):
                pumps.read(bad)
