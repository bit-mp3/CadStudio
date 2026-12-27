"""Read the current set of open layouts and plan explicitly reviewed edits."""
from collections import Counter
import hashlib
import json
import ntpath
import re

import autocad as cad
import sheet_excel as excel
import sheet_register as register
from stamp import FIELDS, clean


STALE = "Состав листов или штампы изменились. Обновите комплект и повторите."
SELECT = "Выберите от 1 до 500 листов."
BAD_ROW = "Книга не соответствует текущему чертежу. Выгрузите новую копию."
PLOTTER = re.compile(r"(?:DWG To PDF|AutoCAD PDF \((?:General Documentation|High Quality Print|Smallest File|Web and Mobile)\))\.pc3", re.I)


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def identity(doc, session_key):
    path = str(getattr(doc, "FullName", "") or "")
    if cad.is_nano():
        try:
            if int(doc.GetVariable("DWGTITLED"))!=1:
                path=""
        except Exception:
            path=""
    try:
        guid = str(doc.GetVariable("FINGERPRINTGUID")).strip().casefold()
    except Exception:
        guid = ""
    if ntpath.isabs(path):
        return digest([ntpath.normcase(ntpath.normpath(path)), guid])
    return digest([session_key, str(doc.HWND), doc.Name, guid])


def _paper(layout):
    try:
        width, height = cad.dimensions(layout)
        paper = next((name for name, pair in cad.PAPER_FORMATS.items()
                      if tuple(sorted((width, height))) == pair), f"{width:g} × {height:g}")
        device = str(layout.ConfigName or "").strip()
        return dict(width=width, height=height, paper=paper, setup=_plot_settings(layout),
                    pdf=(device in cad.NANO_PDF if cad.is_nano() else bool(PLOTTER.fullmatch(device))), plotter=device,
                    media=str(getattr(layout, "CanonicalMediaName", "")),
                    rotation=int(layout.PlotRotation))
    except Exception:
        return dict(width=0, height=0, paper="", pdf=False, plotter="", media="", rotation=0, setup={})


def _plot_settings(layout):
    try:
        mode = int(layout.PlotType)
        result = dict(mode=mode, origin=list(layout.PlotOrigin), style=str(layout.StyleSheet),
                      units=int(layout.PaperUnits), lines=bool(layout.PlotWithLineweights))
        if mode == 4:
            result["window"] = [list(v) for v in layout.GetWindowToPlot()]
        if layout.UseStandardScale:
            result["scale"] = int(layout.StandardScale)
        else:
            result["custom"] = list(layout.GetCustomScale())
        return result
    except Exception:
        return {}


def _annotations(layout):
    frames, unlocked, unknown = 0, 0, False
    links = []
    for item in cad.entities(layout.Block):
        name = item.ObjectName
        if name == "AcDbBlockReference":
            block = item.Name.upper()
            if block.startswith(cad.FRAME_PREFIX) or cad.EPS_FRAME.fullmatch(block):
                frames += 1
        elif name == "AcDbViewport":
            try:
                # The overall paper-space viewport uses ID 1.
                if item.Number > 1 and not item.DisplayLocked:
                    unlocked += 1
            except Exception:
                # The ActiveX PViewport interface may not expose DXF group 69.
                unknown = True
        elif name == "AcDbTable" and item.StyleName != cad.TABLE_STYLE:
            link = register.inspect(item)
            if link:
                links.append(link)
    return frames, unlocked, unknown, links


def _scan(doc, layout, drawing_id):
    item, kind, _, count = cad._scan_sheet(layout, check_conflicts=True)
    data = cad._bulk_info(doc, item, kind, count)
    fields, editable = {}, []
    if data["form"] is not None and count == 1:
        fields = cad.read_stamp_contents(item, kind, include_revisions=False)["fields"]
        if kind == "table" and data["editable"]:
            editable = [k for k in excel.EDITABLE if k in fields]
    frames, unlocked, unknown, links = _annotations(layout)
    handle = str(layout.Handle)
    row = dict(id=digest([drawing_id, handle]), drawing=doc.Name, document=str(doc.HWND),
               layout=layout.Name, handle=handle, order=int(layout.TabOrder),
               stamp=str(getattr(item, "Handle", "") or ""), count=count, form=data["form"],
               fields=fields, editable=editable, reason=data["reason"], frames=frames,
               unlocked=unlocked, viewportUnknown=unknown, **_paper(layout))
    row["revision"] = digest([row[k] for k in ("id", "layout", "stamp", "count", "form", "fields",
                                             "width", "height", "plotter", "media", "rotation", "setup")])
    return row, item, links


