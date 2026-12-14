"""Read model-space axes, equipment ports and optional wall edges. No DWG edits."""

from collections import Counter
from itertools import product
import math
import time
import uuid

import autocad
from autocad import CadError
import axon_selection
import geometry_tools
import tgv_layers
from vent_rules import ARC_SAGITTA, MAX_ANCHORS, MAX_SEGMENTS


_LINE, _ARC, _POLY, _BLOCK = "AcDbLine", "AcDbArc", "AcDbPolyline", "AcDbBlockReference"
_Z = (0., 0., 1.)
_EPS = 1e-5
_AIR = tgv_layers.AIR_BY_LAYER
_GUIDE = tgv_layers.GUIDES.casefold()
_MAX_OBJECTS = 20000
_SECONDS = 25
_LIMIT = "Слишком много объектов. Выбери участок сети и повтори проверку."
_CURVES = "Дуги проверены по хордам с точностью до 0,1 мм."
_NOMINAL = "Выделяй только оси труб на отдельных слоях. Контуры могут дать лишние замечания."


def _items(collection, limit, deadline):
    count = collection.Count
    if count > limit:
        raise CadError(_LIMIT)
    for i in range(count):
        if time.monotonic() > deadline:
            raise CadError("Чтение заняло слишком долго. Выбери меньший участок сети.")
        yield collection.Item(i)


def wall_layers(doc):
    """Offer local layers only. Never resolve external references."""
    names = [obj.Name for obj in _items(doc.Layers, 5000, time.monotonic()+_SECONDS)]
    return sorted((n for n in names if "|" not in n and n.casefold() not in _AIR
                   and n.casefold() != _GUIDE), key=str.casefold)


def _literal(name):
    # DXF 8 uses wildcard matching. Do not interpret punctuation from a layer name.
    return "".join(("\u0060" if c in "\u0060#@.*?~[],-" else "")+c for c in name)


def _model(doc, names, deadline):
    """A temporary named selection avoids thousands of calls into unrelated layers."""
    space = doc.ModelSpace
    owner = space.ObjectID
    layers = {n.casefold() for n in names}
    pattern = ",".join(_literal(n) for n in names)
    sets = getattr(doc, "SelectionSets", None)
    if sets is not None and len(pattern) < 500:
        import pythoncom
        import pywintypes
        group = None
        try:
            group = sets.Add("CST_SCAN_" + uuid.uuid4().hex)
            geometry_tools.select_preserving_pickfirst(
                doc, group, 5, None, None, autocad.array((8,), pythoncom.VT_I2),
                autocad.array((pattern,), pythoncom.VT_VARIANT))
            return [(o, n) for o in _items(group, _MAX_OBJECTS, deadline)
                    if o.OwnerID == owner and (n := o.Layer).casefold() in layers]
        except CadError:
            raise
        except (pywintypes.com_error, TypeError, AttributeError):
            # Some hosts expose ModelSpace but cannot marshal Select filters.
            pass
        finally:
            if group is not None:
                group.Delete()  # Never Erase the entities in the temporary selection.
    return [(o, name) for o in _items(space, _MAX_OBJECTS, deadline)
            if (name := o.Layer).casefold() in layers]


def _p(coords):
    p = tuple(coords)
    if len(p) != 3 or not all(math.isfinite(x) and abs(x) < 1e15 for x in p):
        raise ValueError
    return p


def _mid(a, b):
    return tuple((x+y)/2 for x, y in zip(a, b))


def _arc(center, r, start, sweep, scale):
    if not (math.isfinite(r) and r > 0 and math.isfinite(start) and 0 < abs(sweep) < math.tau):
        raise ValueError
    # Chord sagitta = 2 R sin²(step/4). Use the scaled radius for inserts.
    step = min(math.pi/12, 4*math.asin(math.sqrt(min(1., ARC_SAGITTA/(2*r*scale)))))
    if not step or abs(sweep) > step * MAX_SEGMENTS:
        raise CadError(_LIMIT)
    n = math.ceil(abs(sweep)/step)
    x, y, z = center
    return [(x+r*math.cos(start+sweep*i/n), y+r*math.sin(start+sweep*i/n), z)
            for i in range(n+1)]


