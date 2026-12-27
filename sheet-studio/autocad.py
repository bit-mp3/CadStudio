"""Use the active document of a single, explicitly selected Windows ActiveX host."""

import contextlib
import hashlib
import json
from math import cos, remainder, sin, tau
from ntpath import basename
from pathlib import Path
import os
import re
import time
import uuid

from drawing import TERMS, frame_spec, term
from gost_font import DrawingFonts, restore_styles, write_styles
from stamp import ANSI_PAPER, GOST_EXTENDED, HEIGHTS, ISO_PAPER, REVISION_LABELS, WIDTHS, new_stamp, paper_size, validate
from stamp_forms import FORM_FIELDS, FORM_PEOPLE, FORM_REVISIONS, GEOMETRY, form_geometry


TABLE_STYLE = "SHEET_STUDIO_TITLE"
FRAME_PREFIX = "SHEET_STUDIO_FRAME_"
FRAME_LABEL_MARKER = "_FORMAT_"
SPDS_FRAME_MARKER = "_SPDS1"
VIEWPORT_LAYER = "EPSHEET_VIEWPORTS"
EPS_FRAME = re.compile(r"EPSHEET_3_A[0-4](?:_CSG_[0-9]+)?$", re.I)
MEDIA = re.compile(r"\((\d+(?:\.\d+)?)_x_(\d+(?:\.\d+)?)_(MM|IN|INCH|INCHES)\)", re.I)
PAPER_FORMATS = {**ISO_PAPER, **ANSI_PAPER}
REJECTED_CALLS = (-2147418111, -2147417846)
OBJECT_NOT_RUNNING = -2147221021
ALIGN_TOP_RIGHT = 8
ALIGN_BOTTOM_RIGHT = 14
GOST_LABEL_HEIGHT = 2.5
GOST_LABEL_CLEARANCE = .5
FRAME_CONTENTS = ("frame", "frame_stamp")
BULK_FIELDS = ("code", "object", "section", "organization", "stage")
SIGNER_COLUMNS = {"role": 0, "name": 2, "signature": 4, "date": 5}
ATTRS = {
    "CODE": "code", "OBJECT": "object", "SECTION": "section", "TITLE": "title",
    "ORG": "organization", "STAGE": "stage", "NUMBER": "number", "TOTAL": "total",
}


class CadError(Exception):
    pass


class CadBusy(CadError):
    pass


class FramePrintAreaError(CadError):
    def __init__(self, message, *, required_bottom=0):
        super().__init__(message)
        self.required_bottom = required_bottom


def cad_read(operation):
    return cad_call(operation, read_only=True)


def cad_call(operation, *, property_name=None, read_only=False):
    """Retry only an individual rejected COM call, never a sequence of drawing edits."""
    import pywintypes

    for attempt in range(5):
        try:
            return operation()
        except pywintypes.com_error as error:
            if error.hresult not in REJECTED_CALLS:
                raise
            rejected = error
        except AttributeError as error:
            # Dynamic dispatch can hide an RPC rejection during a COM property lookup.
            message = str(error)
            setting = property_name and message.startswith("Property '") and message.endswith(
                f".{property_name}' can not be set.")
            # GetActiveObject can succeed before AutoCAD answers its HWND
            # lookup. pywin32 can include the ProgID instead of "<unknown>".
            # Re-read the same proxy. Never resend a command on this signal.
            window = read_only and re.fullmatch(r"AutoCAD\.Application(?:\.\d+(?:\.\d+)?)?\.HWND", message, re.I)
            if not window and not setting and not message.startswith(("<unknown>.", "Add.", "Item.")):
                raise
            rejected = error
        if attempt < 4:
            time.sleep(.12)
    raise CadBusy("AutoCAD занят. Заверши текущую команду или закрой диалог в чертеже и повтори.") from rejected


# A side-by-side installation can register a different version under the unqualified ProgID.
OWNER_PID = None
CAD_HOST = "autocad"
_last_nano = None


def is_nano():
    return CAD_HOST=="nanocad"


def host_text(message):
    return message.replace("AutoCAD","nanoCAD") if is_nano() else message


def native_sets(doc):
    """SelectionSet.Select may reset the implied selection. Only AutoCAD can restore it via LISP."""
    return None if is_nano() else getattr(doc,"SelectionSets",None)


def selection(doc):
    if is_nano():
        from nano_pick import picked
        return picked(doc)
    return doc.PickfirstSelectionSet


_APP_VERSIONS = ("26.0", "25.1", "25.0", "24.3", "24.2", "24.1", "24.0", "23.1",
                 "23.0", "22.0", "21.0", "20.1", "20.0", "19.1", "19.0", "18.2",
                 "18.1", "18.0", "17.2", "17.1", "17.0")
_last_progid = None


def _find_application(get_active, pid_for_window, com_error):
    """Only attach to the chosen running host. Never fall back to another CAD product."""
    global _last_progid,_last_nano
    if is_nano():
        if type(OWNER_PID) is not int or OWNER_PID<=0:
            raise CadError("Запустите палитру nanoCAD из меню «Пуск».")
        candidates=[_last_nano,"nanoCAD.Application.25.0","nanoCAD.Application"]
    elif CAD_HOST=="autocad":
        prefix = "AutoCAD.Application"
        candidates = [_last_progid, prefix] + [prefix + "." + ver for ver in _APP_VERSIONS]
        candidates += [prefix + "." + ver.split(".")[0] for ver in _APP_VERSIONS]
    else:
        raise CadError("Неизвестная платформа САПР.")
    wrong_owner = False
    for progid in dict.fromkeys(candidates):
        if not progid:
            continue
        try:
            app = cad_read(lambda: get_active(progid))
            if OWNER_PID and pid_for_window(int(cad_read(lambda: app.HWND))) != OWNER_PID:
                wrong_owner = True
                continue
        except com_error as error:
            if error.hresult not in (OBJECT_NOT_RUNNING, -2147221005, -2147221164):
                raise
            continue
        if is_nano():
            _last_nano=progid
        else:
            _last_progid = progid
        return app
    if wrong_owner:
        raise CadError(host_text("Редактор открыт в другом экземпляре AutoCAD. Оставь один экземпляр и открой палитру заново."))
    raise CadError(host_text("Открой AutoCAD, затем открой чертёж."))


def check_document(app,doc,pid_for_window):
    """nanoCAD exposes separate document windows. A zero or changed HWND is not a valid binding."""
    hwnd=cad_read(lambda:int(doc.HWND))
    if not hwnd or pid_for_window(hwnd)!=OWNER_PID or cad_read(lambda:int(app.ActiveDocument.HWND))!=hwnd:
        raise CadError("Окно документа nanoCAD изменилось. Считайте чертёж повторно.")


@contextlib.contextmanager
def document(*, require_idle=True):
    try:
        import pythoncom
        import pywintypes
        import win32com.client
        import win32process
    except ImportError as error:
        raise CadError("Для подключения к AutoCAD запусти приложение через Запустить.cmd.") from error
    pythoncom.CoInitialize()
    try:
        try:
            app = _find_application(win32com.client.GetActiveObject,
                                    lambda hwnd: win32process.GetWindowThreadProcessId(hwnd)[1],
                                    pywintypes.com_error)
        except pywintypes.com_error as error:
            if error.hresult == OBJECT_NOT_RUNNING:
                raise CadError(host_text("Открой AutoCAD, затем открой чертёж.")) from error
            raise CadError(host_text("Не удалось подключиться к AutoCAD.")) from error
        try:
            doc = cad_read(lambda: app.ActiveDocument)
            if is_nano() and doc is not None:
                check_document(app,doc,lambda hwnd:win32process.GetWindowThreadProcessId(hwnd)[1])
            if require_idle and doc is not None and cad_read(lambda: doc.GetVariable("CMDNAMES")):
                raise CadBusy("Заверши текущую команду AutoCAD и повтори.")
        except pywintypes.com_error as error:
            if not cad_read(lambda: app.Documents.Count):
                raise CadError("Открой чертёж в AutoCAD.") from error
            raise CadError("Не удалось получить активный чертёж AutoCAD.") from error
        if doc is None:
            raise CadError("Открой чертёж в AutoCAD.")
        yield doc
    finally:
        pythoncom.CoUninitialize()


def array(values, vt=None):
    import pythoncom
    from win32com.client import VARIANT
    return VARIANT(pythoncom.VT_ARRAY | (pythoncom.VT_R8 if vt is None else vt), tuple(values))


def xyz(x, y):
    return array((x, y, 0.0))


def entities(block):
    return [block.Item(i) for i in range(block.Count)]


def block_name(item):
    return item.Name.upper() if item.ObjectName == "AcDbBlockReference" else ""


def role_values(stamp):
    result = {tag: stamp["fields"][key] for tag, key in ATTRS.items()}
    for i, row in enumerate(stamp["people"], 1):
        for tag, key in (("PERSON", "name"), ("DATE", "date"), ("ROLE", "role")):
            result[f"{tag}{i}"] = row[key]
    return result


def dimensions(layout):
    width, height = layout.GetPaperSize()
    if layout.PaperUnits == 0:
        width, height = 25.4 * width, 25.4 * height
    if layout.PlotRotation in (1, 3):
        width, height = height, width
    if not (26 - .01 <= width <= 5000 and 26 - .01 <= height <= 5000):
        raise CadError("В параметрах листа укажи бумагу с размерами от 26 до 5000 мм.")
    return round(width, 2), round(height, 2)


def layout_info(doc, layout):
    document_id = str(doc.HWND)
    info = {"drawing": doc.Name, "layout": layout.Name, "model": bool(layout.ModelType), "document": document_id}
    if info["model"]:
        return info
    info["target"] = f"{document_id}:{layout.Handle}"
    try:
        width, height = dimensions(layout)
    except CadError:
        return {**info, "paperNeedsSetup": True, "paperValid": False}
    if (layout.ConfigName or "").strip().casefold() in ("", "нет", "none", "none_device"):
        info["paperNeedsSetup"] = True
    return {
        **info,
        "width": width, "height": height, "orientation": "landscape" if width > height else "portrait",
        "format": next((key for key, size in PAPER_FORMATS.items() if tuple(sorted((width, height))) == size), ""),
    }


def status():
    with document(require_idle=False) as doc:
        return cad_read(lambda: layout_info(doc, doc.ActiveLayout))


def command_state(expected):
    with document(require_idle=False) as doc:
        document_id = cad_read(lambda: str(doc.HWND))
        if expected is not None and expected != document_id:
            raise CadError("Открыт другой чертёж. Обнови текущий лист в редакторе.")
        active = cad_read(lambda: doc.GetVariable("CMDACTIVE"))
        names = cad_read(lambda: doc.GetVariable("CMDNAMES"))
        if active or names:
            if active & 8:
                raise CadError("Закрой открытый диалог AutoCAD вручную и повтори.")
            return document_id, None
        return document_id, cad_read(lambda: layout_info(doc, doc.ActiveLayout))


def send_escape():
    import ctypes
    from ctypes import wintypes

    class KeyboardInput(ctypes.Structure):
        _fields_ = [("key", wintypes.WORD), ("scan", wintypes.WORD), ("flags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]

    class MouseInput(ctypes.Structure):
        _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG), ("data", wintypes.DWORD),
                    ("flags", wintypes.DWORD), ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]

    class InputData(ctypes.Union):
        _fields_ = [("keyboard", KeyboardInput), ("mouse", MouseInput)]

    class Input(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("data", InputData)]

    events = (Input * 2)(Input(1, InputData(keyboard=KeyboardInput(0x1B))),
                         Input(1, InputData(keyboard=KeyboardInput(0x1B, flags=0x0002))))
    if ctypes.windll.user32.SendInput(len(events), events, ctypes.sizeof(Input)) != len(events):
        raise CadBusy("Windows не передала клавишу Esc в AutoCAD. Нажми Esc в чертеже и повтори.")


