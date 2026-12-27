"""Isolated WebView acceptance fixture. Never connect to a real AutoCAD session."""
from contextlib import nullcontext
from pathlib import Path
import sys
import tempfile
import argparse

APP = Path(__file__).resolve().parents[1] / "sheet-studio"
sys.path[:0] = [str(APP), str(APP / "tests")]

import autocad
import server
from test_bulk import BulkTests
from types import SimpleNamespace


class DemoHandler(server.Handler):
    def do_POST(self):
        if self.path not in {
            "/api/language", "/api/favorites", "/api/save", "/api/book/people/preview", "/api/book/people",
            "/api/release/list", "/api/release/preview", "/api/release/import", "/api/release/export",
            "/api/release/register-preview", "/api/release/locate", "/api/release/print",
            "/api/release/cancel", "/api/release/progress", "/api/release/accept",
            "/api/network/open", "/api/network/solve", "/api/network/copy", "/api/network/xlsx",
            "/api/ventilation/axon-preview",
            "/api/ventilation/balance", "/api/ventilation/balance-save", "/api/ventilation/balance-open",
            "/api/ventilation/balance-recent", "/api/ventilation/balance-import",
            "/api/ventilation/designs", "/api/ventilation/blocks", "/api/ventilation/context",
        }:
            return self.send_json({"error": "Unsupported fixture operation"}, 404)
        return super().do_POST()


def fixture(http, path):
    test = BulkTests()
    test.setUp()
    doc = test.doc
    doc.Name = "Корпус 2. ОВ.dwg"
    doc.FullName = "C:\\QA\\" + doc.Name
    doc.Application = SimpleNamespace(ActiveDocument=doc, Documents=[doc])
    variables = {"DWGTITLED":1, "FINGERPRINTGUID":"{51BD3419-FD95-4113-A825-483B4E7E1F05}",
                 "CMDNAMES":"", "BACKGROUNDPLOT":2}
    doc.GetVariable = variables.__getitem__
    doc.SetVariable = variables.__setitem__
    def fake_plot(name):
        from test_sheet_plot import make
        return bool(Path(name).write_bytes(make()))
    doc.Plot = SimpleNamespace(PlotToFile=fake_plot)
    doc.Layouts = doc.Layouts[:3]
    for i, layout in enumerate(doc.Layouts):
        layout.Name = ["01 Общие данные", "02 План этажа", "03 Схема В1"][i]
        sheet = layout.Block.Item(0)
        sheet.Handle = "F" + str(i)
        layout.GetPaperSize = lambda: (420, 297)
        layout.ConfigName = "DWG To PDF.pc3"
        layout.PlotType, layout.PlotOrigin, layout.StyleSheet = 4, (0,0), ""
        layout.PlotWithLineweights, layout.UseStandardScale = True, False
        layout.GetWindowToPlot = lambda: ((0,0),(420,297))
        layout.GetCustomScale = lambda: (1,1)
        layout.PaperUnits, layout.PlotRotation = 1, 0
        fields = autocad.table_fields(i+3)
        for field, text in (("title", ["Общие данные", "План этажа", "Схема В1"][i]),
                            ("total", "3" if i != 1 else "4"), ("code","ОВ-02")):
            at = fields[field]
            sheet.text[at["r"], at["c"]] = at.get("prefix", "") + text
        items = [sheet, SimpleNamespace(ObjectName="AcDbBlockReference", Name="SHEET_STUDIO_FRAME_A3")]
        layout.Block = SimpleNamespace(Count=len(items), Item=items.__getitem__)
        row = 3 if i == 2 else 5
        sheet.text[row,2] = "Смирнов"
        sheet.text[row+1,2] = "Иванова"
    autocad.document = lambda **kwargs: nullcontext(doc)
    autocad.status = lambda: dict(document="81", drawing=doc.Name, layout=doc.ActiveLayout.Name,
                                  target="81:A", model=False, width=420, height=297, orientation="landscape")
    app = server.Studio(server.Storage(path), "http://127.0.0.1:" + str(http.server_address[1]))
    app.storage.write("language", {"language":"ru"})
    stamp = app.state["stamp"]
    stamp["form"] = 3
    stamp["people"][0].update(name="Петрова",role="Разработал")
    stamp["people"][1].update(name="Орлов",role="Проверил")
    stamp["fields"].update(object="Жилой корпус", title="План вентиляции", code="ОВ-02", stage="Р", number="2", total="3")
    http.app = app
    return test


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=18819)
    parser.add_argument("--stop-file", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp, server.LocalApp(("127.0.0.1", args.port), DemoHandler) as http:
        test = fixture(http, Path(temp))
        print(http.app.origin, flush=True)
        http.timeout = 0.3
        try:
            while not (args.stop_file and args.stop_file.exists()):
                http.handle_request()
        finally:
            test.doCleanups()
