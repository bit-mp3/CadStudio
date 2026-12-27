"""Read ventilation axes from a model-space selection. No drawing edits."""

import hashlib
import json
import math
import re
import uuid

import autocad
from autocad import CadError
import geometry_tools
import tgv_layers
import tgv_path
import ventilation


MAX_OBJECTS = 3000
_EPS = 1e-5
_Z = (0., 0., 1.)
_LINE = "AcDbLine"
_ARC = "AcDbArc"
_BLOCK = "AcDbBlockReference"
_GUIDE = tgv_layers.GUIDES.casefold()
_APP = "CST_PORTS"


def _point(values):
    p = tuple(values)
    if len(p) != 3 or not all(map(math.isfinite, p)):
        raise CadError("Проверь координаты осей на плане.")
    return p


def _line(item):
    a, b = _point(item.StartPoint), _point(item.EndPoint)
    if abs(a[2]-b[2]) > 1e-8 or math.dist(a,b) < 1e-8:
        raise CadError("Проверь длину и отметки прямых участков оси.")
    return a, b


def _corner(arc, segments):
    """Replace the two tangent endpoints with their untrimmed intersection."""
    center = _point(arc.Center)
    first, last, radius = arc.StartAngle, arc.EndAngle, arc.Radius
    sweep = (last-first) % math.tau
    if (math.dist(_point(arc.Normal), _Z) > 1e-8 or not 0 < sweep < math.pi
            or not math.isfinite(radius) or radius <= 0):
        raise CadError("Выдели обычные отводы в плоскости XY.")
    mid = first + sweep/2
    dist = radius/math.cos(sweep/2)
    x,y,z = center
    corner = (x + dist*math.cos(mid), y + dist*math.sin(mid), z)
    ends = []
    for angle in (first,last):
        ux, uy = math.cos(angle), math.sin(angle)
        p = x + radius*ux, y + radius*uy, z
        candidates = []
        for i, line in enumerate(segments):
            for end in (0,1):
                if math.dist(p, line[end]) > _EPS:
                    continue
                q = line[1-end]
                dx,dy = q[0]-p[0], q[1]-p[1]
                if (abs(dx*ux + dy*uy) <= _EPS and
                        dx*(corner[0]-p[0]) + dy*(corner[1]-p[1]) < 0):
                    candidates.append((i,end))
        if len(candidates) != 1:
            raise CadError("Выдели отвод вместе с прямыми участками оси с обеих сторон.")
        ends.append(candidates[0])
    for i,end in ends:
        segments[i][end] = corner


def _cross_axes(segments, contours):
    """Remove transverse unit marks without removing 300 mm duct segments."""
    matches = []
    mids = [tgv_path._mid(a,b) for a,b in contours if abs(math.dist(a,b)-400) < _EPS]
    for i,(a,b) in enumerate(segments):
        if (abs(math.dist(a,b)-300) < _EPS
                and all(any(math.dist(p,q) < _EPS for q in mids) for p in (a,b))):
            matches.append(i)
    centers = [tgv_path._mid(*segments[i]) for i in matches]
    for i in reversed(matches):
        segments.pop(i)
    return centers


def _is_axis(item, kind, layer):
    if layer == tgv_layers.AXIS.casefold():
        return True
    return (layer in tgv_layers.AIR_BY_LAYER and kind in (_LINE, _ARC)
            and getattr(item, "Lineweight", None) in (9, 50)
            and getattr(item, "Linetype", "").casefold()
            in (tgv_layers.LOCAL_TYPE.casefold(), tgv_layers.AXIS_TYPE.casefold()))