def issues(rows):
    """Report document-level inconsistencies, even if a print subset is selected."""
    numbers, codes, stages = Counter(), set(), set()
    for row in rows:
        f = row["fields"]
        if number := f.get("number", "").strip().casefold():
            numbers[int(number) if re.fullmatch(r"[0-9]{1,12}", number) else number] += 1
        if code := f.get("code", "").strip().casefold():
            codes.add(code)
        if stage := f.get("stage", "").strip().casefold():
            stages.add(stage)
    total = sum(row["form"] is not None for row in rows)
    numeric = sorted(n for n in numbers if type(n) is int)
    gaps = {b for a, b in zip(numeric, numeric[1:]) if b > a + 1} if len(numeric) == len(numbers) else set()
    for row in rows:
        f = row["fields"]
        errors, notes = [], []
        if not row["count"]:
            errors.append("Нет штампа")
        elif row["count"] > 1:
            errors.append("Несколько штампов")
        elif row["form"] is None:
            errors.append("Неизвестная форма")
        else:
            for field, message in (("number", "Нет номера"), ("title", "Нет наименования"),
                                   ("code", "Нет обозначения"), ("stage", "Нет стадии")):
                if field in f and not f[field].strip():
                    (errors if field in ("number", "title") else notes).append(message)
            number = f.get("number", "").strip().casefold()
            if number and numbers[int(number) if re.fullmatch(r"[0-9]{1,12}", number) else number] > 1:
                errors.append("Номер повторяется")
            if re.fullmatch(r"[0-9]{1,12}", number) and int(number) in gaps:
                notes.append("Пропуск в нумерации")
            declared = f.get("total", "").strip()
            if re.fullmatch(r"[0-9]{1,8}", declared) and int(declared) != total:
                notes.append("Количество листов не совпадает")
            if len(codes) > 1 and f.get("code"):
                notes.append("Разные обозначения")
            if len(stages) > 1 and f.get("stage"):
                notes.append("Разные стадии")
        if not row["width"]:
            errors.append("Не задана бумага")
        elif not row["pdf"]:
            notes.append("Нужен PDF-плоттер")
        elif row["setup"].get("mode") not in (4, 5):
            notes.append("Проверьте область печати")
        elif row["setup"]["mode"] == 4:
            setup = row["setup"]
            low, high = setup["window"]
            factor = 25.4 if setup["units"] == 0 else 1
            scale = setup.get("custom")
            if (not scale or not scale[1] or abs(scale[0]/scale[1] - 1) > 1e-6
                    or abs((high[0]-low[0])*factor - row["width"]) > 1.5
                    or abs((high[1]-low[1])*factor - row["height"]) > 1.5):
                notes.append("Проверьте масштаб и окно печати")
        if not row["frames"]:
            notes.append("Рамка CadStudio не найдена")
        elif row["frames"] > 1:
            notes.append("Несколько рамок")
        if row["unlocked"]:
            notes.append("Видовой экран разблокирован")
        if row["viewportUnknown"]:
            notes.append("Проверьте блокировку видовых экранов")
        row.update(errors=errors, notes=notes)


def inventory(active, raw, session_key):
    """Never trust a path or a COM object reference supplied by the browser."""
    anchor = str(active.HWND)
    if raw.get("document", anchor) != anchor:
        raise cad.CadError(STALE)
    docs = [active]
    if raw.get("all") is True:
        docs.extend(doc for doc in active.Application.Documents if str(doc.HWND) != anchor)
    rows, objects, registers = [], {}, []
    for doc in docs:
        drawing_id = identity(doc, session_key)
        own = []
        layouts = sorted((layout for layout in doc.Layouts if not layout.ModelType), key=lambda x: x.TabOrder)
        for layout in layouts:
            row, item, links = _scan(doc, layout, drawing_id)
            if row["id"] in objects:
                raise cad.CadError("Открыты две копии одного файла. Оставьте одну и повторите.")
            own.append(row)
            objects[row["id"]] = (doc, layout, item)
            if doc is active:
                for link in links:
                    registers.append({**link, "layout": layout.Name, "layoutId": row["id"]})
        issues(own)
        rows.extend(own)
    target = f"{anchor}:{active.ActiveLayout.Handle}"
    if getattr(active, "Application", None) and str(active.Application.ActiveDocument.HWND) != anchor:
        raise cad.CadError(STALE)
    for link in registers:
        linked = [row for row in rows if row["document"] == anchor and row["form"]]
        link["outdated"] = not register.matches(link, linked)
        if link["outdated"]:
            next(row for row in rows if row["id"] == link["layoutId"])["notes"].append("Ведомость устарела")
    data = dict(document=anchor, drawing=active.Name, layout=active.ActiveLayout.Name,
                layoutTarget=target, model=bool(active.ActiveLayout.ModelType),
                rows=rows, registers=registers)
    return data, objects