class _Curve(list):
    """Vertex chain retaining indices of the chords that approximate real arcs."""

    def __init__(self, vertices, arc_edges=()):
        super().__init__(vertices)
        self.arc_edges = list(arc_edges)


def _points(obj, kind, wall, scale, warnings, deadline):
    arc_edges = []
    if kind == _LINE:
        a, b = _p(obj.StartPoint), _p(obj.EndPoint)
        if not wall and abs(a[2]-b[2]) > _EPS:
            raise ValueError
        pts = [a, b]
    elif kind in (_ARC, _POLY) and math.dist(_p(obj.Normal), _Z) <= 1e-8:
        if kind == _ARC:
            start = obj.StartAngle
            pts = _arc(_p(obj.Center), obj.Radius, start, (obj.EndAngle-start) % math.tau, scale)
            arc_edges.extend(range(len(pts)-1))
            warnings.add(_CURVES)
        else:
            xy, z = tuple(obj.Coordinates), obj.Elevation
            if len(xy) < 4 or len(xy) % 2 or (obj.Closed and not wall):
                raise ValueError
            if len(xy) > 2*(MAX_SEGMENTS+1):
                raise CadError(_LIMIT)
            vertices = [_p((x,y,z)) for x,y in zip(xy[::2],xy[1::2])]
            if obj.Closed and vertices[-1] != vertices[0]:
                vertices.append(vertices[0])
            if not wall and vertices[-1] == vertices[0]:
                raise ValueError
            pts = vertices[:1]
            for i, (a,b) in enumerate(zip(vertices, vertices[1:])):
                if time.monotonic() > deadline:
                    raise CadError(_LIMIT)
                bulge = obj.GetBulge(i)
                if not math.isfinite(bulge):
                    raise ValueError
                if abs(bulge) > 1e-10:
                    k = (1/bulge - bulge)/4
                    x = (a[0]+b[0])/2 - k*(b[1]-a[1])
                    y = (a[1]+b[1])/2 + k*(b[0]-a[0])
                    r = math.hypot(a[0]-x, a[1]-y)
                    start = math.atan2(a[1]-y, a[0]-x)
                    first = len(pts)-1
                    pts.extend(_arc((x,y,z), r, start, 4*math.atan(bulge), scale)[1:-1])
                    arc_edges.extend(range(first, len(pts)))
                    warnings.add(_CURVES)
                pts.append(b)
                if len(pts) > MAX_SEGMENTS+1:
                    raise CadError(_LIMIT)
    else:
        raise ValueError
    if any(math.hypot(a[0]-b[0], a[1]-b[1]) < _EPS for a,b in zip(pts, pts[1:])):
        raise ValueError
    return _Curve(pts, arc_edges)


def _key(p):
    return tuple(round(x, 5) for x in p)


def _edge(a,b):
    return tuple(sorted((_key(a), _key(b))))


def _unit_mark(a,b,edges):
    """Recognise only a closed 400x300 housing, not two 400 mm grille faces."""
    if abs(math.dist(a,b)-300) >= _EPS:
        return False
    x,y = -(b[1]-a[1])*2/3, (b[0]-a[0])*2/3
    pairs = [((p[0]-x,p[1]-y,p[2]), (p[0]+x,p[1]+y,p[2])) for p in (a,b)]
    return all(_edge(*face) in edges for face in pairs+list(zip(*pairs)))


