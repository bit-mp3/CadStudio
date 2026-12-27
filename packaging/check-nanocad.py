"""Opt-in nanoCAD 25 COM smoke test with a copy of check-services.py's synthetic proof.dwg.

Requires 64-bit Windows, pywin32, pypdf and a licensed installation. No sendkeys or
drawing in an existing session. User point inputs are deterministic fixtures.
"""
from pathlib import Path
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import gc
import io
import json
import shutil
import sys
import tempfile
from unittest.mock import patch
from zipfile import ZipFile

import pythoncom
import win32api
import win32com.client
import win32process
from pypdf import PdfReader

if not sys.flags.isolated:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"sheet-studio"))
import autocad as cad
import geometry_tools
import nano_pick
import network_cad
import room_area
import server
import service_cad
import sheet_excel
import sheet_plot
import sheet_release
import stamp
import vent_axon
import vent_blocks

if sys.flags.isolated:
    bundled=Path(sys.executable).resolve().parents[1]/"app"
    assert all(Path(m.__file__).resolve().parent==bundled for m in (cad,server,sheet_plot,network_cad))
    print("Isolated packaged runtime and application",server.__file__)


def hosts():
    wmi=win32com.client.GetObject("winmgmts:")
    return {int(p.ProcessId) for p in wmi.ExecQuery("SELECT ProcessId FROM Win32_Process WHERE Name='nCad.exe'")}


def blank(doc):
    return not (doc.GetVariable("CMDNAMES") or doc.GetVariable("DWGTITLED") or
                doc.GetVariable("DBMOD") or doc.ModelSpace.Count)


@contextmanager
def isolated(source,exe,folder):
    if (source.name!="proof.dwg" or not exe.is_file() or exe.name.lower()!="ncad.exe"
            or source.read_bytes()[:6]!=b"AC1032"):
        raise ValueError("Supply the AC1032 test fixture from check-services.py and nCad.exe")
    test=folder/"room-copy.dwg"
    shutil.copyfile(source,test)
    pythoncom.CoInitialize()
    own=False
    app=doc=None
    try:
        if hosts():
            raise RuntimeError("nanoCAD is already running. No session was used.")
        app=win32com.client.DispatchEx("nanoCAD.Application.25.0")
        pid=win32process.GetWindowThreadProcessId(int(app.HWND))[1]
        if not pid or hosts()!={pid} or not server.live_cad(pid,"ncad.exe"):
            raise RuntimeError("Unverified automation host")
        proc=win32api.OpenProcess(0x1000,False,pid)
        try:
            if not Path(win32process.GetModuleFileNameEx(proc,0)).samefile(exe):
                raise RuntimeError("Unexpected installation")
        finally:
            proc.Close()
        initial=app.Documents.Count
        if initial>1 or initial and not blank(app.Documents.Item(0)):
            raise RuntimeError("Unexpected startup project. No changes.")
        own=True
        app.Visible=False
        print("Dedicated nanoCAD",app.Version,"PID",pid,"HWND",app.HWND)
        doc=app.Documents.Open(str(test))
        if not Path(doc.FullName).samefile(test):
            raise RuntimeError("Wrong document")
        app.Visible=False
        if app.Visible:
            raise RuntimeError("Could not hide test application")
        with patch.object(cad,"CAD_HOST","nanocad"),patch.object(cad,"OWNER_PID",pid):
            yield doc
    finally:
        if own:
            if doc is not None and Path(doc.FullName).parent==folder:
                doc.Close(False)
            if app.Documents.Count==0 or app.Documents.Count==initial==1 and blank(app.ActiveDocument):
                app.Quit()
                print("Closed temporary nanoCAD instance")
        app=doc=None
        gc.collect()
        pythoncom.CoUninitialize()


def worker(fn,*args,**kwargs):
    # Simulate the HTTP worker. Never hand a COM pointer to another apartment.
    with ThreadPoolExecutor(1) as pool:
        return pool.submit(fn,*args,**kwargs).result(120)


def ticket(studio,doc,objects):
    group=doc.SelectionSets.Add("CADSTUDIO_SMOKE")
    try:
        group.AddItems(cad.array(objects,pythoncom.VT_DISPATCH))
        value=nano_pick.snapshot(doc,group)
    finally:
        group.Delete()
    return studio.nano_picks.add(value)["ticket"]