def _restore(items, block=False):
    segments, arcs, outlines = [], [], []
    for item, kind, layer in items:
        if _is_axis(item, kind, layer):
            if kind == _LINE:
                segments.append(list(_line(item)))
            elif kind == _ARC:
                arcs.append(item)
            else:
                raise CadError("Оси готовой разводки должны состоять из отрезков и дуг.")
        elif (not block and kind == _LINE and
              (layer == tgv_layers.OUTLINE.casefold() or layer in tgv_layers.AIR_BY_LAYER)):
            outlines.append(item)
    if not segments or len(segments)>2*ventilation.MAX_AXES or len(arcs)>ventilation.MAX_AXES:
        raise CadError("Выдели разводку воздуховодов вместе с осевыми линиями.")
    if block:
        # TGV presets keep both centre marks at local (0,0). Only the
        # longitudinal mark is a real connection between the two runs.
        cross = [i for i,(a,b) in enumerate(segments)
                 if abs(a[0])<_EPS and abs(b[0])<_EPS and abs(a[1]+b[1])<_EPS]
        if len(cross)!=1:
            raise CadError("В блоке не найдена центральная поперечная ось установки.")
        segments.pop(cross[0])
        anchors = [(0.,0.,0.)]
    else:
        anchors = []
        if any(abs(math.dist(a,b)-300) < _EPS for a,b in segments):
            anchors = _cross_axes(segments, map(_line, outlines))
    if not 1 <= len(segments) <= ventilation.MAX_AXES:
        raise CadError("Проверь число прямых участков в разводке.")
    for arc in arcs:
        _corner(arc, segments)
    try:
        paths = tgv_path.join_routes(segments)
    except ValueError as exc:
        raise CadError(str(exc)) from exc
    return paths, anchors


def _plain_assembly(items):
    """The plain assembly has no axes. Verify its entire template first."""
    import vent_symbols

    error = "Блок разводки изменён. Выдели исходные оси воздуховода."
    lines = [_line(obj) for obj, kind, _ in items if kind == _LINE]
    arcs = [obj for obj, kind, _ in items if kind == _ARC]
    if not 50 <= len(lines) <= 54 or len(arcs) != 4 or len(items) != len(lines) + len(arcs):
        raise CadError(error)
    # Decoration changes the number of strokes near the beginning. Each
    # of the three terminals at the end always contains eight lines.
    faces = (-24, -16, -8)
    try:
        settings = dict(
            kind="assembly", mirror=lines[0][0][0]>0,
            boxWidth=round(math.dist(*lines[0])), boxDepth=round(math.dist(*lines[1])),
            duct=round(math.dist(*lines[faces[0]+4])), terminal=round(math.dist(*lines[faces[0]])))
        for design in range(5):
            expected = vent_symbols.symbol(dict(settings, design=design))
            if len(expected["lines"]) == len(lines) and all(
                    math.dist(a,p) <= _EPS and math.dist(b,q) <= _EPS
                    for (a,b), (p,q) in zip(lines,expected["lines"],strict=True)):
                break
        else:
            raise CadError(error)
    except ValueError as exc:
        raise CadError(error) from exc
    for arc, (p,r,a,b) in zip(arcs,expected["arcs"],strict=True):
        if (math.dist(_point(arc.Center),p)>_EPS or abs(arc.Radius-r)>_EPS
                or math.dist(_point(arc.Normal),_Z)>1e-8
                or abs(math.remainder(arc.StartAngle-a,math.tau))>1e-8
                or abs(math.remainder(arc.EndAngle-b,math.tau))>1e-8):
            raise CadError(error)
    upper, lower, side = (tgv_path._mid(*lines[i]) for i in faces)
    return [[upper,(upper[0],0.,0.),(lower[0],0.,0.),lower],[(lower[0],side[1],0.),side]]


def _block_paths(doc, ref, cache):
    name = ref.Name
    if not name.upper().startswith(("CST_OV_ASSEMBLY_", "CST_OV_PAIR_")):
        raise CadError("Выдели блок разводки на два или три выхода.")
    sx, sy, angle = ref.XScaleFactor, ref.YScaleFactor, ref.Rotation
    if (not all(map(math.isfinite, (sx,sy,angle))) or sx == 0 or sy == 0
            or not math.isclose(abs(sx),abs(sy)) or math.dist(_point(ref.Normal),_Z)>1e-8):
        raise CadError("Блок должен лежать в плоскости XY с одинаковым масштабом по осям.")
    origin = _point(ref.InsertionPoint)
    c, s = math.cos(angle), math.sin(angle)

    def transform(p):
        x,y = p[0]*sx,p[1]*sy
        return (origin[0]+x*c-y*s, origin[1]+x*s+y*c, origin[2])

    if name not in cache:
        definition = doc.Blocks.Item(name)
        size = definition.Count
        if definition.IsXRef or size > MAX_OBJECTS or math.dist(_point(definition.Origin), (0,0,0)) > _EPS:
            raise CadError("Выдели исходный блок разводки без внешней ссылки.")
        entities = (definition.Item(i) for i in range(size))
        items = [(o,o.ObjectName,o.Layer.casefold()) for o in entities]
        if name.upper().startswith("CST_OV_ASSEMBLY_") and not any(
                _is_axis(*item) for item in items):
            cache[name] = _plain_assembly(items)
        else:
            cache[name], _ = _restore(items, block=True)
    return [[transform(p) for p in path] for path in cache[name]], origin


