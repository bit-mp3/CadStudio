"""Constant-width planar ducts. Lines and CCW arcs use drawing units and radians."""

import math


_EPS = 1e-7  # millimetres
_ANGLE = 1e-10


def _number(value):
    try:
        if isinstance(value, bool):
            raise ValueError
        x = float(value)
        if math.isfinite(x):
            return x
    except (TypeError, ValueError, OverflowError):
        pass
    raise ValueError("Для координат, ширины и радиуса нужны конечные числа.")


def _vector(a, b):
    return b[0] - a[0], b[1] - a[1]


def _direction(a, b):
    dx, dy = _vector(a, b)
    length = math.hypot(dx, dy)
    if length <= _EPS or not math.isfinite(length):
        raise ValueError("Участок нулевой длины или с недопустимыми координатами.")
    return dx / length, dy / length


def _normal(u):
    return -u[1], u[0]


def _offset(p, u, distance):
    return p[0] + distance * u[0], p[1] + distance * u[1], p[2]


def _cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def _on_arc(arc, p):
    center, radius, start, end = arc
    angle = math.atan2(p[1] - center[1], p[0] - center[0])
    delta = (angle - start) % math.tau
    tol = _EPS / radius
    return delta <= (end - start) % math.tau + tol or math.tau - delta <= tol


def _line_arc(line, arc):
    a, b = line
    center, radius, _, _ = arc
    u = _direction(a, b)
    to_center = _vector(a, center)
    d = abs(_cross(u, to_center))
    if d > radius + _EPS:
        return False
    along = _dot(u, to_center)
    delta = math.sqrt(max(0, (radius - d) * (radius + d)))
    limit = math.dist(a, b) + _EPS
    return any(-_EPS <= t <= limit and _on_arc(arc, _offset(a, u, t))
               for t in (along - delta, along + delta))


def _arc_arc(a, b):
    center, r, first, last = a
    other, s, _, _ = b
    d = math.dist(center, other)
    if d > r + s + _EPS or d < abs(r - s) - _EPS:
        return False
    if d <= _EPS:
        # Concentric arcs on the same circle intersect if an endpoint is shared.
        return any(_on_arc(target, _offset(center, (math.cos(t), math.sin(t)), r))
                   for target, angles in ((b, (first, last)), (a, b[2:])) for t in angles)
    u = _direction(center, other)
    along = ((r - s) * (r + s) + d * d) / (2 * d)
    mid = _offset(center, u, along)
    height = math.sqrt(max(0, (r - along) * (r + along)))
    for sign in (-1, 1):
        p = _offset(mid, _normal(u), sign * height)
        if _on_arc(a, p) and _on_arc(b, p):
            return True
    return False


def _intersects(a, b):
    # Bounding boxes already overlap. A line has two values, an arc four.
    if len(a) == 4:
        return _arc_arc(a, b) if len(b) == 4 else _line_arc(b, a)
    if len(b) == 4:
        return _line_arc(a, b)
    for line, opposite in ((a, b), (b, a)):
        u = _direction(*line)
        d1, d2 = (_cross(u, _vector(line[0], p)) for p in opposite)
        if min(d1, d2) > _EPS or max(d1, d2) < -_EPS:
            return False
    return True


def _bounds(curve):
    if len(curve) == 4:
        (x, y, _), r, _, _ = curve
        return x - r, x + r, y - r, y + r
    (x, y, _), (xx, yy, _) = curve
    return min(x, xx), max(x, xx), min(y, yy), max(y, yy)


def _check_path(curves, closed=False):
    boxes = sorted((*_bounds(curve), i) for i, curve in enumerate(curves))
    active = []
    for left, right, bottom, top, i in boxes:
        active = [box for box in active if box[0] >= left - _EPS]
        for _, low, high, j in active:
            if high < bottom - _EPS or low > top + _EPS:
                continue
            if abs(i - j) == 1 or (closed and abs(i - j) == len(curves) - 1):
                continue  # Intentional tangent joints.
            if _intersects(curves[i], curves[j]):
                if closed:
                    raise ValueError("Стенки воздуховода пересекаются. Увеличь расстояние между участками.")
                raise ValueError("Ось воздуховода пересекает сама себя. Выбери открытую ломаную без петель.")
        active.append((right, bottom, top, i))


