"""Independent DWG persistence test of service diagram primitives, 3D axes and block links."""
import argparse
from pathlib import Path
import runpy
import shutil
import sys
import tempfile

package=Path(__file__).resolve().parent
sys.path.insert(0,str(package.parent/"sheet-studio"))
import pipe_model
import service_shape
import service_cad
import heat_cad
import heat_model

core=runpy.run_path(str(package/"check-cad.py"))
execute,command=core["execute"],core["command"]


def xyz(values):
    return " ".join(f"{float(value):.8f}" for value in values)


def literal(value):
    return "".join(c if 32<=ord(c)<127 and c not in '"\\' else f"\\\\U+{ord(c):04X}" for c in value)


def primitive(item):
    entity=item["shape"].upper()
    data=f'(0 . "{entity}") (8 . "0") (10 {xyz(item["a"])})'
    if entity=="LINE":
        data+=f' (11 {xyz(item["b"])})'
    elif entity=="CIRCLE":
        data+=f' (40 . {item["radius"]:.6f})'
    elif entity=="TEXT":
        data+=f' (40 . {item["height"]:.6f}) (1 . "{literal(item["value"])}")'
    else:
        raise ValueError(entity)
    return "(entmake '("+data+"))"


def define(name,items):
    return [f"""(entmake '((0 . "BLOCK") (2 . "{name}") (70 . 0) (10 0.0 0.0 0.0)))""",
            *map(primitive,items),"""(entmake '((0 . "ENDBLK")))"""]


def insert(name,where):
    return f"""(entmake '((0 . "INSERT") (2 . "{name}") (10 {xyz(where)})))"""


