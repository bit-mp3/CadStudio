"""Managed AutoCAD schedules. Only our own tagged, verified tables are replaceable."""
import hashlib
import json
import re
import autocad as cad

APP = "CST_REGISTER_V1"
STALE = "Ведомость изменилась. Обновите список и проверьте строки ещё раз."


def _digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def _data(table):
    if not hasattr(table, "GetXData"):
        return None
    if not hasattr(table, "_oleobj_"):
        return table.GetXData(APP)
    import pythoncom
    from win32com.client import VARIANT
    codes, values = (VARIANT(pythoncom.VT_BYREF | pythoncom.VT_VARIANT, None) for _ in range(2))
    try:
        result = table.GetXData(APP, codes, values)
    except TypeError:
        result = table.GetXData(APP)
    return (codes.value, values.value) if result is None else result


def _cells(table):
    return [[table.GetText(i, j) for j in range(3)] for i in range(2, table.Rows)]


def _owned(table, rows):
    return _digest([table.GetText(0, 0), [table.GetText(1, j) for j in range(3)], [r[:2] for r in rows]])


def inspect(table):
    try:
        data = _data(table)
        if not data or not any(data):
            return None
        codes, values = data
        if not values or values[0] != APP:
            return None
        if not (table.Columns == 3 and 3 <= table.Rows <= 502 and len(values) == table.Rows
                and list(codes) == [1001, 1000] + [1005] * (len(values)-2)
                and all(re.fullmatch(r"[a-fA-F0-9]{1,16}", h) for h in values[2:])):
            return dict(id=str(table.Handle), damaged=True)
        rows = _cells(table)
        return dict(id=str(table.Handle), damaged=values[1] != _owned(table, rows),
                    rows=[dict(handle=h.upper(), number=n, name=t, note=a)
                          for h, (n, t, a) in zip(values[2:], rows)])
    except Exception as error:
        raise cad.CadError("Не удалось прочитать связь ведомости с листами.") from error


def attach(doc, table, rows):
    if cad.get_item(doc.RegisteredApplications, APP) is None:
        doc.RegisteredApplications.Add(APP)
    handles = [r["handle"].upper() for r in rows]
    codes = [1001, 1000] + [1005] * len(rows)
    raw = _cells(table)
    if raw != [[r[k] for k in ("number", "name", "note")] for r in rows]:
        raise cad.CadError("AutoCAD не сохранил строки ведомости. Создание отменено.")
    values = [APP, _owned(table, raw), *handles]
    if hasattr(table, "_oleobj_"):
        import pythoncom
        codes = cad.array(codes, pythoncom.VT_I2)
        values = cad.array(values, pythoncom.VT_VARIANT)
    table.SetXData(codes, values)
    check = inspect(table)
    if not check or check["damaged"] or [r["handle"] for r in check["rows"]] != handles:
        raise cad.CadError("AutoCAD не сохранил связь ведомости. Создание отменено.")


def _line(row):
    fields = row["fields"]
    return dict(handle=row["handle"].upper(), number=cad.text_for_cad(fields.get("number", "")),
                name=cad.text_for_cad(fields.get("title") or row["layout"]))


def matches(link, rows):
    return not link.get("damaged") and [dict(_line(row), note=old["note"]) for row, old
                                        in zip(rows, link["rows"])] == link["rows"] and len(rows) == len(link["rows"])


def prepare(data, raw):
    if data["layoutTarget"] != raw.get("layoutTarget") or data["model"]:
        raise cad.CadError("Откройте лист для ведомости и обновите комплект.")
    links = data["registers"]
    if len(links) > 1:
        raise cad.CadError("В чертеже несколько связанных ведомостей. Проверьте копии таблиц.")
    link = links[0] if links else None
    if link and link["damaged"]:
        raise cad.CadError("Служебные строки ведомости отредактированы вручную. Замена отменена.")
    if link and link["layout"] != data["layout"]:
        raise cad.CadError(f'Откройте лист «{link["layout"]}» и обновите комплект.')
    old = link["rows"] if link else []
    previous = {r["handle"]: r for r in old}
    if len(previous) != len(old):
        raise cad.CadError("Не удалось различить строки ведомости. Проверьте удалённые листы.")
    own = [r for r in data["rows"] if r["document"] == data["document"]]
    if any(r["count"] and not r["form"] for r in own):
        raise cad.CadError("Устраните неопределённые или повторные штампы перед вставкой ведомости.")
    lines = [_line(r) for r in own if r["form"]]
    if not 1 <= len(lines) <= 500:
        raise cad.CadError("Для ведомости требуется от 1 до 500 листов со штампами.")
    for row in lines:
        row["note"] = previous.get(row["handle"], {}).get("note", "")
    kept = {r["handle"] for r in lines}
    if any(row["note"] and row["handle"] not in kept for row in old):
        raise cad.CadError("В удаляемой строке есть примечание. Сохраните его отдельно и очистите ячейку.")
    return dict(rows=lines, previous=old, table=link["id"] if link else "",
                review=_digest([data["layoutTarget"], link, lines]), changed=lines != old)


def plan(doc, data, objects, raw, stamp, *, write=False):
    result = prepare(data, raw)
    if write:
        if not result["changed"] or result["review"] != raw.get("review") or raw.get("confirm") is not True:
            raise cad.CadError(STALE)
        cad._check_bulk_document(doc, data["document"])
        old = None
        if result["table"]:
            old = doc.HandleToObject(result["table"])
            cad._check_layer(doc, old)
            check = inspect(old)
            if (not check or check["damaged"] or check["rows"] != result["previous"]
                    or old.RegenerateTableSuppressed or abs(float(old.Rotation)) > 1e-8):
                raise cad.CadError(STALE)
            for row in range(old.Rows):
                for col in range(1 if row == 0 else old.Columns):
                    cad.require_plain_cell(old, row, col)
        cad.insert_register(data["document"], data["layoutTarget"], stamp=stamp,
                            linked=result["rows"], existing=old, source=doc)
    return result
