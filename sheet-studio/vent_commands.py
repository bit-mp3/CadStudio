"""Queue native, point-driven CAD commands. User text never enters the command line."""

import hashlib
import json
import math
import re

import autocad
import vent_blocks
import ventilation
import tgv_layers
import tgv_style
from autocad import CadError
from vent_symbols import symbol


def _check_plane(doc):
    x, y = (tuple(doc.GetVariable(k)) for k in ("UCSXDIR", "UCSYDIR"))
    if abs(x[2]) > 1e-8 or abs(y[2]) > 1e-8 or x[0]*y[1] - x[1]*y[0] < .999999:
        raise CadError("Для построения в плане выбери горизонтальную ПСК с осью Z вверх.")


def _matches(block, shape, units, layers=None):
    pieces = list(tgv_style.records(shape, layers))
    refs = shape.get("blockRefs", ())
    if (block.Count != len(pieces) + len(refs) or block.IsXRef
            or block.Units != units or tuple(block.Origin) != (0, 0, 0)):
        return False
    for i, (kind,element,layer,weight) in enumerate(pieces):
        item = block.Item(i)
        if item.Layer != layer or not item.Visible or item.ObjectName!="AcDb"+kind:
            return False
        if layers is not None:
            color, linetype, scale = tgv_style.appearance(shape, layers, kind, weight)
            if (item.Lineweight != (weight if weight is not None else -1) or item.Color != color
                    or item.Linetype.casefold() != linetype.casefold()
                    or not math.isclose(item.LinetypeScale, scale)):
                return False
        if kind=="Solid":
            expected = tuple(value for point in element for value in point)
            if math.dist(item.Coordinates, expected) > 1e-6:
                return False
        elif kind=="Ellipse":
            center, vector, ratio = element
            if (math.dist(item.Center, center)>1e-6 or math.dist(item.MajorAxis, vector)>1e-6
                    or abs(item.RadiusRatio-ratio)>1e-8
                    or abs(item.EndParameter-item.StartParameter-math.tau)>1e-8):
                return False
        elif kind=="Circle":
            center,radius = element
            if math.dist(item.Center,center)>1e-6 or abs(item.Radius-radius)>1e-6:
                return False
        elif kind=="Line":
            start, end = element
            if (item.ObjectName != "AcDbLine" or math.dist(item.StartPoint, start) > 1e-6
                    or math.dist(item.EndPoint, end) > 1e-6):
                return False
        else:
            center, radius, a, b = element
            if (item.ObjectName != "AcDbArc" or math.dist(item.Center, center) > 1e-6
                    or math.dist(item.Normal, (0, 0, 1)) > 1e-8 or abs(item.Radius - radius) > 1e-6
                    or abs(math.remainder(item.StartAngle - a, math.tau)) > 1e-8
                    or abs(math.remainder(item.EndAngle - b, math.tau)) > 1e-8):
                return False
    return all(vent_blocks.matches_reference(block.Item(i), ref, layers[0] if layers else "0")
               for i, ref in enumerate(refs, len(pieces)))


def _define(doc, shape, units, layers=None):
    pieces = list(tgv_style.records(shape,layers))
    refs = shape.get("blockRefs", ())
    vent_blocks.check_references(doc, refs)
    # A window handle is transient. Identical layouts keep their name after reopening.
    content = (units, layers, pieces)
    if refs:
        content += ([(r["name"], r["handle"], r["point"], r["scale"], r["angle"]) for r in refs],)
    key = hashlib.sha256(json.dumps(content, separators=(",", ":")).encode("ascii")).hexdigest()
    name = "CST_OV_" + shape["kind"].upper() + "_" + key[:16].upper()
    existing = autocad.get_item(doc.Blocks, name)
    count = len(pieces) + len(refs)
    if existing is not None:
        if not _matches(existing, shape, units, layers):
            raise CadError("Определение узла в этом DWG изменено. Проверь блок " + name + ".")
        return name, None

    block = doc.Blocks.Add(autocad.xyz(0, 0), name)
    try:
        block.Units = units
        tgv_style.emit(block, shape, layers, [])
        vent_blocks.emit_references(doc, block, refs, layers[0] if layers else "0", [])
        if block.Count != count or block.Units != units:
            raise CadError("Не все элементы узла попали в блок.")
    except Exception as exc:
        _discard(block)
        if isinstance(exc, CadError):
            raise
        raise CadError("AutoCAD не смог собрать блок. Проверь доступ к слою вентиляции.") from exc
    return name, block


