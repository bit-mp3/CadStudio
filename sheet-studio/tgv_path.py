"""Plan geometry of duct runs, paneled bends, tees and equipment clearances.

All coordinates are in millimetres. Symbols are drawn by the caller.
"""

import math
from dataclasses import dataclass, field

import duct_path


_EPS = 1e-6
_UNIT_LENGTH = 400.0


def _mid(a, b):
    return tuple(x / 2 + y / 2 for x, y in zip(a, b))


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def join_routes(routes):
    """Join endpoint chains while retaining the direction of their first input edge."""
    if not isinstance(routes, (list, tuple)) or not routes:
        raise ValueError("Выбери хотя бы одну открытую трассу воздуховода.")
    parts, ends, edges, parents = [], {}, set(), {}

    def vertex(point):
        try:
            p = tuple(float(x) for x in point)
            if isinstance(point, (str, bytes)) or len(p) != 3 or not all(map(math.isfinite, p)):
                raise ValueError
        except (ValueError, TypeError, OverflowError) as error:
            raise ValueError("Проверь координаты вершин X, Y, Z.") from error
        for existing in parents:
            if math.dist(p, existing) <= _EPS:
                return existing
        parents[p] = p
        return p

    def root(p):
        while p != parents[p]:
            parents[p] = parents[parents[p]]
            p = parents[p]
        return p

    for i, route in enumerate(routes):
        if not isinstance(route, (list, tuple)) or len(route) < 2:
            raise ValueError("Для каждой трассы нужны как минимум две точки.")
        pts = [vertex(p) for p in route]
        if any(abs(p[2] - pts[0][2]) > _EPS for p in pts):
            raise ValueError("Проверь высоту оси. Трасса должна иметь одну отметку Z.")
        for a, b in zip(pts, pts[1:]):
            key = frozenset((a, b))
            if a == b or a[:2] == b[:2]:
                raise ValueError("Удали участок нулевой длины.")
            if key in edges:
                raise ValueError("Найдены совпадающие звенья. Убери повторяющиеся оси из выделения.")
            edges.add(key)
            # Detect loops before splitting the graph into trunks and branches.
            ra, rb = root(a), root(b)
            if ra == rb:
                raise ValueError("Замкнутую трассу нужно разделить на открытые участки.")
            parents[ra] = rb
        parts.append(pts)
        ends.setdefault(pts[0], []).append((i, 0))
        ends.setdefault(pts[-1], []).append((i, 1))

    links = {}
    for p, ports in ends.items():
        if len(ports) == 1:
            continue
        if len(ports) > 3:
            raise ValueError("В одной точке сходятся более трёх концов. Раздели сложный узел.")
        if len(ports) == 3:
            vectors = []
            for i, end in ports:
                neighbor = parts[i][-2 if end else 1]
                dx, dy = neighbor[0] - p[0], neighbor[1] - p[1]
                length = math.hypot(dx, dy)
                vectors.append((dx / length, dy / length))
            for j, k, branch in ((0, 1, 2), (0, 2, 1), (1, 2, 0)):
                u, v = vectors[j], vectors[k]
                if math.hypot(u[0] + v[0], u[1] + v[1]) <= 1e-10 and abs(_dot(u, vectors[branch])) <= 1e-9:
                    ports = (ports[j], ports[k])
                    break
            else:
                raise ValueError("Для тройника нужны прямая магистраль и перпендикулярное ответвление.")
        a, b = ports
        links[a], links[b] = b, a

    used = set()

    def extend(port):
        points = []
        while port in links:
            i, entry = links[port]
            used.add(i)
            points.extend(parts[i][-2::-1] if entry else parts[i][1:])
            port = (i, 1 - entry)
        return points

    joined = []
    for i, pts in enumerate(parts):
        if i not in used:
            used.add(i)
            joined.append(extend((i, 0))[::-1] + pts + extend((i, 1)))
    return joined


def _free(length, cuts):
    """Unoccupied intervals along a run, in order from its start."""
    at = 0.0
    for lo, hi in sorted(cuts):
        if lo > at + _EPS:
            yield at, min(lo, length)
        at = max(at, hi)
        if at >= length - _EPS:
            return
    if length > at + _EPS:
        yield at, length


