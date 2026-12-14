"""Read-only checks on duct or pipe centre lines in model millimetres."""

import math
from dataclasses import dataclass, field

MAX_SEGMENTS = 6000
MAX_ANCHORS = 3000
MAX_CHECKS = 500_000
MAX_ISSUES = 1000
ARC_SAGITTA = 0.1  # Maximum chord approximation error in model millimetres.
_EPS = 1e-5
_LIMIT = "Проверка не завершена. Выдели меньший участок сети."


def _number(value):
    return type(value) in (float, int) and -1e15 < value < 1e15


def _point(value):
    if not isinstance(value, (tuple, list)) or len(value) != 3 or not all(map(_number, value)):
        raise ValueError("Проверь координаты осей и стен.")
    return tuple(value)


def _identity(item, anchor=False, wall=False):
    if isinstance(item, dict):
        system, handle = item.get("system", ""), item.get("handle", "")
        if (isinstance(system, str) and (wall or system)
                and isinstance(handle, str) and (anchor or handle)):
            return system, handle
    raise ValueError("Не удалось определить слой или объект для проверки.")


@dataclass
class _Edge:
    path: int
    handle: str
    system: str
    a: tuple
    b: tuple
    first: bool
    last: bool
    index: int = -1
    arc: int | None = None
    length: float = field(init=False)
    ux: float = field(init=False)
    uy: float = field(init=False)
    box: tuple = field(init=False)

    def __post_init__(self):
        x, y = self.a[:2]
        u, v = self.b[:2]
        self.box = min(x, u), min(y, v), max(x, u), max(y, v)
        self.length = math.hypot(u-x, v-y)
        if self.path < 0:  # Equipment port, indexed as a point.
            self.ux = self.uy = 0.
        elif self.length <= _EPS:
            raise ValueError("Проверь совпадающие вершины или вертикальные участки.")
        else:
            self.ux, self.uy = (u-x)/self.length, (v-y)/self.length

    def along(self, p):
        return (p[0]-self.a[0])*self.ux + (p[1]-self.a[1])*self.uy

    def side(self, p):
        return (p[1]-self.a[1])*self.ux - (p[0]-self.a[0])*self.uy

    def at(self, t):
        if t <= 0:
            return self.a
        if t >= self.length:
            return self.b
        return (self.a[0]+self.ux*t, self.a[1]+self.uy*t,
                self.a[2]+(self.b[2]-self.a[2])*(t/self.length))


def _segments(lines, budget, wall=False):
    edges = []
    for path, item in enumerate(lines):
        system, handle = _identity(item, wall=wall)
        points = item.get("points")
        if not isinstance(points, (tuple, list)) or len(points) < 2:
            raise ValueError("На каждой оси или стене нужны хотя бы две точки.")
        if len(points)-1 + len(edges) > budget:
            raise ValueError(_LIMIT)
        chords = item.get("arcEdges", ())
        if (not isinstance(chords, (tuple, list)) or len(chords) >= len(points)
                or any(type(i) is not int or not 0 <= i < len(points)-1 for i in chords)):
            raise ValueError("Проверь разбиение дуг на участки.")
        chords = set(chords)
        arc = None
        pts = [_point(p) for p in points]
        ends = not wall and math.dist(pts[0], pts[-1]) > _EPS
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            if i not in chords:
                arc = None
            elif arc is None:
                arc = i
            edges.append(_Edge(path, handle, system, a, b,
                               ends and i == 0, ends and i == len(pts)-2, i, arc))
    return edges


def _intersects(a, b):
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


class _Index:
    """Median split along the longer side, so long plan lines need no grid cells."""

    def __init__(self, items):
        boxes = [edge.box for edge in items]
        self.box = (min(b[0] for b in boxes), min(b[1] for b in boxes),
                    max(b[2] for b in boxes), max(b[3] for b in boxes))
        self.items = items if len(items) <= 8 else None
        if not self.items:
            x, y, u, v = self.box
            k = 0 if u-x >= v-y else 1
            by_center = sorted(items, key=lambda e: e.box[k]+e.box[k+2])
            n = len(items)//2
            self.left, self.right = _Index(by_center[:n]), _Index(by_center[n:])

    def near(self, box):
        if not _intersects(box, self.box):
            return
        if self.items:
            for edge in self.items:
                if _intersects(box, edge.box):
                    yield edge
        else:
            yield from self.left.near(box)
            yield from self.right.near(box)


