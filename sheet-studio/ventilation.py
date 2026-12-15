"""Model-space duct outlines and labels on straight axes and open runs, in mm."""

import hashlib
import json
import math
from contextlib import contextmanager
from decimal import Decimal

import autocad
import duct_path
import geometry_tools
import tgv_layers
import tgv_style
from autocad import CadError


MAX_AXES = 200
ALIGN_BOTTOM_CENTER = 13


@contextmanager
def _document(expected):
    if not isinstance(expected, str) or not expected:
        raise CadError("Обнови подключение к чертежу AutoCAD.")
    try:
        with autocad.document() as doc:
            yield doc
    except CadError:
        raise
    except Exception as error:
        raise CadError("Не удалось прочитать данные AutoCAD. Проверь чертёж и выделение.") from error


def _check_document(doc, expected):
    app = getattr(doc, "Application", None)
    if str(doc.HWND) != expected or app is not None and str(app.ActiveDocument.HWND) != expected:
        raise CadError("Чертёж изменился. Считай выделение заново.")
    if doc.GetVariable("CVPORT") <= 1:
        raise CadError("Выдели оси воздуховодов в пространстве модели.")
    units = doc.GetVariable("INSUNITS")
    if units not in (0, 4):
        raise CadError("Размеры воздуховодов заданы в миллиметрах. Проверь единицы чертежа.")
    return units


def _axis(item, budget=MAX_AXES):
    if budget < 1:
        raise CadError(f"В одном выделении допускается до {MAX_AXES} прямых звеньев.")
    kind = item.ObjectName
    if kind == "AcDbLine":
        start, end = tuple(item.StartPoint), tuple(item.EndPoint)
        if (len(start) != 3 or len(end) != 3 or not all(math.isfinite(x) for x in start + end)
                or not math.isclose(start[2], end[2], rel_tol=0, abs_tol=1e-8)):
            raise CadError("У каждого отрезка обе точки должны быть на одной отметке Z.")
        points = (start, end)
    elif kind == "AcDbPolyline":
        if item.Closed:
            raise CadError("Для трассы воздуховода выдели открытую полилинию.")
        normal = tuple(item.Normal)
        if len(normal) != 3 or not math.dist(normal, (0, 0, 1)) <= 1e-10:
            raise CadError("Полилиния должна лежать в плоскости XY с нормалью по положительной оси Z.")
        xy, z = tuple(item.Coordinates), item.Elevation
        if len(xy) < 4 or len(xy) % 2 or not math.isfinite(z) or not all(map(math.isfinite, xy)):
            raise CadError("Проверь вершины и отметку полилинии.")
        if len(xy) // 2 - 1 > budget:
            raise CadError(f"В одном выделении допускается до {MAX_AXES} прямых звеньев.")
        points = tuple((x, y, z) for x, y in zip(xy[::2], xy[1::2]))
        if points[0] == points[-1]:
            raise CadError("Начало и конец трассы должны различаться.")
        if any(item.GetBulge(i) != 0 for i in range(len(points) - 1)):
            raise CadError("Выдели полилинию без дуг. Круговые отводы будут построены автоматически.")
    else:
        raise CadError("Выдели только отрезки и открытые полилинии в пространстве модели.")
    return item.Handle, kind, points


def _snapshot(doc, expected, handles=None):
    units = _check_document(doc, expected)
    count = doc.PickfirstSelectionSet.Count
    if not 1 <= count <= MAX_AXES:
        raise CadError(f"Выдели оси воздуховодов в модели. Допускается от 1 до {MAX_AXES} прямых звеньев.")
    selected = geometry_tools.checked_selection(doc, expected, handles)
    if handles:
        # Joined segments inherit the direction of the first previewed axis.
        order = {handle: index for index, handle in enumerate(handles)}
        selected = sorted(selected, key=lambda item: order[item.Handle])
    if len(selected) != count:
        raise CadError("Выдели только оси в пространстве модели.")
    return _snapshot_items(expected, units, selected)


def _snapshot_items(expected, units, selected):
    """Hash the same geometry for current selections and previously captured axes."""
    count = len(selected)
    axes = []
    length = 0.0
    segments = 0
    for item in selected:
        axis = _axis(item, MAX_AXES - segments)
        points = axis[2]
        for start, end in zip(points, points[1:]):
            distance = math.hypot(end[0] - start[0], end[1] - start[1])
            length += distance
            if not math.isfinite(length) or distance <= 1e-8:
                raise CadError("Обнаружен участок с нулевой или недопустимой длиной.")
        segments += len(points) - 1
        axes.append(axis)
    ids = [axis[0] for axis in axes]
    if len(set(ids)) != count:
        raise CadError("Оси в выделении повторяются. Выдели их заново.")
    # Keep the original line hash while also covering every polyline vertex.
    geometry = [(h, *pts) if kind == "AcDbLine" else (h, kind, *pts) for h, kind, pts in axes]
    key = json.dumps([expected, units, sorted(geometry)], separators=(",", ":")).encode("ascii")
    snapshot = {"document": expected, "handles": ids, "length": length, "count": segments,
                "geometry": hashlib.sha256(key).hexdigest()}
    if any(kind == "AcDbPolyline" for _, kind, _ in axes):
        snapshot["routes"] = count
    return snapshot, axes, selected