def _discard(block):
    if block is not None:
        try:
            block.Delete()
        except Exception as exc:
            raise CadError("Проверь список блоков. Возможно, осталось неиспользуемое определение.") from exc


def start(raw):
    action = raw.get("action")
    if action == "toggle-guides":
        with ventilation._document(raw.get("document")) as doc:
            layer = tgv_layers.guide_layer(doc)
            if layer.LayerOn and doc.ActiveLayer.Name.casefold()==layer.Name.casefold():
                raise CadError("Перед скрытием осей сделай другой слой текущим.")
            if doc.ReadOnly:
                raise CadError("Чертёж открыт только для чтения.")
            layer.LayerOn = not layer.LayerOn
            doc.Regen(0)
            return {"started":True, "visible":bool(layer.LayerOn)}
    if action not in ("path", "insert"):
        raise CadError("Выбери построение оси или вставку узла.")
    shape = symbol(raw) if action == "insert" else None
    expected = raw.get("document")
    with ventilation._document(expected) as doc:
        queue_shape(doc, expected, shape, raw.get("air", "exhaust"),
                    guides=action=="path" and raw.get("guides") is True)
    return {"started": True, "action": action}


def _placement(layer_handle, name=None, degrees=None):
    """Keep normal point prompts and never touch CLAYER or pre-existing objects."""
    if not isinstance(layer_handle, str) or not re.fullmatch(r"[a-fA-F0-9]{1,16}", layer_handle):
        raise CadError("Не удалось определить слой вентиляции.")
    if name is not None:
        if (not re.fullmatch(r"CST_OV_[A-Z]+_[A-F0-9]{16}", name)
                or not re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,10})?", degrees or "")):
            raise CadError("Проверь имя и поворот узла.")
        draw = f'(command "_.-INSERT" b "_Scale" 1 "_Rotate" "{degrees}d" pause)'
        check = '(= "INSERT" (cdr (assoc 0 d))) (= b (cdr (assoc 2 d)))'
    else:
        draw = '(command "_.PLINE")'
        check = '(member (cdr (assoc 0 d)) (list "LWPOLYLINE" "POLYLINE"))'
    # ESC may finish a polyline with its existing vertices. The scoped handler
    # also covers that case. No input from the drawing is evaluated as Lisp.
    return ('((lambda (p b l / *error* n d) (defun *error* (x) '
            f'(if (and (setq n (entlast)) (not (eq n p)) (setq d (entget n)) {check}) '
            '(entmod (subst (cons 8 l) (assoc 8 d) d))) (princ)) '
            f'{draw} (while (= 1 (logand 1 (getvar "CMDACTIVE"))) (command pause)) '
            f'(*error* nil)) (entlast) "{name or ""}" (cdr (assoc 2 (entget (handent "{layer_handle}")))))\n')


