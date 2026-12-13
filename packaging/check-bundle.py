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
    import autocad, pythoncom, pywintypes, win32api, win32process, win32gui, win32event
    import win32com.client
    import server, room_area, vent_commands, build_ribbon, ribbon_map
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
    print("Isolated runtime and 72 command dispatches to a simulated document OK")


def verify(bundle):
    bundle=bundle.resolve()
    files=bundle/"Contents"
    root=ET.parse(bundle/"PackageContents.xml")
    groups=root.findall("Components")
    assert len(groups)==4
    for release in ("R25.0","R25.1","R26.0"):
        targets=[]
        for group in groups:
            req=group.find("RuntimeRequirements")
            if req.get("SeriesMin")<=release<=req.get("SeriesMax"):
                targets.extend(bundle/item.attrib["ModuleName"] for item in group.findall("ComponentEntry"))
        assert len(targets)==3 and all(f.is_file() for f in targets)
        assert sorted(f.suffix for f in targets)==[".cuix",".dll",".lsp"]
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
            assert health["version"]==root.getroot().get("AppVersion")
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
            state=api("/api/state")
            assert len(state["forms"]["labels"])==4
            draft=dict(state["stamp"],revision=state["revision"])
            draft["fields"]["title"]="QA"
            api("/api/save",draft)
            assert api("/api/state")["stamp"]["fields"]["title"]=="QA"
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
