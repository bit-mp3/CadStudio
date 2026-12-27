from copy import deepcopy
import json
import math
import unittest

import coordination as geo
import engineering as eng


class CoordinationTests(unittest.TestCase):
    def test_closest_points_skew_reversed_and_degenerate(self):
        a,b=(0,0,0),(400,0,0)
        c,d=(30,-20,55),(30,300,55)
        self.assertEqual(geo.segments(a,b,c,d),(55.,(30.,0.,0.),(30.,0.,55.)))
        self.assertAlmostEqual(geo.segments(d,c,b,a)[0],55)
        self.assertEqual(geo.segments(a,a,c,d)[0],math.hypot(30,55))
        self.assertEqual(geo.segments((1,2),(1,2),(7,10),(7,10))[0],10)

    def test_cylinders_parallel_flat_ends_and_offset(self):
        a=geo.solid("S1","A",(0,0,0),(500,0,0),100)
        for start,end,expected in [
                ((580,0,0),(750,0,0),80),((750,160,0),(580,160,0),100),
                ((0,135,0),(800,135,0),35),((0,100,0),(500,100,0),0)]:
            b=geo.solid("S2","B",start,end,100)
            for x,y in ((a,b),(b,a)):
                gap,p,q=geo.distance(x,y)
                self.assertAlmostEqual(gap,expected)
                self.assertAlmostEqual(math.dist(p,q),gap)
        b=geo.solid("S2","B",(580,0,0),(750,0,0),100)
        self.assertEqual(geo.conflicts([a,b],80),([],0))
        self.assertEqual(geo.conflicts([a,b],81)[1],1)

    def test_flat_pipe_end_versus_transverse_pipe_or_duct(self):
        for origin,scale in [((0,0,0),1),((1300000,3140000,56000),-1)]:
            def at(x,y,z):
                return geo.plus(origin,(x*scale,y*scale,z))
            a=geo.solid("S1","A",at(0,0,0),at(500,0,0),100)
            for x,width,height,expected in [(605,100,0,55),(600,100,0,50),(550,100,0,0),
                                           (549,100,0,-1),(555,20,60,45),(510,20,60,0)]:
                b=geo.solid("S2","B",at(x,-300,0),at(x,300,0),width,height)
                for first,second in ((a,b),(b,a)):
                    gap,p,q=geo.distance(first,second)
                    self.assertAlmostEqual(gap,expected,places=5)
                    if expected>=0:
                        self.assertAlmostEqual(math.dist(p,q),expected,places=5)
                hits,count=geo.conflicts([a,b],50)
                self.assertEqual(count,int(expected<50))
                if count:
                    self.assertEqual(hits[0]["overlap"],expected<0)

    def test_flat_end_diagonal_clearances(self):
        a=geo.solid("S1","A",(0,0,0),(500,0,0),100)
        # Closest point on the rim to a transverse cylinder and a duct corner.
        for b,expected in [
                (geo.solid("S2","B",(580,-200,110),(580,200,110),40),80),
                (geo.solid("S3","C",(590,-200,125),(590,200,125),20,30),100),
                (geo.solid("S4","D",(540,-200,80),(540,200,80),100),0)]:
            gap,p,q=geo.distance(a,b)
            self.assertAlmostEqual(gap,expected,places=4)
            self.assertAlmostEqual(math.dist(p,q),expected,places=4)
            self.assertAlmostEqual(geo.distance(b,a)[0],expected,places=4)
            self.assertEqual(geo.conflicts([a,b],expected)[1],int(expected==0))

    def test_parallel_nested_profiles(self):
        a=geo.solid("S1","A",(0,0,0),(500,0,0),100)
        b=geo.solid("S2","B",(240,0,0),(260,0,0),20)
        self.assertAlmostEqual(geo.distance(a,b)[0],-60)
        self.assertAlmostEqual(geo.distance(b,a)[0],-60)


    def test_circle_to_duct_and_insulation(self):
        box=geo.solid("S1","D",(0,0,0),(500,0,0),400,150,10)
        pipe=geo.solid("S2","P",(100,-300,156),(100,500,156),40,0,7)
        self.assertAlmostEqual(geo.distance(box,pipe)[0],44.)
        self.assertAlmostEqual(geo.distance(pipe,box)[0],44.)
        hits,count=geo.conflicts([box,pipe],50)
        self.assertEqual(count,1)
        self.assertFalse(hits[0]["overlap"])
        self.assertAlmostEqual(hits[0]["point"][2],107.)

    def test_orthogonal_rotated_and_contained_boxes(self):
        box=geo.solid("S1","A",(0,0,0),(800,0,0),400,200)
        for z,expected in ((160,10),(150,0),(130,-20)):
            diag=geo.solid("S2","B",(0,-400,z),(800,400,z),100,100)
            self.assertAlmostEqual(geo.distance(box,diag)[0],expected)
        vertical=geo.solid("S2","V",(860,255,0),(860,255,500),60,30)
        self.assertAlmostEqual(geo.distance(box,vertical)[0],50.)
        inner=geo.solid("S2","C",(300,0,0),(400,0,0),100,80)
        hits,count=geo.conflicts([box,inner],0)
        self.assertTrue(count==1 and hits[0]["overlap"])
        self.assertAlmostEqual(geo.distance(inner,box)[0],-140.)

    def test_ignore_own_system_and_bound_display_not_totals(self):
        pipes=[geo.solid("S"+str(i),"P",(0,0,0),(400,0,0),10+i) for i in range(1,11)]
        self.assertEqual(geo.conflicts([pipes[0]]*3,500)[1],0)
        hits,count=geo.conflicts(pipes,0,limit=4)
        self.assertEqual((len(hits),count),(4,45))
        self.assertEqual(hits[0]["gap"],-19.5)
        self.assertEqual(hits,sorted(hits,key=lambda p:p["gap"]))


