"""Room areas from closed straight boundaries. Coordinates and wall widths in mm."""

import math


_EPS = 1e-6
_LIMIT = 512
_COLLAPSE = "При такой толщине стены перекрывают часть контура. Выдели оба контура."


def _number(value):
    return type(value) in (float, int) and -1e15 < value < 1e15


def _vertices(points):
    if not isinstance(points, (list, tuple)) or not 3 <= len(points) <= _LIMIT + 1:
        raise ValueError(f"Выдели замкнутый контур от 3 до {_LIMIT} сторон.")
    if any(not isinstance(p, (list, tuple)) or len(p) != 2 or not all(map(_number, p))
           for p in points):
        raise ValueError("Проверь координаты вершин помещения.")
    ring = [(float(x), float(y)) for x, y in points]
    if math.dist(ring[-1], ring[0]) <= _EPS:
        ring.pop()
    if not 3 <= len(ring) <= _LIMIT:
        raise ValueError(f"В контуре должно быть от 3 до {_LIMIT} сторон.")
    return ring


def _edges(ring):
    return zip(ring, ring[1:] + ring[:1])


def _twice_area(ring):
    # Local coordinates keep the area stable near large survey coordinates.
    x, y = ring[0]
    return math.fsum((ax-x)*(by-y) - (ay-y)*(bx-x) for (ax, ay), (bx, by) in _edges(ring))


def _side(a, b, p):
    dx, dy = b[0]-a[0], b[1]-a[1]
    distance = dx*(p[1]-a[1]) - dy*(p[0]-a[0])
    return 0 if abs(distance) <= _EPS*math.hypot(dx, dy) else (1 if distance > 0 else -1)


def _intersect(a, b, c, d):
    for k in (0, 1):
        if (min(a[k], b[k]) > max(c[k], d[k])+_EPS
                or min(c[k], d[k]) > max(a[k], b[k])+_EPS):
            return False
    return (_side(a, b, c)*_side(a, b, d) <= 0
            and _side(c, d, a)*_side(c, d, b) <= 0)


def _check(ring):
    edges = list(_edges(ring))
    for i, (a, b) in enumerate(edges):
        if math.dist(a, b) <= _EPS:
            raise ValueError("В контуре есть сторона нулевой длины.")
        prev = ring[i-1]
        if not _side(prev, a, b) and (a[0]-prev[0])*(b[0]-a[0]) + (a[1]-prev[1])*(b[1]-a[1]) < 0:
            raise ValueError("Стороны контура накладываются друг на друга.")
        for j in range(i+2, len(edges) - (i == 0)):
            if _intersect(a, b, *edges[j]):
                raise ValueError("Контур пересекает или касается сам себя.")
    if abs(_twice_area(ring)) <= _EPS:
        raise ValueError("У контура нет площади.")
    return ring


def _spans(ring, y):
    """Horizontal interior intervals with a half-open vertex convention."""
    crossings = sorted(x1 + (x2-x1)*((y-y1)/(y2-y1))
                       for (x1, y1), (x2, y2) in _edges(ring) if (y1 > y) != (y2 > y))
    return zip(crossings[::2], crossings[1::2])


def _nested(inner, outer):
    x, y = inner[0]
    return (any(lo < x < hi for lo, hi in _spans(outer, y))
            and not any(_intersect(a, b, c, d) for a, b in _edges(inner)
                        for c, d in _edges(outer)))


def _covered(inner, outer):
    """Containment allowing shared walls, but never a shortcut across a recess."""
    for a,b in _edges(inner):
        points = [a,b]
        for u,v in _edges(outer):
            if not _intersect(a,b,u,v):
                continue
            if _side(a,b,u)*_side(a,b,v)<0 and _side(u,v,a)*_side(u,v,b)<0:
                return False
            for p in (u,v):
                if not _side(a,b,p) and all(min(a[k],b[k])<=p[k]<=max(a[k],b[k]) for k in (0,1)):
                    points.append(p)
        points = sorted(set(points),key=lambda p:math.dist(p,a))
        for m,n in zip(points,points[1:]):
            x,y = (m[0]+n[0])/2, (m[1]+n[1])/2
            if not (any(lo<x<hi for lo,hi in _spans(outer,y)) or
                    any(_intersect(u,v,(x,y),(x,y)) for u,v in _edges(outer))):
                return False
    return True


