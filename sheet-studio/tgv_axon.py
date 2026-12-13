"""Editable single-line TGV axonometric drawings, in millimetres.

The source axes remain in world coordinates. Geometry returned to AutoCAD and
to the preview is local to the riser connection and lies in the drawing plane.
"""

import math
from collections import defaultdict

import tgv_path


_EPS = 1e-6
_K = math.sqrt(.5)
_LIMIT = 3000
_ORIGIN = (0., 0., 0.)


def _integer(value, name, minimum=0, maximum=1000000):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{name}. Введи целое число от {minimum} до {maximum}.")
    return value


def _point(p):
    if (not isinstance(p, (list, tuple)) or len(p) != 3
            or any(type(v) not in (int, float) or not -1e15 < v < 1e15 for v in p)):
        raise ValueError("Проверь координаты осей и точки подключения к стояку.")
    return tuple(map(float, p))


def _unit(a, b):
    dx, dy = b[0]-a[0], b[1]-a[1]
    length = math.hypot(dx, dy)
    if length <= _EPS:
        raise ValueError("В трассе есть звено нулевой длины.")
    return dx/length, dy/length


def _at(a, u, distance):
    return a[0]+u[0]*distance, a[1]+u[1]*distance, a[2]


def _station(a, b, point):
    if abs(point[2]-a[2]) > _EPS:
        return None
    u, v = _unit(a, b)
    x, y = point[0]-a[0], point[1]-a[1]
    if abs(x*v-y*u) > _EPS:
        return None
    t = x*u+y*v
    if -_EPS <= t <= math.dist(a,b)+_EPS:
        return t
    return None


def _network(routes):
    """Split trunks at actual branch tips. A crossing alone is not a tee."""
    if not isinstance(routes, (list, tuple)) or not routes:
        raise ValueError("Выбери оси воздуховода.")
    if (any(not isinstance(row, (list, tuple)) or len(row) < 2 for row in routes)
            or sum(len(row)-1 for row in routes) > 200):
        raise ValueError("Выбери открытые трассы суммарно до 200 звеньев.")
    joined = tgv_path.join_routes([[_point(p) for p in row] for row in routes])
    tips = [p for row in joined for p in (row[0], row[-1])]
    graph = defaultdict(set)
    rows = []
    for row in joined:
        # Redundant intermediate vertices must not shorten a terminal tail.
        clean = []
        for p in row:
            if len(clean) >= 2:
                u, v = _unit(*clean[-2:])
                s, t = _unit(clean[-1], p)
                if abs(u*t-v*s) < 1e-10:
                    if u*s+v*t < 0:
                        raise ValueError("В трассе есть наложение звеньев с разворотом на 180°.")
                    clean.pop()
            clean.append(p)
        path = [clean[0]]
        for a,b in zip(clean,clean[1:]):
            length = math.dist(a,b)
            interior = [(t,p) for p in tips if (t := _station(a,b,p)) is not None
                        and _EPS < t < length-_EPS]
            path.extend(p for _,p in sorted(interior))
            path.append(b)
        for a,b in zip(path,path[1:]):
            if b in graph[a]:
                raise ValueError("Две оси накладываются. Проверь выбранные участки.")
            graph[a].add(b)
            graph[b].add(a)
        rows.append(path)
    for p, neighbors in graph.items():
        if len(neighbors)>3:
            raise ValueError("В одной точке сходится больше трёх ветвей.")
        vectors = [_unit(p,q) for q in neighbors]
        if any(abs(u*t-v*s)<1e-10 and u*s+v*t>0
               for i,(u,v) in enumerate(vectors) for s,t in vectors[:i]):
            raise ValueError("Две оси накладываются. Проверь выбранные участки.")
    return rows, graph, joined


def _component(graph, start):
    todo, seen = [start], set()
    while todo:
        p = todo.pop()
        if p not in seen:
            seen.add(p)
            todo.extend(graph[p]-seen)
    return seen


def _check_connected(graph):
    if len(_component(graph,next(iter(graph)))) != len(graph):
        raise ValueError("Для одного стояка выбери связанную сеть. Доведи ответвления до осей "
                         "магистрали на той же высоте или отключи стояк.")
    if sum(map(len,graph.values())) >= 2*len(graph):
        raise ValueError("Обнаружена замкнутая ветвь. Раздели кольцо на открытые трассы.")


