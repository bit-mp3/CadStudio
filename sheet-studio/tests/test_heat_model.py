from copy import deepcopy
import math
import unittest

import heat_model as h
import pipe_model
import room_geometry as rg


def setup(path=None):
    source=dict(origin="manual",rooms=[dict(path=path or h.EXAMPLE[0]["path"],z=0)])
    settings=h.defaults(source)
    fixture=settings["rooms"][0]
    fixture["faces"]={"0":dict(outer=True,windows=[dict(width=2000,height=1500,u=1.2)])}
    return source,settings,fixture


class Loads(unittest.TestCase):
    def test_idle_branch_is_isolated_and_does_not_size_the_pump(self):
        source=dict(origin="example",rooms=h.EXAMPLE)
        settings=h.defaults(source)
        settings["common"]=40
        vacant=dict(interior=True,faces={},bridges=0,air=0,valve=100)
        settings["rooms"][1].update(vacant)
        result=h.solve(source,settings)
        self.assertAlmostEqual(result["loss"],40+result["rooms"][0]["circuit"]["loss"])
        self.assertEqual(result["rooms"][1]["circuit"]["loss"],0)
        self.assertIsNone(result["rooms"][1]["circuit"]["diameter"])
        self.assertEqual(result["rooms"][1]["circuit"]["length"],0)
        self.assertEqual(result["rooms"][1]["inputs"]["supplyM"],14)
        self.assertFalse(result["rooms"][1]["circuit"]["active"])
        settings["rooms"][0].update(vacant)
        result=h.solve(source,settings)
        self.assertEqual((result["head"],result["flow"],result["loss"]),(0,0,0))

    def test_sill_and_ceiling_clearance(self):
        source,s,r=setup()
        window=r["faces"]["0"]["windows"][0]
        window.update(width=1000,height=3000,center=1000)
        self.assertFalse(h.solve(source,s)["ready"])
        window.update(height=1200,sill=360)
        self.assertFalse(h.solve(source,s)["ready"])
        window.update(sill=900)
        self.assertTrue(h.solve(source,s)["ready"])
        window.update(sill=1900)
        with self.assertRaises(ValueError):
            h.solve(source,s)

    def test_settings_missing_and_exact_boundary(self):
        source,s,r=setup()
        with self.assertRaises(ValueError):
            h.solve(source,{})
        s.update(supply=75.1,returnT=75)
        self.assertGreater(h.solve(source,s)["flow"],0)

    def test_exact_loads_and_air(self):
        src,s,room=setup()
        room.update(air=60,infiltration=10,recovery=50,bridges=2,reserve=10,
                    floorU=.2,floorT=10,ceilingU=.15,ceilingT=0)
        data=h.solve(src,s)
        r=data["rooms"][0]
        self.assertEqual((r["area"],r["volume"],r["windows"],r["wallArea"]),(24,72,3,15))
        q=r["details"]
        self.assertAlmostEqual(q["wall"],.4*15*40)
        self.assertAlmostEqual(q["window"],1.2*3*40)
        self.assertAlmostEqual(q["floor"],24*.2*10)
        self.assertAlmostEqual(q["ceiling"],24*.15*20)
        self.assertAlmostEqual(q["bridges"],80)
        self.assertAlmostEqual(q["air"],1.2*1005/3600*30*40)
        self.assertAlmostEqual(q["infiltration"],1.2*1005/3600*10*40)
        self.assertAlmostEqual(q["reserve"],r["base"]*.1)
        self.assertAlmostEqual(r["watts"],(240+144+48+72+80+402+134)*1.1)
        self.assertEqual(data["devices"],1)
        self.assertEqual(data["sections"],math.ceil(data["watts"]/130))
        self.assertAlmostEqual(data["flow"],data["watts"]*3600*1000/(4180*10*983))
        self.assertTrue(data["incomplete"])

    def test_axis_offset(self):
        src,s,r=setup()
        r.update(mode="axes",thickness=[200]*4)
        room=h.solve(src,s)["rooms"][0]
        self.assertAlmostEqual(room["area"],5.8*3.8)
        self.assertAlmostEqual(room["walls"][0]["length"],5800)
        self.assertAlmostEqual(room["wallArea"],5.8*3-3)

    def test_temperature_and_exponent(self):
        src,s,room=setup()
        s.update(supply=55,returnT=45,nominal=150,exponent=1.31,correction=.9)
        actual=h.solve(src,s)["rooms"][0]
        self.assertAlmostEqual(actual["rating"],150*(30/50)**1.31*.9)
        s.update(method="log",reference=10/math.log(55/45))
        actual=h.solve(src,s)["rooms"][0]
        self.assertAlmostEqual(actual["delta"],10/math.log(35/25))
        self.assertAlmostEqual(actual["rating"],150*(math.log(55/45)/math.log(35/25))**1.31*.9)
        s.update(supply=75,returnT=65,correction=1)
        self.assertEqual(h.solve(src,s)["rooms"][0]["rating"],150)

    def test_several_openings_and_emitter_count(self):
        src,s,r=setup()
        face=r["faces"]["0"]
        face["windows"]=[dict(center=center,width=900,height=1200,u=1.2) for center in (1000,4600)]
        result=h.solve(src,s)
        self.assertEqual(result["devices"],2)
        self.assertEqual([x["center"] for x in result["rooms"][0]["radiators"]],[1000,4600])
        face["center"]=3000
        self.assertEqual(h.solve(src,s)["devices"],1)
        face["count"]=1
        self.assertFalse(h.solve(src,s)["ready"])
        face["windows"][0]["center"]=3900
        with self.assertRaisesRegex(ValueError,"перекрываются"):
            h.solve(src,s)

    def test_incomplete_room_not_silently_ready(self):
        src,s,r=setup()
        r.update(air=40,faces={})
        self.assertFalse(h.solve(src,s)["ready"])
        r.update(interior=True,faces={"1":dict(outer=False,emit=True)})
        self.assertTrue(h.solve(src,s)["ready"])
        r["faces"]["1"]["outer"]=True
        with self.assertRaises(ValueError):
            h.solve(src,s)

    def test_manual_bad_fields(self):
        src,s,r=setup()
        for bad in (dict(rooms=[]),dict(supply=40,returnT=40),dict(returnT=18),dict(exponent=0),
                    dict(raw={}),dict(outdoor=25),dict(nominal=-1),dict(correction=False),dict(cp=math.inf)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                h.solve(src,{**s,**bad})
        for bad in (dict(faces={"4":{}}),dict(faces={"0":{"count":1.5}}),dict(height=True),dict(height=0),
                    dict(mode="axes",thickness=0),dict(faces={"1":{"outer":None}})):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                h.solve(src,{**s,"rooms":[{**r,**bad}]})

    def test_parallel_branches_use_worst_loss(self):
        src=dict(origin="example",rooms=h.EXAMPLE)
        s=h.defaults(src)
        s["common"]=12
        r=h.solve(src,s)
        self.assertEqual(r["sections"],18)
        self.assertAlmostEqual(r["watts"],2173.05)
        self.assertAlmostEqual(r["loss"],12+max(room["circuit"]["loss"] for room in r["rooms"]))
        self.assertAlmostEqual(r["head"],1000*r["loss"]/(s["rho"]*pipe_model.G))
        self.assertAlmostEqual(min(room["circuit"]["balance"] for room in r["rooms"]),0)
        self.assertFalse(r["incomplete"])


class Geometry(unittest.TestCase):
    def test_winding_always_inside(self):
        path=h.EXAMPLE[0]["path"]
        for ring in (path,path[::-1]):
            src,s,r=setup(ring)
            result=h.solve(src,s)
            self.assertTrue(result["ready"])
            emitter=result["rooms"][0]["radiators"][0]
            self.assertTrue(rg._nested(emitter["box"],ring))

    def test_niche_overflow_is_blocked(self):
        path=[[0,0],[6000,0],[6000,3000],[4200,3000],[4200,100],[2300,100],[2300,3000],[0,3000]]
        src,s,r=setup(path)
        result=h.solve(src,s)
        self.assertFalse(result["ready"])
        self.assertIn("границу",result["rooms"][0]["radiators"][0]["problems"][0])

    def test_oversize_and_adjacent_corner_clash(self):
        src,s,r=setup()
        r["faces"]["0"]["count"]=80
        self.assertFalse(h.solve(src,s)["ready"])
        r["faces"]={"0":dict(outer=True,count=6,center=260),"3":dict(outer=True,count=6,center=3740)}
        result=h.solve(src,s)
        self.assertFalse(result["ready"])
        for rad in result["rooms"][0]["radiators"]:
            self.assertIn("Приборы пересекаются",rad["problems"])

    def test_adjacent_rooms_allowed_duplicates_rejected_at_same_height(self):
        src,s,r=setup()
        src["rooms"].append(dict(path=[[6000,0],[12000,0],[12000,4000],[6000,4000]]))
        s["rooms"].append(deepcopy(r))
        self.assertEqual(h.solve(src,s)["area"],48)
        for offset in (0,10,5500):
            src["rooms"][1]=dict(path=[[x+offset,y] for x,y in h.EXAMPLE[0]["path"]])
            with self.assertRaisesRegex(ValueError,"перекрывающиеся"):
                h.solve(src,s)
        src["rooms"][1]["z"]=2
        with self.assertRaises(ValueError):
            h.solve(src,s)
        src["rooms"][1]["z"]=3000
        self.assertEqual(h.solve(src,s)["area"],48)

    def test_bad_room_data(self):
        for rooms in (None,[],[{}],[{"path":[[0,0],[1,1],[2,2]]}],h.EXAMPLE*21):
            with self.assertRaises(ValueError):
                h.rooms_data(rooms)