def _guide_tag(item):
    """GetXData has out parameters on late-bound ActiveX objects."""
    if not hasattr(item, "GetXData"):
        return None
    try:
        if hasattr(item, "_oleobj_"):
            import pythoncom
            from win32com.client import VARIANT
            codes, values = (VARIANT(pythoncom.VT_BYREF | pythoncom.VT_VARIANT, None) for _ in range(2))
            try:
                data = item.GetXData(_APP, codes, values)
            except TypeError:
                data = item.GetXData(_APP)
            if data is None:
                data = codes.value, values.value
        else:
            data = item.GetXData(_APP)
        if not data or not any(data):
            return None
        codes, values = data
        if (tuple(codes) == (1001,1005,1070) and len(values)==3 and values[0]==_APP
                and re.fullmatch(r"[a-fA-F0-9]{1,16}",values[1])
                and type(values[2]) is int and values[2] in (-1,0,1)):
            return values[1].upper(), values[2]
    except Exception as exc:
        raise CadError("Не удалось прочитать привязку оси к вентблоку.") from exc
    raise CadError("Повреждена привязка оси к вентблоку.")


def _guide_frame(doc, handle):
    try:
        ref = doc.HandleToObject(handle)
        if (ref.ObjectName != _BLOCK or ref.OwnerID != doc.ModelSpace.ObjectID
                or not ref.Name.upper().startswith(("CST_OV_PAIR_","CST_OV_ASSEMBLY_","CST_OV_UNIT_"))
                or math.dist(_point(ref.Normal),_Z)>1e-8
                or not all(math.isclose(abs(v),1.) for v in (ref.XScaleFactor,ref.YScaleFactor))
                or not math.isfinite(ref.Rotation)):
            raise CadError("Проверь тип, масштаб и ориентацию вентблока.")
        if ref.Name.upper().startswith("CST_OV_UNIT_"):
            block = doc.Blocks.Item(ref.Name)
            edges = [_line(block.Item(i)) for i in range(4)]
            corners = [(-200,-150,0),(200,-150,0),(200,150,0),(-200,150,0)]
            if (block.IsXRef or math.dist(block.Origin,(0,0,0))>_EPS or
                not all(any((math.dist(a,p)<=_EPS and math.dist(b,q)<=_EPS) or
                            (math.dist(a,q)<=_EPS and math.dist(b,p)<=_EPS) for a,b in edges)
                        for p,q in zip(corners,corners[1:]+corners[:1]))):
                raise CadError("Для осей требуется вентблок 400×300 мм.")
        dx,dy = math.cos(ref.Rotation)*ref.XScaleFactor, math.sin(ref.Rotation)*ref.XScaleFactor
        return _point(ref.InsertionPoint), dx, dy, ref.Layer.casefold()
    except CadError:
        raise
    except Exception as exc:
        raise CadError("Связанный вентблок недоступен. Проверь оси на плане.") from exc


def _unit_handles(doc, starts):
    """Only ask for named inserts. Never enumerate the entire ModelSpace."""
    sets = getattr(doc, "SelectionSets", None)
    if sets is None:
        return []
    import pythoncom
    import pywintypes
    group = None
    try:
        group = sets.Add("CST_PORTS_"+uuid.uuid4().hex)
        geometry_tools.select_preserving_pickfirst(doc,group,5,None,None,autocad.array((0,2,8),pythoncom.VT_I2),
                     autocad.array(("INSERT","CST_OV_UNIT_*",",".join(tgv_layers.SYSTEMS.values())),
                                   pythoncom.VT_VARIANT))
        if group.Count>MAX_OBJECTS:
            raise CadError("Слишком много вставок. Уточни привязку к вентблоку.")
        owner = doc.ModelSpace.ObjectID
        handles = []
        for ref in autocad.entities(group):
            if (ref.OwnerID!=owner or ref.ObjectName!=_BLOCK
                    or not ref.Name.upper().startswith("CST_OV_UNIT_")
                    or ref.Layer.casefold() not in tgv_layers.AIR_BY_LAYER):
                continue
            point = _point(ref.InsertionPoint)
            if any(abs(math.dist(point,p)-200)<=_EPS for p in starts):
                handles.append(ref.Handle)
        return handles
    except (pywintypes.com_error,TypeError,AttributeError) as exc:
        raise CadError("Не удалось проверить вентблоки. Повтори считывание осей.") from exc
    finally:
        if group is not None:
            group.Delete()


