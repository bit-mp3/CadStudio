"""Plan symbols and native entities for the TGV drawing profile."""

import math

import autocad
from autocad import CadError


def _frame(origin, vector):
    x, y, z = origin
    ux, uy, _ = vector

    def point(a, b):
        return x + a*ux - b*uy, y + a*uy + b*ux, z

    return point


def _round_marks(data, width, directions):
    """Draw the bowed stroke inside each round sign, including the tee itself."""
    for center, r in data["circles"]:
        if r != width/2:
            continue
        # A tee sign is half a width from the branch endpoint. Its centre
        # lies on the branch axis, not the trunk axis.
        def distance(axis):
            a, b = axis
            u, v = b[0]-a[0], b[1]-a[1]
            t = max(0, min(1, ((center[0]-a[0])*u+(center[1]-a[1])*v)/(u*u+v*v)))
            return math.dist(center, (a[0]+u*t, a[1]+v*t, a[2]))
        index = min(range(len(directions)), key=lambda i: distance(data["axes"][i]))
        a, b = data["axes"][index]
        side = directions[index]
        theta = math.atan2(b[1]-a[1], b[0]-a[0]) + side*math.pi/4
        # Endpoints lie on a diameter. Sagitta is 1/4 of the sign radius.
        normal = theta + side*math.pi/2
        offset = 1.875*r
        o = (center[0]-offset*math.cos(normal), center[1]-offset*math.sin(normal), center[2])
        delta = math.atan2(r, offset)
        data["arcs"].append((o, math.hypot(offset, r),
                             (normal-delta) % math.tau, (normal+delta) % math.tau))


def grille_lines(p, terminal, reverse, design, width=0):
    """Draw from the centre of the duct face in local axial/transverse coordinates."""
    half = terminal / 2
    depth = half * math.sqrt(3)
    if not design:
        face, base = (depth, 0) if reverse else (0, depth)
        return [(p(0, -half), p(0, half)), (p(depth, -half), p(depth, half)),
                (p(face, 0), p(base, half)), (p(face, 0), p(base, -half))]
    # A narrow terminal must still meet both walls of the connected duct.
    near, far = (half, half/2) if reverse else (max(half/2, width/2), half)
    a, b = p(0, near), p(0, -near)
    c, d = p(depth, -far), p(depth, far)
    lines = [(a,b), (b,c), (c,d), (d,a)]
    if design in (2, 3):
        lines.append((a,c))
        if design == 3:
            lines.append((d,b))
    elif design == 4:
        for u in (.6, .2, -.2, -.6):
            lines.append((p(0, near*u), p(depth, far*u)))
    return lines


def _terminal(data, origin, vector, free, width, terminal, reverse, slash, shaded=False, design=0):
    p = _frame(origin, vector)
    lines = data["lines"]
    # A DWG reference replaces only the grille. Leave the marks on the duct.
    if design is not None:
        lines.extend(grille_lines(p, terminal, reverse, design, width))
    # In the source the band starts 100 mm behind the face and is 30 mm long
    # on a 75 mm duct. Short outlets keep the band clear of the fitting.
    # Keep the 100 and 130 mm stations even on the short tee branch.
    tee = shaded and any(math.dist(c, p(-free-width/2, 0)) < 1e-5
                         for c, _ in data["circles"][:data["tees"]])
    ring = shaded and not tee and free >= 2*width
    unit = min(width/75, (free-1.10*width)/135 if ring else free/135)
    for distance in (100, 130):
        lines.append((p(-distance*unit, -width/2), p(-distance*unit, width/2)))
    center = p(-115*unit, 0)
    data["circles"].append((center, 5*unit))
    # Keep the original fixed plan angle for the unshaded profile.
    if shaded:
        ux, uy, _ = vector
        slash = (5*math.sqrt(3)*ux+5*uy, 5*math.sqrt(3)*uy-5*ux)
    lines.append(tuple((center[0]+s*unit*slash[0], center[1]+s*unit*slash[1], center[2])
                       for s in (-1, 1)))
    if ring:
        data["circles"].append((p(-min(width*205/75, free-0.60*width), 0), width/2))
    elif not shaded and free >= width*3.25:
        data["circles"].append((p(-width*205/75, 0), width/2))


def _unit(data, origin, vector, w, h):
    p = _frame(origin, vector)
    x, y = w/2, h/2
    for side in (-1, 1):
        data["lines"].extend([(p(-x, side*y), p(x, side*y)), (p(side*x, -y), p(side*x, y))])
    mid = p(-.3*w, .25*h)
    data["lines"].extend([(p(-x, -y), mid), (mid, p(x,y))])
    data["axes"].append((p(0, -y), p(0, y)))


