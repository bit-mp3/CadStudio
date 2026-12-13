"""Install the ribbon and floating palette for AutoCAD 2027."""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import time
import uuid
import xml.etree.ElementTree as ET

import pywintypes
import win32api
import win32event
import win32process
import win32com.client
from win32com.shell import shell, shellcon


ROOT = Path(__file__).resolve().parent
GROUP = "CADSTUDIO"
NATIVE_FILES = ("CadStudio.Palette.dll", "Microsoft.Web.WebView2.Core.dll",
                "Microsoft.Web.WebView2.Wpf.dll", "WebView2Loader.dll")
BUNDLE_PATH = Path("Autodesk/ApplicationPlugins/CadStudio.bundle")
PRODUCT_CODE = "{332E777C-95B7-4BD3-B4B6-FE545FAF27C0}"
PACKAGE_VERSION = "1.2.0"


class AutoCADBusy(RuntimeError):
    pass


def retry(operation):
    for attempt in range(24):
        try:
            return operation()
        except pywintypes.com_error as error:
            if error.hresult not in (-2147418111, -2147417846):
                raise
            if attempt == 23:
                raise AutoCADBusy from error
        except AttributeError as error:
            if not str(error).startswith("<unknown>."):
                raise
            if attempt == 23:
                raise AutoCADBusy from error
        time.sleep(.25)


def put(path, content):
    if path.is_file() and path.read_bytes() == content:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    stage = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    stage.write_bytes(content)
    stage.replace(path)


def manifest_bytes():
    package = ET.Element("ApplicationPackage", {
        "SchemaVersion": "1.0", "ProductType": "Application", "Name": "CadStudio",
        "AppVersion": PACKAGE_VERSION, "Description": "CAD drafting and sheet tools", "Author": "CAD Studio",
        "ProductCode": PRODUCT_CODE,
        "UpgradeCode": "{FB9D9983-009F-44C7-B8FF-97A66BD6E6BE}",
    })
    ET.SubElement(package, "CompanyDetails", {"Name": "CAD Studio"})
    items = ET.SubElement(package, "Components")
    ET.SubElement(items, "RuntimeRequirements", {
        "OS": "Win64", "Platform": "AutoCAD", "SeriesMin": "R26.0", "SeriesMax": "R26.0",
    })
    ET.SubElement(items, "ComponentEntry", {
        "AppName": "CadStudio", "ModuleName": "./Contents/CadStudio.lsp", "AppType": "Lisp",
        "PerDocument": "True", "LoadOnAutoCADStartup": "True", "LoadOnAppearance": "True",
    })
    ET.SubElement(items, "ComponentEntry", {
        "AppName": "CadStudioRibbon", "ModuleName": "./Contents/CadStudio.cuix",
        "LoadOnAutoCADStartup": "True", "LoadOnAppearance": "True",
    })
    palette = ET.SubElement(items, "ComponentEntry", {
        "AppName": "CadStudioPalette", "ModuleName": "./Contents/CadStudio.Palette.dll",
        "AppType": ".Net", "Version": PACKAGE_VERSION, "LoadOnAutoCADStartup": "True",
        "LoadOnAppearance": "True", "LoadOnCommandInvocation": "True",
    })
    commands = ET.SubElement(palette, "Commands", {"GroupName": "CADSTUDIOPALETTE"})
    for name in ("CADSTUDIOPALETTE", "CADSTUDIOFRAMES", "CADSTUDIOSTAMP", "CADSTUDIOBOOK"):
        ET.SubElement(commands, "Command", {"Global": name, "Local": name})
    return ET.tostring(package, encoding="utf-8", xml_declaration=True)


