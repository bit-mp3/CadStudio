"""Plot synthetic geometry with AutoCAD Core Console and verify release output."""
import argparse
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from io import BytesIO
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sheet-studio"))
import sheet_plot


def fixture(exe, template, folder, index, landscape):
    root = folder / f"sheet{index}"
    root.mkdir()
    dwg = Path(shutil.copyfile(template, root / "proof.dwg"))
    paper = "ISO без полей A3 (420.00 x 297.00 мм)" if landscape else "ISO без полей A4 (210.00 x 297.00 мм)"
    mode, right = ("_Landscape", 410) if landscape else ("_Portrait", 200)
    script = root / "plot.scr"
    script.write_text(f'''(command "_.-LAYOUT" "_New" "Studio")
(setvar "CTAB" "Studio")
_.PSPACE
(setvar "OSMODE" 0)
(if (setq vp (ssget "_X" '((0 . "VIEWPORT")(410 . "Studio")(-4 . ">")(69 . 1)))) (command "_.ERASE" vp ""))
(command "_.RECTANG" "_non" '(10 10) "_non" '({right} 287))
(command "_.LINE" "_non" '(20 240) "_non" '({right-10} 240) "")
(entmake (list '(0 . "TEXT") '(10 20 250 0) '(40 . 7) '(1 . "CadStudio / PDF / {index}") '(7 . "Standard")))
_.REGENALL
_.-PLOT
_Yes
Studio
DWG To PDF.pc3
{paper}
_Millimeters
{mode}
_No
_Layout
1:1
0,0
_No
.
_Yes
_No
_No
_No
proof.pdf
_No
_Yes
(if (findfile "proof.pdf") (princ "\\nCST_PLOT_OK\\n"))
_.QUIT
_Yes
''', encoding="cp1251")
    child = subprocess.run([str(exe), "/i", str(dwg), "/s", str(script)], timeout=90, cwd=root,
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           creationflags=subprocess.CREATE_NO_WINDOW)
    log = child.stdout.decode("utf-16le", errors="replace").replace("\0", "")
    (root / "plot.log").write_text(log, encoding="utf-8")
    page = root / "proof.pdf"
    if child.returncode or not re.search(r"(?m)^CST_PLOT_OK\s*$", log) or not page.is_file():
        raise RuntimeError(f"Check {root}/plot.log")
    return page


def verify(folder):
    from pypdf import PdfReader
    entries = []
    for i, size in enumerate(((420, 297), (210, 297)), 1):
        pdf = (folder / f"sheet{i}" / "proof.pdf").read_bytes()
        row = dict(document=str(i), drawing=f"Тест {i}.dwg", fields=dict(number=f"{i:02}", title="Проверка"),
                   layout=f"Лист {i}", width=size[0], height=size[1])
        page = sheet_plot._page(pdf, row)
        assert sheet_plot.fingerprint(page) == sheet_plot.fingerprint(sheet_plot._page(pdf, row))
        entries.append((row, pdf, page))
    combined = sheet_plot.archive(entries, "pdf")
    (folder / "test.pdf").write_bytes(combined)
    parsed = PdfReader(BytesIO(combined))
    assert len(parsed.pages) == 2 and len(parsed.outline) == 4
    assert parsed.outline[1][0].title == "01 Проверка"
    with ZipFile(BytesIO(sheet_plot.archive(entries, "zip"))) as archive:
        assert [archive.read(f) for f in archive.namelist()] == [e[1] for e in entries]
    print("A3 + A4, two drawings, bookmarks and separate PDF files OK")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cad", type=Path, required=True)
    p.add_argument("--template", type=Path, required=True)
    p.add_argument("--work", type=Path, required=True)
    args = p.parse_args()
    folder = Path(tempfile.mkdtemp(prefix="pdf-test-", dir=args.work.resolve()))
    print(folder, flush=True)
    pages = [fixture(args.cad, args.template, folder, i+1, i == 0) for i in range(2)]
    print([x.stat().st_size for x in pages])
    verify(folder)
