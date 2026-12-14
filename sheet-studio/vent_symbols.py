"""Parametric plan symbols shared by the preview and the CAD block writer."""

from math import cos, sin, sqrt, pi, tau

import duct_path
import tgv_layers
import tgv_style


def _decoration(kind, design, width, height, mirror):
    """Local graphics only. Keep the ports, centre marks and route geometry intact."""
    x = (-1 if mirror else 1) * width / 2
    y = -height if kind == "wall" else height
    base = 0 if kind == "wall" else -height/2

    def point(u, v):
        return (u*x, base + v*y, 0)

    def frame(dx=0, dy=0):
        a, b = point(-1+dx, dy), point(1-dx, dy)
        c, d = point(1-dx, 1-dy), point(-1+dx, 1-dy)
        return [(a,b), (b,c), (c,d), (d,a)]

    result = []
    if (kind == "wall" and design == 1) or (kind == "shaft" and design == 3):
        inset = min(width, height) * .14
        result.extend(frame(2*inset/width, inset/height))
    elif design in (2, 3):
        result.append((point(-1, 0), point(1, 1)))
        if design == 3:
            result.append((point(-1, 1), point(1, 0)))
    elif design == 4:
        # Four equally spaced slats leave the central axis unobstructed.
        for i in range(1, 5):
            if kind == "wall":
                result.append((point(-1, i/5), point(1, i/5)))
            else:
                u = 2*i/5 - 1
                result.append((point(u, 0), point(u, 1)))
    return result