def symbols(expected,doc):
    with patch.object(service_cad,"pick",return_value=[0,20000,0]):
        body=dict(origin="example",document=expected)
        body["digest"]=vent_axon.preview(body)["digest"]
        result=worker(vent_axon.insert,body)
        ax=doc.HandleToObject(result["handle"]).Name
    with patch.object(service_cad,"pick",return_value=[0,30000,0]):
        current=worker(vent_axon.insert,body)
        assert doc.HandleToObject(current["handle"]).Name==ax
    item=doc.Blocks.Add(cad.xyz(0,0),"CADSTUDIO_QA_VALVE")
    item.AddLine(cad.xyz(0,0),cad.xyz(400,0))
    with patch.object(service_cad,"pick",return_value=[0,40000,0]):
        block=vent_blocks._identity(item)
        assert block in worker(vent_blocks.listing,dict(document=expected))["blocks"]
        obj=worker(vent_blocks.insert,dict(document=expected,**block,scale=1.5,angle=90))
        assert doc.HandleToObject(obj["handle"]).Name==item.Name
    print("PASS axonometry, repeat definition and rotated library symbol")


def model(studio,doc,folder,autocad_pick=None):
    expected=str(doc.HWND)
    assert worker(cad.status)["document"]==expected
    boundary=next(x for x in cad.entities(doc.ModelSpace) if x.ObjectName=="AcDbPolyline" and x.Closed)
    axes=[doc.ModelSpace.AddLine(cad.xyz(*a),cad.xyz(*b))
          for a,b in [((-9000,-1000),(-3000,-1000)),((-3000,-1000),(-3000,-4500))]]
    group=autocad_pick(axes) if autocad_pick else ticket(studio,doc,axes)
    room=autocad_pick([boundary]) if autocad_pick else ticket(studio,doc,[boundary])

    def selected(token,fn,*args):
        if autocad_pick:
            autocad_pick(None,token)
            return fn(*args)
        with studio.nano_picks.use(token):
            return fn(*args)
    assert worker(selected,group,geometry_tools.inspect_selection,expected)["count"]==2
    assert worker(selected,room,room_area.capture,expected)["handles"]==[boundary.Handle]
    print("PASS selection and room")
    if not autocad_pick:
        symbols(expected,doc)
    result_handles=[]
    project={}
    for index,medium in enumerate(("air","water","drain","heat")):
        print("Reading",medium)
        query=dict(origin="selection",medium=medium,document=expected)
        call=studio.networks.request
        data=worker(selected,room if medium=="heat" else group,call,studio,"open",query)
        assert data["bound"]
        raw={k:data[k] for k in ("token","settings","rev")}
        if medium=="heat":
            raw["settings"]["rooms"][0].update(air=32,faces={"2":dict(outer=True,emit=True)})
        answer=worker(call,studio,"solve",dict(raw,save=True))
        raw.update(rev=answer["rev"],digest=answer["result"]["digest"],confirm=True,scale=50)
        change=dict(operation="add",title="Тест ВК и ОВ",calculation=raw,**project)
        def action(name,body):
            return worker(selected,room if medium=="heat" else group,studio.models.request,studio,name,body)
        proposal=action("preview",change)
        assert proposal["after"]["systems"]==index+1
        state=action("commit",dict(ticket=proposal["ticket"],confirm=True))
        project=dict(id=state["id"],rev=state["rev"],digest=state["view"]["digest"])
        report=worker(call,studio,"xlsx",dict(raw,kind="report"))
        assert ZipFile(io.BytesIO(report)).testzip() is None
        (folder/(medium+".xlsx")).write_bytes(report)
        with patch.object(network_cad,"pick",return_value=[18000*index,-9000,0]):
            assert worker(selected,room if medium=="heat" else group,call,studio,"insert",dict(raw,kind="spec"))
        for kind in {"air":(),"heat":("radiators",),"water":("markers","plan"),"drain":("axes","axon")}[medium]:
            with patch.object(service_cad,"pick",return_value=[30000*index,20000,0]):
                placed=worker(selected,room if medium=="heat" else group,call,studio,"insert",dict(raw,kind=kind))
            assert placed["count"]>0
            result_handles.extend(placed["handles"])
        print("PASS",medium,"calculation, spreadsheet and CAD placement")
    assert worker(studio.models.request,studio,"check",project)==dict(count=4,outdated=[])
    print("Model sections",[(item["medium"],item["ready"]) for item in state["view"]["systems"]])
    assert all(s["canSchedule"] and s["linked"] and not s["override"] for s in state["view"]["systems"])
    assert state["view"]["preliminary"]
    with patch.object(network_cad,"pick",return_value=[-36000,12000,0]):
        summary=worker(studio.models.request,studio,"insert",dict(project,confirm=True,scale=50))
        assert summary
    report=worker(studio.models.request,studio,"xlsx",project)
    assert ZipFile(io.BytesIO(report)).testzip() is None
    (folder/"model.xlsx").write_bytes(report)
    print("PASS 4-section model, current DWG links and combined table",summary)
    return result_handles