def _infer_tags(doc, axes, tags):
    from tgv_axon import _station

    for handle in _unit_handles(doc, [row[0] for _,_,row in axes]):
        try:
            center,dx,dy,_ = _guide_frame(doc,handle)
        except CadError:
            continue
        for i,(_,_,row) in enumerate(axes):
            for side in (-1,1):
                face = center[0]+200*side*dx, center[1]+200*side*dy, center[2]
                if math.dist(face,row[0])<=_EPS:
                    if tags[i]:
                        raise CadError("У начала оси несколько вентблоков. Проверь план.")
                    tags[i] = handle,side
    if not any(tags):
        return
    for i,(_,_,row) in enumerate(axes):
        if tags[i]:
            continue
        hits = {tag[0] for tag,(_,_,root) in zip(tags,axes) if tag and tag[1]
                and any(_station(a,b,row[0]) is not None for a,b in zip(root,root[1:]))}
        if len(hits)==1:
            tags[i] = hits.pop(),0


def _guided(doc, items, axes, result):
    from tgv_axon import _station

    tags = [_guide_tag(item) if layer == _GUIDE and kind == "AcDbPolyline" else None
            for item,kind,layer in items]
    if not any(tags) and all(layer==_GUIDE and kind=="AcDbPolyline" for _,kind,layer in items):
        _infer_tags(doc,axes,tags)
    if not any(tags):
        return
    if not all(tags):
        raise CadError("Выдели оси с привязкой к вентблокам отдельно от остальных линий.")
    groups = {}
    for (handle,side), (_,_,points) in zip(tags,axes):
        groups.setdefault(handle,[]).append((side,points))
    paths, anchors, layers, ports = [], [], set(), []
    for handle, group in groups.items():
        center, dx, dy, layer = _guide_frame(doc,handle)
        anchors.append(center)
        layers.add(layer)
        roots, branches = {}, []
        for side,points in group:
            if not side:
                branches.append(points)
                continue
            a,b = points[:2]
            face = (center[0]+200*side*dx,center[1]+200*side*dy,center[2])
            x,y = b[0]-a[0], b[1]-a[1]
            if (side in roots or math.dist(face,a)>_EPS or abs(x*dy-y*dx)>_EPS
                    or side*(x*dx+y*dy)<=_EPS):
                raise CadError("Ось должна начинаться на грани своего вентблока и выходить наружу.")
            roots[side] = points
            ports.append([center,a])
        if not roots:
            raise CadError("Выдели ответвление вместе с основной осью вентблока.")
        # Only the diagram connects the two ports. No line is drawn inside
        # the physical block. A single port starts at the riser centre.
        if len(roots)==2:
            first,second = roots.values()
            main = first[:0:-1] + second[1:]
        else:
            main = (center,)+next(iter(roots.values()))[1:]
        for branch in branches:
            if not any(_station(a,b,branch[0]) is not None
                       for root in roots.values() for a,b in zip(root,root[1:])):
                raise CadError("Выдели ось, к которой подходит ответвление.")
        paths.extend((main,*branches))
    if len(layers.intersection(tgv_layers.AIR_BY_LAYER))>1:
        raise CadError("Для одной схемы выдели только вытяжку или только приток.")
    result.update(paths=paths, guidePorts=ports, **tgv_layers.selected_air(layers))
    if len(anchors)==1:
        result["anchorPoint"] = anchors[0]
    else:
        result["anchorPoints"] = anchors
    key = [result["geometry"],tags,anchors,sorted(layers)]
    result["geometry"] = hashlib.sha256(json.dumps(key,allow_nan=False).encode()).hexdigest()


def connected_axes(doc, selected, axes, snapshot):
    """Keep the plan snapshot physical. Only the diagram joins the two faces."""
    items = [(o, o.ObjectName, getattr(o, "Layer", "").casefold()) for o in selected]
    if not any(item[2]==_GUIDE for item in items):
        return None
    result = dict(snapshot, source="axes", anchorPoint=None)
    _guided(doc, items, axes, result)
    return result if result["geometry"] != snapshot["geometry"] else None