def _anchor(rows, mode, point):
    if mode in ("start", "end"):
        return rows[0][0 if mode=="start" else -1]
    if mode != "auto":
        raise ValueError("Выбери точку подключения к стояку.")
    spans = [(a,b) for row in rows for a,b in zip(row,row[1:])]
    if point is not None:
        p = _point(point)
        if not any(_station(a,b,p) is not None for a,b in spans):
            raise ValueError("Точка подключения стояка должна лежать на выбранной оси.")
        return p
    a,b = max(spans, key=lambda span: math.dist(*span))
    return tuple((x+y)/2 for x,y in zip(a,b))


def _free_ends(rows, graph, ends):
    if ends not in ("both","start","end","none"):
        raise ValueError("Проверь расположение решёток на плане.")
    return [p for row in rows for p,kind in ((row[0],"start"),(row[-1],"end"))
            if len(graph[p])==1 and ends in ("both",kind)]


def _ports(rows, graph, options, anchor):
    free = _free_ends(rows, graph, options.get("ends","both"))
    return [p for p in free if not options.get("riser",True) or math.dist(p,anchor)>_EPS]


def _indices(values, count, message):
    if (not isinstance(values,list) or len(values)>count
            or any(type(i) is not int or not 0<=i<count for i in values)
            or len(values)!=len(set(values))):
        raise ValueError(message)
    return set(values)


def _markers(rows, graph, options, ports):
    # A riser may replace an outlet. Identify inherited flips by the original
    # terminal coordinates, not by positions in the shorter list of outlets.
    indexed = (_free_ends(rows,graph,options["planEnds"]) if "planEnds" in options else ports)
    flip = _indices(options.get("reverseEnds",[]),len(indexed),
                    "Обнови список развёрнутых решёток.")
    plain = _indices(options.get("triangleOnly",[]),len(ports),
                     "Обнови список решёток без риски.")
    return {indexed[i] for i in flip}, {ports[i] for i in plain}


def _grille(shape, tip, previous, reverse, triangle_only):
    """Skewed end symbols measured in the supplied TGV drawing."""
    dx, dy = _unit(previous,tip)
    if abs(dy) < .38268343:
        u,v = -1.,0.
        corners = ((-133.75,-24.64),(-50.12,59.91))
        bar, offset = (60*_K,60*_K),136.58
        sign = -1 if dx>0 else 1
    else:
        sign = -1 if dx*dy<0 else 1
        bar = (60.,0.)
        if dy>0:
            u,v = _K,_K
            corners,offset = ((80.22,56.99),(-26.84,57.01)),90.
        else:
            u,v = -_K,-_K
            corners,offset = ((18.71,-100.27),(-102.83,-101.09)),104.
    # Rotate the nearest mirrored symbol for non-orthogonal source axes.
    c, s = sign*u*dx+v*dy, sign*u*dy-v*dx
    def vector(x,y):
        return c*sign*x-s*y, s*sign*x+c*y, 0.
    def at(x,y):
        a,b,_ = vector(x,y)
        return tip[0]+a, tip[1]+b, 0.
    a,b = corners
    apex = tip
    if reverse:
        apex = at((a[0]+b[0])/2, (a[1]+b[1])/2)
        a = ((a[0]-b[0])/2, (a[1]-b[1])/2)
        b = -a[0],-a[1]
    first,last = at(*a),at(*b)
    shape["lines"].extend([(at(-bar[0],-bar[1]),at(*bar)), (apex,first), (first,last), (last,apex)])
    if triangle_only:
        return
    length = math.dist(tip,previous)
    scale = min(1., length/(offset+36))
    center = _at(tip,(dx,dy),-offset*scale)
    major = vector(14.07169015*scale,6.70080483*scale)
    shape["ellipses"].append((center,major,.43770184627))
    tick = vector(18*math.sqrt(3)*scale,18*scale)
    shape["lines"].append((_at(center,tick,-1),_at(center,tick,1)))


def _riser(shape, levels, pitch, head):
    lines = shape["lines"]
    for y,following in zip(levels,levels[1:]):
        first = min(300., pitch*.1)
        gap = min(1000., pitch*.25)
        extra = following-y-pitch
        low, high = (0.,y+first,0.),(0.,y+first+gap+extra,0.)
        bottom = low
        if extra:
            # The TGV break is an empty strip between two five-segment marks.
            zig = [(-594,0),(-94,0),(-38,-75),(38,92),(94,-16),(594,-16)]
            separation = min(1000.,extra)
            scale = min(1.,separation/200,pitch/1000)
            for base in (y+first,y+first+separation):
                points = [(x,base+dy*scale,0.) for x,dy in zig]
                lines.extend(zip(points,points[1:]))
            # The tilted middle segment crosses X=0 just above its baseline.
            bottom = (0.,y+first+8.5*scale,0.)
            low = (0.,bottom[1]+separation,0.)
        lines.extend([((0.,y,0.),bottom),(high,(0.,following,0.))])
        shape["axes"].append((low,high))
    top = levels[-1]
    y = top+head
    a,b,c,d = (-300.,y,0.), (300.,y,0.), (300.,y+400,0.), (-300.,y+400,0.)
    roof = (0.,y+700,0.)
    lines.extend([((0.,top,0.),(0.,y,0.)),(a,b),(b,c),(c,d),(d,a),(d,roof),(roof,c)])


