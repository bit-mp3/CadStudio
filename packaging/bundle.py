"""Create a Windows AutoCAD application bundle in a fresh staging directory."""
import argparse
import hashlib
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET
import urllib.request
from zipfile import ZipFile

import legacy_menu
import json
import modules

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "sheet-studio"
VER = "3.0.0"
RELEASES = {
    "2012":"R18.2", "2013":"R19.0", "2014":"R19.1", "2015":"R20.0",
    "2016":"R20.1", "2017":"R21.0", "2018":"R22.0", "2019":"R23.0",
    "2020":"R23.1", "2021":"R24.0", "2022":"R24.1", "2023":"R24.2",
    "2024":"R24.3", "2025":"R25.0", "2026":"R25.1", "2027":"R26.0"
}
PYTHON = ("https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip",
          "9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38")
PYWIN = ("https://files.pythonhosted.org/packages/ba/db/36a78e3403099d31d9746d13fdcde5accc43c1155f375a34d15983a479a7/pywin32-312-cp313-cp313-win_amd64.whl",
         "c53e878d15a1c44788082bfe712a905433473aa38f86375b7cf8b45e3acbaaf9")
PYPDF = ("https://files.pythonhosted.org/packages/3f/4b/77e8ad4ac42c9d93600f40541a50e9feb3a61d2bbee2d76f659346072051/pypdf-6.21.4-py3-none-any.whl",
         "33e4fb41ca352810eb4e9838aa0d82d6888a5f8bf682f43e99cce5faa666255c")
DLLS = ("CadStudio.Palette.dll", "Microsoft.Web.WebView2.Core.dll",
        "Microsoft.Web.WebView2.Wpf.dll", "WebView2Loader.dll")
APP_FILES = """drawing.py drawing.js drawing-terms.json air_exchange.py autocad.py gost_font.py build_ribbon.py ribbon_map.py axon_selection.py duct_path.py geometry_tools.py
room_area.py room_geometry.py server.py workspace.py stamp.py stamp_forms.py tgv_axis.lin tgv_axon.py
sheet_excel.py sheet_release.py sheet_plot.py sheet_register.py
network.js network.css network_model.py network_cad.py network_store.py
services.js services.css pipe_model.py service_excel.py service_cad.py service_shape.py pumps.py
heat.js heat.css heat_model.py heat_cad.py heat_excel.py
model.js model.css model-add.js model-add.css model-scene.js model_store.py engineering.py coordination.py model_excel.py cadbereit.py
nano_pick.py nano.js nano.css
tgv_layers.py tgv_path.py tgv_reference.py tgv_shade.py tgv_style.py vent_axon.py
vent_rules.py vent_scan.py vent_review.py vent_commands.py vent_blocks.py vent_import.py vent_import.lsp vent_symbols.py vent_window.py ventilation.py index.html app.js style.css
vent-window.js languages.py language.js language.css lang-air.json lang-systems.json lang-sheets.json lang-commands.json lang-ui.json""".split()
for page in ("hybrid","hybrid-sheets","hybrid-templates","release","ventilation","vent-blocks","vent-check","room-area","air-exchange","vent-axon"):
    APP_FILES.extend([page+".js",page+".css"])


def download(cache, source):
    url, digest = source
    cache.mkdir(parents=True, exist_ok=True)
    file = cache / url.rsplit("/", 1)[1]
    if not file.exists():
        with urllib.request.urlopen(url,timeout=90) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise RuntimeError(f"Unverified download: {file.name}")
        file.write_bytes(data)
    if hashlib.sha256(file.read_bytes()).hexdigest() != digest:
        raise RuntimeError(f"Unverified dependency: {file.name}")
    return file


def embed(cache, runtime):
    runtime.mkdir()
    with ZipFile(download(cache, PYTHON)) as src:
        src.extractall(runtime)
    with ZipFile(download(cache, PYWIN)) as src:
        for name in src.namelist():
            if name.startswith("pywin32_system32/") and name.endswith(".dll"):
                (runtime / Path(name).name).write_bytes(src.read(name))
            elif name.startswith("win32com/") and name.endswith(".py") and "/test/" not in name:
                src.extract(name,runtime)
            elif name in {"pythoncom.py","win32/lib/pywintypes.py","win32/lib/win32con.py",
                          "win32/lib/winerror.py","win32/lib/win32timezone.py",
                          "win32/lib/win32comutil.py","win32/lib/win32evtlogutil.py",
                          "win32/lib/win32traceutil.py","win32/lib/ntsecuritycon.py","win32/lib/pywin32_testutil.py",
                          "win32/win32api.pyd","win32/win32gui.pyd","win32/win32event.pyd",
                          "win32/win32process.pyd","win32/win32security.pyd","win32/win32trace.pyd",
                          "win32/_win32sysloader.pyd","win32/win32file.pyd","win32/win32timezone.pyd"}:
                src.extract(name,runtime)
            elif ".dist-info/licenses/" in name:
                src.extract(name,runtime)
    with ZipFile(download(cache, PYPDF)) as src:
        for name in src.namelist():
            if (name.startswith("pypdf/") and name.endswith(".py")) or ".dist-info/licenses/" in name:
                src.extract(name, runtime)
    # Isolated search path. Do not load site-packages or PYTHONPATH from the machine.
    (runtime/"python313._pth").write_text("python313.zip\n.\nwin32\nwin32/lib\n../app\n",encoding="ascii")


