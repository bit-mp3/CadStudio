from copy import deepcopy
import math
import unittest

import cadbereit as cb
import engineering as eng


def route(a,b,system="П1",kind="duct",width=100,flow=90):
    return dict(points=[a,b],system=system,kind=kind,width=width,height=width,round=True,
                flow_m3h=flow if kind=="duct" else None)


def own_report(view):
    params=dict(cb.revision(view),CS_Version=1,CS_Pages=0)
    routes={}
    ends={(t["key"],t["part"]):t for t in view["terminals"]}
    labels={x["id"]:x["id"]+" "+x["label"] for x in view["systems"]}
    for i,r in enumerate(view["routes"],1):
        a,b=r["xyz"][::-1] if r["reverse"] else r["xyz"]
        end=ends.get((r["key"],r["end"]))
        air=r["medium"]=="air"
        if end and not air:
            params["CS_L"+str(i)]=end["flow"]
        routes["run"+str(i)]=route(a,b,labels[r["key"]],"duct" if air else "pipe",r["width"],r["flow"])
    return dict(services=dict(routes=routes),parameters=params)


class Exchange(unittest.TestCase):
    def setUp(self):
        self.data=eng.example()
        self.view=eng.evaluate(self.data)

    def test_exact_export_and_explicit_reducers_only(self):
        exact=cb.source(self.view)
        self.assertNotIn("stub",exact)
        self.assertNotIn("sheet(",exact)
        self.assertIn("param QS1_N7 = 120",exact)
        self.assertIn("param CS_L13 = 0.12",exact)
        self.assertIn("param CS_Code_S3 = 11",exact)
        self.assertIn("param CS_H1 = 3",exact)
        self.assertEqual(len(cb.adjustments(self.view)["proposals"]),2)
        with self.assertRaises(ValueError):
            cb.source(self.view,sheets=True)
        adjusted=cb.source(self.view,sheets=True,confirmed=True)
        self.assertEqual(adjusted.count(" = sheet("),5)
        self.assertEqual(adjusted.count(" = duct("),10)
        self.assertEqual(adjusted.count(" = pipe("),18)
        self.assertIn('mark="P3.1"',adjusted)
        plan=cb.adjustments(self.view)["proposals"]
        for i,row in enumerate(self.view["routes"],1):
            self.assertAlmostEqual(sum(math.dist(p,q) for _,p,q,_ in cb.cut(row,i,plan)),row["length"]*1000)
        self.assertEqual(cb.source(self.view),exact)

    def test_no_injection_or_unchecked_geometry(self):
        self.view["systems"][0]["label"]='П1")\nfoo = line(12) # "'
        self.assertNotIn("\nfoo",cb.source(self.view))
        self.view["routes"][0]["xyz"][0]=(100.,0.,42.)
        self.assertTrue(cb.adjustments(self.view)["warnings"])
        with self.assertRaises(ValueError):
            cb.source(self.view,sheets=True,confirmed=True)
        with self.assertRaises(ValueError):
            cb.num(float("inf"))
        for raw in ([],{},dict(source="code()"),dict(services={"routes":{"x":None}})):
            with self.assertRaises(ValueError):
                cb.describe(raw)

    def test_common_source_two_branches_and_manual_flow(self):
        a,b,c=(0,0,500),(1000,0,500),(0,1000,500)
        val=dict(services=dict(routes=dict(first=route(a,b),second=route(a,c))))
        result=cb.from_report(val,{"G1":{"code":"air"}},"Приток")
        self.assertEqual(eng.evaluate(result)["systems"][0]["flow"],180)
        for r in val["services"]["routes"].values():
            r.update(kind="pipe",system="К10",flow_m3h=None)
        self.assertEqual(cb.describe(val)[0]["code"],"")
        with self.assertRaises(ValueError):
            cb.from_report(val,{"G1":{"code":"В1"}},"Водопровод")
        result=cb.from_report(val,{"G1":{"code":"В1","flow":.15}},"Водопровод")
        self.assertAlmostEqual(eng.evaluate(result)["systems"][0]["flow"],.3)

    def test_mismatched_trunk_and_reversed_flow_fail(self):
        a,b,c,d=(0,0,0),(1000,0,0),(1000,2000,0),(1500,0,0)
        data=dict(services=dict(routes=dict(one=route(a,b),two=route(b,c),three=route(b,d))))
        with self.assertRaisesRegex(ValueError,"не сходятся"):
            cb.from_report(data,{"G1":{"code":"air"}},"Вентиляция")
        data["services"]["routes"]["one"]["flow_m3h"]=180
        data["services"]["routes"]["two"]["points"]=[c,b]
        with self.assertRaisesRegex(ValueError,"направлениям"):
            cb.from_report(data,{"G1":{"code":"air"}},"Вентиляция")
        model=cb.from_report(data,{"G1":{"code":"air","root":"N1"}},"Вентиляция")
        self.assertEqual(eng.evaluate(model)["systems"][0]["flow"],180)

    def test_explicit_code_role_and_flows_survive_renaming(self):
        xyz=[(0,0,0),(2200,0,0)]
        data=dict(services=dict(routes=dict(run1=route(*xyz,"S1 В1"),run2=route(*xyz,"S2 К1","pipe",25))),
                  parameters=dict(CS_Version=1,CS_Dir_S1=1,CS_Code_S2=1,CS_L2=.32,CS_F2_sink=2))
        rows=cb.describe(data)
        self.assertEqual((rows[0]["role"],rows[1]["code"],rows[1]["flow"]),("supply","В1",False))
        received=cb.from_report(data,{r["id"]:dict(code=r["code"]) for r in rows},"Проверка")
        view=eng.evaluate(received)
        self.assertEqual(view["systems"][0]["role"],"supply")
        self.assertEqual(view["systems"][1]["medium"],"water")
        fixture=view["terminals"][1]
        self.assertEqual((fixture["kind"],fixture["count"],fixture["flow"]),("sink",2,.32))

    def test_room_contours_preserve_levels_without_imaginary_heat(self):
        region=[[[[0,0],[4000,0],[4000,3000],[0,3000],[0,0]]]]
        val=dict(services=dict(routes={}),levels={"A":0,"B":2800},rooms={
            "one":dict(level="A",name="Нижний",region=region),"two":dict(level="B",name="Верхний",region=region)})
        self.assertTrue(cb.describe(val)[0]["height"])
        data=cb.from_report(val,{"G1":{}},"Этажи")
        view=eng.evaluate(data)
        self.assertEqual([r["height"] for r in view["rooms"]],[2.8,3.])
        self.assertEqual(view["total"]["area"],24)
        self.assertFalse(view["systems"][0]["ready"])
        self.assertEqual(view["devices"],[])
        val["rooms"]["one"]["region"]=[region[0]*2]
        with self.assertRaises(ValueError):
            cb.from_report(val,{"G1":{}},"Этажи")

    def test_sync_only_flows_without_dropping_manual_assignments_or_radiators(self):
        self.data["assignments"]={"S1.N7":"S4.R2"}
        result=own_report(self.view)
        with self.assertRaisesRegex(ValueError,"совпадают"):
            cb.update_flows(self.data,result)
        result["parameters"]["CS_L13"]=.25
        for seq in (1,2,4):
            result["services"]["routes"][f"run{seq}"]["flow_m3h"]+=45
        new,changes=cb.update_flows(self.data,result)
        self.assertEqual([r["id"] for r in changes],["S1.N7","S2.N5"])
        model=eng.evaluate(new)
        self.assertEqual(new["assignments"],self.data["assignments"])
        self.assertEqual(model["total"],self.view["total"])
        self.assertEqual(model["devices"],self.view["devices"])
        self.assertEqual([s["flow"] for s in model["systems"][:2]],[405,.65])
        self.assertEqual(eng.evaluate(self.data)["systems"][0]["flow"],360)
        with self.assertRaises(ValueError):
            cb.update_flows(new,result)

    def test_sync_refuses_geometry_or_flow_mismatch(self):
        report=own_report(self.view)
        for changes in (dict(points=[[0,0,0],[1,1,1]]),dict(width=999),dict(flow_m3h=170),
                        dict(system="S2"),dict(kind="pipe")):
            edited=deepcopy(report)
            edited["services"]["routes"]["run1"].update(changes)
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                cb.update_flows(self.data,edited)
        report["services"]["routes"].pop("run12")
        with self.assertRaises(ValueError):
            cb.update_flows(self.data,report)