def _check_projection(spans):
    """Reject coincident lines without rejecting ordinary crossing lines."""
    groups = defaultdict(list)
    for a,b in spans:
        u,v = _unit(a,b)
        if u < -1e-10 or (abs(u)<1e-10 and v<0):
            u,v = -u,-v
        axis = round(u,9),round(v,9),round(a[0]*v-a[1]*u,6)
        lo,hi = sorted((p[0]*u+p[1]*v for p in (a,b)))
        groups[axis].append((lo,hi))
    for collinear in groups.values():
        limit = -math.inf
        for lo,hi in sorted(collinear):
            if lo < limit-_EPS:
                raise ValueError("Линии аксонометрии накладываются. Смени направление проекции, "
                                 "высоту опуска или шаг ярусов.")
            limit = hi


def _project_runs(rows, graph, origin, heights, lead, riser, direction):
    k = _K if direction=="right" else -_K
    def project(p):
        depth = p[1]-origin[1]
        return p[0]-origin[0]+k*depth, depth*_K+(p[2]-origin[2]), 0.
    # Trim only the end span. Its final tip retains the exact plan X,Y position.
    cuts, endings = {}, {}
    occupied = [0.] if riser else []
    for p,h in heights.items():
        q = next(iter(graph[p]))
        distance = math.dist(p,q)
        station = _station(p,q,origin) if riser else None
        if station is not None:
            distance = min(distance,station*.85)
        if heights.get(q):
            distance = min(distance,.4*math.dist(p,q))
        tail = min(lead,distance) if h else 0.
        # If a vertical drop hides another one, shorten its horizontal return.
        # This leaves the grille exactly at its original plan coordinates.
        toward = _unit(p,q)
        for factor in (1.,.75,.5,.25):
            cuts[p] = _at(p,toward,tail*factor)
            top = project(cuts[p])
            if not h or not any(abs(x-top[0])<=_EPS for x in occupied):
                break
        if h:
            occupied.append(top[0])
        foot = (top[0],top[1]-h,0.)
        end = project(p)
        tip = (end[0],end[1]-h,0.)
        previous = foot if tail>_EPS else (top if h else project(q))
        endings[p] = (top,foot,tip,previous)
    base = []
    for row in rows:
        for a,b in zip(row,row[1:]):
            start,end = cuts.get(a,a),cuts.get(b,b)
            p,q = project(start),project(end)
            if math.dist(p,q)<=_EPS:
                continue
            station = _station(start,end,origin) if riser else None
            if station is not None and _EPS<station<math.dist(start,end)-_EPS:
                base.extend(((p,_ORIGIN),(_ORIGIN,q)))
            else:
                base.append((p,q))
    return base,endings


def _spread_drops(origin, heights, endings, base):
    """Keep projected drops on the same side as the plan terminals.

    An auxiliary horizontal transfer changes the diagram only. Move the
    complete end assembly together so neither the drop nor return changes.
    """
    transfers = []
    taken = [0.]
    for port in sorted(heights):
        if not heights[port] or abs(port[0]-origin[0]) < _EPS:
            continue
        top, foot, tip, previous = endings[port]
        side = 1 if port[0] > origin[0] else -1
        clearance = min(side*top[0], side*tip[0])
        shift = max(0., 255.-clearance)
        if top[1] > _EPS:
            # A descending return can cross its own horizontal takeoff.
            for a,b in base:
                if abs(a[1]) < _EPS and abs(b[1]) < _EPS and foot[1] < _EPS:
                    outer = max(side*a[0], side*b[0])
                    if outer > 0 and clearance < outer+130.:
                        shift = max(shift, outer+210.-clearance)
        for x in sorted((side*x for x in taken)):
            u = side*top[0]+shift
            if abs(u-x)<175.:
                shift += x+215.-u
        if shift>_EPS:
            def moved(p):
                return (p[0]+side*shift,p[1],0.)
            transfers.append((top,moved(top)))
            endings[port] = tuple(map(moved,(top,foot,tip,previous)))
        taken.append(endings[port][0][0])
    return transfers