def elevated_copy(files, bundle, *, only_ribbon=False):
    print("Windows запрашивает разрешение на установку панели в Program Files.", flush=True)
    with tempfile.TemporaryDirectory(prefix="CadStudio-install-") as stage:
        stage = Path(stage)
        for path, content in files.items():
            put(stage / path, content)
        copier = Path(win32api.GetSystemDirectory()) / "robocopy.exe"
        paths = [str(stage), str(bundle), "/E"]
        if only_ribbon:
            paths = [str(stage / "Contents"), str(bundle / "Contents"), "CadStudio.cuix", "CadStudio.lsp"]
        process = shell.ShellExecuteEx(fMask=shellcon.SEE_MASK_NOCLOSEPROCESS, lpVerb="runas",
                                       lpFile=str(copier), nShow=0,
                                       lpParameters=subprocess.list2cmdline([
                                           *paths, "/IS", "/IT", "/R:1", "/W:1",
                                       ]))["hProcess"]
        try:
            win32event.WaitForSingleObject(process, win32event.INFINITE)
            if win32process.GetExitCodeProcess(process) >= 8:
                raise RuntimeError("Windows не удалось установить файлы панели.")
        finally:
            process.Close()


def cached_ribbon_update(profile, packaged, original_hash):
    """Only update a byte-identical copy of the stock CadStudio ribbon."""
    cache = profile / "rus/Support/CadStudio.cuix"
    if not cache.is_file():
        return None
    data = cache.read_bytes()
    if data == packaged:
        return None
    if (cache.resolve() != cache or hashlib.sha256(data).hexdigest() != original_hash):
        raise RuntimeError("В профиле лежит изменённая лента CadStudio. Она оставлена без изменений.")
    return cache, data


def update_ribbon(*, check_only=False):
    """Only update the two ribbon files in the known baseline release."""
    bundle = Path(os.environ["ProgramFiles"]) / BUNDLE_PATH
    manifest = ET.parse(bundle / "PackageContents.xml").getroot()
    if manifest.get("ProductCode") != PRODUCT_CODE:
        raise RuntimeError("В этой папке установлена другая программа.")
    baseline = {
        "CadStudio.cuix": "ddf4cdf0e30c5ac217ac82e266375e587035b8e84266c45a8eeb1e0bc57f17b3",
        "CadStudio.lsp": "22afefa65e5a5eb469a19214dbd4b89259c9ca56999db78996887e3b59078362",
    }
    files, originals = {}, {}
    for name, known in baseline.items():
        path = Path("Contents") / name
        if (bundle / path).resolve() != bundle / path:
            raise RuntimeError("Папка установки содержит ссылку. Обновление остановлено.")
        files[path] = (ROOT / "AutoCAD" / name).read_bytes()
        originals[path] = (bundle / path).read_bytes()
        if originals[path] != files[path] and hashlib.sha256(originals[path]).hexdigest() != known:
            raise RuntimeError(f"Файл {name} уже изменён. Обновление остановлено.")
    ribbon = Path("Contents/CadStudio.cuix")
    profile = Path(os.environ["APPDATA"]) / "Autodesk/AutoCAD 2027/R26.0"
    cached = cached_ribbon_update(profile, files[ribbon], baseline["CadStudio.cuix"])
    if check_only or (files == originals and not cached):
        print("Проверка двух файлов пройдена." if check_only else "Обновление уже установлено.")
        return originals[ribbon]
    backup = ROOT / "backups" / ("ribbon-" + uuid.uuid4().hex)
    for path, data in originals.items():
        put(backup / path.name, data)
    if cached:
        put(backup / "profile" / cached[0].name, cached[1])
    print(f"Исходные файлы сохранены в {backup}", flush=True)
    if files != originals:
        elevated_copy(files, bundle, only_ribbon=True)
    if any((bundle / path).read_bytes() != content for path, content in files.items()):
        raise RuntimeError(f"Обновление не завершено. Исходные файлы в {backup}")
    if cached:
        target, initial = cached
        if target.read_bytes() == initial:
            put(target, files[ribbon])
        if target.read_bytes() != files[ribbon]:
            raise RuntimeError(f"Копия в профиле изменилась во время установки. Резервная копия в {backup}")
        print("Проверена загрузочная копия ленты в профиле AutoCAD.")
    print("Оба файла ленты обновлены и проверены.")
    return originals[ribbon]