def _marks(outlines, paths):
    """Recognise grille faces and transverse centre marks, never all crossing lines."""
    mids, unit_edges, possible = {}, set(), []
    for handle,a,b in outlines:
        mid, length = _mid(a,b), math.dist(a,b)
        if length < _EPS:
            continue
        if abs(length-400) < _EPS or abs(length-300) < _EPS:
            unit_edges.add(_edge(a,b))
        mids.setdefault(_key(mid), []).append((handle,a,b,length))
        # Standard and tapered end caps. The far face has full or half width.
        dx, dy = b[0]-a[0], b[1]-a[1]
        for k in (-math.sqrt(3), -math.sqrt(3)/2, math.sqrt(3)/2, math.sqrt(3)):
            possible.append(((mid[0]-k*dy, mid[1]+k*dx, mid[2]), mid, dx, dy, length))
    # A detached grille can be a short distance beyond the endpoint. Compare
    # only nearby endpoints, keeping the face towards the duct, not its far side.
    ends, ports = {}, {}
    cell = lambda p: (math.floor(p[0]/100), math.floor(p[1]/100))
    for path in paths:
        if len(path)==2 and not getattr(path, "arc_edges", ()):
            for a,b in (path, path[::-1]):
                ends.setdefault(cell(b), []).append((a,b))
    checks = 0
    for p, far, dx, dy, width in possible:
        for handle,a,b,size in mids.get(_key(p), ()):
            checks += 1
            if checks > 500_000:
                raise CadError(_LIMIT)
            if (not width/2-_EPS <= size <= 2*width+_EPS
                    or abs(dx*(b[1]-a[1])-dy*(b[0]-a[0])) > _EPS*width):
                continue
            x, y = cell(p)
            for key in product(range(x-1,x+2),range(y-1,y+2)):
                for tail, tip in ends.get(key, ()):
                    checks += 1
                    if checks > 500_000:
                        raise CadError(_LIMIT)
                    if math.dist(p,tip) > 100+_EPS or abs(p[2]-tip[2]) > _EPS:
                        continue
                    u,v = tip[0]-tail[0], tip[1]-tail[1]
                    if ((far[0]-p[0])*u+(far[1]-p[1])*v > 0
                            and abs(u*dx+v*dy) < _EPS*width):
                        ports[_key(p)] = (handle,p)
    return unit_edges, ports.values()