def _issue(kind, edge, p, handles, distance=0., other=None):
    item = dict(kind=kind, point=list(p), system=edge.system, distance=distance,
                handles=list(dict.fromkeys(h for h in handles if h)))
    if other is not None:
        item["other"] = list(other)
    return item


def _overlap(a, b):
    if abs(a.side(b.a)) > _EPS or abs(a.side(b.b)) > _EPS:
        return
    lo, hi = sorted((a.along(b.a), a.along(b.b)))
    lo, hi = max(0., lo), min(a.length, hi)
    if hi-lo <= _EPS:
        return
    for t in (lo, hi):
        p = a.at(t)
        if abs(p[2]-b.at(b.along(p))[2]) > _EPS:
            return
    return lo, hi


def _vertex(system, p):
    return (system, *(round(c, 5) for c in p))


def _wall_contact(edge, wall, contacts):
    """Collect all sides at one XY contact, including splits at polyline vertices."""
    cross = edge.ux*wall.uy-edge.uy*wall.ux
    if abs(cross) < 1e-12:
        return
    t, u = wall.side(edge.a)/cross, -edge.side(wall.a)/cross
    if not (-_EPS <= t <= edge.length+_EPS and -_EPS <= u <= wall.length+_EPS):
        return
    point = edge.at(t)
    key = _vertex(edge.system, point)
    if key not in contacts:
        contacts[key] = (edge, point, {}, {})
    _, _, axes, walls = contacts[key]
    for part, offset, directions in ((edge, t, axes), (wall, u, walls)):
        # Angles are keys, not a count. Two coincident axes are still just one side.
        angle = math.atan2(part.uy, part.ux)
        if offset < part.length-_EPS:
            directions[round(angle % math.tau, 10)] = part.handle
        if offset > _EPS:
            directions[round((angle+math.pi) % math.tau, 10)] = part.handle


def _walls(contacts):
    for edge, point, axes, walls in contacts.values():
        if len(axes) < 2 or len(walls) < 2:
            continue
        # A true crossing has alternating axis/wall rays around the contact.
        # This excludes stop-at-wall terminals and bends touching but not crossing.
        directions = [angle in axes for angle in sorted(axes.keys() ^ walls.keys())]
        if sum(v != directions[i-1] for i, v in enumerate(directions)) >= 4:
            yield _issue("wall", edge, point, [*axes.values(), *walls.values()])


def _tip(edge, p, sign, nearby, tolerance):
    """An actual joint always wins over a nearby candidate, independent of order."""
    best = None
    for other in nearby:
        if other is edge or other.system != edge.system:
            continue
        if other.path == edge.path and (abs(edge.index-other.index) == 1
                                        or edge.arc is not None and edge.arc == other.arc):
            continue
        t = other.along(p)
        q = other.at(t)
        dx, dy = q[0]-p[0], q[1]-p[1]
        gap = math.hypot(dx, dy)
        if gap > tolerance+_EPS:
            continue
        dz = abs(q[2]-p[2])
        # A radial branch can touch the original arc while missing its chord.
        # Straight edges and sampled endpoints have no chord sagitta.
        on_chord = other.arc is not None and 0 < t < other.length
        if gap <= _EPS + (ARC_SAGITTA if on_chord else 0.) and dz <= _EPS:
            return None
        target_end = (other.first and t <= _EPS) or (other.last and t >= other.length-_EPS)
        if gap > _EPS:
            # Do not bridge two parallel pipes sideways or reach back along a bend.
            if sign*(edge.ux*dx+edge.uy*dy) <= _EPS:
                continue
            if (other.path >= 0 and abs(edge.ux*other.uy-edge.uy*other.ux) < 1e-9
                    and abs(edge.side(q)) > _EPS):
                continue
        if dz > _EPS and (not target_end or gap > min(tolerance, 1.)+_EPS):
            continue
        score = (dz > _EPS, gap, dz, other.handle, q)
        if best is None or score < best[0]:
            best = (score, other)
    if best is None:
        return _issue("open", edge, p, [edge.handle])
    (height, gap, dz, _, q), other = best
    return _issue("height" if height else "gap", edge, p, [edge.handle, other.handle],
                  dz if height else gap, q)