def nano_insert(doc,expected,air,angle,*,shape=None,block=None,scale=1.,verify=None):
    """Direct COM placement. Only the point prompt may wait for the user."""
    import service_cad
    import nano_pick

    def check():
        units=ventilation._check_document(doc,expected)
        _check_plane(doc)
        identity=nano_pick._identity(doc)
        layer=ventilation._layer(doc)
        if block is not None:
            vent_blocks._selected(doc,block)
        if shape is not None:
            vent_blocks.check_references(doc,shape.get("blockRefs",()))
        return units,identity,layer,tuple(doc.GetVariable("UCSXDIR"))

    if not autocad.is_nano() or (block is None)==(shape is None):
        raise CadError("Для вставки выберите один блок или схему.")
    tgv_layers.system(air)
    before=check()
    point=service_cad.pick(doc)
    if check()!=before:
        raise CadError("Чертёж или система координат изменились. Повторите вставку.")
    if verify:
        verify()
    units,_,_,x=before
    rotation=(math.radians(angle)+math.atan2(x[1],x[0]))%math.tau
    with service_cad.changes(doc) as made:
        axes=bool(shape and (shape.get("axes") or shape.get("axis_arcs")))
        layers=tgv_layers.ensure(doc,made,air,axes=axes)
        if shape is not None:
            name,created=_define(doc,shape,units,layers)
            if created is not None:
                made.append(created)
        else:
            name=vent_blocks._selected(doc,block).Name
        if check()!=before:
            raise CadError("Модель изменилась во время вставки.")
        obj=doc.ModelSpace.InsertBlock(autocad.array(point),name,scale,scale,scale,rotation)
        made.append(obj)
        obj.Layer=layers.outline
        if (obj.Layer!=layers.outline or obj.Name!=name or not obj.Visible
                or obj.OwnerID!=doc.ModelSpace.ObjectID or not service_cad.close(point,obj.InsertionPoint)
                or abs(math.remainder(obj.Rotation-rotation,math.tau))>1e-8
                or any(abs(v-scale)>1e-8 for v in (obj.XScaleFactor,obj.YScaleFactor,obj.ZScaleFactor))
                or check()!=before):
            raise CadError("nanoCAD не подтвердил точку, угол, масштаб или слой вставки.")
        return obj.Handle


def queue_shape(doc, expected, shape, air="exhaust", *, guides=False):
    """Queue insertion only after all definition and document checks succeeded."""
    if autocad.is_nano():
        if shape is None:
            raise CadError("Начертите ось полилинией в nanoCAD и нажмите «Считать оси».")
        return nano_insert(doc,expected,air,shape["angle"],shape=shape)
    units = ventilation._check_document(doc, expected)
    layer = ventilation._layer(doc)
    _check_plane(doc)
    refs = shape.get("blockRefs", ()) if shape else ()
    vent_blocks.check_references(doc, refs)
    created = None
    added = []
    reveal = None
    try:
        axes = bool(shape and (shape.get("axes") or shape.get("axis_arcs")))
        if guides and shape is None:
            tgv_layers.system(air)
            target = tgv_layers.guide_layer(doc, added)
            handle = target.Handle
            if not target.LayerOn:
                reveal = target
                target.LayerOn = True
        else:
            layers = tgv_layers.ensure(doc, added, air, axes=axes)
            handle = doc.Layers.Item(layers.outline).Handle
        command = _placement(handle)
        if shape:
            angle = shape["angle"] - math.degrees(doc.GetVariable("ANGBASE"))
            if doc.GetVariable("ANGDIR"):
                angle = -angle
            degrees = format(angle % 360, ".10f").rstrip("0").rstrip(".")
            name, created = _define(doc, shape, units,layers)
            command = _placement(handle, name, degrees)
        if ventilation._check_document(doc, expected) != units:
            raise CadError("Единицы модели изменились. Повтори построение.")
        _check_plane(doc)
        if ventilation._layer(doc) != layer:
            raise CadError("Слой изменился. Повтори построение.")
        vent_blocks.check_references(doc, refs)
        autocad.post_command(doc, command)
    except Exception as exc:
        if reveal is not None:
            try:
                reveal.LayerOn = False
            except Exception:
                pass
        _discard(created)
        for entry in reversed(added):
            _discard(entry)
        if isinstance(exc, CadError):
            raise
        raise CadError("Не удалось начать построение. Проверь доступность AutoCAD.") from exc
