"""Round-trip only the synthetic CadStudio test fixture in a new Excel process."""
import argparse
import base64
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sheet-studio"))
import sheet_excel


def check(root):
    from win32com.client import DispatchEx
    rows = [{"id": str(i) * 64, "revision": "a" * 64, "drawing": "Книга.dwg", "layout": f"Лист {i}",
             "paper": "A3", "editable": ["number", "title"], "fields": {"number": f"0{i}", "title": title}}
            for i, title in enumerate(("План кровли", "=1+2", "Стояк _x0041_\nЭтаж 1"), 1)]
    with tempfile.TemporaryDirectory(dir=root) as folder:
        source, copy = (Path(folder).resolve() / f"{n}.xlsx" for n in ("studio", "roundtrip"))
        source.write_bytes(sheet_excel.export(rows))
        excel = DispatchEx("Excel.Application")
        wb = None
        try:
            if excel.Visible or excel.Workbooks.Count:
                raise RuntimeError("New empty Excel process required")
            excel.DisplayAlerts = False
            excel.EnableEvents = False
            excel.AutomationSecurity = 3
            wb = excel.Workbooks.Open(str(source), UpdateLinks=0, ReadOnly=True, AddToMru=False, CorruptLoad=0)
            sheet = wb.Worksheets(1)
            assert sheet.Range("C2").Value2 == "01" and sheet.Range("D2").Value2 == "План кровли"
            assert sheet.Range("D3").Value2 == "=1+2" and not sheet.Range("D3").HasFormula
            assert sheet.Range("L1:M1").EntireColumn.Hidden
            assert sheet.Range("D4").Value2 == rows[2]["fields"]["title"]
            assert wb.Windows(1).FreezePanes
            assert sheet.AutoFilterMode
            sheet.Range("D2").Value2 = "План этажа"
            wb.SaveCopyAs(str(copy))
            print("Excel", excel.Version, "text/leading zeros/filters/hidden IDs/UTF-8 OK")
        finally:
            if wb is not None:
                wb.Close(False)
            excel.Quit()
        data = sheet_excel.read(base64.b64encode(copy.read_bytes()).decode())
        assert len(data) == 3 and data[0]["number"] == "01" and data[0]["title"] == "План этажа"
        assert data[1]["title"] == "=1+2" and data[2]["title"] == rows[2]["fields"]["title"]
        print("SaveCopyAs and reimport OK")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--work", type=Path, required=True)
    check(p.parse_args().work)