def analyze(paths, walls, anchors, tolerance, open_ends=False):
    """Check independent systems. Raise ValueError instead of returning partial results."""
    if not _number(tolerance) or not 1 <= tolerance <= 100:
        raise ValueError("Укажи допуск от 1 до 100 мм.")
    if type(open_ends) is not bool or not all(isinstance(s, (tuple, list)) for s in (paths, walls, anchors)):
        raise ValueError("Проверь параметры поиска ошибок.")
    if len(anchors) > MAX_ANCHORS:
        raise ValueError(_LIMIT)
    edges = _segments(paths, MAX_SEGMENTS)
    wall_edges = _segments(walls, MAX_SEGMENTS-len(edges), wall=True)
    if not edges:
        raise ValueError("Выдели хотя бы одну ось для проверки.")
    ports = []
    for item in anchors:
        system, handle = _identity(item, anchor=True)
        p = _point(item.get("point"))
        ports.append(_Edge(-1, handle, system, p, p, True, True))
    index = _Index(edges + ports)
    wall_index = _Index(wall_edges) if wall_edges else None
    checks = 0

    def nearby(tree, box, padding):
        nonlocal checks
        x, y, u, v = box
        for item in tree.near((x-padding, y-padding, u+padding, v+padding)):
            checks += 1
            if checks > MAX_CHECKS:
                raise ValueError(_LIMIT)
            yield item

    overlaps, joints, contacts, free = [], {}, {}, {}
    ends = set()
    order = {id(edge): i for i, edge in enumerate(edges)}
    path = None
    for edge in edges:
        if path != edge.path:
            path, station, runs = edge.path, 0., {}
        pieces = {}
        for other in nearby(index, edge.box, _EPS):
            if (edge.system != other.system or other.path < 0
                    or order[id(other)] >= order[id(edge)]):
                continue
            overlap = _overlap(edge, other)
            if overlap:
                pieces.setdefault(other.path, []).append((*overlap, other.handle))
        # Join touching intervals by distance along the current path. A duplicated arc
        # yields one issue, but a second overlap after a clear span has its own point.
        for source, spans in pieces.items():
            previous, issue = runs.get(source, (-math.inf, None))
            for lo, hi, handle in sorted(spans):
                if station+lo > previous+_EPS:
                    issue = _issue("overlap", edge, edge.at((lo+hi)/2),
                                   [handle, edge.handle], hi-lo)
                    overlaps.append(issue)
                elif station+hi > previous:
                    issue["distance"] += station+hi-previous
                previous = max(previous, station+hi)
            runs[source] = previous, issue
        station += edge.length
        if wall_index:
            for wall in nearby(wall_index, edge.box, _EPS):
                _wall_contact(edge, wall, contacts)
        for enabled, p, sign in ((edge.first, edge.a, -1), (edge.last, edge.b, 1)):
            if not enabled:
                continue
            box = (p[0], p[1], p[0], p[1])
            item = _tip(edge, p, sign, nearby(index, box, tolerance+_EPS), tolerance)
            if item is None:
                continue
            first = _vertex(edge.system, p)
            if item["kind"] == "open":
                if open_ends:
                    free[first] = item
                continue
            last = _vertex(edge.system, item["other"])
            ends.update((first, last))
            joints.setdefault(tuple(sorted((first, last))), item)
        if len(overlaps)+len(joints) > MAX_ISSUES or len(contacts) > MAX_SEGMENTS:
            raise ValueError(_LIMIT)
    result = [*joints.values(), *overlaps, *_walls(contacts),
              *(v for k, v in free.items() if k not in ends)]
    if len(result) > MAX_ISSUES:
        raise ValueError(_LIMIT)
    return result
