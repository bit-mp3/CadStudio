"""Read existing DWG definitions and insert references without changing them."""

import math
import re
import time

import autocad
import tgv_layers
import ventilation
from autocad import CadError


_HANDLE = re.compile(r"[a-fA-F0-9]{1,16}")
_PRIVATE = ("*", "CST_OV_", "SHEET_STUDIO_", "EPSHEET_", "CST_TGV_")
_UNSAFE = re.compile(r'[\x00-\x1f\x7f<>/\\":;?*|=]|\$\d+\$')
_CHANGED = "Блок изменился или недоступен. Обнови список блоков и выбери его заново."
_MAX_ITEMS = 140
_MAX_EDGES = 480
_PREVIEW_SECONDS = 1.25


def _handle(value):
    if not isinstance(value, str) or not _HANDLE.fullmatch(value) or int(value, 16) == 0:
        raise CadError(_CHANGED)
    return value.upper()


def _named(name):
    return (isinstance(name, str) and 0 < len(name) <= 255 and name.isprintable() and name.strip() == name
            and not name.upper().startswith(_PRIVATE) and not _UNSAFE.search(name)
            and not name.lower().endswith((".", ".dwg", ".dxf", ".dwt")))


def _identity(block):
    name = block.Name
    if (not _named(name) or block.IsLayout or block.IsXRef or block.Count < 1
            or block.ObjectName != "AcDbBlockTableRecord"):
        raise CadError(_CHANGED)
    _xy(block.Origin)
    return {"name": name, "handle": _handle(block.Handle)}


def _selected(doc, raw):
    name = raw.get("name")
    handle = _handle(raw.get("handle"))
    if not _named(name):
        raise CadError(_CHANGED)
    try:
        block = doc.Blocks.Item(name)
        if _identity(block) != {"name": name, "handle": handle}:
            raise CadError(_CHANGED)
        return block
    except Exception as exc:
        raise CadError(_CHANGED) from exc


def listing(raw):
    expected = raw.get("document")
    with ventilation._document(expected) as doc:
        ventilation._check_document(doc, expected)
        blocks = []
        for block in doc.Blocks:
            try:
                blocks.append(_identity(block))
            except Exception:
                # One erased or unreadable symbol must not hide the rest of the library.
                continue
        ventilation._check_document(doc, expected)
    blocks.sort(key=lambda item: item["name"].casefold())
    return {"document": expected, "blocks": blocks}


def _numeric(value, low, high, message):
    if type(value) not in (int, float) or not low <= value <= high:
        raise CadError(message)
    return float(value)


def _settings(raw):
    return (_numeric(raw.get("scale", 1), .01, 100, "Укажи масштаб от 0,01 до 100."),
            _numeric(raw.get("angle", 0), -360, 360, "Укажи угол от -360 до 360 градусов.") % 360)


def check_references(doc, refs):
    """Resolve the selected definitions before a drawing edit or definition reuse."""
    for ref in refs:
        if not isinstance(ref, dict) or ref.get("document") != str(doc.HWND):
            raise CadError("Обнови список блоков. Один из выходов относится к другому чертежу.")
        ventilation._check_document(doc, ref["document"])
        point = ref.get("point")
        if (not isinstance(point, (tuple, list)) or len(point) != 3
                or any(type(v) not in (int, float) or not -1e15 < v < 1e15 for v in point)):
            raise CadError("Проверь координаты выхода воздуховода.")
        _settings(ref)
        _selected(doc, ref)


def matches_reference(item, ref, layer):
    scale, angle = _settings(ref)
    return (item.ObjectName == "AcDbBlockReference" and item.Name == ref["name"]
            and item.Visible and item.Layer == layer
            and math.dist(item.InsertionPoint, ref["point"]) <= 1e-6
            and math.dist(item.Normal, (0, 0, 1)) <= 1e-8
            and abs(math.remainder(item.Rotation - math.radians(angle), math.tau)) <= 1e-8
            and all(math.isclose(v, scale) for v in
                    (item.XScaleFactor, item.YScaleFactor, item.ZScaleFactor)))


def emit_references(doc, space, refs, layer, created):
    """Use the same local definition in model space or a nested assembly."""
    for ref in refs:
        def place():
            # Also check on retry after AutoCAD rejects a busy COM call.
            check_references(doc, (ref,))
            scale, angle = _settings(ref)
            return space.InsertBlock(autocad.array(ref["point"]), ref["name"],
                                     scale, scale, scale, math.radians(angle))

        item = autocad.cad_call(place)
        # A failed property assignment still needs rollback of this reference.
        created.append(item)
        autocad.cad_call(lambda: setattr(item, "Layer", layer), property_name="Layer")
        if not matches_reference(item, ref, layer):
            raise CadError("Проверь положение, масштаб и видимость блока на выходе воздуховода.")