def test(exe,dwt,folder):
    active=folder/"blank.dwt"
    shutil.copyfile(dwt,active)
    app=service_cad.APP
    src=pipe_model.example("drain")
    config=pipe_model.start("drain",src)
    result=pipe_model.solve(src,config,"drain")
    plan=service_shape.diagram(result,"plan",50)["entities"]
    axon=service_shape.diagram(result,"axon",50)["entities"]
    rows=result["segments"]
    fixture=result["ends"][0]
    last=next(r for r in rows if r["end"]==fixture["id"])
    script=['(setvar "CMDECHO" 0)',f'(regapp "{app}")']
    heat=dict(origin="example",rooms=heat_model.EXAMPLE)
    room=heat_model.solve(heat,heat_model.defaults(heat))["rooms"][0]
    device=room["radiators"][0]
    center,outline=heat_cad.symbol(device)
    z=3500
    boundary=" ".join(f"(10 {xyz(p)})" for p in room["path"])
    names={"PLAN":plan,"AXON":axon,"FIXTURE":service_shape.symbol(fixture["kind"],[0,0,0],125),
           "RISER":service_shape.symbol("riser",[0,0,0],125),"RADIATOR":outline}
    for label,items in names.items():
        script+=define("CST_SVC_"+label,items)
    for i,seg in enumerate(rows):
        role,a,b=service_cad.axis_output(result,seg)
        assert role=="invert"
        script.append(primitive(service_shape.line(a,b)))
        script.append(command("L"+str(i),'(cdr (assoc 5 (entget (entlast))))'))
        if seg==last:
            script.append('(setq cst:ref (cdr (assoc 5 (entget (entlast)))))')
    port=service_cad.axis_output(result,last)[2]
    for label,p in (("AXON",[16000,0,0]),("PLAN",[30000,0,0]),("RISER",service_cad.axis_output(result,rows[0])[1]),
                    ("FIXTURE",port)):
        script.extend([insert("CST_SVC_"+label,p),command(label,'(cdr (assoc 5 (entget (entlast))))')])
    script+=[
        f"""(setq cst:tag (list -3 (list "{app}" '(1000 . "K1") '(1000 . "fixture") '(1000 . "{fixture['kind']}") (cons 1005 cst:ref) '(1040 . 1.0) '(1040 . 0.4) '(1000 . "Fixture"))))""",
        "(entmod (append (entget (entlast)) (list cst:tag)))",
        f"""(entmake '((0 . "LWPOLYLINE") (100 . "AcDbEntity") (8 . "0") (100 . "AcDbPolyline") (90 . {len(room['path'])}) (70 . 1) (38 . {z}.0) {boundary}))""",
        command("ROOM",'(setq cst:ref (cdr (assoc 5 (entget (entlast)))))'),
        insert("CST_SVC_RADIATOR",[*center,z]),
        command("RADIATOR",'(cdr (assoc 5 (entget (entlast))))'),
        f"""(setq cst:tag (list -3 (list "{app}" '(1000 . "HEAT") '(1000 . "radiator") '(1000 . "radiator") (cons 1005 cst:ref) '(1040 . {device['count']}.0) '(1040 . {device['output']:.6f}) '(1000 . "Test"))))""",
        "(entmod (append (entget (entlast)) (list cst:tag)))",
        '_.ZOOM','_Extents','_.SAVEAS','_2018','proof.dwg']
    _,handles=execute(exe,active,"create","\n".join(script))
    proof=folder/"proof.dwg"
    assert proof.is_file() and proof.read_bytes()[:6]==b"AC1032",folder
    assert len(set(handles.values()))==len(rows)+len(names)+1,handles
    replay=["_.AUDIT","_No",
        """(defun cst:count (name / e n) (setq n 0 e (tblobjname "BLOCK" name)) (while (and e (setq e (entnext e)) (/= "ENDBLK" (cdr (assoc 0 (entget e))))) (setq n (1+ n))) n)"""]
    for i,row in enumerate(rows):
        replay.append(f'''(setq cst:e (entget (handent "{handles['L'+str(i)]}")))''')
        _,a,b=service_cad.axis_output(result,row)
        replay.append(command("L"+str(i),f'''(and (equal (cdr (assoc 10 cst:e)) '({xyz(a)}) 0.00001) (equal (cdr (assoc 11 cst:e)) '({xyz(b)}) 0.00001))'''))
    for label,items in names.items():
        replay.append(command(label,f"""(and (= "CST_SVC_{label}" (cdr (assoc 2 (entget (handent "{handles[label]}"))))) (= {len(items)} (cst:count "CST_SVC_{label}")))"""))
    replay.append(f"""(setq cst:data (cadr (assoc -3 (entget (handent "{handles['FIXTURE']}") '("{app}")))))""")
    ref=handles["L"+str(rows.index(last))]
    replay.append(command("LINK",f'''(and (= "{ref}" (cdr (assoc 1005 (cdr cst:data)))) (equal (cdr (assoc 10 (entget (handent "{handles['FIXTURE']}")))) '({xyz(port)}) 0.00001))'''))
    replay.append(f"""(setq cst:r (entget (handent "{handles['RADIATOR']}") '("{app}")) cst:data (cadr (assoc -3 cst:r)))""")
    replay.append(f"""(setq cst:room (entget (handent "{handles['ROOM']}")))""")
    replay.append(command("ROOM",f"""(and (= "LWPOLYLINE" (cdr (assoc 0 cst:room))) (= {z} (cdr (assoc 38 cst:room))) (= 1 (logand 1 (cdr (assoc 70 cst:room)))))"""))
    replay.append(command("HEAT",f"""(and (= "{handles['ROOM']}" (cdr (assoc 1005 (cdr cst:data)))) (= {device['count']} (cdr (assoc 1040 (cdr cst:data)))) (equal (cdr (assoc 10 cst:r)) '({xyz([*center,z])}) 0.00001))"""))
    _,results=execute(exe,proof,"verify","\n".join(replay))
    errors={k:results.get(k) for k in (*handles,"LINK","HEAT") if results.get(k)!="T"}
    assert not errors,errors
    print("DWG 2018: 3D axes",len(rows),"plan and axon primitives",len(plan)+len(axon),
          "5 inserts, fixture and radiator XData, room and elevations verified after reopen/AUDIT")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--cad",type=Path,required=True)
    parser.add_argument("--template",type=Path,required=True)
    parser.add_argument("--work",type=Path,required=True)
    args=parser.parse_args()
    folder=Path(tempfile.mkdtemp(prefix="services-",dir=args.work)).resolve()
    print(folder)
    assert args.cad.name.lower()=="accoreconsole.exe" and args.template.suffix.lower()==".dwt"
    test(args.cad.resolve(strict=True),args.template.resolve(strict=True),folder)