def install(native_bin):
    bundle = Path(os.environ["ProgramFiles"]) / BUNDLE_PATH
    previous_bundle = Path(os.environ["ProgramData"]) / BUNDLE_PATH
    manifest = bundle / "PackageContents.xml"
    previous_manifest = previous_bundle / manifest.name
    for candidate in (manifest, previous_manifest):
        if candidate.exists() and PRODUCT_CODE.encode() not in candidate.read_bytes():
            raise RuntimeError("Найдена другая программа с именем CadStudio.")

    files = {Path("Contents") / name: (native_bin / name).read_bytes() for name in NATIVE_FILES}
    files[Path("Contents/CadStudio.ServerPath.txt")] = str(ROOT / "server.py").encode("utf-8")
    for name in ("CadStudio.cuix", "CadStudio.lsp"):
        files[Path("Contents") / name] = (ROOT / "AutoCAD" / name).read_bytes()
    files[Path(manifest.name)] = manifest_bytes()
    ribbon_path = Path("Contents/CadStudio.cuix")
    installed_ribbon = bundle / ribbon_path
    previous_ribbon = installed_ribbon.read_bytes() if installed_ribbon.is_file() else None
    if previous_ribbon == files[ribbon_path]:
        previous_ribbon = None

    try:
        for path, content in files.items():
            put(bundle / path, content)
    except PermissionError:
        elevated_copy(files, bundle)
    if any((bundle / path).read_bytes() != content for path, content in files.items()):
        raise RuntimeError("Установленные файлы отличаются от сборки панели.")
    if previous_manifest.exists():
        backup = previous_manifest.with_name("PackageContents.pre-palette.xml")
        if backup.exists():
            backup = previous_manifest.with_name(f"PackageContents.{uuid.uuid4().hex}.xml")
        previous_manifest.rename(backup)
    print(f"Панель установлена в {bundle}")
    return previous_ribbon


def active_autocad(wait_seconds):
    deadline = time.monotonic() + wait_seconds
    announced = False
    while True:
        try:
            return win32com.client.GetActiveObject("AutoCAD.Application")
        except pywintypes.com_error as error:
            if error.hresult != -2147221021:
                raise
        if time.monotonic() >= deadline:
            return None
        if not announced:
            print("Откройте AutoCAD 2027, чтобы подключить вкладку «Чертежи».", flush=True)
            announced = True
        time.sleep(.5)


def load_ribbon(app, cuix, refresh=False, previous_ribbon=None):
    cuix = cuix.resolve()
    previous_cuix = (Path(os.environ["ProgramData"]) / BUNDLE_PATH / "Contents" / cuix.name).resolve()
    workspace_cuix = (ROOT / "AutoCAD" / cuix.name).resolve()
    session_cuix = (ROOT / "AutoCAD" / "local" / cuix.name).resolve()

    def groups():
        menu = app.MenuGroups
        groups = [menu.Item(index) for index in range(menu.Count)]
        return {group.Name: group for group in groups}

    before = retry(groups)
    old_menu = None
    if GROUP in before:
        path = Path(retry(lambda: before[GROUP].MenuFileName)).resolve()
        if path == cuix:
            if not refresh:
                return
            old_menu = path
        profile = (Path(os.environ["APPDATA"]) / "Autodesk/AutoCAD 2027/R26.0").resolve()
        if path.is_relative_to(profile) and path.name.casefold() == cuix.name.casefold() and path.is_file():
            cached = path.read_bytes()
            if cached == cuix.read_bytes():
                if not refresh:
                    return
                old_menu = path
            if previous_cuix.is_file() and cached == previous_cuix.read_bytes():
                old_menu = path
            if previous_ribbon is not None and cached == previous_ribbon:
                old_menu = path
        if path in (previous_cuix, workspace_cuix, session_cuix):
            old_menu = path
        if old_menu is None:
            raise RuntimeError("Уже загружена другая вкладка CadStudio.")
        retry(lambda: before[GROUP].Unload())
    try:
        loaded = retry(lambda: app.MenuGroups.Load(str(cuix), False))
        if retry(lambda: loaded.Name) != GROUP:
            retry(loaded.Unload)
            raise RuntimeError("AutoCAD не подключил вкладку «Чертежи».")
    except Exception:
        if old_menu is not None and old_menu.is_file() and GROUP not in retry(groups):
            retry(lambda: app.MenuGroups.Load(str(old_menu), False))
        raise