def _xy(point):
    x, y = point[:2]
    if not all(math.isfinite(v) for v in (x, y)):
        raise ValueError("Invalid vertex")
    return x, y


def _arc(shape, center, radius, start, sweep, budget):
    if not (math.isfinite(radius) and radius > 0 and math.isfinite(start) and 0 < sweep <= math.tau):
        raise ValueError("Invalid arc")
    # The shared SVG renderer draws only short, counterclockwise arcs.
    if sweep > math.pi:
        if budget < 2:
            shape["partial"] = True
            return 0
        shape["arcs"].append((center, radius, start, start + sweep / 2))
        start += sweep / 2
        sweep /= 2
        budget -= 1
    shape["arcs"].append((center, radius, start, start + sweep))
    return budget - 1


def _polyline(shape, item, point, budget, deadline):
    coords = item.Coordinates
    if len(coords) < 4 or len(coords) % 2:
        raise ValueError("Invalid polyline")
    count = len(coords) // 2
    segments = count if item.Closed else count - 1
    for i in range(segments):
        if budget <= 0 or time.monotonic() >= deadline:
            shape["partial"] = True
            break
        j = (i + 1) % count
        p = point(coords[2*i:2*i+2])
        q = point(coords[2*j:2*j+2])
        bulge = item.GetBulge(i)
        if not math.isfinite(bulge):
            raise ValueError("Invalid bulge")
        if abs(bulge) < 1e-10:
            shape["lines"].append((p, q))
            budget -= 1
            continue
        k = (1 / bulge - bulge) / 4
        x = (p[0] + q[0])/2 - (q[1] - p[1])*k
        y = (p[1] + q[1])/2 + (q[0] - p[0])*k
        start = p if bulge > 0 else q
        budget = _arc(shape, _xy((x, y)), math.hypot(p[0]-x, p[1]-y),
                      math.atan2(start[1]-y, start[0]-x), 4*math.atan(abs(bulge)), budget)


def _sketch(doc, block, angle, scale):
    shape = {"angle": angle, "lines": [], "arcs": [], "circles": [], "partial": False}
    remaining = _MAX_ITEMS
    deadline = time.monotonic() + _PREVIEW_SECONDS

    def draw(definition, origin, factor, turn, depth):
        nonlocal remaining
        bx, by = _xy(definition.Origin)
        c, s = factor * math.cos(turn), factor * math.sin(turn)

        def point(coords):
            x, y = _xy(coords)
            x, y = x-bx, y-by
            return _xy((origin[0] + c*x - s*y, origin[1] + s*x + c*y))

        for i in range(definition.Count):
            budget = _MAX_EDGES - sum(len(shape[k]) for k in ("lines", "arcs", "circles"))
            if remaining <= 0 or budget <= 0 or time.monotonic() >= deadline:
                shape["partial"] = True
                return
            remaining -= 1
            try:
                item = definition.Item(i)
                if not item.Visible:
                    continue
                kind = item.ObjectName
                if kind != "AcDbLine" and math.dist(item.Normal, (0, 0, 1)) > 1e-8:
                    shape["partial"] = True
                    continue
                if kind == "AcDbLine":
                    shape["lines"].append((point(item.StartPoint), point(item.EndPoint)))
                elif kind == "AcDbCircle":
                    radius = item.Radius * factor
                    if not math.isfinite(radius) or radius <= 0:
                        raise ValueError("Invalid circle")
                    shape["circles"].append((point(item.Center), radius))
                elif kind == "AcDbArc":
                    start = item.StartAngle
                    _arc(shape, point(item.Center), item.Radius * factor, start + turn,
                         (item.EndAngle - start) % math.tau, budget)
                elif kind == "AcDbPolyline":
                    _polyline(shape, item, point, budget, deadline)
                elif kind == "AcDbSolid":
                    # In SOLID entities the last two corners are stored in reverse order.
                    coords = item.Coordinates
                    corners = [point(coords[i:i+3]) for i in (0, 3, 9, 6, 0)]
                    edges = [(p, q) for p, q in zip(corners, corners[1:]) if p != q]
                    shape["lines"].extend(edges[:budget])
                    shape["partial"] = True  # Outline only, no fill.
                elif kind == "AcDbBlockReference" and depth < 3 and _named(item.Name):
                    child = doc.Blocks.Item(item.Name)
                    _identity(child)
                    sx, sy = item.XScaleFactor, item.YScaleFactor
                    if sx <= 0 or not math.isclose(sx, sy):
                        raise ValueError("Non-uniform reference")
                    draw(child, point(item.InsertionPoint), factor*sx, turn+item.Rotation, depth+1)
                else:
                    shape["partial"] = True
            except Exception:
                # A non-planar, proxy or unsupported entity does not alter the actual DWG block.
                shape["partial"] = True

    draw(block, (0, 0), scale, 0, 0)
    if not any(shape[k] for k in ("lines", "arcs", "circles")):
        shape["partial"] = True
    return shape