class _Scan:
    def __init__(self):
        self.deadline = time.monotonic()+_SECONDS
        self.paths, self.walls, self.anchors = [], [], []
        self.warnings, self.skipped = set(), Counter()
        self.blocks = {}
        self.remaining = MAX_SEGMENTS

    def add(self, handle, system, pts, wall=False):
        self.remaining -= len(pts)-1
        if self.remaining < 0:
            raise CadError("В осях и стенах больше 6000 звеньев. Выбери меньший участок сети.")
        row = dict(handle=handle, system=system, points=[list(_p(p)) for p in pts])
        if getattr(pts, "arc_edges", ()):
            row["arcEdges"] = pts.arc_edges
        (self.walls if wall else self.paths).append(row)

    def anchor(self, handle, system, point):
        if len(self.anchors) >= MAX_ANCHORS:
            raise CadError(_LIMIT)
        self.anchors.append(dict(handle=handle, system=system, point=list(_p(point))))

    def points(self, obj, wall=False, scale=1.):
        return _points(obj, obj.ObjectName, wall, scale, self.warnings, self.deadline)

    def definition(self, doc, name, scale):
        """Cache local paths, including arcs, before mapping them into the model."""
        cache_key = name, scale
        if cache_key in self.blocks:
            return self.blocks[cache_key]
        definition = doc.Blocks.Item(name)
        if definition.IsXRef or math.dist(_p(definition.Origin), (0,0,0)) > _EPS:
            raise ValueError
        items = [(o, o.ObjectName, o.Layer.casefold())
                 for o in _items(definition, axon_selection.MAX_OBJECTS, self.deadline)]
        paths, anchors, lines = [], [], []
        cost = 0
        for obj, kind, layer in items:
            if kind == _BLOCK:
                anchors.append(_p(obj.InsertionPoint))
            elif axon_selection._is_axis(obj, kind, layer):
                pts = self.points(obj, scale=scale)
                a, b = pts[0], pts[-1]
                if (kind == _LINE and abs(a[0]) < _EPS and abs(b[0]) < _EPS
                        and abs(a[1]+b[1]) < _EPS):
                    continue
                cost += len(pts)-1
                if cost > MAX_SEGMENTS:
                    raise CadError(_LIMIT)
                paths.append(pts)
            elif kind == _LINE:
                lines.append((_p(obj.StartPoint), _p(obj.EndPoint)))
        if name.upper().startswith(("CST_OV_UNIT_", "CST_OV_SHAFT_")):
            if len(lines)<4:
                raise ValueError
            # The first four edges are the housing. Neither centre mark is a duct.
            anchors = [_mid(a,b) for a,b in lines[:4]
                       if name.upper().startswith("CST_OV_SHAFT_") or abs(a[0]-b[0]) < _EPS]
            paths = []
        elif not paths and name.upper().startswith("CST_OV_ASSEMBLY_"):
            paths = axon_selection._plain_assembly(items)
            anchors.extend((paths[0][0], paths[0][-1], paths[1][-1]))
            self.warnings.add("Упрощённая разводка проверена по восстановленным осям без скруглений.")
        elif not paths:
            raise ValueError
        else:
            _, faces = _marks([(None, a, b) for a,b in lines], paths)
            anchors.extend(p for _,p in faces)
        self.blocks[cache_key] = paths, anchors
        return paths, anchors

    def insert(self, doc, ref, layer):
        handle, name, origin = ref.Handle, ref.Name, _p(ref.InsertionPoint)
        if not name.upper().startswith(("CST_OV_PAIR_", "CST_OV_ASSEMBLY_", "CST_OV_UNIT_", "CST_OV_SHAFT_")):
            # User grille references are placed on the duct face. Do not recurse into user DWGs.
            if not name.upper().startswith(("CST_OV_AXON_", "*")):
                self.anchor(handle, layer, origin)
            return
        sx, sy, angle = ref.XScaleFactor, ref.YScaleFactor, ref.Rotation
        if (not all(map(math.isfinite, (sx,sy,angle))) or sx == 0
                or not math.isclose(abs(sx),abs(sy)) or math.dist(_p(ref.Normal),_Z) > 1e-8):
            raise ValueError
        c, s = math.cos(angle), math.sin(angle)

        def transform(p):
            x, y = p[0]*sx, p[1]*sy
            return (origin[0]+x*c-y*s, origin[1]+x*s+y*c, origin[2])

        paths, anchors = self.definition(doc, name, abs(sx))
        for path in paths:
            self.add(handle, layer, _Curve((transform(p) for p in path), getattr(path, "arc_edges", ())))
        for p in anchors:
            self.anchor(handle, layer, transform(p))

    def ready(self, doc, rows):
        by_layer = {layer: ([], []) for layer in tgv_layers.SYSTEMS.values()}
        cost = 0
        for obj, layer in rows:
            if time.monotonic() > self.deadline:
                raise CadError(_LIMIT)
            key = layer.casefold()
            if key not in _AIR:
                continue
            layer = tgv_layers.SYSTEMS[_AIR[key]]
            paths, outlines = by_layer[layer]
            kind = obj.ObjectName
            if kind == _BLOCK:
                try:
                    self.insert(doc, obj, layer)
                except ValueError:
                    self.skipped["блоков"] += 1
            elif kind in (_LINE, _ARC):
                try:
                    if axon_selection._is_axis(obj, kind, key):
                        pts = self.points(obj)
                        cost += len(pts)-1
                        if cost > MAX_SEGMENTS+len(rows):
                            raise CadError(_LIMIT)
                        paths.append((obj.Handle,pts))
                    elif kind == _LINE:
                        outlines.append((obj.Handle, _p(obj.StartPoint), _p(obj.EndPoint)))
                except ValueError:
                    self.skipped["объектов вентиляции"] += 1
        for layer, (paths, outlines) in by_layer.items():
            edges, ports = _marks(outlines, [path for _,path in paths])
            for handle, point in ports:
                self.anchor(handle, layer, point)
            for handle, path in paths:
                a, b = path[0], path[-1]
                if len(path) == 2 and not path.arc_edges and _unit_mark(a,b,edges):
                    continue
                self.add(handle, layer, path)

    def selection(self, doc, wall_key):
        if doc.PickfirstSelectionSet.Count > MAX_SEGMENTS:
            raise CadError(_LIMIT)
        picked = geometry_tools.checked_selection(doc, doc.HWND)
        rows = [(o,o.Layer) for o in picked if o.Layer.casefold() != wall_key]
        guides = any(n.casefold() == _GUIDE for _,n in rows)
        ready = []
        for obj, layer in rows:
            if time.monotonic() > self.deadline:
                raise CadError(_LIMIT)
            kind = obj.ObjectName
            if layer.casefold() in _AIR and kind != _POLY:
                if guides:
                    self.warnings.add("Выбраны направляющие. Готовая вентиляция исключена из проверки.")
                else:
                    ready.append((obj,layer))
                continue
            if kind not in (_LINE, _POLY, _ARC):
                self.skipped["объектов выделения"] += 1
                continue
            try:
                pts = self.points(obj)
            except ValueError:
                self.skipped["осей"] += 1
                continue
            self.add(obj.Handle, layer, pts)
            if layer.casefold() != _GUIDE:
                self.warnings.add(_NOMINAL)
        if ready:
            self.warnings.add("На слоях вентиляции учтены только распознанные оси и блоки CadStudio.")
            self.ready(doc, ready)