def cancel_foreground_command(expected):
    import pywintypes
    import win32api
    import win32con
    import win32gui
    import win32process

    def active_document(main):
        mdi = win32gui.FindWindowEx(main, 0, "MDIClient", None)
        if not mdi:
            raise CadBusy("Активный чертёж AutoCAD недоступен. Перейди в чертёж и нажми Esc.")
        _, child = win32gui.SendMessageTimeout(mdi, win32con.WM_MDIGETACTIVE, 0, 0,
                                              win32con.SMTO_ABORTIFHUNG, 350)
        if not child or win32gui.GetAncestor(child, win32con.GA_ROOT) != main:
            raise CadBusy("Активный чертёж AutoCAD недоступен. Перейди в чертёж и нажми Esc.")
        return str(child)

    try:
        foreground = win32gui.GetForegroundWindow()
        main = win32gui.GetAncestor(foreground, win32con.GA_ROOT) if foreground else 0
        while main and not win32gui.GetClassName(main).startswith("AfxMDIFrame"):
            # AutoCAD modeless WPF tools can expose their owner only through GW_OWNER.
            main = win32gui.GetWindow(main, win32con.GW_OWNER)
        if not main:
            raise CadBusy("Открой окно инструмента внутри AutoCAD или нажми Esc в самом чертеже.")
        _, pid = win32process.GetWindowThreadProcessId(main)
        if win32process.GetWindowThreadProcessId(foreground)[1] != pid:
            raise CadBusy("Перейди в окно AutoCAD и нажми Esc.")
        process = win32api.OpenProcess(win32con.PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        try:
            image = win32process.GetModuleFileNameEx(process, 0)
        finally:
            process.Close()
        if basename(image).casefold() != "acad.exe":
            raise CadBusy("Не удалось подтвердить окно AutoCAD. Нажми Esc в чертеже.")
        if not win32gui.IsWindowEnabled(main):
            raise CadBusy("Закрой открытый диалог AutoCAD вручную и повтори.")
        document_id = active_document(main)
        if expected is not None and expected != document_id:
            raise CadError("Открыт другой чертёж. Обнови текущий лист в редакторе.")
        if win32gui.GetForegroundWindow() != foreground:
            raise CadBusy("Активное окно изменилось. Нажми Esc в чертеже и повтори.")
        if foreground != main:
            win32gui.SetForegroundWindow(main)
        if any(win32api.GetAsyncKeyState(key) & 0x8000 for key in (
                win32con.VK_CONTROL, win32con.VK_MENU, win32con.VK_SHIFT, win32con.VK_LWIN, win32con.VK_RWIN)):
            raise CadBusy("Отпусти клавиши-модификаторы и повтори снятие команды.")
        if (active_document(main) != document_id or not win32gui.IsWindowEnabled(main)
                or win32gui.GetForegroundWindow() != main):
            raise CadBusy("Активное окно изменилось. Нажми Esc в чертеже и повтори.")
        send_escape()
        return document_id
    except pywintypes.error as error:
        raise CadBusy("Windows не подтвердила активный чертёж AutoCAD. Нажми Esc в чертеже.") from error


def cancel_command(expected):
    if is_nano():
        raise CadBusy("В nanoCAD завершите команду клавишей Esc.")
    try:
        expected, info = command_state(expected)
    except CadBusy:
        info = None
    if info is not None:
        return {"cancelled": False, "cad": info}
    document_id = cancel_foreground_command(expected)
    deadline = time.monotonic() + 1.5
    while True:
        try:
            _, info = command_state(document_id)
        except CadBusy:
            info = None
        if info is not None:
            return {"cancelled": True, "cad": info}
        if time.monotonic() >= deadline:
            raise CadBusy("AutoCAD всё ещё занят. Проверь командную строку в чертеже перед повтором.")
        time.sleep(.1)


def refresh_paper_display(doc):
    try:
        cad_read(lambda: doc.Regen(1))
    except Exception:
        # A display refresh can be retried without repeating the committed insertion.
        return False
    return True


def post_command(doc, value):
    if is_nano():
        raise CadError("Передача команд AutoCAD в nanoCAD отключена.")
    # Older releases only expose SendCommand. Never retry a call already made.
    try:
        send = doc.PostCommand
    except AttributeError:
        send = doc.SendCommand
    send(value)


def run_command(command, expected):
    if is_nano():
        raise CadError("Эта команда доступна только в AutoCAD.")
    from build_ribbon import BUILTINS, NATIVE_ROUTES, PICKERS
    from ribbon_map import ITEMS

    with document() as doc:
        if expected != str(doc.HWND):
            raise CadError("Обнови текущий чертёж перед запуском команды.")
        if not isinstance(command, str) or command not in ITEMS or command == "CADSTUDIOOPEN":
            raise CadError("Команда не входит в набор приложения.")
        # A palette can survive switching documents after a manual APPLOAD.
        version = getattr(getattr(doc, "Application", None), "Version", None)
        use_legacy = isinstance(version, str) and re.match(r"^(1[789]|2[0-3])\.", version)
        ensure_loaded = ""
        if use_legacy:
            ensure_loaded = ('(if (not *cst-mbcs*) (load (strcat '
                             '(if (getenv "ProgramW6432") (getenv "ProgramW6432") (getenv "ProgramFiles")) '
                             '"/Autodesk/ApplicationPlugins/CadStudio.bundle/Contents/legacy/CadStudio.lsp")))\n')
        if command in NATIVE_ROUTES:
            post_command(doc, ensure_loaded + NATIVE_ROUTES[command] + "\n")
            return
        if command == "CSTSELSIM" and use_legacy:
            post_command(doc, ensure_loaded + "CSTSELSIM\n")
            return
        if command in BUILTINS:
            post_command(doc, "_." + BUILTINS[command] + "\n")
            return
        if command in PICKERS:
            # Keep the older installed version usable until the system update is confirmed.
            fallback = "CADSTUDIOBOOK" if command == "CADSTUDIOBOOK" else "C:" + command
            action = ('(if (car (atoms-family 1 \'("CSTUI:LAUNCH"))) '
                      f'(cstui:launch "{command}") '
                      + ('(cadstudio-open "book")' if command == "CADSTUDIOBOOK" else
                         f'(if (car (atoms-family 1 \'("{fallback}"))) ({fallback}) '
                         '(prompt "\\nНужно обновить модуль «Чертежи» в AutoCAD."))') + ')')
            post_command(doc, ensure_loaded + action + "\n")
            return
        loader = ('(if (not (member "C:' + command + '" (atoms-family 1))) '
                  '(load (strcat (if (getenv "ProgramW6432") (getenv "ProgramW6432") (getenv "ProgramFiles")) '
                  '"/Autodesk/ApplicationPlugins/CadStudio.bundle/Contents/" '
                  '(if (< (atof (getvar "ACADVER")) 24.0) "legacy/" "") "CadStudio.lsp")))')
        post_command(doc, loader + "\n" + command + "\n")


def get_item(collection, name):
    try:
        return collection.Item(name)
    except Exception:
        return None


NANO_PDF=("Встроенный PDF-принтер","Built-in PDF printer")


def nano_media(width,height):
    """Names used by nanoCAD's own PDF device. Paper size is rechecked on the actual device."""
    sizes={"ISO "+key:size for key,size in ISO_PAPER.items()}
    sizes.update({f"{key}x{n}":size for key,formats in GOST_EXTENDED.items() for n,size in formats.items()})
    for label,mm in sizes.items():
        if max(abs(x-y) for x,y in zip(mm,sorted((width,height))))<=.01:
            return label+("_L" if width>height else "")
    return None


def configure_nano_pdf(layout,width,height):
    devices={str(name).casefold():name for name in cad_read(lambda:layout.GetPlotDeviceNames()) or ()}
    driver=next((devices[key.casefold()] for key in NANO_PDF if key.casefold() in devices),None)
    if driver is None:
        raise CadError("В nanoCAD не найден встроенный принтер PDF. Настройте лист вручную.")
    media=nano_media(width,height)
    if not media:
        raise CadError("Для этого формата задайте параметры листа в nanoCAD вручную.")
    cad_call(lambda:setattr(layout,"ConfigName",driver),property_name="ConfigName")
    cad_call(lambda:layout.RefreshPlotDeviceInfo())
    if layout.ConfigName!=driver or media not in (cad_read(lambda:layout.GetCanonicalMediaNames()) or ()):
        raise CadError("Встроенный принтер PDF в nanoCAD не поддерживает выбранный размер.")
    layout.CanonicalMediaName=media
    layout.PaperUnits=1
    layout.PlotRotation=0
    if max(abs(a-b) for a,b in zip(dimensions(layout),(width,height)))>.01:
        raise CadError("Размер бумаги nanoCAD не совпадает с форматом. Проверьте параметры листа.")
    _print_window(layout,width,height)


def configure_pdf_layout(layout, width, height):
    if is_nano():
        return configure_nano_pdf(layout,width,height)
    cad_call(lambda: setattr(layout, "ConfigName", "DWG To PDF.pc3"), property_name="ConfigName")
    cad_call(lambda: layout.RefreshPlotDeviceInfo())
    choices = []
    for media in cad_read(lambda: layout.GetCanonicalMediaNames()) or ():
        match = MEDIA.search(media)
        if not match or "full_bleed" not in media.lower():
            continue
        factor = 1.0 if match[3].casefold() == "mm" else 25.4
        x, y = float(match[1]) * factor, float(match[2]) * factor
        for rotate, (a, b) in enumerate(((width, height), (height, width))):
            delta = max(abs(x - a), abs(y - b))
            if delta <= .01:
                choices.append((rotate, delta, media))
    if not choices:
        raise CadError("В DWG To PDF нет бумаги такого размера. Можно вставить рамку по настройкам на лист большего размера.")
    rotate, _, media = min(choices)
    layout.CanonicalMediaName = media
    layout.PaperUnits = 1
    layout.PlotRotation = int(rotate)
    _print_window(layout,width,height)


def _print_window(layout,width,height):
    layout.SetWindowToPlot(array((0.0, 0.0)), array((float(width), float(height))))
    layout.PlotType = 4
    layout.CenterPlot = True
    layout.UseStandardScale = False
    layout.SetCustomScale(1.0, 1.0)
    layout.PlotWithLineweights = True


def new_layout(doc, stamp, orientation, *, frame_only=False):
    layouts = doc.Layouts
    width, height = paper_size(stamp, orientation)
    title = stamp["fields"]["code" if stamp.get("form") == 6 else "title"]
    sheet = term(stamp, "Лист")
    if frame_only:
        title = f"{sheet} {frame_caption(width, height, stamp)}"
    base = title.split("\n")[0].strip() or sheet
    base = re.sub(r'[<>/\\":;?*|=]', " ", base)[:45].strip() or sheet
    name = base
    index = 2
    while get_item(layouts, name) is not None:
        name = f"{base} ({index})"
        index += 1
    previous=doc.ActiveLayout if is_nano() else None
    layout = layouts.Add(name)
    try:
        # nanoCAD initialises a new layout's paper device on first activation.
        if previous is not None:
            doc.ActiveLayout=layout
            if doc.ActiveLayout.Handle!=layout.Handle:
                raise CadError("Не удалось активировать новый лист nanoCAD.")
        configure_pdf_layout(layout, width, height)
        return layout
    except BaseException:
        if previous is not None and doc.ActiveLayout.Handle==layout.Handle:
            doc.ActiveLayout=previous
        cad_call(lambda: layout.Delete())
        raise


def new_layout_viewport(layout):
    viewports = [item for item in entities(layout.Block) if item.ObjectName == "AcDbViewport"]
    # A fresh layout has its paper-space viewport and, when enabled, one
    # model viewport allocated afterwards. ActiveX omits the viewport number.
    if len(viewports) == 2:
        return max(viewports, key=lambda viewport: int(viewport.Handle, 16))
    return None


def nonplot_viewport_layer(layers):
    index = 1
    while True:
        name = VIEWPORT_LAYER if index == 1 else f"{VIEWPORT_LAYER}_{index}"
        layer = get_item(layers, name)
        if layer is None:
            layer = cad_read(lambda: next(
                (item for item in layers if item.Name.casefold() == name.casefold()), None))
        if layer is None:
            layer = layers.Add(name)
            try:
                layer.Plottable = False
            except BaseException:
                layer.Delete()
                raise
            return layer, True
        if not layer.Plottable and layer.LayerOn and not layer.Freeze and not layer.Lock:
            return layer, False
        index += 1


def text_for_cad(value):
    return (value.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
            .replace("%<", "%\\<").replace("\n", "\\P"))


def title_style(doc):
    styles = cad_read(lambda: doc.Dictionaries.Item("ACAD_TABLESTYLE"))
    if get_item(styles, TABLE_STYLE) is None:
        styles.AddObject(TABLE_STYLE, "AcDbTableStyle")
    return TABLE_STYLE


def _drawing_text_style(doc, stamp):
    """Retained for callers that ask for the drawing's default text style."""
    return DrawingFonts(doc, stamp).for_locale((stamp or {}).get("drawing_locale", "ru"))


def _stamp_size(stamp):
    widths, heights = GEOMETRY.get((stamp or {}).get("form", 3), (WIDTHS, HEIGHTS))
    return sum(widths), sum(heights)


def set_stamp_cells(table, stamp, fonts=None, base=None):
    for cell in form_geometry(stamp)["cells"]:
        table.SetText(cell["r"], cell["c"], text_for_cad(cell["text"]))
        if fonts is not None:
            fonts.set_cell(table, cell["r"], cell["c"], cell["text"], base)


def _revision_header_row(form):
    # Form 6 splits the second revision into 2 and 3 mm to fit the sheet index.
    return 3 if form == 6 else FORM_REVISIONS.get(form, 4)


def set_stamp_grid_weights(table, geometry, form):
    # AcGridLineType and AcRowType masks. Weights are in hundredths of a millimetre.
    interior_horizontal, all_grid_lines, all_row_types = 2, 0x3F, 7
    thin, thick = 25, 50
    table.SetGridLineWeight(all_grid_lines ^ interior_horizontal, all_row_types, thick)
    table.SetGridLineWeight(interior_horizontal, all_row_types, thin)

    # Appendix E emphasizes the changes header and the fields to its right.
    change_header = _revision_header_row(form)
    rows = len(geometry["heights"])
    top_edge, bottom_edge = 1, 4  # AcCellEdgeMask
    for cell in geometry["cells"]:
        left, right = cell["c"], cell["c2"]
        for boundary, row, edge in ((cell["r"], cell["r"], top_edge),
                                    (cell["r2"] + 1, cell["r2"], bottom_edge)):
            if boundary in (0, rows):
                continue
            if left < len(REVISION_LABELS) and boundary not in (change_header, change_header + 1):
                continue
            for col in range(left, right + 1):
                table.SetCellGridLineWeight(row, col, edge, thick)


def make_table(doc, layout, stamp, right, bottom):
    geometry = form_geometry(stamp)
    widths, heights = geometry["widths"], geometry["heights"]
    style = title_style(doc)
    table = layout.Block.AddTable(xyz(right - sum(widths), bottom + sum(heights)),
                                  len(heights), len(widths), 5.0, 10.0)
    try:
        table.RegenerateTableSuppressed = True
        table.StyleName = style
        table.TitleSuppressed = True
        table.HeaderSuppressed = True
        try:
            table.UnmergeCells(0, 0, 0, len(widths) - 1)
        except Exception:
            pass
        fonts = DrawingFonts(doc, stamp)
        base = fonts.table_style(table, stamp.get("drawing_locale", "ru"))
        table.SetTextHeight(7, 2.0)
        table.HorzCellMargin = .33
        table.VertCellMargin = .28
        for i, mm in enumerate(widths):
            table.SetColumnWidth(i, mm)
        for cell in geometry["cells"]:
            if (cell["r"], cell["c"]) != (cell["r2"], cell["c2"]):
                table.MergeCells(cell["r"], cell["r2"], cell["c"], cell["c2"])
            table.SetCellAlignment(cell["r"], cell["c"], 5)
            if cell["c"] < 6 and cell["r"] == _revision_header_row(stamp.get("form", 3)):
                # Size revision headers by position even when the text is translated.
                label_height = 1.5 if cell["c"] == 1 else 1.7
                if stamp.get("drawing_locale", "ru") != "ru":
                    fit = (widths[cell["c"]] - .7) / max(1, len(cell["text"]))
                    label_height = min(label_height, max(1.3, fit))
                table.SetCellTextHeight(cell["r"], cell["c"], label_height)
        for i, mm in enumerate(heights):
            table.SetRowHeight(i, mm)
        set_stamp_grid_weights(table, geometry, stamp.get("form", 3))
        set_stamp_cells(table, stamp, fonts, base)
        table.RegenerateTableSuppressed = False
        table.Update()
        table.InsertionPoint = xyz(right - table.Width, bottom + table.Height)
        if table.Width > sum(widths) + .05 or table.Height > sum(heights) + .05:
            raise CadError("Текст не помещается в ячейках штампа. Сократи длинные значения или исправь переносы.")
        return table
    except BaseException:
        cad_call(lambda: table.Delete())
        raise


def fill_existing_stamp(table, stamp, *, doc=None):
    geometry = form_geometry(stamp)
    if (table.Rows, table.Columns) != (len(geometry["heights"]), len(geometry["widths"])):
        raise CadError("У выделенной таблицы другая форма основной надписи.")
    changes = []
    for cell in geometry["cells"]:
        row, col = cell["r"], cell["c"]
        old = table.GetText(row, col)
        new = text_for_cad(cell["text"])
        if old != new:
            changes.append((row, col, old, new))
    fonts = DrawingFonts(doc if doc is not None else getattr(table, "Document", None), stamp)
    styles = fonts.cell_changes(table, ((c["r"], c["c"], c["text"]) for c in geometry["cells"]))
    if not changes and not styles:
        return
    heights = [table.GetRowHeight(row) for row in range(table.Rows)]
    widths = [table.GetColumnWidth(col) for col in range(table.Columns)]
    original_size = table.Height, table.Width
    written, style_undo = [], []
    try:
        table.RegenerateTableSuppressed = True
        write_styles(styles, style_undo)
        for row, col, old, new in changes:
            written.append((row, col, old))
            table.SetText(row, col, new)
        table.RegenerateTableSuppressed = False
        table.Update()
        if abs(table.Height - original_size[0]) > .05 or abs(table.Width - original_size[1]) > .05:
            raise CadError("Текст не помещается в ячейках штампа. Сократи длинные значения или исправь переносы.")
        if any(table.GetText(row, col) != new for row, col, _, new in changes):
            raise CadError("AutoCAD не подтвердил запись всех ячеек. Изменения отменены.")
    except BaseException:
        try:
            table.RegenerateTableSuppressed = True
            for row, col, value in reversed(written):
                table.SetText(row, col, value)
            restore_styles(style_undo)
            for col, width in enumerate(widths):
                if abs(table.GetColumnWidth(col) - width) > .001:
                    table.SetColumnWidth(col, width)
            for row, height in enumerate(heights):
                if abs(table.GetRowHeight(row) - height) > .001:
                    table.SetRowHeight(row, height)
        finally:
            table.RegenerateTableSuppressed = False
            table.Update()
        raise


def fill_at_corner(table, stamp, right, bottom, *, doc=None):
    low, high = table.GetBoundingBox()
    width, height = _stamp_size(stamp)
    if abs(high[0]-low[0]-width) > .05 or abs(high[1]-low[1]-height) > .05:
        raise CadError("Размеры штампа изменены. Чтобы сохранить его положение, выдели его и нажми «Заполнить выделенный».")
    old_corner = xyz(high[0], low[1])
    new_corner = xyz(right, bottom)
    move = abs(high[0]-right) > .05 or abs(low[1]-bottom) > .05
    if move:
        table.Move(old_corner, new_corner)
    try:
        if move:
            low, high = table.GetBoundingBox()
            if abs(high[0]-right) > .05 or abs(low[1]-bottom) > .05:
                raise CadError("Не удалось совместить штамп с углом рамки.")
        fill_existing_stamp(table, stamp, doc=doc)
    except BaseException:
        if move:
            table.Move(new_corner, old_corner)
        raise


def stamp_matches(table, stamp, right, bottom):
    if table_form(table) != stamp.get("form", 3):
        return False
    geometry = form_geometry(stamp)
    if (table.Rows, table.Columns) != (len(geometry["heights"]), len(geometry["widths"])):
        return False
    height = sum(geometry["heights"])
    low, high = table.GetBoundingBox()
    if any(abs(actual - expected) > .05 for actual, expected in
           zip((*low[:2], *high[:2]), (right - sum(geometry["widths"]), bottom, right, bottom + height))):
        return False
    return all(table.GetText(cell["r"], cell["c"]) == text_for_cad(cell["text"])
               for cell in geometry["cells"])


def looks_like_stamp(table):
    if table.Rows != 11 or table.Columns != 10:
        return False
    labels = [str(table.GetText(row, col)).strip().casefold().rstrip(".")
              for row, col in ((4, 0), (5, 7), (5, 8), (5, 9))]
    return labels[0] in ("изм", "измен") and labels[1:] == ["стадия", "лист", "листов"]


def table_form(table):
    rows, columns = table.Rows, table.Columns
    for form, (widths, heights) in GEOMETRY.items():
        if (rows, columns) == (len(heights), len(widths)):
            return form
    return 3


def _table_locale(table, form):
    # Column 2 in the revision header is always the fixed "Sheet" caption.
    # Leave unrelated text (names, custom roles and project IDs) untouched.
    header = _revision_header_row(form)
    sheet = str(table.GetText(header, 2)).strip().casefold()
    return next((code for code, labels in TERMS.items() if labels["Лист"].casefold() == sheet), None)


def table_fields(form, locale="ru"):
    geometry = form_geometry({**new_stamp(), "form": form, "drawing_locale": locale})
    return {cell["key"]: cell for cell in geometry["cells"] if cell["key"]}


def _scan_sheet(layout, *, include_volume=False, check_conflicts=False):
    block = layout.Block
    candidates = []
    stamp, kind, volume = None, "", None
    count = 0
    for index in range(block.Count):
        item = block.Item(index)
        object_name = item.ObjectName
        if (stamp is None or check_conflicts) and object_name == "AcDbTable":
            if item.StyleName == TABLE_STYLE:
                count += 1
                if stamp is None:
                    stamp, kind = item, "table"
            elif looks_like_stamp(item):
                candidates.append(item)
        elif object_name == "AcDbBlockReference":
            name = item.Name
            if EPS_FRAME.fullmatch(name):
                count += 1
                if stamp is None:
                    stamp, kind = item, "block"
            if include_volume and volume is None and name.upper().startswith(FRAME_PREFIX) and name.upper().endswith("_VOLUME"):
                volume = next((attr for attr in item.GetAttributes()
                               if attr.TagString.upper() == "VOLUME_NUMBER"), None)
        if not check_conflicts and stamp is not None and (not include_volume or volume is not None):
            break
    if stamp is None and len(candidates) == 1:
        stamp, kind = candidates[0], "table"
    return stamp, kind, volume, count + len(candidates)


def sheet_objects(layout, *, include_volume=False):
    return _scan_sheet(layout, include_volume=include_volume)[:3]


def stamp_object(layout):
    stamp, kind, _, count = _scan_sheet(layout, check_conflicts=True)
    if count > 1:
        raise CadError("На листе несколько штампов. Для автоматического считывания нужен один штамп.")
    if kind == "table":
        _check_stamp_shape(stamp)
    return stamp, kind


def _known_stamp_shape(table, form):
    widths, heights = GEOMETRY.get(form, (WIDTHS, HEIGHTS))
    if (table.Rows, table.Columns) != (len(heights), len(widths)):
        return False
    if form in (7, 8):
        # A legacy table with extra columns must not be mistaken for a new
        # international template solely because its dimensions now match.
        locale = _table_locale(table, form)
        key = "Наименование листа" if form == 7 else "Организация"
        return bool(locale and table.GetText(0, 6) == TERMS[locale][key])
    return True


def _check_stamp_shape(table):
    if not _known_stamp_shape(table, table_form(table)):
        raise CadError("Сетка штампа изменена. Проверь число строк, столбцов и заголовки.")


def _check_layer(doc, entity):
    layer = getattr(entity, "Layer", None)
    if layer and doc.Layers.Item(layer).Lock:
        raise CadError(f"Слой «{layer}» заблокирован. Разблокируй его перед изменением.")


def _field_prefix(cell, value):
    # In form 4 the prefix and number share one cell. Respect the *existing*
    # prefix when different languages occur in a single drawing or table.
    prefix = cell.get("prefix", "")
    if prefix and isinstance(value, str):
        key = "Лист" if cell["key"] == "number" else "Листов"
        for labels in TERMS.values():
            label = labels[key]
            if value == label or value.startswith(label + " "):
                return label + " "
    return prefix


def field_value(value, cell):
    prefix = _field_prefix(cell, value)
    return "" if value.strip() == prefix.strip() else value.removeprefix(prefix).strip()


def read_stamp_contents(item, kind, *, include_revisions=True):
    def plain(text):
        return re.sub(r"%\\<|\\([\\{}P])", lambda match: {
            "%\\<": "%<", "\\P": "\n",
        }.get(match[0], match[1]), text)

    if kind == "table":
        form = table_form(item)
        locale = _table_locale(item, form)
        settings = {"drawing_locale": locale} if locale else {}
        if form != 3:
            geometry = form_geometry({**new_stamp(), **settings, "form": form})
            read = {**settings, "form": form, "fields": {}, "people": [{} for _ in range(6)],
                    "revisions": [[""] * 6 for _ in range(4)]}
            sections = ("people", "revisions") if include_revisions else ("people",)
            for cell in geometry["cells"]:
                source = cell.get("source")
                if not cell["key"] and (source is None or source[0] not in sections):
                    continue
                value = plain(item.GetText(cell["r"], cell["c"]))
                if cell["key"]:
                    read["fields"][cell["key"]] = field_value(value, cell)
                if source is not None:
                    section, row, key = source
                    read[section][row][key] = value
            return read
        fields = {key: plain(item.GetText(cell["r"], cell["c"])) for key, cell in table_fields(form).items()}
        people = [
            {key: plain(item.GetText(row, col))
             for key, col in (("role", 0), ("name", 2), ("signature", 4), ("date", 5))}
            for row in range(5, 11)
        ]
        revisions = [[plain(item.GetText(r, c)) for c in range(6)] for r in range(4)] if include_revisions else []
        return {**settings, "form": form, "fields": fields, "people": people, "revisions": revisions}
    values = {attr.TagString.upper(): plain(attr.TextString) if attr.MTextAttribute else attr.TextString
              for attr in item.GetAttributes()}
    return {
        "form": 3, "fields": {key: values[tag] for tag, key in ATTRS.items() if tag in values},
        "people": [
            {key: values[f"{tag}{i}"] for key, tag in (("role", "ROLE"), ("name", "PERSON"), ("date", "DATE"))
             if f"{tag}{i}" in values}
            for i in range(1, 7)
        ],
    }


def read_stamp():
    with document() as doc:
        layout = doc.ActiveLayout
        if layout.ModelType:
            raise CadError("Перейди на вкладку листа AutoCAD.")
        item, kind = stamp_object(layout)
        if item is None:
            raise CadError("На текущем листе не найден один подходящий штамп.")
        read = read_stamp_contents(item, kind)
        read["target"] = f"{doc.HWND}:{layout.Handle}"
        if kind == "block":
            # Keep the existing editor behavior for missing eplisp attributes.
            read["fields"] = dict.fromkeys(ATTRS.values(), "") | read["fields"]
            read["people"] = [{"name": "", "date": ""} | row for row in read["people"]]
        return read


def preceding_stamp(doc, layout):
    cutoff = None
    if not layout.ModelType:
        item, kind = stamp_object(layout)
        if item is not None:
            return read_stamp_contents(item, kind, include_revisions=False)
        cutoff = layout.TabOrder
    candidates = [(candidate.TabOrder, candidate) for candidate in doc.Layouts if not candidate.ModelType]
    for order, candidate in sorted(candidates, key=lambda pair: pair[0], reverse=True):
        if cutoff is not None and order >= cutoff:
            continue
        item, kind = stamp_object(candidate)
        if item is not None:
            return read_stamp_contents(item, kind, include_revisions=False)
    return None


_BUILTIN_ROLES = ("Разработал", "Разраб.", "Проверил", "Нач. отд.", "Н. контр.", "ГИП", "Исполнил",
                  "Вед. инж.", "Выполнил", "Студент", "Руковод.", "Консульт.", "Зав. каф.", "Архитектор",
                  "ГАП", "Составил", "Согласовал", "Утвердил", "Гл. констр.", "Рецензент", "Руководитель", "Куратор")


def _role_for_sheet(value, origin, destination):
    if not value or not destination or origin == destination:
        return value
    source = TERMS.get(origin or "ru", {})
    target = TERMS[destination]
    return next((target[key] for key in _BUILTIN_ROLES if source.get(key) == value), value)


def stamp_for_next_sheet(draft, source, *, inherit_people=True):
    fields = draft["fields"].copy()
    people = [row.copy() for row in draft["people"]]
    number = (fields["number"] or "1").strip() or "1"
    if source is not None:
        previous = source["fields"]
        number = previous.get("number", "").strip()
        if not re.fullmatch(r"[0-9]{1,8}", number) or int(number) < 1:
            raise CadError("Укажи числовой номер в предыдущем штампе или отключи автозаполнение нового листа.")
        number = str(int(number) + 1).zfill(len(number))
        if len(number) > 8:
            raise CadError("Следующий номер листа длиннее 8 цифр. Отключи автозаполнение и укажи номер вручную.")
        form = draft.get("form", 3)
        displayed_fields = FORM_FIELDS.get(form, ("object", "stage"))
        for key in ("object", "stage"):
            if key in displayed_fields and key in previous:
                fields[key] = previous[key]
        if inherit_people:
            for index in FORM_PEOPLE.get(form, range(6)):
                inherited = source["people"][index]
                people[index].update(inherited)
                if "role" in inherited:
                    people[index]["role"] = _role_for_sheet(inherited["role"], source.get("drawing_locale"),
                                                           draft.get("drawing_locale", "ru"))
    elif not re.fullmatch(r"[0-9]{1,8}", number) or int(number) < 1:
        raise CadError("Для первого листа укажи числовой номер или оставь поле «Лист» пустым.")
    fields["number"] = number
    return validate({**draft, "fields": fields, "people": people}, draft["id"])


def _bulk_info(doc, item, kind, count):
    form, reason = None, ""
    if count > 1:
        reason = "На листе несколько штампов. Выбрать один автоматически нельзя."
    elif not kind:
        reason = "На листе нет поддерживаемого штампа."
    elif kind == "block":
        form, reason = 3, "В блоке eplisp нет отдельных ячеек для всех подписей."
    else:
        form = table_form(item)
        if not _known_stamp_shape(item, form):
            form, reason = None, "Структура таблицы не соответствует известной форме штампа."
        elif form == 6:
            reason = "В форме 6 нет строк для подписей."
        elif doc.ReadOnly:
            reason = "Чертёж открыт только для чтения."
        elif getattr(item, "RegenerateTableSuppressed", False):
            reason = "Штамп уже редактируется."
        elif getattr(item, "Layer", None) and doc.Layers.Item(item.Layer).Lock:
            reason = "Слой штампа заблокирован."
    available = FORM_FIELDS.get(form, BULK_FIELDS)
    info = {"form": form, "editable": not reason, "reason": reason,
            "bulkFields": [] if reason else [key for key in BULK_FIELDS if key in available]}
    table_handle = getattr(item, "Handle", None) if not reason else None
    if table_handle:
        info["stampHandle"] = table_handle
    return info


def register_rows(doc, *, include_volume=False):
    raw = []
    for layout in sorted((x for x in doc.Layouts if not x.ModelType), key=lambda x: x.TabOrder):
        item, kind, volume, count = _scan_sheet(layout, include_volume=include_volume,
                                               check_conflicts=include_volume)
        info = _bulk_info(doc, item, kind, count) if include_volume else {}
        layout_name = layout.Name
        name, number, total = layout_name, "", ""
        if kind == "table" and (not include_volume or info["form"] is not None):
            if not include_volume:
                _check_stamp_shape(item)
            layout_fields = table_fields(table_form(item))
            data = {key: field_value(item.GetText(c["r"], c["c"]), c)
                    for key, c in layout_fields.items() if key in ("title", "number", "total")}
            name, number, total = data.get("title"), data.get("number"), data.get("total")
        elif kind == "block":
            values = {}
            for attr in item.GetAttributes():
                tag = attr.TagString.upper()
                if tag in ("TITLE", "NUMBER", "TOTAL"):
                    values[tag] = attr.TextString
            name, number, total = values.get("TITLE"), values.get("NUMBER"), values.get("TOTAL")
        row = {"layout": layout_name, "name": name or layout_name, "number": number or "",
               "total": total or "", "handle": layout.Handle, "stamp": bool(kind)}
        if include_volume:
            row.update(info)
            row["volume"] = volume.TextString if volume is not None else ""
        raw.append(row)
    return raw


def book_data(doc):
    layout = doc.ActiveLayout
    return {"drawing": doc.Name, "target": str(doc.HWND), "volumeNumbering": True,
            "layout": layout.Name, "layoutTarget": f"{doc.HWND}:{layout.Handle}",
            "rows": register_rows(doc, include_volume=True)}


def book():
    with document() as doc:
        return book_data(doc)


def _bulk_changes(table, form, stamp, fields, *, columns=tuple(SIGNER_COLUMNS),
                  skip_empty=True, details=None):
    """Only address the anchors of visible signer and selected common cells."""
    changes = []

    def add(row, col, text, key, index=None):
        if skip_empty and not text.strip():
            return
        old, new = table.GetText(row, col), text_for_cad(text)
        if old != new:
            changes.append((row, col, old, new))
            if details is not None:
                details.append({"key": key, "index": index, "old": old, "new": new})

    visible = FORM_PEOPLE.get(stamp["form"], range(6))
    start = _revision_header_row(form) + 1
    destination = _table_locale(table, form) if "role" in columns else None
    for row, index in enumerate(FORM_PEOPLE.get(form, range(6)), start):
        if index in visible:
            for key in columns:
                value = stamp["people"][index][key]
                if key == "role" and value:
                    value = _role_for_sheet(value, stamp.get("drawing_locale"), destination)
                add(row, SIGNER_COLUMNS[key], value, key, index)
    cells = table_fields(form)
    for key in fields:
        add(cells[key]["r"], cells[key]["c"], stamp["fields"][key], key)
    return changes


def require_plain_cell(table, row, col):
    """GetText can hide a formula or a field behind its displayed value."""
    message = "Ячейка содержит поле, формулу, блок или защищена. Автоматическая замена отменена."
    try:
        if "%<" in table.GetText(row, col):
            raise CadError(message)
        if not hasattr(table, "_oleobj_") and not hasattr(table, "GetContentType"):
            return
        if not table.IsContentEditable(row, col) or table.GetContentType(row, col) not in (0, 1):
            raise CadError(message)
        if table.IsEmpty(row, col):
            return
        if table.GetFieldId(row, col) or table.GetHasFormula(row, col, 0):
            raise CadError(message)
        # Older COM table interfaces have no NumContents. Probe a second
        # content item, which is invalid on ordinary single-value cells.
        try:
            more = table.GetTextString(row, col, 1)
        except Exception as error:
            if getattr(error, "hresult", None) in REJECTED_CALLS:
                raise
        else:
            if more not in ("", None):
                raise CadError(message)
    except CadError:
        raise
    except Exception as error:
        raise CadError("AutoCAD не подтвердил, что в ячейке обычный текст. Проверьте таблицу.") from error


def _bulk_size(table):
    return ([table.GetRowHeight(row) for row in range(table.Rows)],
            [table.GetColumnWidth(col) for col in range(table.Columns)])


def _bulk_size_matches(table, sizes):
    return all(len(before) == len(after) and all(abs(a - b) <= .05 for a, b in zip(before, after))
               for before, after in zip(sizes, _bulk_size(table)))


def _bulk_restore(written):
    failed = False
    for table, sizes, touched, style_undo in reversed(written):
        try:
            table.RegenerateTableSuppressed = True
            for row, col, old in reversed(touched):
                try:
                    if table.GetText(row, col) != old:
                        table.SetText(row, col, old)
                except Exception:
                    failed = True
            try:
                restore_styles(style_undo)
            except Exception:
                failed = True
            for values, get, put in ((sizes[1], table.GetColumnWidth, table.SetColumnWidth),
                                     (sizes[0], table.GetRowHeight, table.SetRowHeight)):
                for index, value in enumerate(values):
                    try:
                        if abs(get(index) - value) > .001:
                            put(index, value)
                    except Exception:
                        failed = True
        except Exception:
            failed = True
        finally:
            try:
                table.RegenerateTableSuppressed = False
                table.Update()
                if (not _bulk_size_matches(table, sizes)
                        or any(table.GetText(row, col) != old for row, col, old in touched)):
                    failed = True
            except Exception:
                failed = True
    return not failed


def _check_bulk_document(doc, expected):
    if doc.ReadOnly or expected != str(doc.HWND):
        raise CadError("Обнови ведомость для текущего редактируемого чертежа.")
    app = getattr(doc, "Application", None)
    if app is not None and expected != str(app.ActiveDocument.HWND):
        raise CadError("Активный чертёж изменился. Обнови ведомость.")


def _bulk_write(doc, plans, expected):
    written = []
    _check_bulk_document(doc, expected)
    for table, _, changes in plans:
        for r, c, _, _ in changes:
            require_plain_cell(table, r, c)
    try:
        doc.StartUndoMark()
    except Exception as error:
        raise CadError("Не удалось начать группу отмены. Подписи не изменены.") from error
    try:
        fonts = DrawingFonts(doc)
        for table, sizes, changes in plans:
            _check_bulk_document(doc, expected)
            touched, style_undo = [], []
            written.append((table, sizes, touched, style_undo))
            table.RegenerateTableSuppressed = True
            styles = fonts.cell_changes(table, ((r, c, value) for r, c, _, value in changes))
            write_styles(styles, style_undo)
            for row, col, old, new in changes:
                if table.GetText(row, col) != old:
                    raise CadError("Содержимое штампа изменилось. Обнови ведомость.")
                touched.append((row, col, old))
                table.SetText(row, col, new)
            table.RegenerateTableSuppressed = False
            table.Update()
            if not _bulk_size_matches(table, sizes):
                raise CadError("Текст не помещается в ячейках штампа. Сократи длинные значения.")
            if any(table.GetText(r, c) != new for r, c, _, new in changes):
                raise CadError("AutoCAD не сохранил часть подписей.")
        _check_bulk_document(doc, expected)
        doc.Regen(1)
        _check_bulk_document(doc, expected)
        doc.EndUndoMark()
    except BaseException as error:
        restored = _bulk_restore(written)
        try:
            doc.EndUndoMark()
        except Exception:
            restored = False
        if not restored:
            raise CadError("Не удалось подтвердить полный откат. Проверь выбранные штампы в AutoCAD.") from error
        if isinstance(error, CadError):
            raise
        raise CadError("Не удалось обновить подписи. Изменения отменены.") from error


def bulk_people(handles, expected, stamp, *, fields=(), targets=None,
                columns=tuple(SIGNER_COLUMNS), skip_empty=True, preview=False, review=None):
    """Update a validated draft across selected layouts, keeping sheet-specific data."""
    if (not isinstance(handles, list) or not 1 <= len(handles) <= 500
            or any(not isinstance(h, str) or not h.strip() for h in handles)
            or len({h.upper() for h in handles}) != len(handles)):
        raise CadError("Выбери один или несколько листов без повторов.")
    if (not isinstance(fields, (list, tuple)) or any(key not in BULK_FIELDS for key in fields)
            or len(set(fields)) != len(fields)):
        raise CadError("Проверь выбранные общие поля штампа.")
    if (not isinstance(columns, (list, tuple)) or not (columns or fields)
            or any(not isinstance(key, str) or key not in SIGNER_COLUMNS for key in columns)
            or len(set(columns)) != len(columns) or type(skip_empty) is not bool):
        raise CadError("Выберите графы для замены.")
    if not skip_empty and not preview and not review:
        raise CadError("Перед очисткой ячеек проверьте изменения.")
    if targets is not None and (not isinstance(targets, dict) or set(targets) != set(handles)):
        raise CadError("Набор штампов изменился. Обнови список листов.")
    if stamp["form"] == 6 or not set(fields).issubset(FORM_FIELDS.get(stamp["form"], BULK_FIELDS)):
        raise CadError("В исходной форме нет строк подписей или выбранных полей.")
    with document() as doc:
        _check_bulk_document(doc, expected)
        layouts = {layout.Handle: layout for layout in doc.Layouts if not layout.ModelType}
        if any(handle not in layouts for handle in handles):
            raise CadError("Набор листов изменился. Обнови ведомость.")
        plans, sheets = [], []
        for handle in handles:
            layout = layouts[handle]
            table, kind, _, count = _scan_sheet(layout, check_conflicts=True)
            info = _bulk_info(doc, table, kind, count)
            if not info["editable"]:
                raise CadError(f"Лист «{layout.Name}». {info['reason']}")
            if targets is not None and (not info.get("stampHandle") or targets[handle] != {
                    "form": info["form"], "stampHandle": info["stampHandle"]}):
                raise CadError(f"На листе «{layout.Name}» изменился штамп. Обнови список листов.")
            if not set(fields).issubset(info["bulkFields"]):
                raise CadError(f"На листе «{layout.Name}» нет всех выбранных полей.")
            details = []
            changes = _bulk_changes(table, info["form"], stamp, fields, columns=columns,
                                    skip_empty=skip_empty, details=details)
            sheets.append({"handle": handle, "layout": layout.Name, "form": info["form"],
                           "stampHandle": info.get("stampHandle"), "changes": details})
            if changes:
                plans.append((table, _bulk_size(table), changes))
        if preview or review is not None:
            # Re-read the DWG at commit time. Never use client-provided cell coordinates or old values.
            _check_bulk_document(doc, expected)
            identity = [expected, doc.Name, str(getattr(doc, "FullName", "")), sheets]
            fingerprint = hashlib.sha256(json.dumps(identity, ensure_ascii=False,
                                                      separators=(",", ":")).encode()).hexdigest()
            if preview:
                return {"sheets": sheets, "review": fingerprint, "changed": len(plans)}
            if review != fingerprint:
                raise CadError("Изменения устарели. Проверьте штампы ещё раз.")
        if plans:
            _bulk_write(doc, plans, expected)
        else:
            _check_bulk_document(doc, expected)
        result = {"count": len(handles), "handles": list(handles)}
        if targets is not None:
            result["changed"] = len(plans)
        return result


def renumber(handles, first, expected, *, kind="stamp"):
    with document() as doc:
        if doc.ReadOnly or expected != str(doc.HWND):
            raise CadError("Обнови ведомость для текущего редактируемого чертежа.")
        layouts = {layout.Handle: layout for layout in doc.Layouts if not layout.ModelType}
        if len(set(handles)) != len(handles) or any(handle not in layouts for handle in handles):
            raise CadError("Набор листов изменился. Обнови ведомость.")
        changes = []
        fonts = DrawingFonts(doc)
        if kind == "volume":
            for offset, handle in enumerate(handles):
                _, _, attribute = sheet_objects(layouts[handle], include_volume=True)
                if attribute is None:
                    raise CadError("На одном из выбранных листов нет поля «Номер в томе». Добавь его через «Форматки».")
                changes.extend(fonts.attribute_change(attribute, str(first + offset)))
                changes.append((setattr, (attribute, "TextString"), attribute.TextString, str(first + offset)))
        else:
            changes = stamp_number_changes(layouts, handles, first, fonts=fonts)
        written = []
        doc.StartUndoMark()
        try:
            for setter, args, old, value in changes:
                written.append((setter, args, old))
                setter(*args, value)
            doc.Regen(1)
        except BaseException as error:
            for setter, args, old in reversed(written):
                setter(*args, old)
            raise CadError("Номера листов не удалось применить.") from error
        finally:
            doc.EndUndoMark()
        return book_data(doc)


def stamp_number_changes(layouts, handles, first, *, fonts=None):
    changes = []
    stamps = {handle: stamp_object(layout) for handle, layout in layouts.items()}
    total = sum(item is not None for item, _ in stamps.values())
    for offset, handle in enumerate(handles):
        item, kind = stamps[handle]
        if kind == "table":
            form = table_form(item)
            locale = _table_locale(item, form) if form == 4 else None
            fields = table_fields(form, locale or "ru")
            for key, value in (("number", str(first + offset)), ("total", str(total))):
                if key in fields:
                    cell = fields[key]
                    coords = (cell["r"], cell["c"])
                    old = item.GetText(*coords)
                    if fonts:
                        styles = fonts.cell_changes(item, [(*coords, item.GetText(*coords))])
                        changes.extend(styles)
                    changes.append((item.SetText, coords, old, _field_prefix(cell, old) + value))
        elif kind == "block":
            attrs = {a.TagString.upper(): a for a in item.GetAttributes()}
            for key, value in (("NUMBER", str(first + offset)), ("TOTAL", str(total))):
                attr = attrs.get(key)
                if attr is None:
                    raise CadError("У одного из штампов отсутствуют поля нумерации.")
                if fonts:
                    changes.extend(fonts.attribute_change(attr, value))
                changes.append((setattr, (attr, "TextString"), attr.TextString, value))
        else:
            raise CadError("На одном из выбранных листов отсутствует поддерживаемый штамп.")
    return changes


def insert_register(expected, layout_target=None, *, stamp=None, linked=None, existing=None, source=None):
    with (document() if source is None else contextlib.nullcontext(source)) as doc:
        layout = doc.ActiveLayout
        if doc.ReadOnly or layout.ModelType or expected != str(doc.HWND):
            raise CadError("Открой лист текущего чертежа для вставки ведомости.")
        if layout_target is not None and layout_target != f"{doc.HWND}:{layout.Handle}":
            raise CadError("Текущий лист изменился. Нажми «Обновить» в ведомости и проверь лист вставки.")
        rows = linked if linked is not None else [row for row in register_rows(doc) if row["stamp"]]
        if not rows:
            raise CadError("На листах чертежа нет поддерживаемых штампов.")
        stamp = stamp or new_stamp()
        current, kind = stamp_object(layout)
        if kind == "table":
            stamp = {**stamp, "form": table_form(current)}
        elif kind == "block":
            stamp = {**stamp, "form": 3}
        stamp_width, stamp_height = _stamp_size(stamp)
        framed = next((item for item in entities(layout.Block) if block_name(item).startswith(FRAME_PREFIX)), None)
        if framed is not None:
            low, high = frame_border_bounds(doc, framed)
            left, bottom, right, top = low[0], low[1], high[0], high[1]
        else:
            width, height = dimensions(layout)
            left, bottom, right_margin, top_margin = frame_bounds(
                layout, width, height, stamp.get("bottom_margin", 5), True, stamp_height,
                gost=stamp.get("standard") == "gost", stamp=stamp)
            right, top = width - right_margin, height - top_margin
        excluded = None
        if existing is not None:
            excluded = existing.ObjectID
            x, y = existing.InsertionPoint[:2]
            if x < left - .05 or y > top + .05:
                raise CadError("Таблица смещена за рамку. Проверьте положение ведомости.")
            left, top = x, y
        table_height = len(rows) * 7 + 16
        available = min(stamp_width, right - left)
        if available < stamp_width - .01 or table_height > top - bottom - stamp_height:
            raise CadError("Ведомость не помещается на этом листе. Выбери больший формат.")
        if table_at_stamp_area(layout.Block, left, top, available, table_height, exclude_id=excluded):
            raise CadError("Вверху слева уже есть таблица. Выбери свободный лист.")
        doc.StartUndoMark()
        table = None
        try:
            table = layout.Block.AddTable(xyz(left, top), len(rows) + 2, 3, 7, 40)
            if linked is not None:
                if existing is not None:
                    table.Layer = existing.Layer
                    if table.Layer != existing.Layer:
                        raise CadError("Не удалось сохранить слой ведомости.")
                layer = doc.Layers.Item(table.Layer)
                if layer.Lock or layer.Freeze or not layer.LayerOn or not layer.Plottable or not table.Visible:
                    raise CadError("Для ведомости нужен видимый печатаемый слой без блокировки.")
            table.RegenerateTableSuppressed = True
            table.TitleSuppressed = False
            table.HeaderSuppressed = False
            fonts = DrawingFonts(doc, stamp)
            base = fonts.table_style(table, (stamp or {}).get("drawing_locale", "ru"))
            table.SetTextHeight(7, 2.5)
            for col, size in enumerate((16, available - 54, 38)):
                table.SetColumnWidth(col, size)
            table.SetText(0, 0, term(stamp, "Ведомость чертежей"))
            for i, title in enumerate(("Лист", "Наименование", "Примечание")):
                table.SetText(1, i, term(stamp, title))
            for i, row in enumerate(rows, 2):
                table.SetText(i, 0, row["number"])
                table.SetText(i, 1, row["name"])
                if row.get("note"):
                    table.SetText(i, 2, row["note"])
                    fonts.set_cell(table, i, 2, row["note"], base)
                fonts.set_cell(table, i, 0, row["number"], base)
                fonts.set_cell(table, i, 1, row["name"], base)
            table.RegenerateTableSuppressed = False
            table.Update()
            # Wrapped text can expand rows beyond the initial estimate.
            low, high = table.GetBoundingBox()
            if (low[0] < left - .05 or high[0] > right + .05 or high[1] > top + .05
                    or low[1] < bottom + stamp_height - .05):
                raise CadError("После переноса строк ведомость не помещается над штампом. Сократи названия или выбери больший лист.")
            if table_at_stamp_area(layout.Block, low[0], high[1], high[0] - low[0], high[1] - low[1],
                                   exclude_id=table.ObjectID, second_exclusion=excluded):
                raise CadError("После переноса строк ведомость перекрывает другую таблицу. Выбери свободный лист.")
            if linked is not None:
                import sheet_register
                sheet_register.attach(doc, table, rows)
                _check_bulk_document(doc, expected)
                if existing is not None:
                    old = sheet_register.inspect(existing)
                    if not old or old["damaged"] or any(
                            row["note"] != next((r["note"] for r in rows if r["handle"] == row["handle"]), "")
                            for row in old["rows"]):
                        raise CadError(sheet_register.STALE)
                    # Delete is the last operation. A late COM failure must not
                    # remove the only remaining copy of a verified schedule.
                    table = None
                    try:
                        existing.Delete()
                    except Exception as error:
                        raise CadError("Проверьте ведомости на листе. AutoCAD не подтвердил удаление предыдущей таблицы.") from error
            return len(rows)
        except BaseException as error:
            if table is not None:
                table.Delete()
            if isinstance(error, CadError):
                raise
            raise CadError("AutoCAD не создал ведомость.") from error
        finally:
            doc.EndUndoMark()


def table_at_stamp_area(block, left, top, width, height, *, exclude_id=None, second_exclusion=None):
    for item in entities(block):
        if (item.ObjectName == "AcDbTable" and (exclude_id is None or item.ObjectID != exclude_id)
                and (second_exclusion is None or item.ObjectID != second_exclusion)):
            low, high = item.GetBoundingBox()
            if low[0] < left + width and high[0] > left and low[1] < top and high[1] > top - height:
                return True
    return False


def fill_eplisp(block, stamp, *, doc=None):
    attrs = {attr.TagString.upper(): attr for attr in block.GetAttributes()}
    if not ATTRS.keys() <= attrs.keys():
        raise CadError("У рамки eplisp другой набор атрибутов.")
    values = role_values(stamp)
    previous = {tag: attr.TextString for tag, attr in attrs.items() if tag in values}
    fonts = DrawingFonts(doc if doc is not None else getattr(block, "Document", None), stamp)
    style_undo = []
    try:
        for tag in previous:
            attr = attrs[tag]
            write_styles(fonts.attribute_change(attr, values[tag]), style_undo)
            attr.TextString = text_for_cad(values[tag]) if attr.MTextAttribute else values[tag].replace("\n", " ")
            if attr.MTextAttribute:
                attr.UpdateMTextAttribute()
        block.Update()
    except BaseException:
        failed = False
        try:
            restore_styles(style_undo)
        except Exception:
            failed = True
        for tag, value in previous.items():
            try:
                attr = attrs[tag]
                attr.TextString = value
                if attr.MTextAttribute:
                    attr.UpdateMTextAttribute()
            except Exception:
                failed = True
        try:
            block.Update()
        except Exception:
            failed = True
        if failed:
            raise CadError("Не все атрибуты удалось восстановить. Проверь рамку и отмени операцию в AutoCAD.")
        raise


def landscape_a4(width, height):
    return abs(width - 297) <= .05 and abs(height - 210) <= .05


def paper_margins(layout):
    low, high = layout.GetPaperMargins()
    factor = 25.4 if layout.PaperUnits == 0 else 1.0
    left, bottom, right, top = (value * factor for value in (*low, *high))
    return ((left, bottom, right, top), (bottom, right, top, left),
            (right, top, left, bottom), (top, left, bottom, right))[layout.PlotRotation]


def frame_bounds(layout, width, height, bottom_margin=5, include_stamp=True, stamp_height=None, *,
                 gost=False, stamp=None):
    stamp_width, form_height = _stamp_size(stamp)
    if stamp_height is None:
        stamp_height = form_height
    settings = stamp if stamp is not None else {
        "standard": "gost" if gost else "iso", "bottom_margin": bottom_margin,
    }
    gost = gost or settings.get("standard") == "gost"
    desired = frame_spec(settings, width, height)[:4]
    rotated_origin = gost or settings.get("drawing_profile", "ru") != "ru"
    try:
        if rotated_origin:
            margins = paper_margins(layout)
        else:
            # Keep the legacy printable-area placement for older saved drafts.
            low, high = layout.GetPaperMargins()
            if layout.PlotRotation in (1, 3):
                low, high = low[::-1], high[::-1]
            factor = 25.4 if layout.PaperUnits == 0 else 1.0
            margins = tuple(value * factor for value in (*low, *high))
    except Exception as error:
        if rotated_origin:
            raise CadError("Не удалось определить поля печати листа. Проверь устройство печати в параметрах листа.") from error
        margins = (0, 0, 0, 0)
    if gost and any(required + .01 < paper_margin for required, paper_margin in zip(desired, margins)):
        raise FramePrintAreaError("Поля устройства печати больше полей рамки по ГОСТ. Выбери бумагу без полей или другое устройство печати.")
    paper_left, paper_bottom, paper_right, paper_top = margins
    left = max(0, desired[0] - paper_left)
    bottom = max(0, desired[1] - paper_bottom)
    right = paper_left + max(desired[2], paper_right)
    top = paper_bottom + max(desired[3], paper_top)
    available_width, available_height = width - right - left, height - top - bottom
    if available_width <= 0 or available_height <= 0:
        raise CadError("Рамка с такими полями не помещается на бумаге.")
    if include_stamp and (available_width < stamp_width - .01 or available_height < stamp_height + 2.0):
        raise CadError(f"Штамп {stamp_width:g} мм не помещается в рамку. Выбери больший размер или отключи штамп.")
    return left, bottom, right, top


def frame_caption(width, height, settings=None):
    if settings is not None:
        if settings.get("standard") != "manual":
            name, multiple = settings["format"], settings.get("multiple", 1)
            return f"{name}×{multiple}" if multiple > 1 else name
    else:
        size = tuple(sorted((width, height)))
        for name, dimensions_ in PAPER_FORMATS.items():
            if size == dimensions_:
                return name
        for name, multiples in GOST_EXTENDED.items():
            for multiple, dimensions_ in multiples.items():
                if size == dimensions_:
                    return f"{name}×{multiple}"
    return f"{width:g} × {height:g}"


def _frame_suffix(stamp):
    profile = (stamp or {}).get("drawing_profile", "ru")
    locale = (stamp or {}).get("drawing_locale", "ru")
    return "" if profile == locale == "ru" else f"_P{profile.upper()}_L{locale.upper()}"


def frame_block_name(width, height, bounds, caption=None, *, gost=False, stamp=None):
    name = FRAME_PREFIX + "_".join(str(round(x * 100)) for x in (width, height, *bounds))
    if gost:
        name += SPDS_FRAME_MARKER
    if caption:
        name += FRAME_LABEL_MARKER + re.sub(r"[^A-Z0-9]+", "_", caption)
    return name + _frame_suffix(stamp)


def frame_is_aligned(frame):
    tolerance = 1e-6
    return (
        all(abs(value) <= tolerance for value in frame.InsertionPoint)
        and all(abs(value - 1) <= tolerance for value in (frame.XScaleFactor, frame.YScaleFactor, frame.ZScaleFactor))
        and abs(remainder(frame.Rotation, tau)) <= tolerance
        and all(abs(value - expected) <= tolerance for value, expected in zip(frame.Normal, (0, 0, 1)))
    )


def copy_frame_attributes(original, replacement):
    if not original.HasAttributes:
        return
    values = {attr.TagString.upper(): attr.TextString for attr in original.GetAttributes()}
    for attr in replacement.GetAttributes():
        tag = attr.TagString.upper()
        if tag in values:
            attr.TextString = values[tag]


def _frame_fonts(doc, caption, numbered, gost, stamp=None):
    if not caption and not numbered:
        return None, None
    fonts = DrawingFonts(doc, stamp)
    common = fonts.for_locale()
    caption_style = fonts.for_text(term(stamp, "Формат")) if gost and caption else common
    return common, caption_style


def _frame_font_matches(block, caption, numbered, common, caption_style):
    """Never restyle shared definitions, even ones created by this module."""
    has_caption = has_volume = False
    for i in range(block.Count):
        entity = block.Item(i)
        if entity.ObjectName in ("AcDbText", "AcDbMText"):
            if not caption_style or entity.StyleName.casefold() != caption_style.casefold():
                return False
            has_caption = True
        elif entity.ObjectName == "AcDbAttributeDefinition":
            if (entity.TagString.upper() != "VOLUME_NUMBER"
                    or entity.StyleName.casefold() != common.casefold()):
                return False
            has_volume = True
    return has_caption == bool(caption) and has_volume == numbered


def _frame_definition(doc, base, caption, numbered, common, caption_style):
    end = "_VOLUME" if numbered else ""
    if not common:
        return base + end, get_item(doc.Blocks, base + end)
    # Same suffix convention as the in-process .NET frame command.
    for index in range(1000):
        name = base + "_" + common + (f"_D{index}" if index else "") + end
        block = get_item(doc.Blocks, name)
        if block is None or _frame_font_matches(block, caption, numbered, common, caption_style):
            return name, block
    raise CadError("Не удалось подобрать свободное имя блока рамки.")


def add_frame(doc, layout, width, height, bounds, caption=None, *, gost=False, numbered=False, stamp=None):
    left, bottom, right, top = bounds
    frame_name = frame_block_name(width, height, bounds, caption, gost=gost, stamp=stamp)
    common, caption_style = _frame_fonts(doc, caption, numbered, gost, stamp)
    frame_name, definition = _frame_definition(doc, frame_name, caption, numbered, common, caption_style)
    created = definition is None
    if created:
        definition = doc.Blocks.Add(xyz(0, 0), frame_name)
        try:
            corners = [(left, bottom), (width - right, bottom),
                       (width - right, height - top), (left, height - top)]
            lines = list(zip(corners, corners[1:] + corners[:1]))
            if numbered:
                # Match FramePlacement.cs so either implementation can reuse this definition.
                x, y = width - right, height - top
                if x - left < 14 or y - bottom < (6 if gost else 12):
                    raise CadError("Номер в томе не помещается на этом формате.")
                lines.extend([((x - 14, y), (x - 14, y - 6)), ((x - 14, y - 6), (x, y - 6))])
                pt = xyz(x - 7, y - 3)
                field = definition.AddAttribute(2.5, 0, term(stamp, "Номер в томе"), pt, "VOLUME_NUMBER", "")
                if common:
                    field.StyleName = common
                field.Alignment = 10  # acAlignmentMiddleCenter
                field.TextAlignmentPoint = pt
            weight = frame_spec(stamp, width, height)[4] if stamp is not None else (50 if gost else 35)
            for start, end in lines:
                line = definition.AddLine(xyz(*start), xyz(*end))
                line.Lineweight = weight
                if gost or weight in (70, 100):
                    line.Linetype = "Continuous"
            if caption:
                available_width, available_height = width - right - left, height - top - bottom
                if gost:
                    if (stamp or {}).get("drawing_locale", "ru") == "ru" and re.match(r"A\d", caption):
                        caption = "А" + caption[1:]
                    caption = term(stamp, "Формат") + " " + caption
                    text_height = GOST_LABEL_HEIGHT
                    base = bottom - text_height - GOST_LABEL_CLEARANCE
                    if base < 0:
                        raise FramePrintAreaError(
                            "Для обозначения формата мало места под рамкой. Выбери нижнее поле 10 мм или бумагу без полей.",
                            required_bottom=text_height + GOST_LABEL_CLEARANCE,
                        )
                    point = xyz(width - right - 1, base)
                    alignment = ALIGN_BOTTOM_RIGHT
                else:
                    x_inset, y_inset = min(2, available_width / 10), min(2, available_height / 10)
                    text_height = min(3, (available_width - 2 * x_inset) / len(caption), available_height / 3)
                    point = xyz(width - right - x_inset, height - top - y_inset - (6 if numbered else 0))
                    alignment = ALIGN_TOP_RIGHT
                label = definition.AddText(caption, point, text_height)
                if caption_style:
                    label.StyleName = caption_style
                label.Alignment = alignment
                label.TextAlignmentPoint = point
                if gost:
                    low, high = label.GetBoundingBox()
                    ink_height = high[1] - low[1]
                    if low[0] < left:
                        raise CadError("Текст формата не помещается под рамкой. Выбери нижнее поле 10 мм или проверь текстовый стиль.")
                    if ink_height + GOST_LABEL_CLEARANCE > bottom:
                        raise FramePrintAreaError(
                            "Текст формата не помещается под рамкой. Выбери нижнее поле 10 мм или проверь текстовый стиль.",
                            required_bottom=ink_height + GOST_LABEL_CLEARANCE,
                        )
                    # The text style can offset its glyphs from the alignment point.
                    ink_bottom = (bottom - ink_height) / 2
                    label.TextAlignmentPoint = xyz(width - right - 1, base + ink_bottom - low[1])
        except BaseException:
            definition.Delete()
            raise
    try:
        return layout.Block.InsertBlock(xyz(0, 0), frame_name, 1, 1, 1, 0), definition if created else None
    except BaseException:
        if created:
            definition.Delete()
        raise


def prepare_frame(doc, layout, width, height, bounds, framed, previous_name,
                  *, caption_settings, gost, separate, stamp=None):
    caption = None
    numbered = previous_name.endswith("_VOLUME")
    if separate or gost or FRAME_LABEL_MARKER in previous_name or _frame_suffix(stamp):
        caption = frame_caption(width, height, caption_settings)
    same_definition = False
    if framed is not None:
        base = frame_block_name(width, height, bounds, caption, gost=gost, stamp=stamp)
        common, caption_style = _frame_fonts(doc, caption, numbered, gost, stamp)
        expected_frame, _ = _frame_definition(doc, base, caption, numbered, common, caption_style)
        same_definition = previous_name == expected_frame
    replace_frame = framed is not None and (not same_definition or not frame_is_aligned(framed))
    if replace_frame:
        _check_layer(doc, framed)
    frame = definition = None
    if replace_frame and same_definition:
        frame = layout.Block.InsertBlock(xyz(0, 0), framed.Name, 1, 1, 1, 0)
    elif framed is None or replace_frame:
        frame, definition = add_frame(doc, layout, width, height, bounds, caption, gost=gost,
                                      numbered=previous_name.endswith("_VOLUME"), stamp=stamp)
    if replace_frame:
        try:
            copy_frame_attributes(framed, frame)
            if previous_name.endswith("_VOLUME"):
                old = {a.TagString.upper(): a.TextString for a in framed.GetAttributes()}
                new = {a.TagString.upper(): a.TextString for a in frame.GetAttributes()}
                if "VOLUME_NUMBER" not in old or old["VOLUME_NUMBER"] != new.get("VOLUME_NUMBER"):
                    raise CadError("Не удалось перенести номер в томе. Исходная рамка сохранена.")
        except BaseException:
            frame.Delete()
            if definition is not None:
                definition.Delete()
            raise
    return frame, definition, caption, replace_frame


def _frame_restore(layout, old):
    """Snapshot the old reference before either of two original objects is erased."""
    data = (array(old.InsertionPoint), old.Name, old.XScaleFactor, old.YScaleFactor, old.ZScaleFactor, old.Rotation)
    layer, normal = old.Layer, array(old.Normal)
    attrs = {a.TagString.upper(): a.TextString for a in old.GetAttributes()} if old.HasAttributes else {}

    def restore():
        restored = layout.Block.InsertBlock(*data)
        restored.Layer = layer
        restored.Normal = normal
        if attrs:
            for a in restored.GetAttributes():
                if a.TagString.upper() in attrs:
                    a.TextString = attrs[a.TagString.upper()]
    return restore


def table_at_stamp(item, left, bottom, width, height=56):
    low, high = item.GetBoundingBox()
    return (low[0] < width and high[0] > left and low[1] < bottom + height and high[1] > bottom)


def frame_border_bounds(doc, framed):
    if SPDS_FRAME_MARKER not in block_name(framed):
        return framed.GetBoundingBox()
    # The format designation extends below the border, so the block's full bounds
    # no longer describe the corner to which the title block must be attached.
    definition = doc.Blocks.Item(framed.Name)
    border = [point for item in entities(definition) if item.ObjectName == "AcDbLine"
              for point in (item.StartPoint, item.EndPoint)]
    if not border:
        raise CadError("В блоке рамки отсутствует контур.")
    x0, y0, _ = framed.InsertionPoint
    x_scale, y_scale = framed.XScaleFactor, framed.YScaleFactor
    angle = framed.Rotation
    c, s = cos(angle), sin(angle)
    points = [(x0 + x * x_scale * c - y * y_scale * s,
               y0 + x * x_scale * s + y * y_scale * c) for x, y, _ in border]
    xx, yy = zip(*points)
    return (min(xx), min(yy)), (max(xx), max(yy))


def stamp_anchor(doc, layout, stamp, info, framed):
    stamp_width, stamp_height = _stamp_size(stamp)
    width, height = info["width"], info["height"]
    gost = stamp.get("standard", "gost") == "gost"
    margin = stamp.get("bottom_margin", 5)
    if framed is not None:
        low, high = frame_border_bounds(doc, framed)
        # An existing frame owns its binding edge. Only reject an off-paper
        # border, taking the printable origin and the actual plot rotation into account.
        origin_x, origin_y, _, _ = paper_margins(layout)
        if (low[0] + origin_x < -.05 or low[1] + origin_y < -.05
                or high[0] + origin_x > width + .05 or high[1] + origin_y > height + .05):
            raise CadError("Рамка выходит за лист. В «Форматках» выбери «Рамка по размеру листа».")
        if high[0] - low[0] < stamp_width - .01 or high[1] - low[1] < stamp_height + 2.0:
            raise CadError("Штамп не помещается внутри текущей рамки.")
        return high[0], low[1]
    try:
        _, bottom, right, _ = frame_bounds(layout, width, height, margin, True, stamp_height, gost=gost, stamp=stamp)
    except FramePrintAreaError:
        # A standalone stamp can be inset into the printer's available area
        # without touching the user's device, sheet size or plot settings.
        left_mm, bottom_mm, right_mm, top_mm = paper_margins(layout)
        bottom = max(margin - bottom_mm, 0)
        right = left_mm + max(right_mm, 5)
        if width - right < stamp_width - .01 or height - bottom_mm - top_mm - bottom < stamp_height - .01:
            raise CadError("Для штампа не хватает печатной области. Настрой лист через «Форматки».")
    return width - right, bottom


def selected_stamp(doc, stamp, layout):
    picked = selection(doc)
    if picked.Count != 1:
        raise CadError("Выдели одну таблицу штампа целиком на текущем листе AutoCAD.")
    table = picked.Item(0)
    if table.ObjectName != "AcDbTable" or table.OwnerID != layout.Block.ObjectID:
        raise CadError("Выделенный объект должен быть таблицей на текущем листе.")
    if table.StyleName != TABLE_STYLE and not looks_like_stamp(table):
        raise CadError("Выбранная таблица не совпадает с формой из 11 строк и 10 столбцов.")
    _check_stamp_shape(table)
    _check_layer(doc, table)
    # Keep the revision grid and role cells as defined by this form.
    fill_existing_stamp(table, stamp, doc=doc)


def apply(stamp, mode, target, document_id=None, *, content=None, page_setup=None, inherit_previous=False,
          inherit_people=True):
    allowed_modes = {None: ("current", "configured", "new", "selected"),
                     **dict.fromkeys(FRAME_CONTENTS, ("current", "configured", "new")),
                     "stamp": ("current", "selected")}
    if content not in (None, *FRAME_CONTENTS, "stamp") or mode not in allowed_modes[content]:
        raise CadError("Выбери действие, доступное в этом инструменте.")
    if page_setup is not None and (page_setup != "pdf" or content not in FRAME_CONTENTS or mode not in ("current", "configured")):
        raise CadError("PDF без полей настраивается при вставке рамки на текущий лист.")
    if inherit_previous and (mode != "new" or content != "frame_stamp"):
        raise CadError("Автозаполнение доступно при создании нового листа с рамкой и штампом.")
    with document() as doc:
        previous = cad_read(lambda: doc.ActiveLayout)
        is_new = mode == "new"
        if cad_read(lambda: doc.ReadOnly):
            raise CadError("Чертёж открыт только для чтения.")
        active = cad_read(lambda: layout_info(doc, previous))
        if document_id is not None and document_id != active["document"]:
            raise CadError("Открыт другой чертёж. Обнови лист в приложении перед вставкой.")
        if not is_new and (active["model"] or target != active["target"]):
            raise CadError("Обнови текущий лист в приложении перед вставкой.")
        if is_new and (target is not None or content == "frame_stamp") and (target or "") != active.get("target", ""):
            raise CadError("Текущий лист изменился. Обнови его перед созданием нового листа.")
        if inherit_previous:
            source = cad_read(lambda: preceding_stamp(doc, previous))
            stamp = stamp_for_next_sheet(stamp, source, inherit_people=inherit_people)
        if not is_new and not active.get("paperValid", True) and (content not in FRAME_CONTENTS or mode != "configured"):
            raise CadError("У листа нет размера бумаги. Выбери формат и нажми «Вставить рамку» или создай новый лист.")
        include_stamp = content in ("stamp", "frame_stamp") or (content is None and stamp.get("include_stamp", True))
        gost = stamp.get("standard", "gost") == "gost"
        doc.StartUndoMark()
        table = frame = definition = created_layout = None
        plot_backup = None
        created_viewport_layer = None
        restore_plot = False
        try:
            layout = new_layout(doc, stamp, active.get("orientation"), frame_only=content == "frame") if is_new else previous
            if is_new:
                created_layout = layout
            info = cad_read(lambda: layout_info(doc, layout)) if is_new else active
            if mode == "selected":
                selected_stamp(doc, stamp, layout)
                action = "Заполнена выделенная таблица"
            else:
                eplisp = framed = current = None
                previous_name = ""
                other_tables = []
                block = layout.Block
                for index in range(block.Count):
                    item = block.Item(index)
                    object_name = item.ObjectName
                    if object_name == "AcDbBlockReference":
                        name = item.Name.upper()
                        if EPS_FRAME.fullmatch(name):
                            if eplisp is not None:
                                raise CadError("На листе несколько рамок eplisp. Выбери лист с одной рамкой.")
                            eplisp = item
                        if name.startswith(FRAME_PREFIX):
                            if framed is not None:
                                raise CadError("На листе несколько рамок. Оставь одну для привязки штампа.")
                            framed, previous_name = item, name
                    elif include_stamp and object_name == "AcDbTable":
                        if item.StyleName != TABLE_STYLE:
                            other_tables.append(item)
                        else:
                            if current is not None:
                                raise CadError("На листе несколько штампов. Выдели один и нажми «Заполнить выделенный».")
                            _check_stamp_shape(item)
                            _check_layer(doc, item)
                            current = item
                if eplisp is not None and (current is not None or framed is not None):
                    raise CadError("На листе есть и eplisp, и отдельная рамка или штамп. Выбери один штамп вручную.")
                if include_stamp and (current is not None or eplisp is not None) and any(
                        getattr(t, "Rows", 0) == 11 and looks_like_stamp(t) for t in other_tables):
                    raise CadError("Найдено несколько штампов. Выдели один и нажми «Заполнить выделенный».")
                if eplisp is not None:
                    if content == "frame":
                        raise CadError("На листе объединённая рамка eplisp. Чтобы вставить отдельную рамку, создай новый лист.")
                    if mode == "configured" or not include_stamp or stamp.get("form", 3) != 3:
                        raise CadError("На этом листе рамка eplisp. Для других размеров создай отдельный лист.")
                    fill_eplisp(eplisp, stamp, doc=doc)
                    action = "Штамп eplisp обновлён" if content == "stamp" else "Обновлены поля существующей рамки eplisp"
                else:
                    width, height = info.get("width"), info.get("height")
                    requested = None
                    if mode == "configured":
                        requested = paper_size(stamp, info.get("orientation"))
                        if width is None:
                            width, height = requested
                        if requested[0] > width + .01 or requested[1] > height + .01:
                            raise CadError("Выбранная рамка больше бумаги текущего листа.")
                    paper_size_before = (width, height)

                    def set_pdf_page():
                        nonlocal info, plot_backup, restore_plot
                        plot_backup = doc.PlotConfigurations.Add(f"CadStudioBackup_{uuid.uuid4().hex}", False)
                        plot_backup.CopyFrom(layout)
                        restore_plot = True
                        configure_pdf_layout(layout, *paper_size_before)
                        info = layout_info(doc, layout)
                        info["pageSetupRepaired"] = True

                    if content in FRAME_CONTENTS and not is_new and (page_setup == "pdf" or info.get("paperNeedsSetup")):
                        set_pdf_page()
                    if requested is not None:
                        width, height = requested
                    bottom_margin = stamp.get("bottom_margin", 5)
                    caption_settings = None if mode == "current" else stamp
                    stamp_width, stamp_height = _stamp_size(stamp)
                    if content in FRAME_CONTENTS:
                        def prepare_requested_frame():
                            bounds = frame_bounds(layout, width, height, bottom_margin, include_stamp,
                                                  stamp_height, gost=gost, stamp=stamp)
                            return (bounds, *prepare_frame(doc, layout, width, height, bounds, framed, previous_name,
                                                           caption_settings=caption_settings, gost=gost,
                                                           separate=True, stamp=stamp))

                        try:
                            bounds, frame, definition, caption, replace_frame = prepare_requested_frame()
                        except FramePrintAreaError as error:
                            if is_new or restore_plot or not gost or error.required_bottom > bottom_margin:
                                raise
                            set_pdf_page()
                            bounds, frame, definition, caption, replace_frame = prepare_requested_frame()
                        _, bottom, right, _ = bounds
                        anchor_right = width - right
                    else:
                        if content != "stamp":
                            _, bottom, right, _ = bounds = frame_bounds(
                                layout, width, height, bottom_margin, include_stamp, stamp_height, gost=gost, stamp=stamp)
                            anchor_right = width - right
                        else:
                            anchor_right, bottom = stamp_anchor(doc, layout, stamp, info, framed)
                    if include_stamp:
                        if any(table_at_stamp(e, anchor_right - stamp_width, bottom, anchor_right, stamp_height)
                               for e in other_tables):
                            raise CadError("В углу листа уже есть таблица. Выдели её в AutoCAD и выбери «Заполнить выделенный штамп».")
                        if content == "stamp" and current is not None and table_form(current) == stamp.get("form", 3):
                            fill_at_corner(current, stamp, anchor_right, bottom, doc=doc)
                        elif content != "frame_stamp" or current is None or not stamp_matches(current, stamp, anchor_right, bottom):
                            table = make_table(doc, layout, stamp, anchor_right, bottom)
                        else:
                            # Same text is a common case when upgrading an existing stamp.
                            fill_existing_stamp(current, stamp, doc=doc)
                    if content == "stamp":
                        action = "Штамп обновлён" if current is not None else "Штамп вставлен"
                    else:
                        if content not in FRAME_CONTENTS:
                            frame, definition, caption, replace_frame = prepare_frame(
                                doc, layout, width, height, bounds, framed, previous_name,
                                caption_settings=caption_settings, gost=gost, separate=False, stamp=stamp)
                        if replace_frame:
                            if table is not None and current is not None:
                                restore_reference = _frame_restore(layout, framed)
                            framed.Delete()
                        action = "Рамка готова"
                        if include_stamp:
                            action = "Рамка и штамп обновлены" if current is not None else "Вставлены рамка и штамп"
                        if caption is not None:
                            info["frameFormat"] = caption
                    if table is not None and current is not None:
                        try:
                            current.Delete()
                        except BaseException:
                            if content != "stamp" and replace_frame:
                                try:
                                    restore_reference()
                                except Exception as failure:
                                    # Keep the new border if the original could not be restored.
                                    frame = definition = None
                                    raise CadError("Штамп не заменён. Проверь рамку и отмени операцию через Ctrl+Z.") from failure
                            raise
                    if mode == "configured":
                        info["frameSize"] = [width, height]
                    if restore_plot:
                        action = ("Рамка и штамп готовы, лист настроен на PDF без полей" if include_stamp
                                  else "Рамка готова, лист настроен на PDF без полей")
            if is_new:
                doc.ActiveLayout = layout
                viewport = cad_read(lambda: new_layout_viewport(layout))
                if viewport is not None and doc.Layers.Item(viewport.Layer).Plottable:
                    layer, made_layer = nonplot_viewport_layer(doc.Layers)
                    if made_layer:
                        created_viewport_layer = layer
                    viewport.Layer = layer.Name
        except BaseException as error:
            try:
                if created_layout is not None:
                    doc.ActiveLayout = previous
                    cad_call(lambda: created_layout.Delete())
                    if created_viewport_layer is not None:
                        created_viewport_layer.Delete()
                else:
                    for entity in (table, frame):
                        if entity is not None:
                            entity.Delete()
                if definition is not None:
                    definition.Delete()
            finally:
                if restore_plot:
                    layout.CopyFrom(plot_backup)
                    refresh_paper_display(doc)
            if isinstance(error, CadBusy):
                raise CadError("AutoCAD прервал вставку. Проверь текущий лист перед повтором.") from error
            if isinstance(error, CadError):
                raise
            raise CadError("AutoCAD не завершил операцию. Проверь доступность листа и формат бумаги.") from error
        finally:
            try:
                if plot_backup is not None:
                    plot_backup.Delete()
            finally:
                try:
                    cad_call(lambda: doc.EndUndoMark())
                except CadBusy as error:
                    raise CadError("AutoCAD не завершил группу отмены. Проверь лист перед повторной вставкой.") from error
        if content in FRAME_CONTENTS and not refresh_paper_display(doc):
            action += ". Обнови отображение листа командой REGEN"
        if inherit_previous:
            info["sheetNumber"] = stamp["fields"]["number"]
            action += f". Номер в штампе {info['sheetNumber']}"
        return {**info, "message": action}