def choose(data, raw):
    picks = raw.get("sheets")
    if not isinstance(picks, list) or not 1 <= len(picks) <= excel.MAX_ROWS:
        raise ValueError(SELECT)
    pool = {r["id"]: r for r in data["rows"]}
    selected = []
    for pick in picks:
        if not isinstance(pick, dict) or not isinstance(pick.get("id"), str):
            raise ValueError(SELECT)
        row = pool.pop(pick["id"], None)
        if row is None or row["revision"] != pick.get("revision"):
            raise cad.CadError(STALE)
        selected.append(row)
    return selected


def _exchange(active, selected, objects, incoming, raw, write):
    if any(row["document"] != str(active.HWND) for row in selected):
        raise ValueError("Для обмена со штампами выберите только активный чертёж.")
    pool = {row["id"]: row for row in selected}
    skip = raw.get("skipEmpty", True)
    if not isinstance(skip, bool):
        raise ValueError("Проверьте настройку пустых ячеек.")
    preview, plans = [], []
    for sheet in incoming:
        row = pool.pop(sheet["id"], None)
        if row is None or any(row[k] != sheet.get(k, "") for k in ("revision", "layout", "drawing", "paper")):
            raise cad.CadError(BAD_ROW)
        _, _, table = objects[row["id"]]
        changes = []
        for key in excel.EDITABLE:
            new = clean(sheet.get(key, ""), FIELDS[key][1])
            before = row["fields"].get(key, "")
            if new == before or (skip and not new.strip()):
                continue
            if key not in row["editable"]:
                raise cad.CadError(f'{row["layout"]}. {row["reason"] or "Поле недоступно в этой форме."}')
            cell = cad.table_fields(row["form"])[key]
            r, c = cell["r"], cell["c"]
            old = table.GetText(r, c)
            cad.require_plain_cell(table, r, c)
            after = cad.text_for_cad(cad._field_prefix(cell, old) + new)
            changes.append((r, c, old, after))
            preview.append(dict(id=row["id"], layout=row["layout"], field=FIELDS[key][0],
                                old=before, new=new))
        if changes:
            plans.append((table, cad._bulk_size(table), changes))
    review = digest([str(active.HWND), preview, skip, raw.get("sheets")])
    if write:
        if not plans or raw.get("review") != review or raw.get("confirm") is not True:
            raise cad.CadError("Сначала проверьте список изменений из Excel.")
        if any(not c["new"].strip() for c in preview) and raw.get("clear") is not True:
            raise cad.CadError("Подтвердите очистку ячеек.")
        cad._bulk_write(active, plans, str(active.HWND))
    return dict(review=review, changes=preview, count=len(plans))


def perform(app, action, raw):
    if action not in ("list", "export", "preview", "import", "register-preview", "register", "locate"):
        raise ValueError("Действие отсутствует.")
    incoming = excel.read(raw.get("file")) if action in ("preview", "import") else None
    with cad.document() as doc:
        data, objects = inventory(doc, raw, app.key)
        if action == "list":
            return data
        if raw.get("document") != data["document"]:
            raise cad.CadError(STALE)
        if action in ("register-preview", "register"):
            return register.plan(doc, data, objects, raw, app.state["stamp"], write=action == "register")
        selected = choose(data, raw)
        if action == "locate":
            if len(selected) != 1:
                raise ValueError(SELECT)
            drawing, layout, _ = objects[selected[0]["id"]]
            target = str(drawing.HWND)
            expected, name = layout.Handle, layout.Name
            if target != str(doc.HWND):
                drawing.Activate()
            active, command = cad.cad_read(lambda: (str(drawing.Application.ActiveDocument.HWND),
                                                    drawing.GetVariable("CMDNAMES")))
            if active != target or command:
                raise cad.CadBusy(STALE)
            # Switching a tab can briefly reject the next COM read. Check the
            # document again after the switch without ever activating it twice.
            drawing.ActiveLayout = layout
            handle, active = cad.cad_read(lambda: (drawing.ActiveLayout.Handle,
                                                   str(drawing.Application.ActiveDocument.HWND)))
            if active != target or handle != expected:
                raise cad.CadError(STALE)
            return {"layout": name}
        if action == "export":
            if any(row["document"] != data["document"] for row in selected):
                raise ValueError("Для обмена со штампами выберите только активный чертёж.")
            return excel.export(selected)
        return _exchange(doc, selected, objects, incoming, raw, write=action == "import")