def preview(raw):
    expected = raw.get("document")
    scale, angle = _settings(raw)
    with ventilation._document(expected) as doc:
        ventilation._check_document(doc, expected)
        result = _sketch(doc, _selected(doc, raw), angle, scale)
        ventilation._check_document(doc, expected)
        _selected(doc, raw)
    return result


def _placement(expected, block_handle, layer_handle, scale, angle):
    """Use handles, never interpolation of a block name, path or user expression."""
    if not isinstance(expected, str) or not re.fullmatch(r"-?[0-9]{1,20}", expected):
        raise CadError("Обнови подключение к чертежу AutoCAD.")
    block_handle, layer_handle = _handle(block_handle), _handle(layer_handle)
    scale, angle = _settings({"scale": scale, "angle": angle})
    # getpoint returns a UCS point. InsertBlock takes WCS coordinates and radians.
    # Resolve the current names from the records after the pick, leaving CLAYER alone.
    return (
        '((lambda (/ p d b n f l x a r s) (vl-load-com) '
        '(if (and (> (getvar "CVPORT") 1) (member (getvar "INSUNITS") (list 0 4)) (setq p (getpoint)) '
        '(setq d (vla-get-ActiveDocument (vlax-get-acad-object))) '
        f'(= "{expected}" (vl-princ-to-string (vla-get-HWND d))) '
        f'(setq b (entget (handent "{block_handle}"))) (= "BLOCK_RECORD" (cdr (assoc 0 b))) '
        '(setq n (cdr (assoc 2 b))) (/= "*" (substr n 1 1)) '
        '(not (wcmatch (strcase n) "*.DWG,*.DXF,*.DWT,*|*")) '
        '(setq f (tblsearch "BLOCK" n)) (= 0 (logand 29 (cdr (assoc 70 f)))) '
        f'(setq l (entget (handent "{layer_handle}"))) (= "LAYER" (cdr (assoc 0 l))) '
        '(= 0 (logand 5 (cdr (assoc 70 l)))) (> (cdr (assoc 62 l)) 0) (/= 0 (cdr (assoc 290 l)))) '
        f'(progn (setq s {scale:.12f} x (getvar "UCSXDIR") '
        f'a (rem (+ {math.radians(angle):.15f} (* 2 pi) (atan (cadr x) (car x))) (* 2 pi))) '
        '(setq r (vla-InsertBlock (vla-get-ModelSpace d) (vlax-3d-point (trans p 1 0)) n s s s a)) '
        '(if (vl-catch-all-error-p (vl-catch-all-apply \'vla-put-Layer (list r (cdr (assoc 2 l))))) '
        '(vla-Delete r)))) (princ)))\n'
    )


def insert(raw):
    import vent_commands

    expected = raw.get("document")
    scale, angle = _settings(raw)
    air = raw.get("air", "exhaust")
    tgv_layers.system(air)
    with ventilation._document(expected) as doc:
        if autocad.is_nano():
            handle=vent_commands.nano_insert(doc,expected,air,angle,block=raw,scale=scale)
            return {"started":True,"handle":handle}
        units = ventilation._check_document(doc, expected)
        layer = ventilation._layer(doc)
        vent_commands._check_plane(doc)
        _selected(doc, raw)
        added = []
        try:
            target = tgv_layers.ensure(doc, added, air, axes=False)
            entry = doc.Layers.Item(target.outline)
            command = _placement(expected, raw["handle"], entry.Handle, scale, angle)
            if ventilation._check_document(doc, expected) != units or ventilation._layer(doc) != layer:
                raise CadError("Чертёж или его настройки изменились. Проверь выбранный блок.")
            vent_commands._check_plane(doc)
            _selected(doc, raw)
            autocad.post_command(doc, command)
        except Exception as exc:
            for obj in reversed(added):
                vent_commands._discard(obj)
            if isinstance(exc, CadError):
                raise
            raise CadError("Не удалось начать вставку блока. Проверь слои вентиляции.") from exc
    return {"started": True}