def build(routes, options, *, diagram=None):
    """Generate an independent 2D axonometric block without touching the model."""
    if not isinstance(options,dict):
        raise ValueError("Проверь настройки аксонометрии.")
    riser,thin = options.get("riser",True), options.get("thin",False)
    if type(riser) is not bool or type(thin) is not bool:
        raise ValueError("Проверь параметры стояка и толщины линий.")
    direction,ends = options.get("direction","right"),options.get("ends","both")
    if direction not in ("right","left") or ends not in ("start","end","both","none"):
        raise ValueError("Проверь направление проекции и размещение решёток.")
    floors = _integer(options.get("floors",1),"Число ярусов",1,30) if riser else 1
    head = _integer(options.get("head",3000),"Высота до оголовка",1) if riser else 0
    pitch = _integer(options.get("pitch",4100),"Шаг ярусов",1) if floors>1 else 0
    extra = _integer(options.get("extraGap",0),"Дополнительный разрыв") if riser else 0
    after = _integer(options.get("gapAfter",3),"Ярус перед разрывом",1,29) if riser else 3
    if extra and after>=floors:
        raise ValueError("Для разрыва выбери ярус ниже верхнего.")
    levels = [i*pitch + (extra if i>=after else 0) for i in range(floors)]
    drop = _integer(options.get("drop",2800),"Опуск")
    lead = _integer(options.get("lead",200),"Вынос")
    rows,graph,_ = _network(routes)
    if riser:
        _check_connected(graph)
    origin = _anchor(rows, options.get("anchor","auto") if riser else "auto",
                     options.get("anchorPoint") if riser else None)
    ports = _ports(rows,graph,options,origin)
    drops = options.get("drops",[drop]*len(ports))
    if not isinstance(drops,list) or len(drops)!=len(ports):
        raise ValueError("Задай высоту опуска для каждого выбранного выхода.")
    heights = {p:_integer(h,"Опуск") for p,h in zip(ports,drops)}
    flipped,plain = _markers(rows,graph,options,ports)
    if floors>1 and max(heights.values(),default=0)>=min(b-a for a,b in zip(levels,levels[1:])):
        raise ValueError("Опуски соседних ярусов совпадут. Увеличь шаг ярусов или уменьши опуск.")
    result = dict(kind="axon",style="tgv",angle=0,thin=thin,lines=[],axes=[],arcs=[],circles=[],
                  axis_arcs=[],ellipses=[],ports=ports,grillePoints=[],anchor=_ORIGIN if riser else None,
                  stats=dict(floors=floors,outlets=len(ports)*floors,routes=len(rows)))
    if diagram is None:
        base,endings = _project_runs(rows, graph, origin, heights, lead, riser, direction)
        transfers = (_spread_drops(origin,heights,endings,base)
                     if riser and options.get("spreadDrops") is True else [])
    else:
        base,endings,transfers = diagram(heights, lead, direction)
    fixed_runs = len(base)
    for top,foot,tip,_ in endings.values():
        if math.dist(top,foot)>_EPS:
            base.append((top,foot))
        if math.dist(foot,tip)>_EPS:
            base.append((foot,tip))
    expected = floors*(len(base)+len(transfers)+6*len(ports)-2*len(plain))+(3*(floors-1)+7 if riser else 0)
    if extra:
        expected += 10
    if expected>_LIMIT:
        raise ValueError("В схеме больше 3000 объектов. Сократи число ярусов или участков.")
    spans = [(_ORIGIN,(0.,levels[-1]+head,0.))] if riser else []
    for i,elevation in enumerate(levels):
        def raised(p):
            return p[0],p[1]+elevation,0.
        # The penultimate connection of the Bryansk project is 300 mm lower.
        # The spacing of floors on paper is schematic. The drop is measured
        # from the real connection to the real grille level, independently.
        special = (options.get("levelProfile")=="bryansk" and floors==16 and i==14)
        local = endings
        draw_runs = base
        if special:
            local = {}
            draw_runs = base[:fixed_runs]
            for port,(top,foot,tip,previous) in endings.items():
                delta = 300 if heights[port]==2800 else 0
                def lift(p):
                    return (p[0],p[1]+delta,0.)
                foot,tip,previous = lift(foot),lift(tip),lift(previous)
                local[port] = top,foot,tip,previous
                if math.dist(top,foot)>_EPS:
                    draw_runs.append((top,foot))
                if math.dist(foot,tip)>_EPS:
                    draw_runs.append((foot,tip))
        layer = [(raised(a),raised(b)) for a,b in draw_runs]
        result["lines"].extend(layer)
        result["axes"].extend((raised(a),raised(b)) for a,b in transfers)
        spans.extend(layer)
        for p in ports:
            tip,previous = map(raised,local[p][2:])
            if not i:
                result["grillePoints"].append(tip)
            _grille(result,tip,previous,p in flipped,p in plain)
    _check_projection(spans)
    if riser:
        _riser(result,levels,pitch,head)
    return result


