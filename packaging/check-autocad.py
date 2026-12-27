"""Opt-in AutoCAD 2027 automation check with an isolated copy of the COM test drawing."""
from contextlib import contextmanager
from pathlib import Path
import argparse
import gc
import re
import runpy
import shutil
import tempfile
import time
from unittest.mock import patch
import winreg

import pythoncom
import win32api
import win32com.client
import win32process

shared=runpy.run_path(str(Path(__file__).with_name("check-nanocad.py")))
cad,server=shared["cad"],shared["server"]


def hosts():
    wmi=win32com.client.GetObject("winmgmts:")
    return {int(p.ProcessId) for p in wmi.ExecQuery("SELECT ProcessId FROM Win32_Process WHERE Name='acad.exe'")}


def registered(progid):
    with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT,progid+r"\CLSID") as key:
        name=winreg.QueryValueEx(key,None)[0]
    with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT,"CLSID\\"+name+"\\LocalServer32") as key:
        command=winreg.QueryValueEx(key,None)[0]
    m=re.fullmatch(r'\s*"?(.+?acad\.exe)"?\s+/Automation\s*',command,re.I)
    if not m:
        raise ValueError("An AutoCAD automation registration is required")
    return Path(m[1])


def ready(app):
    # Startup COM registration can precede both the document and its ModelSpace.
    deadline=time.monotonic()+25
    while True:
        try:
            if app.GetAcadState().IsQuiescent:
                count=app.Documents.Count
                if count>1 or count and not shared["blank"](app.Documents.Item(0)):
                    raise RuntimeError("Unexpected startup project. No changes.")
                return count
        except (AttributeError,pythoncom.com_error):
            if time.monotonic()>deadline:
                raise
        if time.monotonic()>deadline:
            raise RuntimeError("AutoCAD is busy at startup")
        time.sleep(.2)


@contextmanager
def isolated(source,exe,folder):
    progid="AutoCAD.Application.26"
    if (source.name!="proof.dwg" or not exe.is_file() or exe.name.lower()!="acad.exe"
            or source.read_bytes()[:6]!=b"AC1032" or not registered(progid).samefile(exe)):
        raise ValueError("Use the proof.dwg produced by check-services.py and registered AutoCAD 2027")
    test=folder/"isolated.dwg"
    shutil.copyfile(source,test)
    pythoncom.CoInitialize()
    own=False
    app=doc=None
    try:
        if hosts():
            raise RuntimeError("AutoCAD is already running. No session was used.")
        app=win32com.client.DispatchEx(progid)
        pid=win32process.GetWindowThreadProcessId(int(app.HWND))[1]
        if not pid or hosts()!={pid} or not server.live_autocad(pid):
            raise RuntimeError("Unverified automation host")
        proc=win32api.OpenProcess(0x1000,False,pid)
        try:
            if not Path(win32process.GetModuleFileNameEx(proc,0)).samefile(exe):
                raise RuntimeError("Unexpected installation")
        finally:
            proc.Close()
        initial=ready(app)
        own=True
        print("Dedicated AutoCAD",app.Version,"PID",pid,"HWND",app.HWND,flush=True)
        if app.Visible:
            raise RuntimeError("This host does not support a hidden automation check")
        doc=app.Documents.Open(str(test))
        if not Path(doc.FullName).samefile(test) or app.Visible:
            raise RuntimeError("Unexpected automation document")
        deadline=time.monotonic()+25
        while not app.GetAcadState().IsQuiescent:
            if time.monotonic()>deadline:
                raise RuntimeError("AutoCAD is busy")
            time.sleep(.15)
        with patch.object(cad,"OWNER_PID",pid):
            yield doc
    finally:
        if own:
            if doc is not None and cad.cad_read(lambda:Path(doc.FullName).parent)==folder:
                doc.Close(False)
            remaining=cad.cad_read(lambda:app.Documents.Count)
            if remaining==0 or remaining==initial==1 and cad.cad_read(lambda:shared["blank"](app.ActiveDocument)):
                app.Quit()
                print("Closed temporary AutoCAD instance")
        app=doc=None
        gc.collect()
        pythoncom.CoUninitialize()


def pick(folder,expected):
    def select(objects,handles=None):
        if objects:
            return [obj.Handle for obj in objects]
        if not handles or not all(re.fullmatch(r"[a-fA-F0-9]{1,16}",h) for h in handles):
            raise ValueError("Unexpected object handles")
        with cad.document() as doc:
            if (str(doc.HWND)!=expected or Path(doc.FullName).parent!=folder or doc.GetVariable("CMDNAMES")
                    or doc.Application.Visible or not doc.GetVariable("PICKFIRST")):
                raise RuntimeError("Unexpected drawing or selection state")
            values=" ".join('"'+h+'"' for h in handles)
            doc.SendCommand("((lambda (/ s h e) (setq s (ssadd)) (foreach h '(" + values +
                ") (if (setq e (handent h)) (ssadd e s))) (sssetfirst nil s) (princ)))\n")
            current=doc.PickfirstSelectionSet
            assert sorted(current.Item(i).Handle for i in range(current.Count))==sorted(handles)
    return select


def run(args):
    folder=Path(tempfile.mkdtemp(dir=args.work,prefix="cadstudio-acad-")).resolve()
    print("QA folder",folder,flush=True)
    studio=server.Studio(server.Storage(folder/"state"),"http://127.0.0.1:8766")
    with isolated(args.source,args.exe,folder) as doc:
        ids=shared["model"](studio,doc,folder,pick(folder,str(doc.HWND)))
        shared["sheets"](studio,doc,folder,plot=args.plot or args.changes,changes=args.changes)
        target=folder/"verified.dwg"
        app=doc.Application
        doc.SaveAs(str(target),64)
        assert target.read_bytes()[:6]==b"AC1032"
        replay=folder/"replay.dwg"
        shutil.copyfile(target,replay)
        other=app.Documents.Open(str(replay))
        try:
            assert Path(other.FullName).samefile(replay)
            assert all(other.HandleToObject(h).Handle==h for h in ids)
            assert any(shared["service_cad"].read_tag(other.HandleToObject(h),optional=True) for h in ids)
            assert len([r for r in cad.book_data(other)["rows"] if r["stamp"]])==2
            shared["drawings"](studio,doc,other)
            print("PASS DWG reopen, linked entities and stamp count")
        finally:
            if Path(other.FullName).parent==folder:
                other.Close(False)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions for this check.")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--exe",type=Path,required=True)
    parser.add_argument("--work",type=Path,required=True)
    parser.add_argument("--plot",action="store_true",help="Include PDF and ZIP print jobs.")
    parser.add_argument("--changes",action="store_true",help="Also verify changed-only output.")
    run(parser.parse_args())
