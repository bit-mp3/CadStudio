"""Validate a staged CadStudio release without opening or editing a user's drawing."""
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
from urllib.request import urlopen, Request
from urllib.error import HTTPError
import xml.etree.ElementTree as ET
from zipfile import ZipFile


def imports():
    import autocad, gost_font, pythoncom, pywintypes, win32api, win32process, win32gui, win32event
    import win32com.client
    import server, room_area, vent_commands, build_ribbon, ribbon_map
    import sheet_excel, sheet_plot, sheet_register, sheet_release
    import network_model, network_cad, pipe_model, heat_model, service_cad, heat_cad
    import nano_pick, engineering, coordination, cadbereit, model_store, model_excel
    from pypdf import PdfReader, PdfWriter
    assert PdfReader and PdfWriter and sheet_plot.MAX_PAGES == 100
    assert sys.flags.isolated
    assert all(Path(p).resolve().is_relative_to(Path(sys.executable).resolve().parents[1]) for p in sys.path)
    calls=[]
    autocad.document=lambda:contextlib.nullcontext(SimpleNamespace(HWND=1,PostCommand=calls.append))
    commands=json.loads(server.COMMANDS.read_text(encoding="utf-8"))
    assert len(commands)==73 and len(set(c["command"] for c in commands))==73
    for cmd in commands:
        if cmd["command"]!="CADSTUDIOOPEN":
            autocad.run_command(cmd["command"],"1")
    assert len(calls)==72 and "_.QUICKCALC\n" in calls and "CADSTUDIOSTAMP\n" in calls
    assert all((server.ROOT / name).is_file() for name,_ in server.ASSETS.values())
    view=engineering.evaluate(engineering.example())
    assert len(view["systems"])==4 and len(view["rooms"])==2 and view["totalConflicts"]>0
    assert model_excel.report(view).startswith(b"PK") and "CS_Version" in cadbereit.source(view)
    print("Bundled engineering model, calculations, CADBereit and Excel OK")
    print("Isolated runtime and 72 command dispatches to a simulated document OK")