@dataclass
class _Run:
    start: tuple
    end: tuple
    gaps: dict = field(default_factory=lambda: {1: [], -1: []})
    occupied: list = field(default_factory=list)
    terminals: set = field(default_factory=set)

    def __post_init__(self):
        self.length = math.dist(self.start, self.end)
        dx, dy = ((q - p) / self.length for p, q in zip(self.start[:2], self.end[:2]))
        self.u = dx, dy, 0.0
        self.n = -dy, dx, 0.0

    def point(self, distance, offset=0):
        return tuple(p + distance * t + offset * n for p, t, n in zip(self.start, self.u, self.n))

    def cut(self, side, lo, hi):
        if lo < -_EPS or hi > self.length + _EPS or any(
                min(b, hi) - max(a, lo) > _EPS for a, b in self.gaps[side]):
            raise ValueError("Для тройника мало места. Отодвинь ответвление от поворота или соседнего стыка.")
        self.gaps[side].append((max(0.0, lo), min(self.length, hi)))

    def clearance(self, end):
        limits = [self.length]
        for lo, hi in self.occupied:
            limits.append(self.length - hi if end else lo)
        if len(self.terminals) == 2 and not self.occupied:
            limits.append(self.length / 2)
        free = min(limits)
        if free <= _EPS:
            raise ValueError("Не осталось места для оконечника. Удлини участок или отключи обозначение конца.")
        return free

    def terminal_zones(self, width):
        zones = []
        for end in self.terminals:
            distance = min(2.8 * width, self.clearance(end))
            zones.append((self.length - distance, self.length) if end else (0, distance))
        return zones


def _runs(path, result):
    runs = []
    for left, right in zip(path["lines"][::2], path["lines"][1::2]):
        a, b = _mid(left[0], right[0]), _mid(left[1], right[1])
        runs.append(_Run(a, b))
        result["axes"].append((a, b))
    result["arcs"].extend(path["arcs"])
    for a, b in zip(path["arcs"][::2], path["arcs"][1::2]):
        center, _, first, last = a
        inner, outer = sorted((a[1], b[1]))
        result["axis_arcs"].append((center, (inner + outer) / 2, first, last))
        sweep = (last - first) % math.tau
        sectors = max(1, math.ceil(sweep / (math.pi / 8) - 1e-10))
        for index in range(sectors + 1):
            theta = first + index * sweep / sectors
            c, s = math.cos(theta), math.sin(theta)
            result["lines"].append(tuple((center[0] + r * c, center[1] + r * s, center[2])
                                         for r in (inner, outer)))
    return runs


def _connections(routes, ends, width, result):
    half = width / 2
    for branch in routes:
        for end, run in ((False, branch[0]), (True, branch[-1])):
            point = run.end if end else run.start
            inward = tuple(-x for x in run.u) if end else run.u
            hits = []
            for other in routes:
                if other is branch:
                    continue
                for trunk in other:
                    if abs(trunk.start[2] - point[2]) > _EPS or abs(_dot(trunk.u, inward)) > 1e-9:
                        continue
                    v = tuple(x - y for x, y in zip(point, trunk.start))
                    t = _dot(v, trunk.u)
                    if -_EPS <= t <= trunk.length + _EPS and abs(_dot(v, trunk.n)) <= _EPS:
                        hits.append((trunk, t))
            if not hits:
                if ends in ("both", "end" if end else "start"):
                    run.terminals.add(end)
                continue
            if len(hits) > 1:
                raise ValueError("У ответвления несколько возможных магистралей. Уточни положение стыка.")
            if run.length <= half + _EPS:
                raise ValueError("Ответвление не выходит за стенку магистрали. Удлини его первый прямой участок.")
            trunk, t = hits[0]
            side = 1 if _dot(trunk.n, inward) > 0 else -1
            trunk.cut(side, t - half, t + half)
            trunk.occupied.append((t - half, t + half))
            # Only the branch walls stop at the main wall. Its axis stays connected.
            lo, hi = (run.length - half, run.length) if end else (0.0, half)
            for wall in (1, -1):
                run.cut(wall, lo, hi)
            run.occupied.append((run.length - width, run.length) if end else (0.0, width))
            result["circles"].append((trunk.point(t, side * half), half))
    result["tees"] = len(result["circles"])


