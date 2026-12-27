from contextlib import nullcontext
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import autocad
import engineering as eng
import heat_model
import languages
import model_store
import network_cad
import server
import workspace
from test_service_cad import Database


def address(state):
    return dict(id=state["id"],rev=state["rev"],digest=state["view"]["digest"])


def calculation(data):
    return dict(token=data["token"],rev=data["rev"],settings=data["settings"],digest=data["result"]["digest"])


class Projects(unittest.TestCase):
    def setUp(self):
        self.home=self.enterContext(tempfile.TemporaryDirectory())
        self.store=server.Storage(Path(self.home))
        self.app=server.Studio(self.store,"http://127.0.0.1:12")
        self.db=Database()
        self.doc=self.db.doc([([0,0,0],[1000,0,0])])
        self.axis=self.db.selected[0]
        self.enterContext(patch.object(autocad,"document",side_effect=lambda:nullcontext(self.doc)))

    def model(self,action,**kw):
        return self.app.models.request(self.app,action,kw)

    def net(self,action,**kw):
        return self.app.networks.request(self.app,action,kw)

    def dwg(self,medium="air"):
        return self.net("open",origin="selection",document=str(self.doc.HWND),medium=medium)

    def begin(self,operation,**kw):
        return self.model("preview",operation=operation,**kw)["ticket"]

    def commit(self,ticket):
        return self.model("commit",ticket=ticket,confirm=True)

    def apply(self,operation,**kw):
        return self.commit(self.begin(operation,**kw))

    def test_preview_commit_one_use_timeout_and_revision(self):
        first=self.begin("create",title="Первый")
        self.assertEqual(self.model("list")["rows"],[])
        with self.assertRaises(ValueError):
            self.model("commit",ticket=first)
        state=self.commit(first)
        self.assertEqual(state["rev"],1)
        with self.assertRaises(workspace.Conflict):
            self.commit(first)
        change=self.begin("settings",title="Второй",clearance=75,**address(state))
        parallel=self.begin("settings",title="Третий",clearance=25,**address(state))
        self.commit(change)
        with self.assertRaises(workspace.Conflict):
            self.commit(parallel)
        with self.assertRaises(workspace.Conflict):
            self.model("copy",**address(state))
        self.assertEqual(self.model("open",id=state["id"])["view"]["title"],"Второй")
        with patch.object(model_store.time,"monotonic",return_value=10):
            stale=self.begin("create",title="Истёк")
        with patch.object(model_store.time,"monotonic",return_value=611),self.assertRaises(workspace.Conflict):
            self.commit(stale)

    def test_revisions_survive_reopen_and_restore_is_another_version(self):
        state=self.apply("create",title="Дом")
        for i in range(1,12):
            state=self.apply("settings",title=f"Дом {i}",clearance=i,**address(state))
        self.app.models=model_store.Models(self.store)
        again=self.model("open",id=state["id"])
        self.assertEqual([x["rev"] for x in again["versions"]],list(range(12,2,-1)))
        with self.assertRaises(workspace.Conflict):
            self.begin("restore",version=1,**address(state))
        restored=self.apply("restore",version=5,**address(state))
        self.assertEqual((restored["rev"],restored["view"]["title"]),(13,"Дом 4"))

    def test_new_examples_follow_the_interface_without_translating_existing_user_data(self):
        source=self.apply("example")
        original=self.model("copy",**address(source))
        source_view=source["view"]
        for code in languages.COLUMNS:
            with self.subTest(language=code):
                self.store.write("language",{"language":code})
                current=self.apply("example")
                view=current["view"]
                self.assertEqual(source_view["total"],view["total"])
                self.assertEqual(source_view["conflicts"],view["conflicts"])
                text=[view["title"],*(s["label"] for s in view["systems"]),
                      *(r["name"] for r in view["rooms"]),*(p["material"] for p in view["materials"])]
                self.assertNotRegex(" ".join(text),"[А-Яа-яЁё]")
                data=self.model("copy",**address(current))
                self.assertEqual([x["model"]["settings"]["system"] for x in data["items"][:3]],
                                 ["П1","В1","К1"])
        self.assertEqual(self.model("copy",**address(source)),original)
        imported=self.apply("import",data=original)
        self.assertEqual(self.model("copy",**address(imported)),original)

    def test_pipe_preview_translates_the_labels_only(self):
        self.store.write("language",{"language":"en"})
        sample=self.net("open",medium="drain",origin="example")
        self.assertEqual(sample["result"]["code"],"К1")
        self.assertEqual(sample["settings"]["riser"],"R1")
        labels=[e["value"] for e in sample["views"]["axon"]["entities"] if e["shape"]=="text"]
        self.assertTrue(any("Shower" in s for s in labels))
        self.assertNotRegex(" ".join(labels),"[А-Яа-яЁё]")
        settings=sample["settings"]
        settings["riser"]="Мой стояк"
        settings["tag"]="Корпус Б"
        first=next(iter(settings["fixtures"].values()))
        first.update(kind="custom",name="Пользовательский прибор")
        result=self.net("solve",**calculation(sample))
        entities=result["views"]["plan"]["entities"]
        labels=" ".join(e["value"] for e in entities if e["shape"]=="text")
        for name in ("Корпус Б","Мой стояк","Пользовательский прибор"):
            self.assertIn(name,labels)

    def test_offline_snapshot_air_links_and_report(self):
        state=self.apply("example")
        data=self.model("copy",**address(state))
        copy=self.apply("import",data=json.loads(json.dumps(data)))
        self.assertNotEqual(state["id"],copy["id"])
        self.assertFalse(copy["view"]["bound"])
        self.assertEqual(state["view"]["digest"],copy["view"]["digest"])
        changed=self.apply("assign",assignments={"S1.N7":"S4.R2"},**address(copy))
        new=self.apply("air",room="S4.R2",method="max",**address(changed))
        self.assertEqual(new["view"]["rooms"][1]["air"],240)
        self.assertEqual(self.model("open",id=state["id"])["view"]["rooms"][1]["air"],30)
        removed=self.apply("remove",key="S4",**address(new))
        self.assertEqual(removed["view"]["assignments"],{})
        self.assertEqual(len(removed["view"]["systems"]),3)
        with self.assertRaises(ValueError):
            self.model("insert",confirm=True,scale=50,**address(new))
        with self.assertRaises(ValueError):
            self.model("check",**address(state))
        with ZipFile(BytesIO(self.model("xlsx",**address(state)))) as z:
            self.assertEqual(len([s for s in z.namelist() if s.startswith("xl/worksheets/sheet")]),7)
            self.assertIn(b't="n"',z.read("xl/worksheets/sheet4.xml"))
        self.assertIn(b"param QS1_N7",self.model("ap",**address(state)))
        self.assertEqual(len(self.model("ap-info",**address(state))["proposals"]),2)
        with self.assertRaises(ValueError):
            self.model("ap",sheets=True,**address(state))

    def test_linked_source_pinned_across_reopen_not_moving_dwg(self):
        calc=self.dwg()
        state=self.apply("add",title="Связанный",calculation=calculation(calc))
        self.assertTrue(state["view"]["bound"])
        self.doc.HWND=449
        self.db.select([])
        self.assertEqual(self.model("check",**address(state)),{"count":1,"outdated":[]})
        with patch.object(self.doc,"FullName",r"C:\alt\Тест.dwg"),self.assertRaises(autocad.CadError):
            self.model("check",**address(state))
        self.axis.EndPoint[0]+=1
        with self.assertRaises(autocad.CadError):
            self.model("check",**address(state))

    def test_identical_refresh_does_not_evict_real_history(self):
        calc=self.dwg()
        calc.update(self.net("solve",**calculation(calc),save=True))
        state=self.apply("add",title="Дом",calculation=calculation(calc))
        for _ in range(10):
            with self.assertRaisesRegex(ValueError,"Изменений нет"):
                self.begin("refresh",**address(state),key="S1")
        restored=self.model("open",id=state["id"])
        self.assertEqual(restored["rev"],1)
        self.assertEqual(len(restored["versions"]),1)


    def test_room_refresh_after_document_reopens(self):
        rooms=[self.db.item(ObjectName="AcDbPolyline",Coordinates=sum(room["path"],[]),
                            Closed=True,Elevation=3100,Normal=(0,0,1),GetBulge=lambda i:0.)
               for room in heat_model.EXAMPLE]
        self.db.select(rooms)
        state=self.apply("add",title="Этаж",calculation=calculation(self.dwg("heat")))
        self.doc.HWND=3451
        self.assertEqual(self.model("check",**address(state))["count"],1)
        with self.assertRaises(ValueError):
            self.model("insert",confirm=True,scale=50,**address(state))
        rooms[0].Elevation+=1
        with self.assertRaises(autocad.CadError):
            self.model("check",**address(state))

    def test_alternate_selection_cannot_double_count_or_change_component(self):
        calc=self.dwg()
        state=self.apply("add",title="Дом",calculation=calculation(calc))
        other=self.doc.ModelSpace.AddLine([0,100,0],[500,100,0])
        self.db.select([self.axis,other])
        both=self.dwg()
        selected=calculation(both)
        self.assertEqual(self.model("targets",**selected)["rows"][0]["match"],"S1")
        with self.assertRaises(ValueError):
            self.begin("add",calculation=selected,**address(state))
        state=self.apply("add",calculation=selected,replace="S1",**address(state))
        both["settings"]={"component":1}
        both.update(self.net("solve",**calculation(both),save=True))
        with self.assertRaises(ValueError):
            self.begin("add",calculation=calculation(both),replace="S1",**address(state))
        state=self.apply("add",calculation=calculation(both),**address(state))
        self.assertEqual(state["view"]["total"]["length"],1.5)

    def test_linked_copy_is_inert_even_if_file_contains_forged_ids(self):
        calc=self.dwg("water")
        state=self.apply("add",title="Дом",calculation=calculation(calc))
        data=self.model("copy",**address(state))
        text=json.dumps(data,ensure_ascii=False)
        self.assertNotIn("Тест.dwg",text)
        self.assertNotIn("handles",text)
        self.assertNotIn(calc["token"],text)
        self.assertEqual(self.model("part",**address(state),key="S1")["model"],data["items"][0]["model"])
        item=deepcopy(data)
        item["items"][0]["model"]["drawingId"]="123"
        with self.assertRaises(ValueError):
            self.begin("import",data=item)
        copy=self.apply("import",data=data)
        self.assertFalse(copy["view"]["bound"])
        with self.assertRaises(ValueError):
            self.begin("add",**address(copy),calculation=calculation(calc))
        with patch.object(self.doc,"FullName",r"C:\other\Тест.dwg"):
            with self.assertRaises(ValueError):
                self.begin("add",**address(state),calculation=calculation(self.dwg("water")))

    def test_new_calculation_invalidates_add_and_refreshes_inherited_fields(self):
        calc=self.dwg()
        calc["settings"]={"system":"П1"}
        calc.update(self.net("solve",**calculation(calc),save=True))
        first=self.begin("add",title="Дом",calculation=calculation(calc))
        calc["settings"]={"system":"П2"}
        calc.update(self.net("solve",**calculation(calc),save=True))
        with self.assertRaises(workspace.Conflict):
            self.commit(first)
        state=self.apply("add",title="Дом",calculation=calculation(calc))
        calc["settings"]={"system":"В1","flow":230}
        calc.update(self.net("solve",**calculation(calc),save=True))
        with self.assertRaises(workspace.Conflict):
            self.model("insert",**address(state),scale=50,confirm=True)
        old=self.model("open",id=state["id"])
        self.assertTrue(old["view"]["systems"][0]["outdated"])
        state=self.apply("refresh",**address(old),key="S1")
        item=state["view"]["systems"][0]
        self.assertEqual((item["label"],item["flow"],item["role"]),("В1",230,"exhaust"))
        self.assertFalse(item["outdated"] or item["override"])

    def test_no_geometry_write_after_changing_during_point_pick(self):
        state=self.apply("add",title="Дом",calculation=calculation(self.dwg()))
        def update(doc):
            self.apply("settings",title="Дом 2",clearance=25,**address(state))
            return (0.,0.,0.)
        with patch.object(network_cad,"pick",side_effect=update),patch.object(network_cad,"add_table") as table:
            with self.assertRaises(workspace.Conflict):
                self.model("insert",**address(state),scale=50,confirm=True)
            table.assert_not_called()

    def test_manual_links_survive_repeated_flow_edits(self):
        state=self.apply("example")
        state=self.apply("assign",assignments={"S1.N7":"S4.R2"},**address(state))
        calc=self.net("open",origin="manual",model=self.model("part",key="S1",**address(state))["model"])
        calc["settings"]["flow"]=149
        calc.update(self.net("solve",**calculation(calc),recover=True))
        state=self.apply("add",calculation=calculation(calc),replace="S1",**address(state))
        self.assertEqual(state["view"]["assignments"],{"S1.N7":"S4.R2"})
        self.assertAlmostEqual(state["view"]["rooms"][1]["supply"],298)

    def test_automatic_recovery_is_bounded_isolated_and_inert(self):
        for i in range(17):
            calc=self.net("open",medium="air")
            for j in (0,1):
                calc["settings"]={"flow":100+i+j}
                calc.update(self.net("solve",**calculation(calc),recover=True))
                self.assertTrue(calc["recovered"])
        recent=self.net("recent",medium="air")["rows"]
        self.assertEqual(len(recent),15)
        self.assertEqual(self.net("recent",medium="heat")["rows"],[])
        model=self.net("recent",medium="air",id=recent[0]["id"])["model"]
        self.assertEqual(model["settings"]["flow"],117)
        self.assertFalse(self.net("open",medium="air",origin="manual",model=model)["bound"])
        with self.assertRaises(ValueError):
            self.net("recent",medium="water",id=recent[0]["id"])

    def test_selecting_different_component_preserves_edited_flow(self):
        import test_cadbereit
        other=self.doc.ModelSpace.AddLine([0,100,0],[500,100,0])
        self.db.select([self.axis,other])
        current=self.dwg()
        a=dict(system="П1",component=0,flow=120)
        current["settings"]=a
        current.update(self.net("solve",**calculation(current),save=True))
        state=self.apply("add",title="Дом",calculation=calculation(current))
        report=test_cadbereit.own_report(state["view"])
        report["services"]["routes"]["run1"]["flow_m3h"]=155
        updated=self.apply("sync",data=report,**address(state))
        current["settings"]=dict(system="П2",component=1,parts={"0":a},flow=380)
        current.update(self.net("solve",**calculation(current),save=True))
        self.assertEqual(self.model("check",**address(updated))["outdated"],[])
        state=self.apply("add",calculation=calculation(current),**address(updated))
        self.assertEqual([x["flow"] for x in state["view"]["systems"]],[155,380])
        self.assertTrue(state["view"]["systems"][0]["override"])
        with patch.object(network_cad,"pick",return_value=(0,0,0)),patch.object(network_cad,"add_table") as insert:
            self.model("insert",**address(state),confirm=True,scale=50)
            insert.assert_called_once()
        current["settings"]["parts"]["0"]["flow"]=230
        current.update(self.net("solve",**calculation(current),save=True))
        again=self.model("open",id=state["id"])
        self.assertEqual(self.model("check",**address(again))["outdated"],["S1"])
        preview=self.model("preview",operation="refresh",key="S1",**address(again))
        self.assertEqual([(x["before"],x["after"]) for x in preview["changes"]],[(155,230)])
        final=self.commit(preview["ticket"])
        self.assertEqual(final["view"]["systems"][0]["flow"],230)
