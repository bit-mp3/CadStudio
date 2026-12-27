"""Roundtrip smoke test. Use --exe with a trusted local CADBereit 0.5 build."""
from argparse import ArgumentParser
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"sheet-studio"))
import cadbereit as cb
import engineering as eng


def verify(exe,work):
    folder=Path(tempfile.mkdtemp(dir=work,prefix="cadstudio-bereit-")).resolve()
    print("Working folder",folder,flush=True)
    data=eng.example()
    model=eng.evaluate(data)
    def cli(*args):
        process=subprocess.run([exe,*args],cwd=folder,encoding="utf-8",capture_output=True,timeout=140)
        if process.returncode:
            raise RuntimeError((process.stdout+process.stderr)[:2000])
        return process.stdout
    def number(x):
        return round(x,5)
    def segment(start,end,width,height,flow):
        return tuple(map(number,start)),tuple(map(number,end)),number(width),number(height),number(flow or 0)
    (folder/"exact.ap").write_text(cb.source(model),encoding="utf-8")
    (folder/"book.ap").write_text(cb.source(model,sheets=True,confirmed=True),encoding="utf-8")
    cli("eval","exact.ap","--out","exact.aproj")
    cli("eval","book.ap","--set","QS1_N7=165","--set","CS_L13=0.25","--out","book.aproj")
    cli("issue","book.aproj","--dir","issue","--dwg","--brief")
    check=json.loads(cli("inspect","issue/model.dwg","--dwg","--query","layers"))
    assert check["insunits"]==4 and len(check["layers"])>1
    assert (folder/"issue/sheets.pdf").read_bytes().startswith(b"%PDF-")
    report=json.loads((folder/"issue/report.json").read_text(encoding="utf-8"))
    assert len(report["summary"]["sheets"])==5 and not report["warnings"],report["warnings"]
    choices={r["id"]:dict(code=r["code"],role=r["role"],invert=r["invert"]) for r in cb.describe(report)}
    imported=eng.evaluate(cb.from_report(report,choices,"Сравнение"))
    before=sorted(segment(*r["points"],r["width"],0 if r["round"] else r["height"],r.get("flow_m3h"))
                  for r in report["services"]["routes"].values())
    after=sorted(segment(*(r["xyz"][::-1] if r["reverse"] else r["xyz"]),r["width"],r["height"],
                         r["flow"] if r["medium"]=="air" else None) for r in imported["routes"])
    assert before==after and len(before)==28
    assert math.isclose(imported["total"]["length"],model["total"]["length"])
    assert imported["total"]["area"]==40.
    assert [s["flow"] for s in imported["systems"][:3]]==[405.,.65,2.3]
    edited,changes=cb.update_flows(data,report)
    refreshed=eng.evaluate(edited)
    assert [s["flow"] for s in refreshed["systems"][:3]]==[405.,.65,2.3]
    assert len(changes)==2 and model["devices"]==refreshed["devices"]
    assert refreshed["total"]==model["total"]
    print("PASS exact model, 5 PDF/DWG layouts, 28 directed segments, room areas and two changed flows")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions for this check.")
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--work",type=Path,required=True)
    parser.add_argument("--exe",type=Path,required=True)
    opts=parser.parse_args()
    verify(opts.exe.resolve(strict=True),opts.work)