def sheets(studio,doc,folder,plot=True,changes=False):
    expected=str(doc.HWND)
    info=worker(cad.status)
    spec=stamp.new_stamp()
    spec["fields"].update(code="QA.ОВ",total="2",stage="Р")
    handles=[]
    for index,(paper,title) in enumerate((("A3","План отопления"),("A4","Схема вентиляции")),1):
        spec.update(format=paper,orientation="landscape")
        spec["fields"].update(number=str(index),title=title)
        print("Creating",paper)
        worker(cad.apply,spec,"new",info.get("target"),expected,content="frame_stamp")
        info=worker(cad.status)
        assert info["format"]==paper,info
        layout=doc.ActiveLayout
        handles.append(layout.Handle)
        for i in range(1,6):
            layout.Block.AddCircle(cad.xyz(28+i*27,127),9.)
        doc.Regen(1)
        print("PASS",paper,"frame, stamp and plot setup")
    spec["people"][0]["name"]="Петров"
    bulk=worker(cad.bulk_people,handles,expected,spec,columns=["name"],preview=True)
    assert bulk["changed"]==2
    worker(cad.bulk_people,handles,expected,spec,columns=["name"],review=bulk["review"])
    assert worker(cad.bulk_people,handles,expected,spec,columns=["name"],preview=True)["changed"]==0
    print("PASS bulk preview, apply and idempotence")
    def release(action,**kwargs):
        return worker(sheet_release.perform,studio,action,dict(document=expected,**kwargs))
    def rows():
        data=release("list")
        chosen=[row for row in data["rows"] if row["handle"] in handles]
        assert len(chosen)==2 and all(r["pdf"] and r["editable"] for r in chosen),chosen
        payload=[{k:r[k] for k in ("id","revision")} for r in chosen]
        return data,chosen,payload
    data,chosen,payload=rows()
    assert len(sheet_excel.read(base64.b64encode(release("export",sheets=payload)).decode()))==2
    chosen[0]["fields"]["title"]="План систем отопления"
    encoded=base64.b64encode(sheet_excel.export(chosen)).decode()
    check=release("preview",sheets=payload,file=encoded)
    assert check["count"]==1
    release("import",sheets=payload,file=encoded,review=check["review"],confirm=True)
    data,chosen,payload=rows()
    assert chosen[0]["fields"]["title"]=="План систем отопления"
    print("PASS XLSX write, preview, import and read")
    release("locate",sheets=payload[:1])
    print("PASS layout switch and active drawing verification")
    data,chosen,payload=rows()
    check=release("register-preview",layoutTarget=data["layoutTarget"])
    print("PASS register preview")
    release("register",layoutTarget=data["layoutTarget"],review=check["review"],confirm=True)
    print("PASS register placement")
    data,chosen,payload=rows()
    assert not release("register-preview",layoutTarget=data["layoutTarget"])["changed"]
    print("PASS linked register")
    if not plot:
        return
    available=doc.ActiveLayout.Handle
    for i,mode in enumerate(("pdf","zip","pdf") if changes else ("pdf","zip")):
        if i==2:
            assert doc.ActiveLayout.Handle==handles[0]
            doc.ActiveLayout.Block.AddCircle(cad.xyz(235,127),10.)
            doc.Regen(1)
            data,chosen,payload=rows()
        raw=dict(document=expected,mode=mode,job=f"{i:032x}",sheets=payload,confirm=True,changed=i==2)
        later=sheet_plot.defer_locked
        def held(path):
            print("Temporary viewer pages",path.name)
            later(path)
        with patch.object(sheet_plot,"defer_locked",held):
            blob,_,count=worker(studio.print_jobs.run,studio,raw)
        assert doc.ActiveLayout.Handle==available
        if i==2:
            assert count==1,count
            reader=PdfReader(io.BytesIO(blob))
            assert len(reader.pages)==1 and "отопления" in reader.outline[1][0].title
            (folder/"changed.pdf").write_bytes(blob)
            print("PASS one changed page of two, actual added geometry")
            continue
        assert count==2
        (folder/("issue."+mode)).write_bytes(blob)
        if mode=="pdf":
            reader=PdfReader(io.BytesIO(blob))
            assert len(reader.pages)==2 and len(reader.outline[1])==2
        else:
            assert len(ZipFile(io.BytesIO(blob)).namelist())==2
        if changes:
            signatures=dict(studio.print_jobs.pending[raw["job"]][1])
            if not i:
                original=signatures
            else:
                assert original==signatures,"Repeated print of the same two sheets changed"
                print("PASS unchanged plots")
            assert studio.print_jobs.control(studio.storage,raw,"accept")=={"count":2}
        print("PASS",mode,"two printed sheets, original tab restored")