def _indices(settings, key, count):
    indices = settings.get(key, [])
    if (not isinstance(indices, list) or len(indices) > count
            or any(type(i) is not int or not 0 <= i < count for i in indices)
            or len(set(indices)) != len(indices)):
        raise ValueError("Состав трассы изменился. Заново выбери участки и решётки.")
    return set(indices)


def _outlet_map(settings, key, count):
    """Only accept canonical, zero-based JSON keys for currently present outlets."""
    values = settings.get(key, {})
    if (not isinstance(values, dict) or len(values) > count
            or not values.keys() <= {str(i) for i in range(count)}):
        raise ValueError("Проверь номера выходов и оформление решёток.")
    return values


def _outlet_ref(raw, index, point, vector, mirror, reverse):
    """Use the outlet centre, never coordinates or commands supplied by the UI."""
    import vent_blocks

    if not isinstance(raw, dict) or not vent_blocks._named(raw.get("name")):
        raise ValueError("Выбери блок для выхода из текущего чертежа.")
    document = raw.get("document")
    if (not isinstance(document, str) or not 1 <= len(document) <= 20 or not document.isascii()
            or not document.removeprefix("-").isdigit() or int(document) == 0):
        raise ValueError("Обнови список блоков текущего чертежа.")
    try:
        scale, offset = vent_blocks._settings(raw)
        handle = vent_blocks._handle(raw.get("handle"))
    except CadError as exc:
        raise ValueError(str(exc)) from exc
    # Mirror the direction, never the block contents or the user's local offset.
    # The containing assembly owns the final rotation about its insertion point.
    dx, dy, _ = vector
    heading = math.degrees(math.atan2(dy, -dx if mirror else dx))
    angle = (heading + offset + (180 if reverse else 0)) % 360
    return dict(index=index, name=raw["name"], handle=handle, document=document,
                point=point, scale=scale, angle=angle)


def _path(routes, width, radius, ends, terminal, unit, settings=None, mirror=False, rotation=0):
    import tgv_path

    if type(unit) is not bool or ends not in ("none", "start", "end", "both"):
        raise ValueError("Проверь параметры окончаний и вентблока.")
    if type(width) is not int or not 1 <= width <= 100000:
        raise ValueError("Ширина канала должна быть целым числом в мм.")
    if ends != "none" and (type(terminal) is not int or not width <= terminal <= 100000):
        raise ValueError("Окончание должно быть не уже канала. Задай целое число в мм.")
    if unit and width > 300:
        raise ValueError("Вентблок 400×300 вмещает канал шириной до 300 мм.")
    if radius is None:
        # A smooth 50 mm centreline radius for the sample's 75 mm duct.
        radius = round(width*2/3, 3)
    routes = tgv_path.join_routes(routes)
    settings = settings or {}
    data = tgv_path.build(routes, width, radius=radius, ends=ends, terminal=terminal,
                          unit=unit, unit_point=settings.get("unitPoint"))
    side = settings.get("shadow", "none")
    if side not in ("auto", "left", "right", "none"):
        raise ValueError("Выбери направление дуги.")
    directions = []
    if side != "none":
        from tgv_shade import mark_directions
        if mirror and side != "auto":
            side = "right" if side == "left" else "left"
        flips = _indices(settings, "flips", len(data["axes"]))
        directions = mark_directions(data, side, flips)
        data["shadeAxes"] = list(data["axes"])
    del data["walls"], data["run_counts"]
    reversed_ends = _indices(settings, "reverseEnds", len(data["ends"]))
    designs = _outlet_map(settings, "endDesigns", len(data["ends"]))
    if any(type(value) is not int or not 0 <= value <= 4 for value in designs.values()):
        raise ValueError("Проверь номера выходов и оформление решёток.")
    blocks = _outlet_map(settings, "endBlocks", len(data["ends"]))
    data["grilles"] = []
    angle = math.radians(-30 - rotation)
    slash = ((-10 if mirror else 10)*math.cos(angle), 10*math.sin(angle))
    for i, (point, vector, available) in enumerate(data["ends"]):
        reverse = i in reversed_ends
        design = designs.get(str(i), 0)
        if str(i) in blocks:
            ref = _outlet_ref(blocks[str(i)], i, point, vector, mirror, reverse)
            data.setdefault("blockRefs", []).append(ref)
            design = None
        _terminal(data, point, vector, available, width, terminal, reverse,
                  slash, bool(directions), design)
        data["grilles"].append((point, _frame(point, vector)(terminal*math.sqrt(3)/2, 0)))
    if directions:
        _round_marks(data, width, directions)
    for point, vector in data["units"]:
        _unit(data, point, vector, 400, 300)
    return data


