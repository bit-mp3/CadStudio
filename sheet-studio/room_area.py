"""Read one room from model space and place an editable area label."""
import hashlib
import json
import math
import uuid
from decimal import Decimal, ROUND_HALF_UP

import autocad
from autocad import CadError
from geometry_tools import checked_selection, select_preserving_pickfirst
import room_geometry
import ventilation

EPS = 1e-5
ROOM_LAYER = "СЛУЖЕБНЫЙ_ПЛОЩАДИ_В_ЧИСТОТЕ"
_OPEN = "Граница не замкнута или есть лишняя линия. Выбери только стены одной комнаты."
_FIT = "Подпись выходит за границу комнаты. Уменьши высоту текста или выбери одну площадь."


def _hash(value):
    return hashlib.sha256(json.dumps(value, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def _check(doc, expected):
    if str(doc.HWND) != expected or str(getattr(doc, "Application", None) and
            doc.Application.ActiveDocument.HWND or doc.HWND) != expected:
        raise CadError("Текущий чертёж сменился. Считай комнату заново.")
    if doc.GetVariable("CVPORT") <= 1:
        raise CadError("Перейди в модель и выдели контур комнаты.")
    units = doc.GetVariable("INSUNITS")
    if units not in (0, 4):
        raise CadError("Для расчёта площади нужен план в миллиметрах.")
    return units


def _cross(a, b):
    return a[0]*b[1] - a[1]*b[0]


def _sub(a, b):
    return a[0]-b[0], a[1]-b[1]


def _four_lines(parts):
    # Four grid lines may extend beyond the actual corners of the room.
    corners = [[] for _ in parts]
    for i, (a, b) in enumerate(parts):
        u = _sub(b, a)
        for j, (c, d) in enumerate(parts[:i]):
            v, w = _sub(d, c), _sub(c, a)
            det = _cross(u, v)
            if abs(det) < 1e-10*math.hypot(*u)*math.hypot(*v):
                continue
            t, s = _cross(w, v)/det, _cross(w, u)/det
            if -1e-10 <= t <= 1+1e-10 and -1e-10 <= s <= 1+1e-10:
                p = (a[0]+t*u[0], a[1]+t*u[1])
                corners[i].append(p)
                corners[j].append(p)
    if all(len(row) == 2 for row in corners):
        return corners
    raise CadError(_OPEN)


def _rings(parts, trimmed=None, *, allow_trim=True):
    """Consume endpoint loops first. Only the four leftover grid lines may overshoot."""
    if any(math.dist(a, b) <= EPS for a,b in parts):
        raise CadError("В границе есть отрезок нулевой длины.")
    left, loose = list(parts), []
    while left:
        trail = [left.pop(0)]
        path = list(trail[0])
        while math.dist(path[-1], path[0]) > EPS:
            hits = [(i, piece[1-side]) for i,piece in enumerate(left)
                    for side,p in enumerate(piece) if math.dist(p,path[-1]) <= EPS]
            if not hits:
                loose.extend(trail)
                break
            if len(hits) > 1:
                raise CadError(_OPEN)
            i, p = hits[0]
            trail.append(left.pop(i))
            path.append(p)
        else:
            yield path[:-1]
    if loose:
        if not allow_trim or len(loose) != 4:
            raise CadError(_OPEN)
        corners = _four_lines(loose)
        if trimmed is not None:
            trimmed.append(True)
        yield from _rings(corners, allow_trim=False)


def _read_items(items, trimmed=None):
    closed, parts, z = [], [], None
    for obj in items:
        if obj.ObjectName == "AcDbPolyline":
            if math.dist(obj.Normal, (0,0,1)) > EPS:
                raise CadError("Нужна горизонтальная полилиния в плоскости XY.")
            coords = tuple(obj.Coordinates)
            count = len(coords)//2
            if not 2 <= count <= 513 or len(coords) != 2*count:
                raise CadError("Проверь число вершин полилинии.")
            if any(abs(obj.GetBulge(i)) > 1e-10 for i in range(count if obj.Closed else count-1)):
                raise CadError("У границы есть дуги. Нужен прямолинейный контур.")
            points = list(zip(coords[::2], coords[1::2]))
            height = obj.Elevation
            if obj.Closed or math.dist(points[0],points[-1]) <= EPS:
                closed.append(points[:-1] if math.dist(points[0],points[-1]) <= EPS else points)
            else:
                parts.extend(zip(points,points[1:]))
        elif obj.ObjectName == "AcDbLine":
            a, b = tuple(obj.StartPoint), tuple(obj.EndPoint)
            height = a[2]
            if abs(b[2]-height) > EPS:
                raise CadError("Выбери отрезки на одной отметке.")
            parts.append((a[:2],b[:2]))
        else:
            raise CadError("Выбери полилинию или отрезки по границе комнаты без текста и блоков.")
        if len(closed) > 2 or len(parts) > 1024:
            raise CadError("Выбери границы одной комнаты.")
        if not math.isfinite(height) or (z is not None and abs(z-height)>EPS):
            raise CadError("Выбери контуры на одной отметке.")
        z = height
    closed.extend(_rings(parts, trimmed))
    if len(closed) not in (1,2):
        raise CadError("Выбери один контур или два вложенных контура одной комнаты.")
    return [[list(p) for p in ring] for ring in closed], z


def _text_point(text):
    if text.ObjectName == "AcDbText" and getattr(text,"Alignment",0) not in (0,3,5):
        point = text.TextAlignmentPoint
    else:
        point = text.InsertionPoint
    if len(point) != 3 or not all(map(math.isfinite,point)):
        raise CadError("Проверь положение подписи комнаты.")
    return list(point)


def _boundaries(doc):
    """Use a native layer filter in AutoCAD. DBX only exposes ModelSpace."""
    layer = autocad.get_item(doc.Layers, ROOM_LAYER)
    if layer is None or layer.Name != ROOM_LAYER:
        raise CadError("Нет слоя чистовых границ. Выбери замкнутую полилинию или отрезки.")
    space = doc.ModelSpace
    sets = getattr(doc, "SelectionSets", None)
    if sets is not None and not getattr(layer, "Freeze",False):
        import pythoncom
        import pywintypes
        group = None
        try:
            group = sets.Add("CST_ROOM_" + uuid.uuid4().hex)
            # Missing truncates the optional argument list in late-bound
            # pywin32 calls. Pass explicit points so AutoCAD receives both filters.
            select_preserving_pickfirst(doc, group, 5, None, None,
                         autocad.array((0,8),pythoncom.VT_I2),
                         autocad.array(("LWPOLYLINE",ROOM_LAYER),pythoncom.VT_VARIANT))
            owner = space.ObjectID
            matches = [item for item in autocad.entities(group)
                       if item.OwnerID == owner and item.Layer == ROOM_LAYER
                       and item.ObjectName == "AcDbPolyline"]
            if matches:
                return matches
        except (pywintypes.com_error, TypeError, AttributeError):
            # Some ActiveX hosts can't marshal a filtered Select call.
            pass
        finally:
            # Drop this temporary selection, never erase its drawing entities.
            if group is not None:
                group.Delete()
    return (obj for obj in (space.Item(i) for i in range(space.Count))
            if obj.ObjectName == "AcDbPolyline" and obj.Layer == ROOM_LAYER)


def _boundary_for_text(doc, point):
    """Choose one unambiguous measured contour. Never use a printed area as input."""
    x,y,z = point
    found = None
    for obj in _boundaries(doc):
        if not obj.Closed or abs(obj.Elevation-z) > EPS:
            continue
        coords = tuple(obj.Coordinates)
        if (len(coords)<6 or not min(coords[::2]) < x < max(coords[::2])
                or not min(coords[1::2]) < y < max(coords[1::2])):
            continue
        rings, _ = _read_items([obj])
        path = rings[0]
        if (not any(lo < x < hi for lo,hi in room_geometry._spans(path,y))
                or any(room_geometry._clearance((x,y),a,b)<=EPS for a,b in room_geometry._edges(path))):
            continue
        if found is not None:
            raise CadError("Подпись попала в несколько комнат. Выбери сам контур.")
        found = obj
    if found is None:
        raise CadError("Под подписью нет чистовой границы. Выбери контур комнаты.")
    return found


def _snapshot(doc, expected, handles=None, *, pinned=False):
    units = _check(doc, expected)
    n = len(handles) if pinned and isinstance(handles,list) else doc.PickfirstSelectionSet.Count
    if not 1 <= n <= 1024:
        raise CadError("Выдели в модели границу комнаты или четыре пересекающиеся оси.")
    if pinned:
        if not isinstance(handles,list) or not handles:
            raise CadError("Обновите границы помещений.")
        try:
            items=[doc.HandleToObject(h) for h in handles]
            owner=doc.ModelSpace.ObjectID
            if any(item.Handle!=h or item.OwnerID!=owner for item,h in zip(items,handles)):
                raise CadError("Объекты больше не находятся в модели.")
        except Exception as error:
            raise CadError("Исходные границы изменились. Считайте помещения заново.") from error
    else:
        items = checked_selection(doc, expected, handles)
    if len(items) != n:
        raise CadError("Выдели границу только в модели.")
    items.sort(key=lambda i:int(i.Handle,16))
    base = dict(document=expected, handles=[o.Handle for o in items], units=units)
    if n == 1 and items[0].ObjectName in ("AcDbText","AcDbMText"):
        point = _text_point(items[0])
        boundary = _boundary_for_text(doc,point)
        base.update(boundaryHandle=boundary.Handle,textPoint=point)
        items = [boundary]
    trimmed = []
    rings, z = _read_items(items, trimmed)
    mode = "pair" if len(rings)==2 else "axes" if trimmed else "inside"
    base.update(rings=rings,z=z,suggestedMode=mode)
    if _check(doc, expected) != units:
        raise CadError("Изменились единицы чертежа.")
    base["geometry"] = _hash(base)
    return base, items


def capture(expected):
    with ventilation._document(expected) as doc:
        data, _ = _snapshot(doc,expected)
        return data


def format_area(area, digits):
    return str(Decimal(str(area)).quantize(Decimal(1).scaleb(-digits),
                                            rounding=ROUND_HALF_UP)).replace(".", ",")


def preview(raw):
    base = raw.get("base")
    if not isinstance(base, dict) or not isinstance(base.get("rings"),list) or len(base["rings"]) not in (1,2):
        raise CadError("Считай границу комнаты.")
    rings = base["rings"]
    mode = "pair" if len(rings)==2 else raw.get("mode",base.get("suggestedMode","inside"))
    if len(rings)==1 and mode not in ("inside","axes"):
        raise CadError("Выбери тип границы.")
    thickness = 0 if mode=="pair" else raw.get("thickness",0)
    try:
        result = room_geometry.measure(rings[0], mode, thickness, rings[1] if mode=="pair" else None,
                                       exterior=raw.get("exterior"))
    except ValueError as exc:
        raise CadError(str(exc)) from exc
    digits, height = raw.get("digits",2), raw.get("height",125)
    if type(digits) is not int or not 0 <= digits <= 3:
        raise CadError("Выбери от 0 до 3 знаков после запятой.")
    if type(height) not in (float,int) or not 0.1 <= height <= 10000:
        raise CadError("Задай высоту текста от 0,1 до 10 000 мм.")
    target = raw.get("target", "axes" if mode=="axes" else "inside")
    targets = {"inside":["inside"], "axes":["axes"], "both":["inside","axes"]}
    if "thermal" in result:
        targets.update(thermal=["thermal"], heatPair=["inside","thermal"])
    if not isinstance(target,str) or target not in targets:
        raise CadError("Проверь вид подписи.")
    suffix = " м²" if raw.get("units",True) is True else ""
    rows = []
    for key, title in (("inside", "Внутри"),("axes","По осям"),("thermal","Теплопотери")):
        if key in targets[target] and result[key] is not None:
            prefix = title+"  " if len(targets[target])>1 else ""
            rows.append(prefix+format_area(result[key],digits)+suffix)
    if len(rows) != len(targets[target]):
        rows = []
    result.update(rows=rows, height=height, underline=raw.get("underline",True) is True,
                  mode=mode, geometry=base.get("geometry"))
    result["digest"] = _hash(result)
    return result


def _check_box(path, low, high):
    a,b = low[:2]
    c,d = high[:2]
    if not (a<c and b<d and all(map(math.isfinite,(a,b,c,d)))):
        raise CadError("Не удалось измерить габариты подписи.")
    if not room_geometry._nested([(a,b),(c,b),(c,d),(a,d)],path):
        raise CadError(_FIT)


def _placements(shape):
    """Reject clearly oversized labels before CAD writes. The real font is checked later."""
    x,y = shape["point"]
    h = shape["height"]
    path = shape["insidePath"] or shape["axesPath"]
    rows = []
    for i, row in enumerate(shape["rows"]):
        cy = y+((len(shape["rows"])-1)*.5-i)*h*1.85
        half = h*.5*sum(.25 if c in " ,." else .5 for c in row)
        _check_box(path,(x-half,cy-h*.5),(x+half,cy+h*.5))
        label = "%%u"+row+"%%u" if shape["underline"] and i==0 else row
        rows.append((x,cy,label))
    return rows


def insert(raw):
    expected, base = raw.get("document"), raw.get("base")
    if not isinstance(base,dict) or expected!=base.get("document"):
        raise CadError("Сменился чертёж. Считай контур заново.")
    handles = base.get("handles")
    if not isinstance(handles,list) or not handles or not all(isinstance(s,str) for s in handles):
        raise CadError("Считай границу заново.")
    with ventilation._document(expected) as doc:
        actual, items = _snapshot(doc, expected, handles)
        if actual["geometry"]!=base.get("geometry"):
            raise CadError("Контуры изменились. Считай их заново.")
        shape = preview(dict(raw,base=actual))
        if not shape["rows"] or raw.get("digest")!=shape["digest"]:
            raise CadError("Обнови расчёт и проверь подпись.")
        layer = ventilation._layer(doc)
        rows = _placements(shape)
        created = []
        doc.StartUndoMark()
        try:
            fonts = autocad.DrawingFonts(doc)
            previous_bottom = math.inf
            for x,y,label in rows:
                point = autocad.array((x,y,actual["z"]))
                text = doc.ModelSpace.AddText(label,point,shape["height"])
                created.append(text)
                fonts.set_entity(text, label)
                text.Alignment = 10
                text.TextAlignmentPoint = point
                text.Update()
                low,high = text.GetBoundingBox()
                _check_box(shape["insidePath"] or shape["axesPath"],low,high)
                if high[1] >= previous_bottom:
                    raise CadError("Строки подписи пересекаются. Проверь текстовый стиль.")
                previous_bottom = low[1]
            if (_check(doc,expected)!=actual["units"] or ventilation._layer(doc)!=layer
                    or _read_items(items)!=(actual["rings"],actual["z"])
                    or ("boundaryHandle" in actual and items[0].Layer != ROOM_LAYER)):
                raise CadError("Изменился исходный контур или слой. Повтори расчёт.")
            doc.EndUndoMark()
        except Exception as error:
            failed = False
            for obj in reversed(created):
                try:
                    obj.Delete()
                except Exception:
                    failed = True
            try:
                doc.EndUndoMark()
            except Exception:
                failed = True
            if failed:
                raise CadError("Проверь подпись. Не удалось завершить отмену.") from error
            if isinstance(error,CadError):
                raise
            raise CadError("Не удалось поставить подпись. Проверь текстовый стиль.") from error
        return dict(created=len(created),layer=layer,rows=shape["rows"])

