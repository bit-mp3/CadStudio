"""Editable shadow faces for the straight walls and bends of a TGV network."""

import math


_EPS = 1e-6


def _dot(a, b):
    return a[0]*b[0] + a[1]*b[1]


def _delta(a, b):
    return a[0]-b[0], a[1]-b[1]


def _normal(a, b):
    x, y = _delta(b, a)
    length = math.hypot(x, y)
    return -y/length, x/length


def _face(a, b, c, d):
    # Return perimeter order. The ActiveX caller swaps vertices 3 and 4.
    x, y = _delta(b, a)
    u, v = _delta(d, a)
    return (a, b, c, d) if x*v-y*u > 0 else (a, d, c, b)


def _auto(index, axes, walls, normal, turns):
    # Prefer the uninterrupted side of a tee, then the outside of an elbow.
    left, right = (sum(b-a for a, b in spans) for spans in walls[index])
    if abs(left-right) > _EPS:
        return 1 if left > right else -1
    turn = turns.get(index-1, 0) + turns.get(index, 0)
    if turn:
        return -1 if turn > 0 else 1
    # Parallel runs and S bends face away from the group at this elevation.
    a = axes[index][0]
    score = math.fsum(_dot(_delta(a, p), normal) for axis in axes for p in axis
                      if abs(a[2]-p[2]) <= _EPS)
    if abs(score) <= _EPS:
        # Stable on a lone run even when its endpoints are reversed.
        score = normal[0] if abs(normal[0]) > abs(normal[1]) else -normal[1]
    return 1 if score > 0 else -1


def _arc_faces(center, start, sweep, radius, radial, start_depth, end_depth):
    """Approximate the convex side with tangents and the concave side with chords.

    Both constructions stay outside the actual channel, including on tight elbows.
    """
    count = max(1, min(9, math.ceil(abs(sweep)/(math.pi/12)-1e-9)))
    stations = [(0., 1.)]
    if radial > 0:
        scale = 1/math.cos(sweep/(2*count))
        stations.extend(((i+.5)/count, scale) for i in range(count))
    else:
        stations.extend((i/count, 1.) for i in range(1, count))
    stations.append((1., 1.))
    edge = []
    for t, scale in stations:
        angle = start + t*sweep
        x, y = math.cos(angle)*scale, math.sin(angle)*scale
        a = radius
        b = a + radial*(start_depth + t*(end_depth-start_depth))
        edge.append(((center[0]+x*a, center[1]+y*a, center[2]),
                     (center[0]+x*b, center[1]+y*b, center[2])))
    for (a, d), (b, c) in zip(edge, edge[1:]):
        yield _face(a, b, c, d)


def _tee_trim(index, end, axes, normals, sides, depths, half, walls):
    # A branch is cut back by half a width on BOTH walls at a tee. When the
    # trunk is shaded on that side, let it own the small overlap at the join.
    origin, tip = axes[index][end], axes[index][1-end]
    length = math.dist(origin, tip)
    for intervals in walls[index]:
        if not intervals:
            return 0.
        cut = length-intervals[-1][1] if end else intervals[0][0]
        if abs(cut-half) > _EPS:
            return 0.
    for j, (a, b) in enumerate(axes):
        if j == index or abs(a[2]-origin[2]) > _EPS:
            continue
        n = normals[j]
        if abs(_dot(_delta(origin, a), n)) > _EPS or abs(_dot(n, normals[index])) > 1e-9:
            continue
        if _dot(_delta(origin, a), _delta(origin, b)) < 0 and sides[j]*_dot(_delta(tip, origin), n) > 0:
            return depths[j]
    return 0.


def _orientations(data, side, flips):
    axes, walls = data["axes"], data["walls"]
    normals = [_normal(a, b) for a, b in axes]
    bends = {}
    turns = {}
    arcs = iter(data["axis_arcs"])
    first = 0
    for count in data["run_counts"]:
        for i in range(first, first+count-1):
            bends[i] = next(arcs)
            a, b = normals[i:i+2]
            turns[i] = 1 if a[0]*b[1] > a[1]*b[0] else -1
        first += count
    sides = []
    for i, n in enumerate(normals):
        s = _auto(i, axes, walls, n, turns) if side == "auto" else (1 if side == "left" else -1)
        sides.append(-s if i in flips else s)
    return normals, bends, turns, sides


def mark_directions(data, side, flips):
    """Orient the round symbols without constructing any filled geometry."""
    return _orientations(data, side, flips)[3]


def strips(data, width, side, depth, flips=(), *, directions=None):
    """Return CCW XYZ quads in local coordinates, before mirroring or rotating.

    Pass the output of tgv_path.build before extra symbol axes are appended.
    Left and right refer to each axis direction. Flips are zero-based run IDs.
    """
    if side not in ("auto", "left", "right"):
        raise ValueError("Выбери сторону тени.")
    if any(type(x) not in (int, float) or not math.isfinite(x) or x <= 0
           for x in (width, depth)) or depth > width/2:
        raise ValueError("Ширина тени должна быть положительной и не больше половины канала.")
    axes, walls = data["axes"], data["walls"]
    if not isinstance(flips, (list, tuple, set, frozenset)) or any(
            type(i) is not int or not 0 <= i < len(axes) for i in flips):
        raise ValueError("Повтори выбор участков для тени.")
    half = width/2
    normals, bends, turns, sides = _orientations(data, side, flips)
    if directions is not None:
        directions.extend(sides)
    depths = [depth]*len(axes)
    for i, (_, radius, _, _) in bends.items():
        for j in (i, i+1):
            if sides[j] == turns[i]:
                depths[j] = min(depths[j], .9*(radius-half))

    faces = []
    for i, (a, b) in enumerate(axes):
        nx, ny = normals[i]
        def point(t, offset):
            dist = sides[i]*(half+offset)
            return a[0]+ny*t+nx*dist, a[1]-nx*t+ny*dist, a[2]
        lo = _tee_trim(i, 0, axes, normals, sides, depths, half, walls)
        hi = _tee_trim(i, 1, axes, normals, sides, depths, half, walls)
        intervals = walls[i][0 if sides[i] == 1 else 1]
        for j, (start, end) in enumerate(intervals):
            if not j:
                start += lo
            if j == len(intervals)-1:
                end -= hi
            if end-start > _EPS:
                faces.append(_face(point(start, 0.), point(end, 0.),
                                   point(end, depths[i]), point(start, depths[i])))

    for i, (center, radius, first, last) in bends.items():
        turn = turns[i]
        angle = first if turn == 1 else last
        sweep = turn*((last-first) % math.tau)
        radial = -turn*sides[i]
        if sides[i] == sides[i+1]:
            faces.extend(_arc_faces(center, angle, sweep, radius+radial*half, radial,
                                    depths[i], depths[i+1]))
        else:
            # Fade on the two different walls. Never bridge the duct at a flip.
            tip = .05*min(depths[i], depths[i+1])
            faces.extend(_arc_faces(center, angle, sweep/2, radius+radial*half,
                                    radial, depths[i], tip))
            faces.extend(_arc_faces(center, angle+sweep/2, sweep/2, radius-radial*half,
                                    -radial, tip, depths[i+1]))
    return faces