def plan(axes, raw):
    opts = raw.get("tgv", {})
    if not isinstance(opts, dict):
        raise CadError("Проверь параметры воздуховода.")
    guides = opts.get("hideGuides", False)
    thin = opts.get("thin", False)
    if type(guides) is not bool or type(thin) is not bool:
        raise CadError("Проверь настройки осей и толщин линий.")
    routes = [points for _, _, points in axes]
    try:
        data = _path(routes, raw["width"], raw.get("radius"), opts.get("ends", "end"),
                     opts.get("terminal", 200), opts.get("unit", False), opts)
    except ValueError as exc:
        raise CadError(str(exc)) from exc
    # Older windows can still send hideGuides. Never move a source object.
    data.update(style="tgv", thin=thin, hideGuides=False)
    return data


def _mirror(data):
    def point(p):
        return (-p[0], p[1], p[2])
    for key in ("lines", "axes"):
        data[key] = [(point(a), point(b)) for a, b in data[key]]
    for key in ("arcs", "axis_arcs"):
        data[key] = [(point(c), r, (math.pi-b) % math.tau, (math.pi-a) % math.tau)
                     for c, r, a, b in data[key]]
    data["circles"] = [(point(c), r) for c, r in data["circles"]]
    for key in ("shadeAxes", "grilles"):
        if key in data:
            data[key] = [tuple(point(p) for p in vertices) for vertices in data[key]]
    for ref in data.get("blockRefs", ()):
        ref["point"] = point(ref["point"])


def preset(kind, w, h, duct, terminal, angle, mirror, thin, settings=None):
    """Use the same generator as freehand paths, with the unit fixed at the insertion point."""
    if type(thin) is not bool:
        raise ValueError("Проверь толщину линий.")
    data = dict(style="tgv", kind=kind, angle=angle, thin=thin,
                lines=[], arcs=[], axes=[], axis_arcs=[], circles=[])
    if kind in ("pair", "assembly", "unit"):
        _unit(data, (0,0,0), (1,0,0), w, h)
        data["axes"].append(((-w/2,0,0), (w/2,0,0)))
    if kind in ("pair", "assembly"):
        x, y, u = w/2, h/2, duct/75
        if kind == "assembly":
            left, right = -x-336*u, x+377*u
            top = max(367*u, y+terminal/2+duct)
            tee = -max(478*u, y+terminal/2+duct)
            bottom = tee-866*u
            routes = [[(-x,0,0),(left,0,0),(left,top,0)],
                      [(x,0,0),(right,0,0),(right,bottom,0)],
                      [(right,tee,0),(right-211*u,tee,0)]]
        else:
            left, right = -x-356*u, x+439*u
            routes = [[(-x,0,0),(left,0,0),(left,-max(425*u,y+terminal/2+duct),0)],
                      [(x,0,0),(right,0,0),(right,max(309*u,y+terminal/2+duct),0)]]
        paths = _path(routes, duct, None, "end", terminal, False, settings, mirror, angle)
        for key in ("lines", "arcs", "axes", "axis_arcs", "circles"):
            data[key].extend(paths[key])
        for key in ("shadeAxes", "grilles", "blockRefs"):
            if key in paths:
                data[key] = paths[key]
    if mirror:
        _mirror(data)
    return data


def records(data, layers):
    """A stable order also lets the block writer detect edits to an existing definition."""
    if data.get("style")=="tgv":
        outer, center = layers[:2]
        wall, axis = (20, 9) if data.get("thin") else (70 if data.get("kind")=="axon" else 100, 50)
    else:
        outer = center = layers[0] if layers else "0"
        wall = axis = None
    for key, layer, weight, kind in [
            ("lines", outer, wall, "Line"), ("arcs", outer, wall, "Arc"),
            ("circles", outer, wall, "Circle"), ("ellipses", outer, wall, "Ellipse"),
            ("axes", center, axis, "Line"),
            ("axis_arcs", center, axis, "Arc")]:
        for values in data.get(key, ()):
            yield kind, values, layer, weight


def appearance(data, layers, kind, weight):
    """Keep the original drafting conventions without auxiliary layers."""
    if kind == "Solid":
        return 9, "Continuous", 1.0
    if weight in (9, 50):
        return (7 if data.get("kind") == "axon" else 6,
                getattr(layers, "axis_type", "ByLayer"), 10.0)
    return 256, "Continuous" if weight is not None else "ByLayer", 1.0


def emit(space, data, layers, created):
    for kind, values, layer, weight in records(data,layers):
        # Retry only a rejected COM instruction. Replaying a whole duct could
        # leave duplicate lines after a temporary AutoCAD busy response.
        args = tuple(autocad.array(v) if isinstance(v,(tuple,list)) else v for v in values)
        obj = autocad.cad_call(lambda: getattr(space, "Add"+kind)(*args))
        created.append(obj)
        color, linetype, scale = appearance(data, layers, kind, weight)
        for key,value in (("Layer",layer),("Color",color),("Linetype",linetype),
                          ("LinetypeScale",scale),("Lineweight",weight if weight is not None else -1)):
            autocad.cad_call(lambda: setattr(obj,key,value), property_name=key)

