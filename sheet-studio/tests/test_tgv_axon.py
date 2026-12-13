"""Single-line ventilation drawings built from model-space axes, without COM."""

import json
import math
import unittest

import tgv_axon


ORIGIN = (0.,0.,0.)
EXAMPLE = [[(-510,-324,0),(-510,0,0),(671,0,0),(671,1282,0)],
           [(671,480,0),(456,480,0)]]
LINE = [[(0,0,0),(1000,0,0)]]
BRANCH = [*LINE,[(500,0,0),(500,300,0)]]


class AxonTests(unittest.TestCase):
    def test_reverse_tracks_plan_endpoint_when_riser_replaces_an_outlet(self):
        plan = dict(planEnds="both", anchor="start")
        flipped = tgv_axon.build(LINE, dict(plan, reverseEnds=[1]))
        self.assertEqual(flipped, tgv_axon.build(LINE, dict(anchor="start", reverseEnds=[0])))
        self.assertEqual(tgv_axon.build(LINE, dict(plan, reverseEnds=[0])),
                         tgv_axon.build(LINE, dict(anchor="start")))
        self.assertEqual(tgv_axon.build(LINE, dict(planEnds="end", reverseEnds=[0])),
                         tgv_axon.build(LINE, dict(reverseEnds=[1])))

    def test_reference_projection_symbols_and_head(self):
        data=tgv_axon.build(EXAMPLE,dict(anchorPoint=ORIGIN,thin=True))
        self.assertEqual((data["kind"],data["style"],data["angle"],data["thin"]),
                         ("axon","tgv",0,True))
        self.assertEqual(data["stats"],dict(floors=1,routes=2,outlets=3))
        self.assertEqual(data["ports"],[EXAMPLE[0][0],EXAMPLE[0][-1],EXAMPLE[1][-1]])
        self.assertEqual(data["anchor"],ORIGIN)
        self.assertIn((ORIGIN,(0,3000,0)),data["lines"])
        self.assertIn(((-300,3000,0),(300,3000,0)),data["lines"])
        self.assertIn(((0,3700,0),(300,3400,0)),data["lines"])
        self.assertIn(((-510,0,0),ORIGIN),data["lines"])
        self.assertIn((ORIGIN,(671,0,0)),data["lines"])
        self.assertEqual(len(data["ellipses"]),3)
        for port,tip in zip(data["ports"],data["grillePoints"]):
            x,y,_=port
            self.assertAlmostEqual(tip[0],x+y/math.sqrt(2))
            self.assertAlmostEqual(tip[1],y/math.sqrt(2)-2800)
        for (center,axis,ratio),tip,offset in zip(data["ellipses"],data["grillePoints"],(104,90,136.58)):
            self.assertAlmostEqual(math.dist(center,tip),offset)
            self.assertAlmostEqual(math.dist(ORIGIN,axis),15.59,places=2)
            self.assertAlmostEqual(ratio,.43770184627)
        for tip,(dx,dy) in zip(data["grillePoints"],[(18.71,-100.27),(80.22,56.99),(-133.75,-24.64)]):
            self.assertIn((tip,(tip[0]+dx,tip[1]+dy,0.)),data["lines"])
        self.assertEqual(sum(math.isclose(math.dist(a,b),72) for a,b in data["lines"]),3)
        self.assertEqual(sum(math.isclose(math.dist(a,b),120) for a,b in data["lines"]),3)
        self.assertEqual(sum(math.isclose(math.dist(a,b),2800) for a,b in data["lines"]),3)
        for group in ("lines","axes"):
            for a,b in data[group]:
                self.assertEqual((a[2],b[2]),(0,0))
                self.assertGreater(math.dist(a,b),1e-6)
        json.dumps(data,allow_nan=False)

    def test_per_floor_vertical_offsets_and_repeat_count(self):
        data=tgv_axon.build(EXAMPLE,dict(anchorPoint=ORIGIN,floors=6,head=4000,pitch=4100))
        self.assertEqual(data["stats"]["outlets"],18)
        self.assertEqual(len(data["ports"]),3)
        self.assertEqual(len(data["ellipses"]),18)
        self.assertEqual(len(data["axes"]),5)
        self.assertEqual(data["axes"][0],((0,300,0),(0,1300,0)))
        self.assertIn(((0,20500,0),(0,24500,0)),data["lines"])
        for i in range(3,18):
            a,b=data["ellipses"][i][0],data["ellipses"][i-3][0]
            self.assertAlmostEqual(a[1]-b[1],4100)
            self.assertAlmostEqual(a[0],b[0])

    def test_riser_off_and_zero_drop_keep_the_plan_and_all_tips(self):
        data=tgv_axon.build(LINE,dict(riser=False,floors=6,drop=0,lead=500,anchor="start"))
        self.assertIsNone(data["anchor"])
        self.assertEqual(data["stats"]["floors"],1)
        self.assertEqual(data["grillePoints"],[(-500,0,0),(500,0,0)])
        self.assertEqual(data["lines"][0],((-500,0,0),(500,0,0)))
        self.assertEqual(len(data["lines"]),11)
        self.assertFalse(data["axes"])

    def test_split_axes_and_tee_do_not_add_grilles_at_the_junction(self):
        a,b=LINE[0]
        tee,end=BRANCH[1]
        expected=tgv_axon.build(BRANCH,{})
        split=tgv_axon.build([[a,tee],[b,tee],[tee,end]],{})
        self.assertEqual(split,expected)
        self.assertEqual(split["ports"],[a,b,end])
        self.assertNotIn(tee,split["ports"])
        self.assertEqual(tgv_axon.build(BRANCH,dict(ends="end"))["ports"],[b,end])
        self.assertEqual(tgv_axon.build(BRANCH,dict(ends="start"))["ports"],[a])
        self.assertEqual(tgv_axon.build(BRANCH,dict(ends="none"))["ellipses"],[])

    def test_manual_anchor_replaces_a_grille(self):
        for mode,end,x in (("start",1,1000),("end",0,-1000)):
            data=tgv_axon.build(LINE,dict(anchor=mode))
            self.assertEqual(data["ports"],[LINE[0][end]])
            self.assertEqual(data["grillePoints"],[(x,-2800,0)])
            self.assertEqual(data["anchor"],ORIGIN)
        self.assertEqual(tgv_axon.build(LINE,dict(anchorPoint=[200,0,0]))["grillePoints"],
                         [(-200,-2800,0),(800,-2800,0)])

    def test_large_world_coordinates_and_elevation_stay_local(self):
        offset=(644929334,284522420,12250)
        rows=[[tuple(p+q for p,q in zip(point,offset)) for point in row] for row in EXAMPLE]
        expected=tgv_axon.build(EXAMPLE,dict(anchorPoint=ORIGIN,direction="left"))
        actual=tgv_axon.build(rows,dict(anchorPoint=offset,direction="left"))
        for key in ("grillePoints","lines","ellipses","axes"):
            self.assertEqual(actual[key],expected[key])
        for x,y,z in actual["ports"]:
            self.assertEqual(z,offset[2])

    def test_reflection_and_independent_drops(self):
        y_axis=[[(0,-700,0),(0,1000,0)]]
        opts=dict(anchorPoint=ORIGIN,drops=[800,1400])
        a=tgv_axon.build(y_axis,opts)
        b=tgv_axon.build(y_axis,{**opts,"direction":"left"})
        for tip,reflection,port,drop in zip(a["grillePoints"],b["grillePoints"],y_axis[0],opts["drops"]):
            self.assertEqual(reflection,(-tip[0],tip[1],0))
            self.assertAlmostEqual(tip[1],port[1]/math.sqrt(2)-drop)
        for (p,u,r),(q,v,s) in zip(a["ellipses"],b["ellipses"]):
            self.assertEqual((-p[0],p[1],0),q)
            self.assertEqual((-u[0],u[1],0),v)
            self.assertEqual(r,s)
        reverse=tgv_axon.build(y_axis,{**opts,"reverseEnds":[1]})
        self.assertEqual(a["grillePoints"],reverse["grillePoints"])
        self.assertEqual(a["ellipses"],reverse["ellipses"])
        self.assertEqual(sum(x!=y for x,y in zip(a["lines"],reverse["lines"])),3)

    def test_very_short_and_zero_lead_do_not_collapse_lines(self):
        for lead in (0,10,200):
            data=tgv_axon.build([[(0,0,0),(50,0,0)]],dict(lead=lead))
            self.assertEqual(data["grillePoints"],[(-25,-2800,0),(25,-2800,0)])
            self.assertTrue(all(math.dist(a,b)>1e-6 for a,b in data["lines"]))
            self.assertTrue(all(math.dist(ORIGIN,v)>0 for _,v,_ in data["ellipses"]))

    def test_disconnected_and_crossing_only_networks_do_not_share_riser(self):
        for rows in ([*LINE,[(0,300,0),(1000,300,0)]],
                     [*LINE,[(500,-500,0),(500,500,0)]],
                     [*LINE,[(500,0,15),(500,500,15)]]):
            with self.assertRaisesRegex(ValueError,"связанную"):
                tgv_axon.build(rows,{})
            data=tgv_axon.build(rows,dict(riser=False))
            self.assertEqual(len(data["ports"]),4)

    def test_height_projection_and_superimposed_networks(self):
        rows=[*LINE,[(0,0,750),(1000,0,750)]]
        view=tgv_axon.build(rows,dict(riser=False,drop=0))
        self.assertEqual(view["grillePoints"][2][1],750)
        with self.assertRaisesRegex(ValueError,"накладываются"):
            tgv_axon.build(rows,dict(riser=False,drop=2000,lead=0))

    def test_bad_geometry_and_settings_raise_value_error(self):
        for rows in (None,[],["bad"],[[]],[[ORIGIN,[1,0,1]]],[[ORIGIN,[0,0,0]]],
                     [[ORIGIN,[True,0,0]]], [[ORIGIN,[math.nan,0,0]]],
                     [*LINE,[(500,0,0),(1500,0,0)]],[[ORIGIN,(30,0,0),(10,0,0)]]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                tgv_axon.build(rows,{})
        for key,value in (("floors",31),("floors",False),("head",0),("drop",-1),
                          ("direction","up"),("ends",True),("thin",0),("riser",1),
                          ("anchorPoint",(0,5,0)),("anchor","tip"),("drops",[12]),
                          ("drops",[1,False]),("lead",None),("reverseEnds",[1,1]),("reverseEnds",[2])):
            with self.subTest(key=key),self.assertRaises(ValueError):
                tgv_axon.build(LINE,{key:value})
        with self.assertRaisesRegex(ValueError,"ярусов"):
            tgv_axon.build(LINE,dict(floors=2,pitch=2500))

    def test_entity_limit(self):
        rows=[[(0,0,0),(20000,0,0)]]+ [[(i,0,0),(i,700,0)] for i in range(1000,20000,1000)]
        with self.assertRaisesRegex(ValueError,"3000"):
            tgv_axon.build(rows,dict(floors=30))


class RiserGroupTests(unittest.TestCase):
    def test_exact_middle_break_and_level_spacing(self):
        opts = dict(floors=6, pitch=4100)
        regular = tgv_axon.build(LINE, opts)
        self.assertEqual(regular, tgv_axon.build(LINE, dict(opts, extraGap=0)))
        shape = tgv_axon.build(LINE, dict(opts, extraGap=1009))
        self.assertEqual(len(shape["lines"]), len(regular["lines"])+10)
        self.assertIn(((0,21509,0),(0,24509,0)), shape["lines"])
        centers = [p[1] for p,_,_ in shape["ellipses"][::2]]
        self.assertEqual([round(b-a) for a,b in zip(centers,centers[1:])],
                         [4100,4100,5109,4100,4100])
        for y in (8500,9500):
            points = [(-594,y,0),(-94,y,0),(-38,y-75,0),(38,y+92,0),(94,y-16,0),(594,y-16,0)]
            for segment in zip(points,points[1:]):
                self.assertIn(segment,shape["lines"])
        for a,b in shape["lines"]+shape["axes"]:
            if a[0]==b[0]==0:
                self.assertFalse(min(a[1],b[1])<9000<max(a[1],b[1]))
        self.assertIn(((0,8200,0),(0,8508.5,0)),shape["lines"])
        self.assertIn(((0,9508.5,0),(0,10509,0)),shape["axes"])
        self.assertIn(((0,10509,0),(0,13309,0)),shape["lines"])

    def test_custom_break_and_shorter_first_intervals(self):
        shape = tgv_axon.build(LINE,dict(floors=2,pitch=2400,gapAfter=1,extraGap=900))
        self.assertIn(((0,3300,0),(0,6300,0)),shape["lines"])
        with self.assertRaisesRegex(ValueError,"ярусов"):
            tgv_axon.build(LINE,dict(floors=3,pitch=2400,gapAfter=1,extraGap=900))
        self.assertEqual(tgv_axon.build(LINE,dict(riser=False,floors=6,extraGap=1009)),
                         tgv_axon.build(LINE,dict(riser=False)))

    def test_reference_counts_and_bounds(self):
        outlets = [3,3,3,2,2,3,2,3,3]
        rows = [[(x+i*3000,y,z) for x,y,z in row]
                for i,n in enumerate(outlets) for row in EXAMPLE[:n-1]]
        centers = [(3000*i,0,0) for i in range(9)]
        opts = dict(floors=6,extraGap=1009,triangleOnly=[2,15,23])
        grouped = tgv_axon.group(rows,opts,centers[::-1])
        self.assertEqual(grouped["stats"],dict(floors=6,routes=15,outlets=144,risers=9))
        self.assertEqual(len(grouped["ports"]),24)
        self.assertEqual(len(grouped["grillePoints"]),24)
        self.assertEqual(len(grouped["ellipses"]),126)
        self.assertEqual(len(grouped["axes"]),45)
        self.assertEqual(len(grouped["anchors"]),9)
        self.assertEqual(grouped["anchors"][0],ORIGIN)
        self.assertTrue(all(y==z==0 for x,y,z in grouped["anchors"]))
        self.assertEqual(sum(math.isclose(math.dist(a,b),72) for a,b in grouped["lines"]),126)
        plain = tgv_axon.group(rows,dict(opts,triangleOnly=[]),centers)
        self.assertEqual(len(plain["lines"])-len(grouped["lines"]),18)
        self.assertEqual(len(plain["ellipses"]),144)
        json.dumps(grouped,allow_nan=False)

    def test_selection_order_and_anchor_matching(self):
        right = [(13000,4000,0),(14200,4000,0)]
        opts = dict(direction="left",drops=[850,910,1200,1560],floors=3)
        anchors = [(13500,4000,0),(300,0,0)]
        data = tgv_axon.group([right,*LINE],opts,anchors)
        self.assertEqual(data,tgv_axon.group([*LINE,right],opts,anchors[::-1]))
        self.assertEqual(data["ports"],[*LINE[0],*right])
        self.assertEqual(data["direction"],"left")
        self.assertEqual([p[1] for p in data["grillePoints"]],[-850,-910,-1200,-1560])
        self.assertEqual(data["grillePoints"][0],(-300,-850,0))
        x = data["anchors"][1][0]
        self.assertEqual(data["grillePoints"][2],(x-500,-1200,0))
        left = tgv_axon.build(LINE,dict(anchorPoint=anchors[1],floors=3,drops=[850,910]))
        count = len(left["lines"])
        gap = (min(p[0] for line in data["lines"][count:] for p in line) -
               max(p[0] for line in data["lines"][:count] for p in line))
        self.assertAlmostEqual(gap,1400)
        for i in range(6):
            a,b = data["ellipses"][i],data["ellipses"][i+6]
            self.assertEqual(a[1:],b[1:])
            self.assertAlmostEqual(a[0][0]+x-(200 if i%2==0 else 0),b[0][0])

    def test_auto_projector_once_per_system(self):
        calls = []
        def project(routes,options):
            calls.append(options["anchorPoint"])
            direction = "left" if len(calls)==1 else "right"
            out = tgv_axon.build(routes,dict(options,direction=direction))
            out["direction"] = direction
            return out
        vertical = [(4500,-800,0),(4500,900,0)]
        shape = tgv_axon.group([vertical,*LINE],dict(direction="auto"),projector=project)
        self.assertEqual(calls,[(500,0,0),(4500,50,0)])
        self.assertEqual(shape["direction"],"mixed")

    def test_components_by_tees_and_heights_not_crossings(self):
        a,b = LINE[0]
        t,c = BRANCH[1]
        split = [[a,t],[b,t],[t,c]]
        cross = [(740,-200,0),(740,200,0)]
        raised = [(500,0,20),(500,300,20)]
        networks = [*split,cross,raised]
        result = tgv_axon.group(networks,{})
        self.assertEqual(result["stats"],dict(floors=1,risers=3,routes=4,outlets=7))
        self.assertEqual(result,tgv_axon.group([*BRANCH,cross,raised],{}))
        self.assertNotIn(t,result["ports"])

    def test_sorted_flips_follow_original_plan_ports(self):
        right = [(5000,0,0),(6100,0,0)]
        routes = [right,*LINE]
        plan = dict(anchor="start",planEnds="both",reverseEnds=[1])
        shape = tgv_axon.group(routes,plan)
        self.assertEqual(shape,tgv_axon.group(routes,dict(anchor="start",reverseEnds=[1])))
        self.assertNotEqual(shape,tgv_axon.group(routes,dict(anchor="start",reverseEnds=[0])))

    def test_invalid_breaks_anchors_and_limits(self):
        rows = [*LINE,[(0,500,0),(1200,500,0)]]
        for anchors in ([ORIGIN], [ORIGIN,ORIGIN], [ORIGIN,(0,420,0)], "invalid"):
            with self.subTest(anchors=anchors),self.assertRaises(ValueError):
                tgv_axon.group(rows,{},anchors)
        for opts in (None,dict(extraGap=-1),dict(gapAfter=0),dict(extraGap=True),
                     dict(floors=3,extraGap=1009),dict(drops=[100,200]),
                     dict(triangleOnly=[False]),dict(triangleOnly=[4]),dict(reverseEnds=[0,0])):
            with self.subTest(options=opts),self.assertRaises(ValueError):
                tgv_axon.group(rows,opts)
        many = [[(x,0,0),(x+500,0,0)] for x in range(0,20000,1000)]
        self.assertEqual(tgv_axon.group(many[:13],dict(floors=16))["stats"]["outlets"],416)
        with self.assertRaisesRegex(ValueError,"9000"):
            tgv_axon.group(many,dict(floors=30))
        with self.assertRaisesRegex(ValueError,"200"):
            tgv_axon.group([LINE[0]]*201,{})


if __name__=="__main__":
    unittest.main()