def manifest():
    package = ET.Element("ApplicationPackage",SchemaVersion="1.0",ProductType="Application",
                         Name="CadStudio",AppVersion=VER,Description="CadStudio drafting tools",
                         Author="CadStudio",ProductCode="{8FFDF788-6DB9-4E29-B801-96121A9B2A31}",
                         UpgradeCode="{FB9D9983-009F-44C7-B8FF-97A66BD6E6BE}")
    ET.SubElement(package,"CompanyDetails",Name="CadStudio",Url="https://github.com/bit-mp3/CadStudio")
    common = dict(LoadOnAutoCADStartup="True",LoadOnAppearance="True")
    for year,series in RELEASES.items():
        group = ET.SubElement(package,"Components")
        ET.SubElement(group,"RuntimeRequirements",OS="Win64",Platform="AutoCAD",SeriesMin=series,SeriesMax=series)
        folder = "./Contents/" if year=="2027" else f"./Contents/{year}/"
        lisp = "./Contents/legacy/" if int(year) <= 2020 else "./Contents/"
        ribbon = lisp if int(year) <= 2020 else folder
        ET.SubElement(group,"ComponentEntry",AppName="CadStudio"+year,ModuleName=lisp+"CadStudio.lsp",
                      AppType="Lisp",PerDocument="True",**common)
        ET.SubElement(group,"ComponentEntry",AppName="CadStudioRibbon"+year,
                      ModuleName=ribbon+"CadStudio.cuix",**common)
        if int(year) < 2015:
            continue
        entry = ET.SubElement(group,"ComponentEntry",AppName="CadStudioPalette"+year,
                              ModuleName=folder+DLLS[0],AppType=".Net",Version=VER,
                              LoadOnCommandInvocation="True",**common)
        commands=ET.SubElement(entry,"Commands",GroupName="CADSTUDIOPALETTE")
        for cmd in ("CADSTUDIOPALETTE","CADSTUDIOFRAMES","CADSTUDIOSTAMP","CADSTUDIOBOOK","CADSTUDIOISSUE"):
            ET.SubElement(commands,"Command",Global=cmd,Local=cmd)
    ET.indent(package)
    return ET.tostring(package,encoding="utf-8",xml_declaration=True)


def build(dest, cache, native, webview, versions=None):
    if dest.exists():
        raise FileExistsError("Use a new empty staging path.")
    out=dest/"Contents"
    app=out/"app"
    (app/"AutoCAD").mkdir(parents=True)
    for name in APP_FILES:
        shutil.copyfile(APP/name,app/name)
    shutil.copyfile(APP/"AutoCAD/commands.json",app/"AutoCAD/commands.json")
    for name in ("CadStudio.lsp","CadStudio.cuix"):
        shutil.copyfile(APP/"AutoCAD"/name,out/name)
    legacy_menu.build(APP/"AutoCAD",out/"legacy")
    (out/"legacy/vent_import.lsp").write_bytes((APP/"vent_import.lsp").read_text(encoding="utf-8-sig").encode("cp1251"))
    shutil.copyfile(ROOT/"packaging/compat/Bridge.lsp",out/"legacy/Bridge.lsp")
    (out/"compat").mkdir()
    for name in ("CadStudio.Window.exe", "WebView2Loader.dll", "Microsoft.Web.WebView2.Core.dll",
                 "Microsoft.Web.WebView2.WinForms.dll"):
        shutil.copyfile(native/"compat"/name, out/"compat"/name)
    for year,series in RELEASES.items():
        if int(year) < 2015:
            continue
        bin_dir = native / ("out" if year=="2027" else "out"+year)
        target = out if year=="2027" else out/year
        target.mkdir(exist_ok=True)
        for name in DLLS:
            shutil.copyfile(bin_dir/name,target/name)
        if 2021 <= int(year) < 2027:
            major,minor = map(int,series[1:].split("."))
            legacy_menu.adapt_cuix(out/"CadStudio.cuix",target/"CadStudio.cuix",major,minor)
    for name in ("LICENSE.txt","NOTICE.txt"):
        shutil.copyfile(webview/name,out/("WebView2-"+name))
    (out/"tray").mkdir()
    shutil.copyfile(native/"tray/CadStudio.Tray.exe",out/"tray/CadStudio.Tray.exe")
    modules.write_markers(dest, VER, versions)
    embed(cache,out/"runtime")
    (dest/"PackageContents.xml").write_bytes(manifest())
    (dest/"CadStudio.version").write_text(VER,encoding="ascii")
    print(dest)


if __name__=="__main__":
    args=argparse.ArgumentParser()
    for arg in ("dest","cache","native","webview"):
        args.add_argument("--"+arg,type=Path,required=True)
    args.add_argument("--versions", type=json.loads, help="JSON with module version overrides")
    build(**vars(args.parse_args()))