def activate(wait_seconds=0, previous_ribbon=None):
    bundle = Path(os.environ["ProgramFiles"]) / BUNDLE_PATH
    contents = bundle / "Contents"
    cuix, lisp = contents / "CadStudio.cuix", contents / "CadStudio.lsp"
    manifest = bundle / "PackageContents.xml"
    if not manifest.is_file() or PRODUCT_CODE.encode() not in manifest.read_bytes():
        raise RuntimeError("Сначала установите панель с помощью файла «Установить панель.cmd».")
    if not all(path.is_file() for path in (cuix, lisp, *(contents / name for name in NATIVE_FILES))):
        raise RuntimeError("В папке установки отсутствуют файлы CadStudio.")

    app = active_autocad(wait_seconds)
    if app is None:
        print("AutoCAD сейчас закрыт. Чтобы обновить вкладку в открытом AutoCAD 2027, запустите «Установить панель.cmd» ещё раз.")
        return False
    if not retry(lambda: app.Version).startswith("26.0"):
        print("Откройте AutoCAD 2027 и повторите подключение вкладки «Чертежи».")
        return False
    doc = retry(lambda: app.ActiveDocument) if retry(lambda: app.Documents.Count) else None
    if doc is not None and retry(lambda: doc.GetVariable("CMDNAMES")):
        print("Завершите текущую команду AutoCAD и повторите подключение вкладки «Чертежи».")
        return False

    load_ribbon(app, cuix, refresh=previous_ribbon is not None, previous_ribbon=previous_ribbon)
    if doc is None:
        print("Вкладка «Чертежи» подключена. Откройте чертёж, чтобы увидеть её на ленте.")
        return True
    dll = (contents / NATIVE_FILES[0]).as_posix()
    form = (f'(if (not (car (atoms-family 1 \'("CADSTUDIOSHOWTOOL")))) '
            f'(vl-cmdf "_.NETLOAD" "{dll}"))\n'
            f'(load "{lisp.as_posix()}")\nCADSTUDIOPALETTE\n')
    retry(lambda: doc.PostCommand(form))
    print("Вкладка «Чертежи» подключена. «Штампы» находятся под стрелкой «Форматки» в группе «Оформление».")
    return True


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("native_bin", nargs="?", type=Path, help="directory containing the built palette and WebView2 libraries")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--activate", action="store_true", help="also load into the current AutoCAD session")
    mode.add_argument("--activate-only", action="store_true", help="load the installed bundle without copying files")
    mode.add_argument("--ribbon-only", action="store_true", help="update just the CUIx and LISP files")
    mode.add_argument("--check-ribbon", action="store_true", help="check the installed ribbon before updating")
    cli.add_argument("--wait-for-autocad", type=int, default=0, metavar="SECONDS", help="wait for AutoCAD during activation")
    args = cli.parse_args()
    try:
        previous_ribbon = None
        if args.check_ribbon or args.ribbon_only:
            previous_ribbon = update_ribbon(check_only=args.check_ribbon)
        elif not args.activate_only:
            if args.native_bin is None:
                cli.error("native_bin is required for installation")
            previous_ribbon = install(args.native_bin)
        if (args.activate or args.activate_only or args.ribbon_only) and not activate(args.wait_for_autocad, previous_ribbon):
            cli.exit(2)
    except AutoCADBusy:
        cli.exit(2, "AutoCAD занят. Закройте открытое диалоговое окно, дождитесь загрузки чертежа и повторите подключение.\n")
    except pywintypes.com_error as error:
        info = error.excepinfo
        reason = info[2] if info and info[2] else error.strerror
        cli.exit(1, f"AutoCAD не смог подключить вкладку «Чертежи». {reason}\n")
    except pywintypes.error as error:
        if error.winerror != 1223:
            raise
        cli.exit(1, "Запрос Windows на установку панели закрыт без подтверждения.\n")
    except (OSError, RuntimeError) as error:
        cli.exit(1, f"{error}\n")
