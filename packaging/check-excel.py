"""Round-trip only the synthetic CadStudio test fixture in a new Excel process."""
import argparse
import base64
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sheet-studio"))
import sheet_excel
import network_model
import network_cad
import pipe_model
import service_excel
import heat_model
import heat_excel
import engineering as building
import model_excel


def engineering(excel,folder):
    result = network_model.solve({},{"system":"=1+2","flow":120})
    for kind in ("report","spec"):
        filename=Path(folder).resolve()/(kind+".xlsx")
        filename.write_bytes(network_cad.export(result,kind))
        book=excel.Workbooks.Open(str(filename),UpdateLinks=0,ReadOnly=True,AddToMru=False,CorruptLoad=0)
        try:
            sheet=book.Worksheets(1)
            assert sheet.Range("A2").Value2=="=1+2" and not sheet.Range("A2").HasFormula
            assert sheet.AutoFilterMode and book.Windows(1).FreezePanes
            if kind=="report":
                assert book.Worksheets.Count==3
                assert sheet.Range("K2").Value2=="Не задано"
                assert abs(excel.WorksheetFunction.Sum(sheet.Range("E2:E9"))-result["length"])<.001
                assert excel.WorksheetFunction.Sum(book.Worksheets(2).Range("C2:C4"))==360
                assert book.Worksheets(3).Range("B5").Value2==360
                assert book.Worksheets(3).Range("D2").Value2=="=1+2"
            else:
                assert book.Worksheets.Count==1
                assert isinstance(sheet.Range("F2").Value2,(float,int))
                assert isinstance(sheet.Range("G2").Value2,(float,int))
        finally:
            book.Close(False)
    print("Excel verified all network sheets, sums, units, missing coefficients, literal names")
    for medium in ("water","drain"):
        source=pipe_model.example(medium)
        settings=pipe_model.start(medium,source)
        result=pipe_model.solve(source,settings,medium)
        filename=Path(folder).resolve()/(medium+".xlsx")
        filename.write_bytes(service_excel.report(result,"report"))
        book=excel.Workbooks.Open(str(filename),UpdateLinks=0,ReadOnly=True,AddToMru=False,CorruptLoad=0)
        try:
            assert book.Worksheets.Count==(5 if medium=="water" else 4)
            assert all(book.Worksheets(i).AutoFilterMode for i in range(1,book.Worksheets.Count+1))
            assert abs(excel.WorksheetFunction.Sum(book.Worksheets(1).Range("D2:D10"))-result["length"])<.00001
            assert abs(excel.WorksheetFunction.Sum(book.Worksheets(2).Range("E2:E4"))-result["flow"])<.00001
            if medium=="water":
                assert book.Worksheets(4).Range("A2").Value2==result["pump"]["items"][0]["name"]
                assert abs(book.Worksheets(4).Range("D2").Value2-result["pump"]["items"][0]["head"])<.00001
            else:
                assert book.Worksheets(1).Range("H3").Value2==.02
                assert book.Worksheets(1).Range("J3").Value2==3
        finally:
            book.Close(False)
    print("Excel verified water and drainage schedules, pump duty, elevations, flows and lengths")
    source=dict(origin="example",rooms=heat_model.EXAMPLE)
    settings=heat_model.defaults(source)
    settings["rooms"][0]["name"]="=TEST"
    result=heat_model.solve(source,settings)
    filename=Path(folder).resolve()/"heating.xlsx"
    filename.write_bytes(heat_excel.report(result,"report"))
    book=excel.Workbooks.Open(str(filename),UpdateLinks=0,ReadOnly=True,AddToMru=False,CorruptLoad=0)
    try:
        assert book.Worksheets.Count==6
        assert book.Worksheets(1).Range("B2").Value2=="=TEST" and not book.Worksheets(1).Range("B2").HasFormula
        assert abs(excel.WorksheetFunction.Sum(book.Worksheets(1).Range("G2:G3"))-result["watts"])<.00001
        assert book.Worksheets(2).Range("H3").Value2==800
        assert book.Worksheets(3).Range("C2").Value2==45
        assert excel.WorksheetFunction.Sum(book.Worksheets(4).Range("D2:D3"))==result["sections"]
        assert abs(excel.WorksheetFunction.Sum(book.Worksheets(5).Range("C2:C3"))-result["flow"])<.00001
        assert abs(book.Worksheets(6).Range("B3").Value2-result["watts"])<.00001
    finally:
        book.Close(False)
    print("Excel verified 6 heating sheets, numeric device counts, loads, sills, branch flows and text safety")
    project=building.example()
    project["items"][0]["label"]="=TEST"
    model=building.evaluate(project)
    filename=Path(folder).resolve()/"model.xlsx"
    filename.write_bytes(model_excel.report(model))
    book=excel.Workbooks.Open(str(filename),UpdateLinks=0,ReadOnly=True,AddToMru=False,CorruptLoad=0)
    try:
        assert book.Worksheets.Count==7
        assert book.Worksheets(1).Range("B2").Value2=="=TEST" and not book.Worksheets(1).Range("B2").HasFormula
        assert abs(excel.WorksheetFunction.Sum(book.Worksheets(1).Range("F2:F5"))-model["total"]["length"])<.00001
        assert book.Worksheets(2).UsedRange.Rows.Count==1+len(model["materials"])
        assert book.Worksheets(3).UsedRange.Rows.Count==1+len(model["routes"])
        assert excel.WorksheetFunction.Sum(book.Worksheets(4).Range("E2:E3"))==40
        assert excel.WorksheetFunction.Sum(book.Worksheets(4).Range("M2:M3"))==model["total"]["sections"]
        assert book.Worksheets(5).Range("C2").Value2=="S4.R1"
        assert abs(book.Worksheets(6).Range("E2").Value2-model["conflicts"][0]["gap"])<.00001
        assert book.Worksheets(7).Range("C2").Value2==model["title"]
    finally:
        book.Close(False)
    print("Excel verified 7 model sheets, route lengths, thermal totals, links and clearances")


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
            wb.Close(False)
            wb=None
            engineering(excel,folder)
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