def verify(bundle):
    bundle=bundle.resolve()
    files=bundle/"Contents"
    root=ET.parse(bundle/"PackageContents.xml")
    groups=root.findall("Components")
    series = "18.2 19.0 19.1 20.0 20.1 21.0 22.0 23.0 23.1 24.0 24.1 24.2 24.3 25.0 25.1 26.0".split()
    assert len(groups)==len(series)
    for year, version in enumerate(series, 2012):
        release = "R" + version
        matches = [g for g in groups if g.find("RuntimeRequirements").get("SeriesMin") == release]
        assert len(matches) == 1
        req = matches[0].find("RuntimeRequirements")
        assert req.get("SeriesMax")==release and req.get("OS")=="Win64" and req.get("Platform")=="AutoCAD"
        targets=[bundle/item.attrib["ModuleName"] for item in matches[0].findall("ComponentEntry")]
        assert all(f.is_file() and f.resolve().is_relative_to(files) for f in targets)
        assert sorted(f.suffix for f in targets)==([".cuix",".dll",".lsp"] if year>=2015 else [".cuix",".lsp"])
        folder = files if year==2027 else files/str(year)
        if year >= 2015:
            assert folder/"CadStudio.Palette.dll" in targets
            for dll in ("Microsoft.Web.WebView2.Core.dll","Microsoft.Web.WebView2.Wpf.dll","WebView2Loader.dll"):
                assert (folder/dll).is_file()
        assert (files/"legacy" if year < 2021 else files)/"CadStudio.lsp" in targets
        menu=(files/"legacy" if year<2021 else folder)/"CadStudio.cuix"
        assert menu in targets
        with ZipFile(menu) as z:
            assert not z.testzip()
            revision=ET.fromstring(z.read("MenuGroup.cui")).find(".//Revision")
            assert revision.get("MajorVersion")+"."+revision.get("MinorVersion")==("18.0" if year<2021 else version)
    for name in ("Start.lsp","Bridge.lsp","CadStudio.lsp"):
        assert (files/"legacy"/name).read_text(encoding="cp1251")
    assert (files/"legacy"/"vent_import.lsp").read_text(encoding="cp1251") == (files/"app"/"vent_import.lsp").read_text(encoding="utf-8-sig")
    for name in ("gost_font.py","vent-blocks.js","vent-blocks.css","vent-check.js","vent-check.css","vent_scan.py","vent_rules.py","vent_review.py"):
        assert (files/"app"/name).stat().st_size>0
    tray=files/"tray"/"CadStudio.Tray.exe"
    subprocess.run([tray,"--check"], check=True, timeout=15)
    compat=files/"compat"/"CadStudio.Window.exe"
    subprocess.run([compat,"--check"],timeout=10,check=True)
    assert subprocess.run([compat,"0","palette"],timeout=10).returncode==2
    print("2012-2027 manifest, all 13 palettes, compatibility window and manual files OK")
    assert not list(files.rglob("ac*mgd.dll"))
    with ZipFile(files/"CadStudio.cuix")as z:
        assert not z.testzip()
        assert not any(b":/users/" in z.read(n).lower().replace(b"\\",b"/")for n in z.namelist())
    runtime=files/"runtime"
    subprocess.run([runtime/"python.exe","-B",Path(__file__).resolve(),"--imports"],check=True,timeout=25)
    with tempfile.TemporaryDirectory() as data:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        url=f"http://127.0.0.1:{port}"
        owner=subprocess.Popen([sys.executable,"-c","import sys;sys.stdin.read()"],stdin=subprocess.PIPE)
        proc=subprocess.Popen([runtime/"pythonw.exe","-B",files/"app/server.py","--data",data,
                               "--owner-pid",str(owner.pid),"--port",str(port)],cwd=files/"app")
        try:
            for i in range(70):
                try:
                    health=json.load(urlopen(url+"/health",timeout=.4))
                    break
                except OSError:
                    if proc.poll() is not None:raise RuntimeError("Server exited on startup")
                    time.sleep(.1)
            else:raise RuntimeError("No health response")
            assert health["version"]==root.getroot().get("AppVersion") and health["ownerPid"] == owner.pid
            assert health.get("cadHost")=="autocad"
            body=urlopen(url+"/",timeout=3).read().decode()
            key=re.search(r'<meta name="local-token" content="([^"]+)"',body)[1]
            for resource in re.findall(r'(?:src|href)="(/[^"]+)"',body):
                assert urlopen(url+resource,timeout=3).status==200
            try:urlopen(url+"/api/state",timeout=3)
            except HTTPError as exc:assert exc.code==403
            else:raise AssertionError("Unexpected unauthenticated access")
            def api(path,obj=None):
                req=Request(url+path,headers={"X-Local-Token":key,"Content-Type":"application/json"},
                            data=None if obj is None else json.dumps(obj).encode())
                return json.load(urlopen(req,timeout=5))
            assert len(api("/api/commands"))==72
            assert api("/api/language")["language"] == ""
            for code in ("en","de","es","fr","pt","zh","hi","ar","bn","ur"):
                pack = api("/api/language", {"language":code})
                assert pack["language"] == code and pack["messages"]["Проверка трасс"]
                assert api("/api/language?known="+code)["unchanged"]
            assert api("/api/language", {"language":"ru"})["messages"] == {}
            state=api("/api/state")
            assert len(state["forms"]["labels"])==6
            draft=dict(state["stamp"],revision=state["revision"])
            draft["fields"]["title"]="QA"
            api("/api/save",draft)
            assert api("/api/state")["stamp"]["fields"]["title"]=="QA"
            assert health.get("ventBlocks") and health.get("ventCheck")
            assert b'vent-check.js' in urlopen(url+"/utility?tool=check",timeout=5).read()
            for tool in ("model","network","water","drain","heat"):
                page=urlopen(url+"/utility?host=1&tool="+tool,timeout=5).read().decode()
                assert "model-add.js" in page and "nano.js" not in page
                for resource in re.findall(r'(?:src|href)="(/[^"]+)"',page):
                    assert urlopen(url+resource,timeout=3).status==200
            preview=api("/api/model/preview",{"operation":"example"})
            project=api("/api/model/commit",dict(ticket=preview["ticket"],confirm=True))
            assert project["rev"]==1 and len(project["view"]["systems"])==4
            assert len(api("/api/model/list",{})["rows"])==1
            print("Packaged tool assets, project preview and persisted version OK")
            assert len(api("/api/ventilation/designs",{"kind":"unit","style":"tgv"})["designs"])==5
            assembly=api("/api/ventilation/symbol",{"kind":"assembly","style":"tgv","endDesigns":{"0":2,"1":4}})
            assert len(assembly["grilles"])==3
            assert api("/api/ventilation/balance",dict(rows=[dict(area=32,rooms=2,stove="gas",bath=1,wc=1)],selected=0,floors=16))["building"]==2800
        finally:
            owner.stdin.close()
            owner.wait(5)
            assert proc.wait(8)==0
    print("Manifest, service, UI assets, draft save, air exchange and shutdown OK")


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    if sys.argv[1]=="--imports":imports()
    else:verify(Path(sys.argv[1]))