def context(expected: str, *, preview=False):
    with _document(expected) as doc:
        result, axes, selected = _snapshot(doc, expected)
        result.update(tgv_layers.selected_air(getattr(obj, "Layer", "") for obj in selected))
        if preview:
            result["paths"] = [axis[2] for axis in axes]
            import axon_selection
            connected = axon_selection.connected_axes(doc,selected,axes,result)
            if connected:
                result["axon"] = connected
                result["guideGeometry"] = connected["geometry"]
        _check_document(doc, expected)
        return result


def checked_paths(paths):
    if not isinstance(paths,list) or not 1 <= len(paths) <= MAX_AXES:
        raise CadError("Считай оси в модели.")
    if any(not isinstance(path,list) or len(path)<2 for path in paths) or sum(len(path)-1 for path in paths)>MAX_AXES:
        raise CadError("Проверь число звеньев на трассе.")
    if any(not isinstance(p,list) or len(p)!=3 or any(type(c) not in (int,float) or not -1e15<c<1e15 for c in p)
           for path in paths for p in path):
        raise CadError("Проверь координаты трассы.")
    return paths


def preview(raw):
    """Preview only. Draw always reads and hashes the actual selected axes again."""
    paths = checked_paths(raw.get("paths"))
    axes = [(str(index),None,tuple(map(tuple,path))) for index,path in enumerate(paths)]
    if type(raw.get("width")) is not int:
        raise CadError("Укажи ширину в целых мм.")
    return tgv_style.plan(axes,raw)


def _options(raw):
    if not isinstance(raw, dict):
        raise CadError("Проверь параметры воздуховода.")
    handles = raw.get("handles")
    if (not isinstance(raw.get("document"), str) or not isinstance(raw.get("geometry"), str)
            or not isinstance(handles, list) or not 1 <= len(handles) <= MAX_AXES
            or not all(isinstance(h, str) and h for h in handles) or len(set(handles)) != len(handles)):
        raise CadError("Считай выделенные оси заново.")
    mode, shape = raw.get("mode"), raw.get("shape")
    width, height = raw.get("width"), raw.get("height")
    if mode not in ("label", "outline", "both") or shape not in ("round", "rect"):
        raise CadError("Выбери сечение и способ построения.")
    if (type(width) is not int or type(height) is not int or width <= 0
            or (height != 0 if shape == "round" else height <= 0)):
        raise CadError("Укажи целые размеры сечения в миллиметрах.")
    half = geometry_tools.number(width, "Ширина", positive=True) / 2
    if mode == "outline" and raw.get("flow") is None:
        return mode, half, 0, ""
    flow = geometry_tools.number(raw.get("flow"), "Расход", positive=True)
    text_height = geometry_tools.number(raw.get("textHeight"), "Высота текста", positive=True)
    system = raw.get("system")
    if (not isinstance(system, str) or not system.isprintable() or not 1 <= len(system.strip()) <= 32
            or "%%" in system or "%<" in system):
        raise CadError("Введи марку системы до 32 символов без кодов AutoCAD.")
    dimensions = f"Ø{width}" if shape == "round" else f"{width}×{height}"
    rate = format(Decimal(str(flow)), "f")
    if "." in rate:
        rate = rate.rstrip("0").rstrip(".")
    label = f"{system.strip()}  {dimensions}  {rate.replace('.', ',')} м³/ч"
    if len(label) > 255:
        raise CadError("Текст марки слишком длинный. Проверь размеры и расход.")
    return mode, half, text_height, label


def _segment(space, created, start, end, mode, half, text_height, label, fonts):
    dx, dy = end[0] - start[0], end[1] - start[1]
    # A reversed axis must leave the label on the same side and readable.
    if dx < 0 or (dx == 0 and dy < 0):
        dx, dy = -dx, -dy
    length = math.hypot(dx, dy)
    nx, ny = -dy / length, dx / length

    def offset(point, distance):
        return autocad.array((point[0] + nx * distance, point[1] + ny * distance, point[2]))

    if mode != "label":
        for side in (-half, half):
            created.append(space.AddLine(offset(start, side), offset(end, side)))
    if mode != "outline":
        point = offset(geometry_tools.mid(start, end), half + text_height * .5)
        text = space.AddText(label, point, text_height)
        created.append(text)
        fonts.set_entity(text, label)
        text.Alignment = ALIGN_BOTTOM_CENTER
        text.Rotation = math.atan2(dy, dx) % math.tau
        text.TextAlignmentPoint = point
        text.Update()


def _layer(doc):
    layer = doc.ActiveLayer
    if doc.ReadOnly or layer.Lock or getattr(layer, "Freeze", False) or not getattr(layer, "LayerOn", True):
        raise CadError("Проверь доступ к чертежу. Текущий слой должен быть видимым и разблокированным.")
    return getattr(layer, "Name", None)