def drawings(studio,doc,other):
    """Two copies with identical layout handles must still be distinct drawings."""
    data=worker(sheet_release.perform,studio,"list",{"all":True})
    documents={str(d.HWND) for d in (doc,other)}
    assert len(documents)==2 and data["document"]==str(other.HWND)
    rows=[row for row in data["rows"] if row["document"] in documents and row["form"]]
    assert len(rows)==len({r["id"] for r in rows})==4
    pick=next(r for r in rows if r["document"]==str(doc.HWND))
    payload=[{k:pick[k] for k in ("id","revision")}]
    raw=dict(document=data["document"],all=True,sheets=payload)
    try:
        worker(sheet_release.perform,studio,"export",raw)
    except ValueError as error:
        assert "активный чертёж" in str(error)
    else:
        raise AssertionError("Wrong document allowed for Excel")
    worker(sheet_release.perform,studio,"locate",raw)
    assert doc.Application.ActiveDocument.HWND==doc.HWND and doc.ActiveLayout.Handle==pick["handle"]
    other.Activate()
    assert other.Application.ActiveDocument.HWND==other.HWND
    print("PASS two open drawings, four distinct IDs, switching tabs, Excel limited to active DWG")


def run(args):
    folder=Path(tempfile.mkdtemp(dir=args.work,prefix="cadstudio-nano-")).resolve()
    print("QA folder",folder)
    studio=server.Studio(server.Storage(folder/"state"),"http://127.0.0.1:8767")
    with isolated(args.source,args.exe,folder) as doc:
        ids=model(studio,doc,folder)
        if not args.model_only:
            sheets(studio,doc,folder,plot=not args.no_plot,changes=args.changes)
        target=folder/"verified.dwg"
        app=doc.Application
        doc.SaveAs(str(target),64)
        assert target.read_bytes()[:6]==b"AC1032"
        copy=folder/"replay.dwg"
        shutil.copyfile(target,copy)
        other=app.Documents.Open(str(copy))
        try:
            app.Visible=False
            assert Path(other.FullName).samefile(copy)
            assert all(other.HandleToObject(h).Handle==h for h in ids)
            assert any(service_cad.read_tag(other.HandleToObject(h),optional=True) for h in ids)
            if not args.model_only:
                assert len([r for r in cad.book_data(other)["rows"] if r["stamp"]])==2
                drawings(studio,doc,other)
                print("PASS stamp count")
            print("PASS DWG reopen and linked entities")
        finally:
            if Path(other.FullName).parent==folder:
                other.Close(False)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("This runner needs assertions")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--exe",type=Path,default=Path("C:/Program Files/Nanosoft/nanoCAD x64 25.0/nCad.exe"))
    parser.add_argument("--work",type=Path,required=True)
    parser.add_argument("--model-only",action="store_true",help="Skip layouts and plots.")
    parser.add_argument("--no-plot",action="store_true",help="Verify all except printing.")
    parser.add_argument("--changes",action="store_true",help="Test changed-only output with a third print.")
    run(parser.parse_args())
