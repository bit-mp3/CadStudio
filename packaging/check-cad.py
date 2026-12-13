"""Test a trusted CadStudio installation in a separate AutoCAD Core Console.

Run on Windows from this checkout after installing the matching release.
Supply --cad with the path to accoreconsole.exe and --template with a blank
acadiso.dwt. The script only opens a disposable copy and the DWG it creates.
Outputs and logs remain in the printed work directory for inspection.

Registration, calculations, invalid inputs and helpers use the release code.
For valid polygons, Core Console has no desktop COM document. The test
replaces only the COM undo/tracking wrappers in that temporary process.
This does not test the .NET UI, WebView2, interactive picking or COM undo.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile


PUBLISHED = Path(__file__).resolve().parents[1] / "sheet-studio" / "AutoCAD"
EXPORT = re.compile(r"^\(defun c:([A-Z0-9_]+)", re.MULTILINE | re.IGNORECASE)
VERSION = re.compile(r'\(setq\s+\*cadstudio-version\*\s+"([0-9.]+)"')
POLYGONS = {
    "RECT": [(0, 0), (50, 0), (50, 90), (0, 90)],
    "QUAD": [(0, 0), (50, 0), (40, 30), (0, 40)],
    "ROTATED": [(0, 0), (30, 40), (-10, 70), (-40, 30)],
    "CLEAN": [(0, 0), (40, 0), (40, 30), (0, 30)],
}
CASES = {
    "STRIP": r'(equal "AB" (cadann:plain "{\\C1;A}\\LB\\l"))',
    "LEVEL": '(equal "+2,300" (cadstudio-esp:level-text 2.3 nil))',
    "NEGATIVE": '(equal "-0,025" (cadstudio-esp:level-text -0.025 nil))',
    "ROUND_ZERO": '(equal "0,000" (cadstudio-esp:level-text -0.0001 nil))',
    "ABSOLUTE": '(equal "102,001" (cadstudio-esp:level-text 102.001 T))',
    "NUMBER": '(equal "004,50" (cadstudio-epx:format-number 4.5 3 2 "," nil))',
    "NUM_PARTS": '(equal (mapcar \'caddr (cadstudio-epx:number-parts "V-03 (-2,50)")) \'(3.0 -2.5))',
    "RANGES": '(equal (cadreg:ranges "3-5,8,3" 8) \'(3 4 5 8))',
    "RANGE_ORDER": '(equal (cadreg:ranges "9, 3-5,3, 5-6" 12) \'(3 4 5 6 9))',
    "RANGE_CAP": '(equal 300 (length (cadreg:ranges "1-300" 300)))',
    "OVERFLOW": '(not (cadreg:ranges "1-300,301" 301))',
    "BAD_RANGE": '(not (cadreg:ranges "3-2" 10))',
    "BAD_ROW": '(not (cadreg:ranges "3-4,9" 8))',
    "EMPTY_ROW": '(not (cadreg:ranges "1,3," 9))',
    "ROW": '(equal (cadreg:text-row " 04 | OV | a|b ") \'("04" "OV" "a|b"))',
    "FIELD": '(not (cadreg:text-row "%<field>%|X"))',
    "RODS": '(and (= 4 (cadprod:rods 600.0 200.0)) (= 5 (cadprod:rods 601.0 200.0)))',
    "STEEL": '(equal (cadprod:kgm 12.0 7850.0) 0.8878140839044755 1e-8)',
    "ARC": "(equal (cadvx:arc '(0.0 0.0) '(2.0 0.0) '(1.0 -1.0)) 1.0 1e-8)",
    "LINE": "(not (cadvx:arc '(0.0 0.0) '(2.0 0.0) '(1.0 0.0)))",
}


def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(label, expression):
    return f'(progn (princ "\\nCSTCHECK_{label}=") (princ {expression}) (princ))'


def header(source):
    exports = EXPORT.findall(source)
    version = VERSION.search(source)
    require(version and len(exports) == len(set(exports)) > 0, "Invalid command metadata")
    menu = json.loads((PUBLISHED / "commands.json").read_text(encoding="utf-8"))
    require(set(exports) | {"CADSTUDIOBOOK"} == {c["command"] for c in menu}, "Release catalog differs")
    return exports, version[1]


def registration(exports):
    lines = [command("ACAD", '(getvar "ACADVER")'), command("VERSION", "*cadstudio-version*")]
    lines.extend(command(name, "(type c:" + name + ")") for name in exports)
    return "\n".join(lines)


def checkpoint(key):
    return command("HANDLE_" + key, '(cdr (assoc 5 (entget (entlast))))')


def tests():
    lines = [command(name, expression) for name, expression in CASES.items()]
    lines.extend([
        "CSTARTMASS", "", "1000", "12", "2", "7850", "",
        "CSTMESHMASS", "1000", "600", "8", "200", "8", "200", "2", "7850", "",
        "(setq cstk:prior (entlast))",
        "CSTPLRECT", "0,0", "50,0", "30,0",
        command("BAD_RECT", "(equal cstk:prior (entlast))"),
        "CSTPLQUAD", "0,0", "50,50", "0,50", "50,0",
        command("BAD_QUAD", "(equal cstk:prior (entlast))"),
        # Only the following geometry fixtures avoid desktop COM undo and VLA tracking.
        "(defun cadcurve:run (fn args) (apply fn args))",
        "(defun cadcurve:make (data) (entmake data))",
        "CSTPLRECT", "0,0", "50,0", "30,90", checkpoint("RECT"),
        "CSTPLQUAD", "0,0", "50,0", "40,30", "0,40", checkpoint("QUAD"),
        "CSTPLRECT", "0,0", "30,40", "-10,70", checkpoint("ROTATED"),
        "(cadcurve:polygon '((0.0 0.0 7.5)(20.0 0.0 7.5)(20.0 0.0 7.5)(40.0 0.0 7.5)(40.0 30.0 7.5)(0.0 30.0 7.5)))",
        "(setq cstk:parts (cadvx:parse (entget (entlast))))",
        "(setq cstk:u (cadvx:clean (cadr cstk:parts) T T))",
        "(setq cstk:v (cadvx:clean cstk:u T nil))",
        command("SAVE", "(and (= 5 (length cstk:u)) (= 4 (length cstk:v)) (cadvx:save cstk:parts cstk:v))"),
        checkpoint("CLEAN"),
        "_.SAVEAS", "_2018", "proof.dwg",
    ])
    return "\n".join(lines)


def replay(handles):
    lines = [
        "(defun cstk:pts (e) (mapcar 'cdr (vl-remove-if-not '(lambda (pair) (= 10 (car pair))) e)))",
        "(defun cstk:verify (e pts z) (and (= \"LWPOLYLINE\" (cdr (assoc 0 e)))",
        "(= 4 (cdr (assoc 90 e))) (= 1 (logand 1 (cdr (assoc 70 e))))",
        "(equal (cdr (assoc 38 e)) z 1e-8) (equal (cstk:pts e) pts 1e-8)))",
    ]
    for key, pts in POLYGONS.items():
        xy = " ".join(f"({float(x)} {float(y)})" for x, y in pts)
        z = "7.5" if key == "CLEAN" else "0.0"
        lines.append(command(key, f'(cstk:verify (entget (handent "{handles[key]}")) \'({xy}) {z})'))
    return "\n".join(lines)


def execute(exe, drawing, stage, source, encoding="ascii"):
    root = drawing.parent
    script = root / (stage + ".scr")
    script.write_text(source + "\n_.QUIT\n_Y\n", encoding=encoding)
    child = subprocess.run([str(exe), "/i", str(drawing), "/s", str(script)], timeout=90,
                           cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           creationflags=subprocess.CREATE_NO_WINDOW)
    log = child.stdout.decode("utf-16le", errors="replace").replace("\0", "")
    (root / (stage + ".log")).write_text(log, encoding="utf-8")
    require(child.returncode == 0, f"{stage} failed, see its log.")
    require(not re.search(r"(?im)^(?:;\s*(?:error|ошибка)|неизвестная команда|unknown command)", log),
            f"Core Console error in {stage}.")
    checks = dict(re.findall(r"(?m)^CSTCHECK_([A-Z0-9_]+)=([^\r\n]+)", log))
    return log, {key: value.strip() for key, value in checks.items()}

def validate(log, checks, exports, version):
    require(checks.get("VERSION") == version, "Installed LISP version mismatch or load refusal")
    missing = [k for k in exports if checks.get(k) not in ("SUBR", "USUBR", "EXRXSUBR")]
    require(not missing, f"Missing LISP exports: {missing}")
    print("AutoCAD", checks["ACAD"], "LISP", version, "registered commands", len(exports))
    failures = [k for k in (*CASES, "BAD_RECT", "BAD_QUAD", "SAVE") if checks.get(k) != "T"]
    require(not failures, f"Failed checks: {failures}")
    for value in (r"1[.,]776", r"5[.,]998"):
        require(re.search(r"\b" + value + r"\b", log), "Mass calculation failed")
    print("Passed", len(CASES), "helper checks, two mass calculations and two invalid inputs")
    handles = {key: checks.get("HANDLE_" + key, "") for key in POLYGONS}
    require(len(set(handles.values())) == len(handles) and
            all(re.fullmatch(r"[a-fA-F0-9]+", h) for h in handles.values()), "Missing geometry")
    return handles


def verify_geometry(exe, wd, handles):
    proof = wd / "proof.dwg"
    require(proof.is_file() and proof.read_bytes()[:6] == b"AC1032", "No 2018 DWG output")
    _, measures = execute(exe, proof, "reopen", replay(handles))
    failures = [k for k in POLYGONS if measures.get(k) != "T"]
    require(not failures, f"Geometry mismatch on reopening: {failures}")
    print("Verified four closed polylines after SAVEAS and reopening (COM wrappers isolated)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cad", type=Path, required=True, help="accoreconsole.exe")
    parser.add_argument("--template", type=Path, required=True, help="blank acadiso.dwt")
    parser.add_argument("--work", type=Path, help="existing output directory")
    args = parser.parse_args()
    exe = args.cad.resolve(strict=True)
    require(exe.name.lower() == "accoreconsole.exe", "Specify the AutoCAD Core Console executable")
    require(args.template.is_file() and args.template.suffix.lower() == ".dwt", "Supply a blank DWT")
    contents = Path(os.environ["ProgramFiles"]) / "Autodesk/ApplicationPlugins/CadStudio.bundle/Contents"
    lisp = contents / "CadStudio.lsp"
    require(sha(lisp) == sha(PUBLISHED / lisp.name), "Install the matching LISP release first")
    with zipfile.ZipFile(contents / "CadStudio.cuix") as actual, zipfile.ZipFile(PUBLISHED / "CadStudio.cuix") as expected:
        for name in ("MenuGroup.cui", "RibbonRoot.cui"):
            require(actual.read(name) == expected.read(name), f"Installed {name} differs")
    exports, version = header(lisp.read_text(encoding="utf-8-sig"))
    wd = Path(tempfile.mkdtemp(prefix="cadstudio-test-", dir=args.work)).resolve()
    print("Inspection directory", wd)
    drawing = wd / "empty.dwt"
    shutil.copyfile(args.template, drawing)
    load = '\n'.join([
        '(setq cstk:file (strcat (getenv "ProgramFiles") "/Autodesk/ApplicationPlugins/CadStudio.bundle/Contents/CadStudio.lsp"))',
        '(if (findtrustedfile cstk:file) (progn (load cstk:file) (princ "\\nCSTCHECK_TRUST=OK") (princ)))',
        registration(exports), tests(),
    ])
    log, checks = execute(exe, drawing, "run", load)
    require(checks.get("TRUST") == "OK", "AutoCAD did not accept the installation as trusted")
    handles = validate(log, checks, exports, version)
    verify_geometry(exe, wd, handles)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.TimeoutExpired, zipfile.BadZipFile) as exc:
        raise SystemExit(f"CAD check failed. {exc}") from exc