def _plan(axes, width, radius):
    plans, bends, length = [], 0, 0.0
    seen = set()
    for handle, kind, points in axes:
        key = min(points, points[::-1])
        if key in seen:
            raise CadError("Две оси совпадают. Оставь в выделении одну из них.")
        seen.add(key)
        if kind == "AcDbLine":
            plans.append((points, None))
            length += math.dist(points[0][:2], points[1][:2])
            continue
        try:
            path = duct_path.build(points, width, radius)
        except ValueError as error:
            raise CadError(f"Полилиния {handle}. {error}") from error
        bends += path["bends"]
        length += path["length"]
        plans.append((path["label"], path))
    return plans, bends, length


def draw(raw: dict):
    import vent_blocks

    mode, half, text_height, label = _options(raw)
    air = raw.get("air", "exhaust")
    tgv_layers.system(air)
    expected = raw["document"]
    with _document(expected) as doc:
        snapshot, axes, selected = _snapshot(doc, expected, raw["handles"])
        if snapshot["geometry"] != raw["geometry"]:
            raise CadError("Геометрия осей изменилась. Считай выделение заново.")
        if "guideGeometry" in raw:
            import axon_selection
            connected = axon_selection.connected_axes(doc, selected, axes, snapshot)
            if not connected or connected["geometry"] != raw["guideGeometry"]:
                raise CadError("Изменилась привязка к вентблоку. Считай оси заново.")
            if mode != "label":
                settings = raw.get("tgv") or {}
                if raw["width"] > 300:
                    raise CadError("Для грани вентблока шириной 300 мм выбери канал до 300 мм.")
                if (not isinstance(settings, dict) or settings.get("unit")
                        or settings.get("ends") in ("start", "both")):
                    raise CadError("В начале осей уже стоит вентблок. Оставь окончания только в конце.")
        layer = _layer(doc)
        if raw.get("style","plain") not in ("plain","tgv"):
            raise CadError("Выбери оформление воздуховода.")
        tgv = tgv_style.plan(axes,raw) if raw.get("style")=="tgv" and mode!="label" else None
        refs = tgv.get("blockRefs", ()) if tgv else ()
        vent_blocks.check_references(doc, refs)
        if tgv:
            bends, length = tgv["bends"], tgv["length"]
            plans = []
        else:
            plans, bends, length = _plan(axes, raw["width"], raw.get("radius"))
        space = doc.ModelSpace
        created, resources = [], []
        units = _check_document(doc, expected)
        try:
            doc.StartUndoMark()
        except Exception as error:
            raise CadError("Не удалось начать группу отмены. Объекты не созданы.") from error
        try:
            fonts = autocad.DrawingFonts(doc)
            layers = tgv_layers.ensure(doc, resources, air, axes=bool(tgv))
            if tgv:
                tgv_style.emit(space,tgv,layers,created)
                vent_blocks.emit_references(doc, space, refs, layers.outline, created)
                if mode=="both":
                    for run in tgv["labels"]:
                        _segment(space, created, *run, "label", half, text_height, label, fonts)
                        created[-1].Layer = layers[0]
            for run, path in plans:
                if path is None:
                    _segment(space, created, *run, mode, half, text_height, label, fonts)
                    continue
                if mode != "label":
                    for a, b in path["lines"]:
                        created.append(space.AddLine(autocad.array(a), autocad.array(b)))
                    for center, radius, first, last in path["arcs"]:
                        created.append(space.AddArc(autocad.array(center), radius, first, last))
                if mode != "outline":
                    _segment(space, created, *run, "label", half, text_height, label, fonts)
            if not tgv:
                for item in created:
                    item.Layer = layers.outline
            _check_document(doc, expected)
            doc.Regen(1)
            # Creation can clear PICKFIRST. Verify the original entities directly.
            if any(_axis(item) != axis for item, axis in zip(selected, axes)):
                raise CadError("Во время построения изменились оси. Считай выделение заново.")
            if _layer(doc) != layer:
                raise CadError("Во время построения изменился текущий слой. Повтори построение.")
            if _check_document(doc, expected) != units:
                raise CadError("Во время построения изменились единицы чертежа.")
            vent_blocks.check_references(doc, refs)
            doc.EndUndoMark()
        except Exception as error:
            failed = False
            for entity in reversed(resources+created):
                try:
                    entity.Delete()
                except Exception:
                    failed = True
            try:
                doc.EndUndoMark()
            except Exception:
                failed = True
            if failed:
                raise CadError("Не удалось подтвердить полный откат. Проверь построенные объекты.") from error
            if isinstance(error, CadError):
                raise
            raise CadError("Не удалось завершить построение. Созданные объекты удалены.") from error
        result = {"count": snapshot["count"], "created": len(created), "length": length, "label": label}
        if "routes" in snapshot:
            result.update(routes=snapshot["routes"], bends=bends)
        if tgv:
            result.update(style="tgv",bends=bends,tees=tgv["tees"],ends=len(tgv["ends"]),
                          units=len(tgv["units"]),hidden=0)
            if tgv["units"]:
                result["anchorPoint"] = tgv["units"][0][0]
        return result