def read(doc, expected, handles=None, *, pinned=False):
    """Snapshot the current selection, optionally retaining the preview's pick order."""
    units = ventilation._check_document(doc,expected)
    n = len(handles) if pinned and isinstance(handles,list) else doc.PickfirstSelectionSet.Count
    if not 1 <= n <= MAX_OBJECTS:
        raise CadError("Выдели оси, готовые трассы или блоки разводки.")
    if handles is not None and (not isinstance(handles,list) or len(handles)!=n
            or not all(isinstance(h,str) and h for h in handles) or len(set(handles))!=n):
        raise CadError("Выделение изменилось. Считай объекты заново.")
    if pinned:
        if not handles:
            raise CadError("Считайте исходную сеть повторно.")
        try:
            selected = [doc.HandleToObject(h) for h in handles]
            owner = doc.ModelSpace.ObjectID
            if any(item.OwnerID != owner or item.Handle != h for item,h in zip(selected,handles)):
                raise CadError("Исходные объекты больше не находятся в модели.")
        except Exception as error:
            raise CadError("Не удалось повторно найти исходные объекты в модели.") from error
    else:
        selected = geometry_tools.checked_selection(doc,expected,handles)
    if len(selected)!=n:
        raise CadError("Выдели объекты только в пространстве модели.")
    if handles:
        order = {h:i for i,h in enumerate(handles)}
        selected.sort(key=lambda o: order[o.Handle])
    items = [(o,o.ObjectName,getattr(o,"Layer","").casefold()) for o in selected]
    types = {k for _,k,_ in items}
    layers = {l for _,_,l in items}
    if _BLOCK not in types and len(layers.intersection(tgv_layers.AIR_BY_LAYER)) > 1:
        raise CadError("Для одной схемы выдели только вытяжку или только приток.")
    air = tgv_layers.selected_air(layers)
    extra = {}
    if _BLOCK in types:
        if len(types) != 1:
            raise CadError("Выдели блоки разводки отдельно от остальных объектов.")
        source = "block" if n == 1 else "blocks"
        cache, paths, anchors, groups = {}, [], [], []
        count = 0
        for ref in selected:
            local, origin = _block_paths(doc, ref, cache)
            count += sum(len(path)-1 for path in local)
            if count > ventilation.MAX_AXES:
                raise CadError(f"В выбранных разводках больше {ventilation.MAX_AXES} участков. Раздели выделение.")
            paths.extend(local)
            groups.append(len(local))
            anchors.append(origin)
        if n > 1:
            extra.update(pathGroups=groups, blockAir=[tgv_layers.AIR_BY_LAYER.get(l) for _,_,l in items])
    elif (types <= {_LINE,"AcDbPolyline"}
          and not {tgv_layers.AXIS.casefold(),tgv_layers.OUTLINE.casefold()} <= layers
          and not (air and any(_is_axis(*item) for item in items))):
        # Share the plan reader's hash without doing a second COM selection walk.
        result, axes, _ = ventilation._snapshot_items(expected,units,selected)
        result.update(paths=[list(points) for _,_,points in axes],source="axes",anchorPoint=None,**air)
        if _GUIDE in layers:
            _guided(doc,items,axes,result)
        if ventilation._check_document(doc,expected)!=units:
            raise CadError("Единицы модели изменились. Считай выделение заново.")
        return result
    else:
        paths, anchors = _restore(items)
        source = "plan"
    anchor = anchors[0] if len(anchors) == 1 else None
    if len(anchors) > 1:
        extra["anchorPoints"] = anchors
    ids = [o.Handle for o in selected]
    raw = json.dumps([expected,units,ids,source,paths,anchor,air,extra],allow_nan=False,
                     separators=(",",":")).encode("ascii")
    if ventilation._check_document(doc,expected)!=units:
        raise CadError("Единицы модели изменились. Считай выделение заново.")
    return dict(document=expected, paths=paths, handles=ids, anchorPoint=anchor, **air, **extra,
                source=source, count=sum(len(path)-1 for path in paths),
                geometry=hashlib.sha256(raw).hexdigest(),
                length=math.fsum(math.dist(a,b) for path in paths for a,b in zip(path,path[1:])))