def _vertices(points):
    vertices = []
    try:
        for point in points:
            if isinstance(point, (str, bytes)):
                raise TypeError
            p = tuple(_number(value) for value in point)
            if len(p) != 3:
                raise TypeError
            if vertices:
                if abs(p[2] - vertices[0][2]) > _EPS:
                    raise ValueError("Все вершины воздуховода должны находиться на одной отметке Z.")
                p = (p[0], p[1], vertices[0][2])
                direction = _direction(vertices[-1], p)
                if len(vertices) > 1:
                    previous = _direction(vertices[-2], vertices[-1])
                    if abs(_cross(previous, direction)) <= _ANGLE:
                        if _dot(previous, direction) < 0:
                            raise ValueError("Разворот на 180 градусов нельзя оформить одним отводом.")
                        vertices.pop()  # A straight run may have redundant internal vertices.
            vertices.append(p)
    except TypeError as error:
        raise ValueError("Для каждой вершины нужны три координаты X, Y, Z.") from error
    if len(vertices) < 2 or math.dist(vertices[0], vertices[-1]) <= _EPS:
        raise ValueError("Нужна открытая ось как минимум из двух разных точек.")
    return vertices


def build(points, width, radius=None):
    """Return two unconnected ends, concentric bends and the true axis length."""
    width = _number(width)
    radius = width if radius is None else _number(radius)
    half = width / 2
    if width <= _EPS or radius - half <= _EPS:
        raise ValueError("Ширина должна быть положительной, а радиус по оси больше половины ширины.")
    vertices = _vertices(points)
    segments = list(zip(vertices, vertices[1:]))
    _check_path(segments)
    directions = [_direction(a, b) for a, b in segments]
    trims = [0.0] * len(vertices)
    turns = []
    for i, (u, v) in enumerate(zip(directions, directions[1:]), 1):
        angle = math.atan2(_cross(u, v), _dot(u, v))
        turns.append(angle)
        trims[i] = radius * math.tan(abs(angle) / 2)

    lines, arcs, straight = [], [], []
    walls = ([], [])
    for i, ((a, b), u) in enumerate(zip(segments, directions)):
        if math.dist(a, b) - trims[i] - trims[i + 1] <= _EPS:
            raise ValueError(f"Участок {i + 1} слишком короткий для отводов. Удлини его или уменьши радиус.")
        start = _offset(a, u, trims[i])
        end = _offset(b, u, -trims[i + 1])
        straight.append((start, end))
        normal = _normal(u)
        for wall, offset in zip(walls, (half, -half)):
            edge = _offset(start, normal, offset), _offset(end, normal, offset)
            lines.append(edge)
            wall.append(edge)
        if i < len(turns):
            side = 1 if turns[i] > 0 else -1
            center = _offset(end, normal, side * radius)
            first, last = (math.atan2(-side * t[0], side * t[1]) % math.tau
                           for t in (u, directions[i + 1]))
            if side < 0:
                first, last = last, first  # AutoCAD arcs always sweep counterclockwise.
            for wall, offset in zip(walls, (half, -half)):
                arc = center, radius - side * offset, first, last
                arcs.append(arc)
                wall.append(arc)

    # Temporary end sections detect overlapping open mouths. Never draw the caps.
    left, right = walls
    perimeter = [*left, (left[-1][1], right[-1][1]), *reversed(right), (right[0][0], left[0][0])]
    _check_path(perimeter, closed=True)
    runs = [math.dist(*line) for line in straight]
    length = math.fsum(runs) + radius * math.fsum(abs(angle) for angle in turns)
    return {"lines": lines, "arcs": arcs, "length": length, "bends": len(turns),
            "label": straight[runs.index(max(runs))]}
