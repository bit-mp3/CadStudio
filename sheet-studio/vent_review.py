"""Read-only network checks. Only explicit navigation changes the model view."""

import math
import secrets
import time

import autocad
import ventilation
from autocad import CadError
from vent_rules import analyze
from vent_scan import capture, wall_layers


def _model(doc, expected):
    if doc.GetVariable("TILEMODE") != 1:
        raise CadError("Перейди на вкладку «Модель». Проверка не меняет видовые экраны листа.")
    return ventilation._check_document(doc, expected)


def layers(raw):
    expected = raw.get("document")
    with ventilation._document(expected) as doc:
        _model(doc, expected)
        names = wall_layers(doc)
        _model(doc, expected)
        return {"document": expected, "layers": names}


def _settings(raw):
    scope = raw.get("scope", "network")
    if scope not in ("network", "selection"):
        raise ValueError("Выбери готовую вентиляцию или выделенные оси.")
    wall = raw.get("wallLayer", "")
    if not isinstance(wall, str) or len(wall) > 255 or any(ord(c)<32 for c in wall):
        raise ValueError("Выбери слой стен из списка.")
    tolerance = raw.get("tolerance", 20)
    if type(tolerance) not in (int, float) or not 1 <= tolerance <= 100:
        raise ValueError("Укажи размер зазора от 1 до 100 мм.")
    ends = raw.get("openEnds", False)
    if type(ends) is not bool:
        raise ValueError("Проверь настройку свободных концов.")
    return scope, wall, tolerance, ends


def _identity(doc):
    return str(doc.HWND), doc.FullName, doc.GetVariable("CVPORT")


def scan(app, raw):
    scope, wall, tolerance, ends = _settings(raw)
    expected = raw.get("document")
    with ventilation._document(expected) as doc:
        unit = _model(doc, expected)
        identity = _identity(doc)
        snapshot = capture(doc, scope, wall)
        if _model(doc, expected) != unit or _identity(doc) != identity:
            raise CadError("Вид или чертёж изменился. Повтори проверку.")
    paths, walls = snapshot["paths"], snapshot["walls"]
    if not paths:
        raise CadError("Не нашёл осей для проверки. Выдели их в модели и выбери «Выделенные оси».")
    warnings = list(snapshot.get("warnings", []))
    if unit == 0:
        warnings.append("Единицы не заданы. За 1 мм принята одна единица модели.")
    issues = analyze(paths, walls, snapshot.get("anchors", []), tolerance, open_ends=ends)
    order = {"gap":0, "overlap":1, "height":2, "wall":3, "open":4}
    issues.sort(key=lambda i: (order[i["kind"]], i["system"], -i["distance"], i["point"]))
    # Keep only verified result coordinates in memory. Navigation does not accept
    # arbitrary points, handles, API calls or commands from the WebView.
    now = time.monotonic()
    report = secrets.token_urlsafe(16)
    recent = {k:v for k,v in getattr(app,"route_checks",{}).items() if now - v["time"] < 1800}
    while len(recent) >= 6:
        recent.pop(next(iter(recent)))
    recent[report] = dict(time=now, identity=identity, units=unit, issues=issues, previous=0)
    app.route_checks = recent
    return dict(document=expected, report=report, issues=issues, paths=paths, walls=walls,
                warnings=warnings, segments=sum(len(p["points"])-1 for p in paths))


def locate(app, raw):
    token = raw.get("report")
    entry = getattr(app,"route_checks",{}).get(token) if isinstance(token,str) else None
    if not entry or time.monotonic() - entry["time"] >= 1800:
        raise CadError("Результаты устарели. Нажми «Проверить» ещё раз.")
    expected = raw.get("document")
    if expected != entry["identity"][0]:
        raise CadError("Перейди к проверенному чертежу и повтори проверку.")
    previous = raw.get("previous", False)
    index = raw.get("index")
    if type(previous) is not bool or (previous and not entry["previous"]):
        raise CadError("Сначала покажи замечание на плане.")
    if not previous and (type(index) is not int or not 0 <= index < len(entry["issues"])):
        raise ValueError("Выбери замечание из списка.")
    with ventilation._document(expected) as doc:
        if _model(doc, expected) != entry["units"] or _identity(doc) != entry["identity"]:
            raise CadError("Чертёж или вид изменился. Повтори проверку.")
        if previous:
            doc.Application.ZoomPrevious()
            entry["previous"] -= 1
        else:
            issue = entry["issues"][index]
            for handle in issue["handles"]:
                try:
                    obj = doc.HandleToObject(handle)
                    if obj.Handle.casefold() != handle.casefold():
                        raise ValueError()
                except Exception as exc:
                    raise CadError("Объект изменился или удалён. Повтори проверку.") from exc
            point = issue["point"]
            if len(point)!=3 or not all(math.isfinite(x) for x in point):
                raise CadError("Не удалось определить место на плане.")
            extent = min(8000.0, max(500.0, 3.0*issue.get("distance",0)))
            _model(doc, expected)
            doc.Application.ZoomCenter(autocad.array(point), extent)
            entry["previous"] = min(10, entry["previous"]+1)
    return {"canReturn": bool(entry["previous"])}