def symbol(options):
    tgv_layers.system(options.get("air", "exhaust"))
    kind = options.get("kind")
    profile = options.get("style", "plain")
    if profile not in ("plain", "tgv"):
        raise ValueError("Выбери оформление узла.")
    if kind not in ("assembly", "unit", "shaft", "end") and not (kind in ("pair","wall") and profile=="tgv"):
        raise ValueError("Выбери тип узла.")
    rotation = options.get("angle", 0)
    mirror = options.get("mirror", False)
    if type(rotation) is not int or rotation not in (0, 90, 180, 270) or type(mirror) is not bool:
        raise ValueError("Проверь ориентацию узла.")
    design = options.get("design", 0)
    if type(design) is not int or not 0 <= design <= 4:
        raise ValueError("Выбери один из пяти вариантов оформления.")

    def dimension(name, fallback):
        value = options.get(name, fallback)
        if type(value) is not int or not 1 <= value <= 100000:
            raise ValueError("Задай размеры в целых мм от 1 до 100000.")
        return value

    reverse = profile=="tgv" and kind in ("wall","end") and bool(tgv_style._indices(options,"reverseEnds",1))
    if profile=="tgv" and kind=="wall":
        if type(options.get("thin",False)) is not bool:
            raise ValueError("Проверь толщину линий.")
        # Separate wall symbol. Anchor at the centre of its short outer face.
        height=dimension("wallLength",550)
        side=dimension("wallWidth",100)
        w=side/2
        t=-height-30
        a,b,c,d=(-w,0,0),(w,0,0),(w,-height,0),(-w,-height,0)
        limit=t-side*sqrt(3)/2
        base, tip = (limit,t) if reverse else (t,limit)
        e,f,g=(-w,base,0),(w,base,0),(0,tip,0)
        lines = [(a,b),(b,c),(c,d),(d,a),(e,f),(f,g),(g,e)]
        if design:
            lines.extend(_decoration(kind, design, side, height, mirror))
        return dict(lines=lines,arcs=[],angle=rotation,
                    kind=kind,style=profile,thin=options.get("thin",False),grilles=[((0,t,0),(0,limit,0))])

    w = dimension("boxWidth", 400) if kind != "end" else 400
    h = dimension("boxDepth", 300) if kind != "end" else 300
    duct = dimension("duct", 75) if kind in ("pair", "assembly") else 75
    end = dimension("terminal", 200) if kind in ("pair", "assembly", "end") else 200
    if kind in ("pair", "assembly") and (duct > h or not duct <= end <= 4 * duct):
        raise ValueError("Канал должен помещаться в блок. Ширина окончания от 1 до 4 ширин канала.")
    if profile=="tgv" and kind in ("assembly","pair","unit"):
        data = tgv_style.preset(kind, w, h, duct, end, rotation, mirror, options.get("thin",False), options)
        if design:
            # The first four edges are also used to locate the unit in a drawing.
            # Only replace the two strokes after those edges, before the ductwork.
            data["lines"][4:6] = _decoration(kind, design, w, h, mirror)
        return data

    lines, arcs = [], []

    def point(x, y, z=0):
        return (-x if mirror else x, y, z)

    def line(x1, y1, x2, y2):
        lines.append((point(x1, y1), point(x2, y2)))

    def terminal(x, y, ux, uy):
        # The base of the triangular end is perpendicular to the duct.
        def at(a, b):
            return x + a * ux - b * uy, y + a * uy + b * ux
        depth = end * sqrt(3) / 2
        line(*at(0, -end/2), *at(0, end/2))
        line(*at(depth, -end/2), *at(depth, end/2))
        for side in (-1, 1):
            line(*at(depth if reverse else 0,0), *at(0 if reverse else depth, side * end/2))

    def band(x, y, ux, uy):
        for distance in (duct * 4/3, duct * 26/15):
            cx, cy = x - distance * ux, y - distance * uy
            line(cx - uy * duct/2, cy + ux * duct/2, cx + uy * duct/2, cy - ux * duct/2)
        for t in (1.45, 1.57):
            cx, cy = x - t * duct * ux, y - t * duct * uy
            line(cx - (ux + uy) * duct/12, cy + (ux - uy) * duct/12,
                 cx + (ux + uy) * duct/12, cy - (ux - uy) * duct/12)

    def corner(points):
        path = duct_path.build([(*p, 0) for p in points], duct)
        for a, b in path["lines"]:
            lines.append((point(*a), point(*b)))
        for center, r, a, b in path["arcs"]:
            if mirror:
                a, b = (pi - b) % tau, (pi - a) % tau
            arcs.append((point(*center), r, a, b))
        center, _, first, last = path["arcs"][0]
        for i in range(5):
            angle = first + ((last - first) % tau) * i / 4
            x, y, _ = center
            dx, dy = duct * cos(angle), duct * sin(angle)
            line(x + dx/2, y + dy/2, x + dx*1.5, y + dy*1.5)

    x, y = w / 2, h / 2
    if kind == "end":
        if design:
            lines.extend(tgv_style.grille_lines(lambda a,b: point(-b,a), end, reverse, design))
        else:
            terminal(0, 0, 0, 1)
    else:
        for side in (-1, 1):
            line(-x, side*y, x, side*y)
            line(side*x, -y, side*x, y)
        if design:
            lines.extend(_decoration(kind, design, w, h, mirror))
        elif kind == "shaft":
            line(-x, -y, x, y)
            line(-x, y, x, -y)
        else:
            line(-x, -y, -.3*w, .25*h)
            line(-.3*w, .25*h, x, y)

    if kind == "assembly":
        # The insertion point is the centre of the 400 x 300 symbol, in mm.
        left, right = -x - 4.5 * duct, x + 5 * duct
        top = max(4.9 * duct, y + 2.5 * duct)
        branch = -max(6.4 * duct, y + end/2 + duct)
        bottom = branch - 11.5 * duct
        side = right - 3.1 * duct
        corner([(-x, 0), (left, 0), (left, top)])
        corner([(x, 0), (right, 0), (right, branch + duct/2)])
        # Tee with a continuous far wall and a clear branch opening.
        line(right + duct/2, branch + duct/2, right + duct/2, bottom)
        line(right - duct/2, branch - duct/2, right - duct/2, bottom)
        for sign in (-1, 1):
            line(side, branch + sign * duct/2, right - duct/2, branch + sign * duct/2)
        for args in [(left, top, 0, 1), (right, bottom, 0, -1), (side, branch, -1, 0)]:
            terminal(*args)
            band(*args)

    if profile=="tgv":
        if type(options.get("thin",False)) is not bool:
            raise ValueError("Проверь толщину линий.")
        data=dict(lines=lines, arcs=arcs, angle=rotation, kind=kind, style=profile, thin=options.get("thin",False))
        if kind=="end":
            data["grilles"]=[((0,0,0),(0,end*sqrt(3)/2,0))]
        return data
    return dict(lines=lines, arcs=arcs, angle=rotation, kind=kind)

