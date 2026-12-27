"""Apply geometry tools to the current AutoCAD selection without CAD prompts."""

import math
import autocad
import re
from collections import Counter

from autocad import CadError, array, document


LABELS = {
    "AcDbLine": "Отрезки",
    "AcDbCircle": "Окружности",
    "AcDbArc": "Дуги",
    "AcDbEllipse": "Эллипсы",
    "AcDbPolyline": "Полилинии",
    "AcDb2dPolyline": "Двумерные полилинии",
    "AcDb3dPolyline": "Трёхмерные полилинии",
    "AcDbSpline": "Сплайны",
    "AcDbHatch": "Штриховки",
    "AcDbRegion": "Области",
    "AcDbBlockReference": "Блоки",
    "AcDbText": "Текст",
    "AcDbMText": "Многострочный текст",
}
EDIT_TOOLS = {
    "CSTMULTIROTATE",
    "CSTMULTISCALE",
    "CSTSETZ",
    "CSTMULTIMIRROR",
    "CSTMULTIOFFSET",
}
MEASURE_TOOLS = {"CADSTUDIOLENGTH", "CSTTOTALAREA"}
OFFSET_SUPPORTED = {
    "AcDbLine", "AcDbCircle", "AcDbArc", "AcDbEllipse",
    "AcDbPolyline", "AcDb2dPolyline", "AcDbSpline", "AcDbXline",
}
PIVOTS = {
    "center": (1, 1),
    "lower-left": (0, 0), "lower-mid": (1, 0), "lower-right": (2, 0),
    "mid-left": (0, 1), "mid-right": (2, 1),
    "upper-left": (0, 2), "upper-mid": (1, 2), "upper-right": (2, 2),
}


def select_preserving_pickfirst(doc, group, *args):
    """AutoCAD 2027 drops the implied selection on SelectionSet.Select."""
    if autocad.is_nano():
        raise CadError("В nanoCAD считайте объекты напрямую из модели.")
    send = getattr(doc, "SendCommand", None)
    if not callable(send):
        return group.Select(*args)
    picked = doc.PickfirstSelectionSet
    handles = [picked.Item(i).Handle for i in range(picked.Count)]
    if any(not isinstance(h, str) or not re.fullmatch(r"[a-fA-F0-9]{1,16}", h) for h in handles):
        raise CadError("Не удалось проверить выделенные объекты.")
    try:
        group.Select(*args)
    finally:
        # Restore only a lost selection, never overwrite a new pick or send
        # input to another drawing or an active command.
        if handles and not doc.PickfirstSelectionSet.Count:
            if (doc.Application.ActiveDocument.HWND != doc.HWND or doc.GetVariable("CMDNAMES")
                    or doc.GetVariable("CVPORT") <= 1):
                raise CadError("Сменился чертёж или команда. Повтори выделение.")
            values = " ".join(f'"{h}"' for h in handles)
            send("((lambda (/ s h e) (setq s (ssadd)) (foreach h '(" + values +
                 ") (if (setq e (handent h)) (ssadd e s))) (sssetfirst nil s) (princ)))\n")
            restored = doc.PickfirstSelectionSet
            if sorted(restored.Item(i).Handle for i in range(restored.Count)) != sorted(handles):
                raise CadError("Не удалось восстановить выделение. Выбери объекты повторно.")


def checked_selection(doc, expected, handles=None):
    if expected is not None and str(expected) != str(doc.HWND):
        raise CadError("Текущий чертёж сменился. Считай выделение заново.")
    space = doc.ActiveLayout.Block if doc.GetVariable("CVPORT") == 1 else doc.ModelSpace
    owner = space.ObjectID
    picked = autocad.selection(doc)
    selected = []
    for index in range(picked.Count):
        item = picked.Item(index)
        if item.OwnerID == owner and item.ObjectName != "AcDbViewport":
            selected.append(item)
    if handles is not None and sorted(handles) != sorted(item.Handle for item in selected):
        raise CadError("Выделение изменилось. Считай объекты заново.")
    return selected