def _place_unit(runs, width, result, point=None):
    if point is not None and (not isinstance(point, (list, tuple)) or len(point) != 3 or
                              any(type(c) not in (int, float) or not -1e15 < c < 1e15 for c in point)):
        raise ValueError("Проверь координаты центра вентблока.")
    # Prefer stretches with full terminal clearance. On short runs reduce only
    # the terminal clearance, never the space occupied by a tee or another cut.
    for reserve in (True, False):
        candidates = []
        for run in runs:
            for a, b in _free(run.length, run.occupied):
                low, high = a + _UNIT_LENGTH / 2, b - _UNIT_LENGTH / 2
                if reserve and a <= _EPS and False in run.terminals:
                    low += 2.8 * width
                if reserve and b >= run.length - _EPS and True in run.terminals:
                    high -= 2.8 * width
                if high >= low - _EPS:
                    if point is None:
                        center = min(high, max(low, (a + b) / 2))
                    else:
                        center = _dot(tuple(x-y for x, y in zip(point, run.start)), run.u)
                        if not low-_EPS <= center <= high+_EPS or math.dist(run.point(center), point) > _EPS:
                            continue
                    candidates.append((b - a, run, center))
        if candidates:
            if point is not None and len(candidates) != 1:
                raise ValueError("В центре вентблока пересекаются оси. Выбери одну трассу.")
            _, run, mid = max(candidates, key=lambda x: x[0])
            lo, hi = mid - _UNIT_LENGTH / 2, mid + _UNIT_LENGTH / 2
            for side in (1, -1):
                run.cut(side, lo, hi)
            run.occupied.append((lo, hi))
            result["units"].append((run.point(mid), run.u))
            return
    if point is not None:
        raise ValueError("Проверь вентблок. По обе стороны центра нужно по 200 мм свободной прямой оси.")
    raise ValueError("Нет свободного прямого участка длиной 400 мм. Отключи блок или удлини трассу.")


def _finish(route, width, result):
    places = []
    for run in route:
        for side in (1, -1):
            offset = side * width / 2
            for a, b in _free(run.length, run.gaps[side]):
                result["lines"].append((run.point(a, offset), run.point(b, offset)))
        for end in sorted(run.terminals):
            point = run.end if end else run.start
            outward = run.u if end else tuple(-x for x in run.u)
            result["ends"].append((point, outward, run.clearance(end)))
        for reserve in (True, False):
            blocked = run.occupied + (run.terminal_zones(width) if reserve else [])
            for lo, hi in _free(run.length, blocked):
                places.append((reserve, hi - lo, run.point(lo), run.point(hi)))
    if places:
        _, _, a, b = max(places, key=lambda p: p[:2])
        result["labels"].append((a, b))
    else:
        longest = max(route, key=lambda run: run.length)
        result["labels"].append((longest.start, longest.end))


def build(routes, width, radius=None, ends="end", terminal=200, unit=False, *, unit_point=None):
    """Compute outlines, seams, axes and symbol positions without accessing AutoCAD.

    Each end is (point, outward unit vector, free length inward). Each equipment
    position is (center, direction). Only the walls are cut at tees and equipment.
    """
    if not isinstance(routes, (list, tuple)) or not routes:
        raise ValueError("Выбери хотя бы одну открытую трассу воздуховода.")
    if ends not in ("none", "start", "end", "both") or type(unit) is not bool:
        raise ValueError("Проверь расположение оконечников и выбор вентиляционного блока.")
    if isinstance(terminal, bool) or not isinstance(terminal, (int, float)) or not math.isfinite(terminal) or terminal <= 0:
        raise ValueError("Размер оконечника должен быть положительным числом.")
    paths = [duct_path.build(points, width, radius) for points in routes]
    width = float(width)
    result = {key: [] for key in ("lines", "arcs", "axes", "axis_arcs", "circles", "labels", "ends", "units")}
    result["length"] = math.fsum(path["length"] for path in paths)
    result["bends"] = sum(path["bends"] for path in paths)
    network = [_runs(path, result) for path in paths]
    _connections(network, ends, width, result)
    if unit:
        _place_unit([run for route in network for run in route], width, result, unit_point)
    # Keep wall intervals in axis order for side-specific shading. The layer
    # must stay clear of both the openings and the inserted equipment.
    result["walls"] = [tuple(tuple(_free(run.length, run.gaps[side])) for side in (1, -1))
                       for route in network for run in route]
    result["run_counts"] = [len(route) for route in network]
    for route in network:
        _finish(route, width, result)
    return result