def _offset(ring, widths, inward):
    # A collinear split close to a corner may be consumed by the new joint.
    keep = []
    for i, p in enumerate(ring):
        if _side(ring[i-1], p, ring[(i+1) % len(ring)]):
            keep.append(i)
        elif widths[i-1] != widths[i]:
            raise ValueError("У одной прямой стены указаны разные толщины. Выдели оба контура.")
    if len(keep) < 3:
        raise ValueError(_COLLAPSE)
    sign = 1 if (_twice_area(ring) > 0) == inward else -1
    distances = [sign*widths[i]/2 for i in keep]
    corners = [ring[i] for i in keep]
    directions = []
    for a, b in _edges(corners):
        length = math.dist(a, b)
        directions.append(((b[0]-a[0])/length, (b[1]-a[1])/length))
    result = []
    for i, (x, y) in enumerate(corners):
        # Intersect the two neighboring shifted lines at each original corner.
        ux, uy = directions[i-1]
        vx, vy = directions[i]
        cross = ux*vy - uy*vx
        if abs(cross) < 1e-12:
            raise ValueError("Угол стены слишком острый. Выдели оба контура.")
        d = distances[i-1]
        along = (d*(ux*vx + uy*vy) - distances[i])/cross
        point = x + along*ux - d*uy, y + along*uy + d*ux
        if not all(map(_number, point)):
            raise ValueError(_COLLAPSE)
        result.append(point)
    for ((x, y), (a, b)), (u, v) in zip(_edges(result), directions):
        if (a-x)*u + (b-y)*v <= _EPS:
            raise ValueError(_COLLAPSE)
    _check(result)
    test = _covered if 0 in widths else _nested
    if not (test(result, ring) if inward else test(ring, result)):
        raise ValueError(_COLLAPSE)
    return result


def _clearance(point, a, b):
    # The label is horizontal. Reserve more room along its baseline.
    ax, ay = (a[0]-point[0])/3, a[1]-point[1]
    dx, dy = (b[0]-a[0])/3, b[1]-a[1]
    t = min(1., max(0., -(ax*dx + ay*dy)/(dx*dx + dy*dy)))
    return math.hypot(ax+t*dx, ay+t*dy)


def _label(ring):
    # A polygon centroid can fall outside an L-shaped or U-shaped room.
    ys = sorted(set(y for _, y in ring))
    cy = (ys[0]+ys[-1])/2
    cx = (min(x for x, _ in ring)+max(x for x, _ in ring))/2
    levels = [(a+b)/2 for a, b in zip(ys, ys[1:])]
    best = None
    score = (0., 0.)
    for y in [cy, *levels[::math.ceil(len(levels)/40)]]:
        for lo, hi in _spans(ring, y):
            p = [(lo+hi)/2, y]
            margin = min(_clearance(p, a, b) for a, b in _edges(ring))
            rank = margin, -math.dist(p, (cx, cy))
            if margin > _EPS and rank > score:
                score, best = rank, p
    if best is None:
        raise ValueError("Внутри контура нет места для подписи.")
    return best


def measure(points, mode="inside", thickness=0, other=None, *, exterior=None):
    """Measure clear and centerline areas in m². A zero width leaves one unknown.

    For a single boundary provide the full wall thickness or one width for each
    edge starting at the corresponding vertex. A pair uses measured paths only.
    Returned paths have no duplicate closing vertex and retain their winding.
    """
    ring = _check(_vertices(points))
    extra = {}
    if exterior is not None:
        if mode == "pair":
            raise ValueError("Для теплопотерь выдели только внутренний контур или только оси.")
        if (not isinstance(exterior, list) or len(exterior)>len(ring) or
                any(type(i) is not int or not 0 <= i < len(ring) for i in exterior)
                or len(set(exterior)) != len(exterior)):
            raise ValueError("Проверь номера наружных стен.")
    if mode == "pair":
        second = _check(_vertices(other))
        inside, axes = sorted((ring, second), key=lambda path: abs(_twice_area(path)))
        if not _nested(inside, axes):
            raise ValueError("Внутренний контур должен лежать целиком внутри осевого без касаний.")
    elif mode in ("inside", "axes"):
        alternate = []
        if isinstance(thickness, (list, tuple)):
            widths = thickness
        elif _number(thickness) and thickness == 0:
            widths = None
        else:
            widths = [thickness]*len(ring)
        if widths is not None:
            if len(widths) != len(ring) or any(not _number(w) or w <= 0 for w in widths):
                raise ValueError("Укажи положительную толщину в мм для всех стен или для каждой стороны.")
            try:
                alternate = _offset(ring, widths, mode == "axes")
            except ValueError:
                # A narrow facade recess can make full axes impossible even
                # though the inner face and the coursework area are well defined.
                if mode != "inside" or not exterior:
                    raise
        inside, axes = (ring, alternate) if mode == "inside" else (alternate, ring)
        if exterior is not None:
            if not widths:
                raise ValueError("Укажи толщину стен для расчёта теплопотерь.")
            # From faces expand only partitions. From axes inset only the facade.
            if not exterior:
                path = axes
            elif len(exterior)==len(ring):
                path = inside
            else:
                outside = set(exterior)
                shifts = [width if (i in outside)==(mode=="axes") else 0
                          for i,width in enumerate(widths)]
                path = _offset(ring, shifts, mode=="axes")
                if not _covered(inside, path) or (axes and not _covered(path, axes)):
                    raise ValueError(_COLLAPSE)
            extra.update(thermal=abs(_twice_area(path))/2e6,
                         thermalPath=list(map(list,path)), exterior=sorted(exterior))
    else:
        raise ValueError("Выбери внутренний контур, оси стен или оба контура.")
    return dict(inside=abs(_twice_area(inside))/2e6 if inside else None,
                axes=abs(_twice_area(axes))/2e6 if axes else None,
                point=_label(inside or axes), **extra,
                insidePath=list(map(list, inside)), axesPath=list(map(list, axes)))