class EngineeringTests(unittest.TestCase):
    def setUp(self):
        self.data=eng.example()
        self.view=eng.evaluate(self.data)

    def test_all_systems_roundtrip_recomputes(self):
        view=self.view
        self.assertEqual(view["digest"],eng.evaluate(json.loads(json.dumps(self.data)))["digest"])
        self.assertEqual([x["medium"] for x in view["systems"]],["air","water","drain","heat"])
        self.assertEqual((len(view["routes"]),len(view["devices"])),(26,2))
        self.assertEqual((view["total"]["area"],view["total"]["sections"]),(40,18))
        self.assertAlmostEqual(view["total"]["length"],56.20328,places=5)
        self.assertGreater(view["totalConflicts"],0)
        self.assertEqual(sum(r["sections"] for r in view["rooms"]),sum(r["count"] for r in view["devices"]))
        self.assertEqual([p["num"] for p in view["materials"]],list(range(1,1+len(view["materials"]))))
        self.assertEqual(eng.schedule(view)[1][0]["num"],"1")

    def test_room_boundary_storey_and_ambiguity(self):
        rooms=self.view["rooms"]
        self.assertEqual(eng.room_at((500,200,0),rooms),("S4.R1","auto"))
        self.assertEqual(eng.room_at((0,200,500),rooms),(None,"boundary"))
        self.assertEqual(eng.room_at((6100,100,0),rooms),(None,"outside"))
        self.assertEqual(eng.room_at((500,200,5000),rooms),(None,"outside"))
        self.assertEqual(eng.room_at((500,200,500),rooms*2),(None,"boundary"))

    def test_manual_room_connections_and_ignore(self):
        self.data["assignments"]={"S1.N7":"-","S1.N9":"S4.R1","S2.N5":"S4.R2"}
        first,second=eng.evaluate(self.data)["rooms"]
        self.assertEqual((first["supply"],second["supply"],second["fixtures"]),(120,0,1))
        self.assertTrue(any(x["part"]=="S4.R2" and "Приток" in x["message"]
                            for x in eng.evaluate(self.data)["issues"]))
        eng.find(self.data,"S1")["shift"][2]+=10000
        issues=eng.evaluate(self.data)["issues"]
        self.assertTrue(any(x["part"]=="N9" and "Ручная" in x["message"] for x in issues))
        self.data["assignments"]["S1.N7"]="S4.R7"
        with self.assertRaises(ValueError):
            eng.evaluate(self.data)

    def test_connection_is_not_a_fixture(self):
        view=deepcopy(self.view)
        view["terminals"]=[dict(view["terminals"][3],kind="point",point=(500,500,500),count=3)]
        eng.link_rooms(view,{})
        room=view["rooms"][0]
        self.assertEqual((room["connections"],room["fixtures"]),(3,0))

    def test_inactive_branch_not_added_to_materials(self):
        room=eng.find(self.data,"S4")["model"]["settings"]["rooms"][1]
        room.update(interior=True,faces={},bridges=0,air=0,valve=100)
        view=eng.evaluate(self.data)
        parts=lambda v:sum(p["quantity"] for p in v["materials"] if p["key"]=="S4" and p["unit"]=="м")
        self.assertEqual(parts(self.view)-parts(view),28)
        self.assertTrue(any("не включены" in issue["message"] for issue in view["issues"]))

    def test_calculation_readiness_is_distinct_from_dimensions(self):
        self.assertTrue(self.view["systems"][-1]["ready"])
        room=eng.find(self.data,"S4")["model"]["settings"]["rooms"][1]
        room.update(zeta="")
        water=eng.find(self.data,"S2")["model"]["settings"]
        water.update(pipes={route["part"]:dict(zeta=0,d=4) for route in self.view["routes"] if route["key"]=="S2"})
        view=eng.evaluate(self.data)
        for system in view["systems"]:
            self.assertFalse(system["ready"])
            self.assertEqual(system["canSchedule"],system["medium"]!="drain")

    def test_apply_air_is_explicit_only_one_room(self):
        old=deepcopy(self.data)
        self.assertEqual(eng.apply_air(self.data,"S4.R1","supply")["air"],45)
        new=eng.evaluate(self.data)
        self.assertEqual([x["air"] for x in new["rooms"]],[120,30])
        self.assertGreater(new["total"]["watts"],self.view["total"]["watts"])
        self.assertEqual(old["items"][:3],self.data["items"][:3])
        with self.assertRaises(ValueError):
            eng.apply_air(self.data,"S4.R2","exhaust")
        eng.find(self.data,"S1")["role"]="unknown"
        with self.assertRaises(ValueError):
            eng.apply_air(self.data,"S4.R1","max")

    def test_invalid_content_never_grants_live_links(self):
        for extra in (dict(owner="x"),dict(title=""),dict(next=1),dict(format="CadStudio.Model.0"),
                      dict(clearance=float("inf")),dict(clearance=True),dict(assignments={"S1.N1":[]})):
            with self.subTest(extra=extra),self.assertRaises(ValueError):
                eng.evaluate(dict(deepcopy(self.data),**extra))
        for extra in (dict(id="S01"),dict(id="S2"),dict(shift=[1,2]),dict(role="foo"),dict(link="doc")):
            data=deepcopy(self.data)
            data["items"][0].update(extra)
            with self.subTest(extra=extra),self.assertRaises(ValueError):
                eng.evaluate(data)
        for value in ("%<x>%","%%c",r"\P","{abc}","line\nnext"):
            with self.assertRaises(ValueError):
                eng.valid_table(value)