def _systems(rows, graph, joined, options, anchors):
    """Keep the original uncut routes so tees do not inflate the input budget."""
    owner, networks = {}, []
    for i, row in enumerate(rows):
        if row[0] not in owner:
            owner.update(dict.fromkeys(_component(graph,row[0]),len(networks)))
            networks.append([])
        networks[owner[row[0]]].append(i)

    positions = {}
    if anchors is None and options.get("anchorPoint") is not None:
        anchors = [options["anchorPoint"]]
    if anchors is not None:
        if not isinstance(anchors,(list,tuple)) or len(anchors) not in (0,len(networks)):
            raise ValueError("Для каждой сети нужен один центр вентблока.")
        for raw in anchors:
            point = _point(raw)
            matches = {owner[a] for row in rows for a,b in zip(row,row[1:])
                       if _station(a,b,point) is not None}
            if len(matches)!=1 or positions.keys() & matches:
                raise ValueError("Каждый вентблок должен лежать на оси своей сети.")
            positions[matches.pop()] = point

    systems = []
    for i,indices in enumerate(networks):
        paths = [rows[j] for j in indices]
        mode = options.get("anchor","auto") if options.get("riser",True) else "auto"
        origin = _anchor(paths,mode,positions.get(i))
        systems.append((origin,[joined[j] for j in indices],_ports(paths,graph,options,origin)))
    return sorted(systems,key=lambda item:item[0])


def _place(result, shape, last):
    """Align the riser feet. Ellipse major axes are vectors, never translate them."""
    xs = [p[0] for key in ("lines","axes") for line in shape[key] for p in line]
    for center,major,ratio in shape["ellipses"]:
        half = math.hypot(major[0],major[1]*ratio)
        xs.extend((center[0]-half,center[0]+half))
    dx = 0. if last is None else last+1400.-min(xs)

    def move(p):
        return p[0]+dx,p[1],0.

    for key in ("lines","axes"):
        result[key].extend((move(a),move(b)) for a,b in shape[key])
    result["ellipses"].extend((move(c),v,r) for c,v,r in shape["ellipses"])
    result["ports"].extend(shape["ports"])
    result["grillePoints"].extend(map(move,shape["grillePoints"]))
    if shape["anchor"] is not None:
        result["anchors"].append(move(shape["anchor"]))
    return max(xs)+dx


def group(routes, options, anchors=None, projector=build):
    """Place a row of separate networks. Pass an auto projector to choose each view.

    The port order follows the layout from left to right. Inherited plan flips
    still refer to the original plan order if planEnds is supplied.
    """
    if not isinstance(options,dict) or not callable(projector):
        raise ValueError("Проверь настройки группы стояков.")
    rows,graph,joined = _network(routes)
    systems = _systems(rows,graph,joined,options,anchors)
    ports = [p for _,_,ends in systems for p in ends]
    flipped,plain = _markers(rows,graph,options,ports)
    drops = options.get("drops",[options.get("drop",2800)]*len(ports))
    if not isinstance(drops,list) or len(drops)!=len(ports):
        raise ValueError("Задай высоту опуска для каждого выбранного выхода.")

    start, last, total = 0, None, 0
    result = None
    directions = set()
    for origin,paths,ends in systems:
        local = dict(options,anchorPoint=origin,drops=drops[start:start+len(ends)],
                     reverseEnds=[i for i,p in enumerate(ends) if p in flipped],
                     triangleOnly=[i for i,p in enumerate(ends) if p in plain])
        local.pop("group",None)
        local.pop("planEnds",None)
        shape = projector(paths,local)
        start += len(ends)
        total += sum(len(shape[key]) for key in ("lines","axes","ellipses"))
        if total>3*_LIMIT:
            raise ValueError("В группе больше 9000 объектов. Сократи число ярусов или стояков.")
        if result is None:
            result = dict(shape,lines=[],axes=[],ellipses=[],ports=[],grillePoints=[],anchors=[],
                          stats=dict(floors=shape["stats"]["floors"],routes=len(rows),
                                     outlets=len(ports)*shape["stats"]["floors"],
                                     risers=len(systems) if options.get("riser",True) else 0))
        last = _place(result,shape,last)
        directions.add(shape.get("direction",options.get("direction","right")))
    result["direction"] = directions.pop() if len(directions)==1 else "mixed"
    return result