def capture(doc, scope, wall_layer=""):
    """Read the pre-checked millimetre document, respecting model-space ownership."""
    if scope not in ("network","selection") or not isinstance(wall_layer,str):
        raise CadError("Выбери область проверки и слой стен.")
    scan = _Scan()
    if wall_layer and wall_layer not in wall_layers(doc):
        raise CadError("Слой стен недоступен. Обнови список слоёв.")
    wall_key = wall_layer.casefold()
    if scope == "selection":
        scan.selection(doc, wall_key)
    names = list(tgv_layers.SYSTEMS.values()) if scope == "network" else []
    if wall_layer:
        names.append(wall_layer)
    if names and getattr(doc, "PickfirstSelectionSet", None) is not None and doc.PickfirstSelectionSet.Count > MAX_SEGMENTS:
        raise CadError(_LIMIT)
    rows = _model(doc, names, scan.deadline) if names else []
    if scope == "network":
        scan.ready(doc, rows)
    if not scan.paths:
        if scope == "network":
            raise CadError("Готовых осей CadStudio не найдено. Выдели оси труб и выбери проверку выделения.")
        raise CadError("Выдели в модели отрезки, дуги или открытые полилинии осей отдельно от стен и контуров.")
    if wall_layer:
        for obj, layer in rows:
            if layer.casefold() == wall_key:
                try:
                    pts = scan.points(obj, wall=True)
                except ValueError:
                    scan.skipped["объектов слоя стен"] += 1
                    continue
                scan.add(obj.Handle, layer, pts, wall=True)
        if not scan.walls:
            scan.warnings.add("На выбранном слое нет доступных линий стен. Пересечения со стенами не проверены.")
        else:
            scan.warnings.add("Пересечения со стенами проверены в проекции на план без учёта высоты.")
    for label, count in scan.skipped.items():
        scan.warnings.add(f"Число пропущенных {label} с неподдерживаемой геометрией или типом составляет {count}.")
    return dict(paths=scan.paths, walls=scan.walls, anchors=scan.anchors, warnings=sorted(scan.warnings))