def inspect_selection(expected=None):
    with document() as doc:
        selected = checked_selection(doc, expected)
        counts = Counter(item.ObjectName for item in selected)
        return {
            "document": str(doc.HWND),
            "count": len(selected),
            "handles": [item.Handle for item in selected],
            "details": [
                {"type": kind, "label": LABELS.get(kind, kind), "count": count}
                for kind, count in counts.items()
            ],
        }


def number(value, label, positive=False):
    if isinstance(value, str):
        value = value.strip().replace(",", ".")
    try:
        if isinstance(value, bool):
            raise ValueError
        result = float(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise CadError(f"Введи число в поле «{label}».") from error
    if not math.isfinite(result):
        raise CadError(f"Введи конечное число в поле «{label}».")
    if positive and result <= 0:
        raise CadError(f"Значение поля «{label}» должно быть больше нуля.")
    return result


def offset_distances(values):
    if isinstance(values, str):
        values = re.split(r"[\s;]+", values.strip())
    if not isinstance(values, (tuple, list)) or not values:
        raise CadError("Введи расстояния смещения.")
    result = []
    current = 0.0
    for value in values:
        if isinstance(value, str) and value.startswith("="):
            current = number(value[1:], "Расстояния")
        else:
            current += number(value, "Расстояния")
        if not math.isfinite(current) or current == 0:
            raise CadError("Итоговое расстояние каждого смещения должно отличаться от нуля.")
        if current not in result:
            result.append(current)
    return result


def mid(low, high):
    return tuple(a / 2 + b / 2 for a, b in zip(low, high))


def base_point(item, pivot):
    if pivot == "insert":
        try:
            return tuple(item.InsertionPoint)
        except Exception:
            pivot = "center"
    low, high = item.GetBoundingBox()
    center = mid(low, high)
    points = (low, center, high)
    x, y = PIVOTS[pivot]
    return points[x][0], points[y][1], center[2]


def rotate(item, point, angle):
    x, y, z = point
    item.Rotate3D(array(point), array((x, y, z + 1)), angle)


def move_z(item, distance):
    item.Move(array((0.0, 0.0, 0.0)), array((0.0, 0.0, distance)))


def writable_items(doc, selected):
    locks = {}
    for item in selected:
        layer = item.Layer
        if layer not in locks:
            locks[layer] = bool(doc.Layers.Item(layer).Lock)
        if not locks[layer]:
            yield item


def edit_parameters(command, options):
    pivot = options.get("pivot", "center")
    if pivot not in PIVOTS and pivot != "insert":
        raise CadError("Выбери базовую точку каждого объекта.")
    if command == "CSTMULTIROTATE":
        value = math.radians(math.remainder(number(options.get("angle"), "Угол"), 360))
    elif command == "CSTMULTISCALE":
        value = number(options.get("factor"), "Коэффициент", positive=True)
        if not math.isfinite(1 / value):
            raise CadError("Коэффициент выходит за диапазон масштабирования.")
    elif command == "CSTSETZ":
        value = number(options.get("elevation"), "Отметка Z")
        pivot = options.get("anchor", "min")
        if pivot not in ("min", "center", "max"):
            raise CadError("Выбери привязку по высоте.")
    elif command == "CSTMULTIMIRROR":
        value = options.get("axis", "vertical")
        if value not in ("vertical", "horizontal"):
            raise CadError("Выбери ось отражения.")
        if options.get("copy") is False:
            raise CadError("Выбери отражение с созданием копий.")
    else:
        value = offset_distances(options.get("distances"))
    return value, pivot


def edit_item(item, command, value, pivot, copy, rollback):
    if command == "CSTMULTIOFFSET":
        for distance in value:
            created = item.Offset(distance)
            for entity in created if isinstance(created, (list, tuple)) else (created,):
                rollback.append((entity.Delete, ()))
        return
    if command == "CSTSETZ":
        low, high = item.GetBoundingBox()
        z = {"min": low[2], "center": mid(low, high)[2], "max": high[2]}[pivot]
        distance = value - z
        move_z(item, distance)
        rollback.append((move_z, (item, -distance)))
        return
    point = base_point(item, pivot)
    if command == "CSTMULTIMIRROR":
        x, y, z = point
        axis_point = (x + (value == "horizontal"), y + (value == "vertical"), z)
        created = item.Mirror(array(point), array(axis_point))
        rollback.append((created.Delete, ()))
        return
    target = item.Copy() if copy else item
    if copy:
        rollback.append((target.Delete, ()))
    if command == "CSTMULTIROTATE":
        rotate(target, point, value)
        if not copy:
            rollback.append((rotate, (target, point, -value)))
    else:
        typed_point = array(point)
        target.ScaleEntity(typed_point, value)
        if not copy:
            rollback.append((target.ScaleEntity, (typed_point, 1 / value)))


def apply_edits(doc, selected, command, options):
    if doc.ReadOnly:
        raise CadError("Текущий чертёж открыт только для чтения.")
    value, pivot = edit_parameters(command, options)
    eligible = [item for item in writable_items(doc, selected)
                if command != "CSTMULTIOFFSET" or item.ObjectName in OFFSET_SUPPORTED]
    if not eligible:
        raise CadError("В выделении нет доступных для этой операции объектов.")
    doc.StartUndoMark()
    rollback = []
    try:
        for item in eligible:
            edit_item(item, command, value, pivot, options.get("copy") is True, rollback)
    except Exception as error:
        rollback_failed = False
        for action, arguments in reversed(rollback):
            try:
                action(*arguments)
            except Exception:
                rollback_failed = True
        if rollback_failed:
            raise CadError("AutoCAD отклонил изменение. Проверь чертёж и при необходимости отмени операцию.") from error
        raise CadError("AutoCAD отклонил изменение. Применённые изменения отменены.") from error
    finally:
        doc.EndUndoMark()
    count = len(eligible)
    skipped = len(selected) - count
    return {
        "message": f"Обработано объектов: {count}." + (f" Пропущено: {skipped}." if skipped else ""),
        "count": count, "skipped": skipped, "details": [],
    }


def adaptive_length(speed, start, end):
    """Integrate the curve speed with two successively refined Simpson rules."""
    def simpson(left, right, a, mid_value, b):
        return (right - left) * (a + 4 * mid_value + b) / 6

    def refine(left, right, a, mid_value, b, whole, tolerance, depth):
        middle = (left + right) / 2
        first = speed((left + middle) / 2)
        second = speed((middle + right) / 2)
        before = simpson(left, middle, a, first, mid_value)
        after = simpson(middle, right, mid_value, second, b)
        delta = before + after - whole
        if depth == 0 or abs(delta) <= 15 * tolerance:
            return before + after + delta / 15
        return (refine(left, middle, a, first, mid_value, before, tolerance / 2, depth - 1)
                + refine(middle, right, mid_value, second, b, after, tolerance / 2, depth - 1))

    a, middle, b = speed(start), speed((start + end) / 2), speed(end)
    whole = simpson(start, end, a, middle, b)
    return refine(start, end, a, middle, b, whole, max(abs(whole) * 1e-8, 1e-9), 14)


def ellipse_length(item):
    major, minor = item.MajorRadius, item.MinorRadius
    start, end = item.StartParameter, item.EndParameter
    if end <= start:
        end += math.tau
    speed = lambda t: math.hypot(major * math.sin(t), minor * math.cos(t))
    # Split the ellipse into short intervals so the initial quadrature samples its extrema.
    parts = max(1, math.ceil((end - start) / (math.pi / 4)))
    return math.fsum(adaptive_length(speed, start + (end - start) * i / parts,
                                    start + (end - start) * (i + 1) / parts)
                     for i in range(parts))


def spline_point(points, knots, degree, span, parameter):
    """Evaluate one knot span in homogeneous coordinates with de Boor's rule."""
    origin = span - degree
    work = list(points[origin:span + 1])
    for level in range(1, degree + 1):
        for index in range(degree, level - 1, -1):
            low = knots[origin + index]
            high = knots[origin + index + degree + 1 - level]
            fraction = (parameter - low) / (high - low) if high > low else 0
            work[index] = tuple(a + (b - a) * fraction
                                for a, b in zip(work[index - 1], work[index]))
    return work[-1]


def spline_length(item):
    coordinates = tuple(item.ControlPoints)
    if len(coordinates) % 3:
        raise ValueError("Invalid spline control points")
    points = tuple(zip(coordinates[::3], coordinates[1::3], coordinates[2::3]))
    weights = tuple(item.Weights) if item.IsRational else (1.0,) * len(points)
    knots = tuple(item.Knots)
    degree = item.Degree
    if not (1 <= degree < len(points) and
            len(weights) == len(points) and len(knots) == len(points) + degree + 1):
        raise ValueError("Unsupported spline definition")
    homogeneous = [tuple(coordinate * weight for coordinate in point) + (weight,)
                   for point, weight in zip(points, weights)]
    derivatives = []
    for i, (start, end) in enumerate(zip(homogeneous, homogeneous[1:])):
        width = knots[i + degree + 1] - knots[i + 1]
        derivative = tuple(degree * (b - a) / width for a, b in zip(start, end)) if width else (0.0,) * 4
        derivatives.append(derivative)
    derivative_knots = knots[1:-1]

    def speed(parameter, span):
        hx, hy, hz, weight = spline_point(homogeneous, knots, degree, span, parameter)
        dx, dy, dz, dw = spline_point(derivatives, derivative_knots, degree - 1, span - 1, parameter)
        return math.hypot((dx - (hx / weight) * dw) / weight,
                          (dy - (hy / weight) * dw) / weight,
                          (dz - (hz / weight) * dw) / weight)

    return math.fsum(adaptive_length(lambda t: speed(t, span), knots[span], knots[span + 1])
                     for span in range(degree, len(points)) if knots[span] < knots[span + 1])


def curve_length(item):
    kind = item.ObjectName
    if kind == "AcDbCircle":
        return item.Circumference
    if kind == "AcDbArc":
        return item.ArcLength
    if kind == "AcDbEllipse":
        return ellipse_length(item)
    if kind == "AcDbSpline":
        return spline_length(item)
    return item.Length


def closed_outline(item):
    if item.ObjectName in ("AcDbCircle", "AcDbHatch", "AcDbRegion"):
        return True
    if item.ObjectName == "AcDbEllipse":
        return math.isclose(abs(item.EndParameter - item.StartParameter), math.tau, abs_tol=1e-7)
    return bool(item.Closed)


def measure(selected, command, options):
    area = command == "CSTTOTALAREA"
    factor = number(options.get("factor", 1), "Множитель", positive=True)
    divisor = number(options.get("divisor", 1), "Знаменатель масштаба", positive=True)
    multiplier = factor / divisor
    if area:
        multiplier /= divisor
    if not math.isfinite(multiplier):
        raise CadError("Множитель и масштаб выходят за диапазон вычисления.")
    totals = {}
    for item in selected:
        try:
            if area and options.get("closed") is True and not closed_outline(item):
                continue
            value = (item.Area if area else curve_length(item)) * multiplier
        except Exception:
            continue
        if math.isfinite(value) and value >= 0:
            totals.setdefault(item.ObjectName, []).append(value)
    details = [
        {"type": kind, "label": LABELS.get(kind, kind), "count": len(values),
         "total": math.fsum(values)}
        for kind, values in totals.items()
    ]
    count = sum(item["count"] for item in details)
    if not count:
        raise CadError("Среди выделенных объектов нет подходящих для измерения.")
    return {
        "message": "Сумма площадей" if area else "Сумма длин",
        "count": count, "skipped": len(selected) - count,
        "total": math.fsum(item["total"] for item in details),
        "unit": "ед.²" if area else "ед.", "details": details,
    }


def run(command, options, expected):
    if command not in EDIT_TOOLS | MEASURE_TOOLS:
        raise CadError("Для этой команды ещё нет формы.")
    if not isinstance(options, dict) or expected is None:
        raise CadError("Считай текущее выделение перед запуском.")
    handles = options.get("handles")
    if handles is not None and (not isinstance(handles, list)
                                or any(not isinstance(handle, str) for handle in handles)):
        raise CadError("Считай текущее выделение заново.")
    with document() as doc:
        selected = checked_selection(doc, expected, handles)
        if not selected:
            raise CadError("Выдели объекты в AutoCAD.")
        if command in MEASURE_TOOLS:
            return measure(selected, command, options)
        return apply_edits(doc, selected, command, options)
