"""Topology in mm. SI calculations are kept separate from drawing projections."""
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
import hashlib
import json
import math
import re


EPS = .001
MAX_SEGMENTS = 200
EXAMPLE = [[[0,0,0],[4200,0,0],[4200,2300,0],[6900,2300,0]],
           [[2500,0,0],[2500,-1900,0],[5100,-1900,0]],
           [[4200,1150,0],[7700,1150,0]]]
SIZES = (63,80,100,125,140,160,180,200,225,250,280,315,355,400,450,500,560,630,
         710,800,900,1000,1120,1250,1400,1600,1800,2000)


def digest(value):
    return hashlib.sha256(json.dumps(value, allow_nan=False, sort_keys=True,
                                     separators=(",",":")).encode("ascii")).hexdigest()


def number(value, name, minimum=.000001, maximum=1e7):
    if isinstance(value, str) and re.fullmatch(r"[+-]?(?:\d{1,12}(?:[.,]\d{0,12})?|[.,]\d{1,12})", value.strip()):
        value = float(value.strip().replace(",","."))
    if type(value) not in (int,float) or not minimum <= value <= maximum:
        raise ValueError(f"{name}. Введите число от {minimum:g} до {maximum:g}.")
    return float(value)


def text(value, size=48):
    if (not isinstance(value,str) or not value.strip() or len(value)>size or
            re.search(r"[\x00-\x1f\x7f\ud800-\udfff]",value)):
        raise ValueError(f"Укажите название до {size} знаков без переноса строк.")
    return value.strip()


def mapping(data, allowed):
    if not isinstance(data, dict) or set(data) - set(allowed):
        raise ValueError("Состав сети изменился. Обновите параметры участков.")
    return data


def point(value):
    if (not isinstance(value,(tuple,list)) or len(value)!=3
            or any(type(c) not in (float,int) or not -1e12<c<1e12 for c in value)):
        raise ValueError("Проверьте координаты осей в миллиметрах.")
    return tuple(round(float(c),6) for c in value)


def position(a,b,p):
    direction = [y-x for x,y in zip(a,b)]
    length2 = sum(v*v for v in direction)
    if length2 <= EPS**2:
        raise ValueError("В трассе есть участок нулевой длины.")
    t = sum((z-x)*d for x,z,d in zip(a,p,direction))/length2
    if 0<t<1 and math.dist(p,[x+d*t for x,d in zip(a,direction)]) <= EPS:
        return t
    return None


def geometry(paths, anchors=()):
    """Split only at explicit ends/vertices on an axis. A projected crossing is not a junction."""
    if (not isinstance(paths,(tuple,list)) or not 1<=len(paths)<=MAX_SEGMENTS
            or any(not isinstance(path,(tuple,list)) or len(path)<2 for path in paths)
            or sum(len(path)-1 for path in paths)>MAX_SEGMENTS):
        raise ValueError("Выберите от 1 до 200 прямых участков.")
    if not isinstance(anchors,(list,tuple)) or len(anchors)>MAX_SEGMENTS:
        raise ValueError("Проверьте точки подключения.")
    paths = [[point(p) for p in path] for path in paths]
    anchors = [point(p) for p in anchors]
    vertices = sorted({p for line in paths for p in line} | set(anchors))
    canonical = {}
    for p in vertices:
        canonical[p] = next((q for q in reversed(canonical) if p[0]-q[0] <= EPS and math.dist(p,q)<=EPS),p)
        canonical[p] = canonical.get(canonical[p],canonical[p])
    graph = defaultdict(set)
    tips = set(canonical[p] for path in paths for p in (path[0],path[-1])) | {canonical[p] for p in anchors}
    for path in paths:
        for start,end in zip(path,path[1:]):
            a,b = canonical[start],canonical[end]
            if math.dist(a,b) <= EPS:
                raise ValueError("В трассе есть участок нулевой длины.")
            inside = sorted((t,p) for p in tips if p!=a and p!=b and (t:=position(a,b,p)) is not None)
            line = [a,*[p for _,p in inside],b]
            for u,v in zip(line,line[1:]):
                if v in graph[u]:
                    raise ValueError("Обнаружены дубли или наложения осей. Проверьте трассу.")
                graph[u].add(v)
                graph[v].add(u)
    for p in graph:
        unit = []
        for q in graph[p]:
            d = math.dist(p,q)
            if d <= EPS:
                raise ValueError("Оси пересекаются слишком близко к вершине.")
            vector = [(b-a)/d for a,b in zip(p,q)]
            if any(math.dist(vector,other) < 1e-8 for other in unit):
                raise ValueError("Две оси накладываются в одном направлении.")
            unit.append(vector)
    seeds = [canonical[p] for p in anchors]
    if any(p not in graph for p in seeds):
        raise ValueError("Точка подключения находится вне сети.")
    return graph, seeds


@dataclass
class Tree:
    nodes: dict
    graph: dict
    order: list
    parent: dict
    branches: dict
    edges: dict
    components: list
    index: int
    ports: dict = field(default_factory=dict)

    @property
    def root(self):
        return self.order[0]

    @property
    def terminals(self):
        return [v for v in self.order if not self.branches[v]]

    def path(self, end):
        result = []
        while end != self.root:
            result.append(self.edges[end])
            end = self.parent[end]
        return result[::-1]

    def total_flow(self, consumers):
        amounts = {}
        for v in reversed(self.order):
            amounts[v] = consumers.get(v,0.) + sum(amounts[child] for child in self.branches[v])
        return amounts

    def bend(self, v):
        a,b = self.graph[v]
        p,q,r = self.nodes[a],self.nodes[v],self.nodes[b]
        cosine = sum((y-x)*(z-y) for x,y,z in zip(p,q,r))/(math.dist(p,q)*math.dist(q,r))
        return math.degrees(math.acos(max(-1,min(1,cosine))))

    def info(self):
        return dict(root=self.root, fixedRoot=bool(self.ports), nodes=[dict(id=v,xyz=self.nodes[v],degree=len(self.graph[v]))
                     for v in self.order], terminals=self.terminals, components=self.components, component=self.index)

    def endpoints(self, v):
        return self.ports.get(v,self.nodes[self.parent[v]]),self.nodes[v]


def tree(paths, *, root=None, component=0, anchors=(), prepared=None):
    raw, seeds = prepared if prepared is not None else geometry(paths,anchors)
    names = {p:"N"+str(i) for i,p in enumerate(sorted(raw),1)}
    by_id = {name:p for p,name in names.items()}
    adjacent = {names[p]:sorted((names[q] for q in neighbors),key=by_id.get) for p,neighbors in raw.items()}
    unseen = set(adjacent)
    groups = []
    while unseen:
        head = min(unseen,key=by_id.get)
        bag = set()
        todo = [head]
        while todo:
            current = todo.pop()
            if current in bag:
                continue
            bag.add(current)
            todo.extend(adjacent[current])
        unseen.difference_update(bag)
        groups.append(bag)
    if type(component) is not int or not 0 <= component < len(groups):
        raise ValueError("Выберите одну из найденных сетей.")
    chosen = groups[component]
    if sum(len(adjacent[v]) for v in chosen) != (len(chosen)-1)*2:
        raise ValueError("В сети есть кольцо. Для расчёта выберите разветвлённую сеть без замкнутых контуров.")
    anchors_here = [names[p] for p in seeds if names[p] in chosen]
    if len(anchors_here)>1:
        raise ValueError("В сети несколько точек подключения. Выделите ветви только одного стояка.")
    if root is None:
        root = anchors_here[0] if anchors_here else min((v for v in chosen if len(adjacent[v])==1),key=by_id.get)
    if not isinstance(root,str) or root not in chosen:
        raise ValueError("Выберите точку подключения сети.")
    nodes = {v:by_id[v] for v in by_id if v in chosen}
    graph = {v:adjacent[v] for v in nodes}
    order, parent, branches, edges = [], {}, {v:[] for v in nodes}, {}
    queue = deque([root])
    while queue:
        v = queue.popleft()
        order.append(v)
        for child in graph[v]:
            if child == parent.get(v):
                continue
            parent[child] = v
            branches[v].append(child)
            a,b = sorted((v,child),key=by_id.get)
            edges[child] = a+"-"+b
            queue.append(child)
    return Tree(nodes,graph,order,parent,branches,edges,[len(g)-1 for g in groups],component)


def coefficient(reynolds, relative_roughness):
    """Darcy friction factor, not Fanning. Transition is a flagged estimate."""
    if not (math.isfinite(reynolds) and reynolds>0 and 0<=relative_roughness<=.1):
        raise ValueError("Проверьте число Рейнольдса и относительную шероховатость.")
    if reynolds < 2300:
        return 64/reynolds, "laminar"

    def turbulent(re):
        inverse = 7.
        for _ in range(50):
            value = -2 * math.log10(relative_roughness/3.7 + 2.51*inverse/re)
            if abs(inverse-value)<1e-10:
                return 1/(value*value)
            inverse = value
        raise ValueError("Не удалось вычислить коэффициент трения.")
    if reynolds < 4000:
        fraction = (reynolds-2300)/1700
        return (1-fraction)*64/2300 + fraction*turbulent(4000), "transition"
    return turbulent(reynolds), "turbulent"


def friction(flow_m3s, area, diameter, length, density, viscosity, roughness, zeta):
    """Interior hydraulic diameter, length and roughness in metres. Dynamic viscosity in Pa s."""
    velocity = flow_m3s/area
    re_value = density*velocity*diameter/viscosity
    factor, regime = coefficient(re_value,roughness/diameter)
    dynamic = density*velocity**2/2
    loss = factor*dynamic*length/diameter
    return dict(velocity=velocity, re=re_value, regime=regime, friction=factor, dynamic=dynamic,
                linear=loss, local=dynamic*zeta, loss=loss+dynamic*zeta, rate=loss/length)


def section(options, flow, limit):
    mapping(options,("shape","width","height"))
    kind = options.get("shape","auto")
    for key in ("width","height"):
        if key in options and options[key] not in ("",None):
            number(options[key],"Размер сечения",0,5000)
    if kind == "auto":
        required = 1000*math.sqrt(4*flow/(math.pi*limit))
        width = next((d for d in SIZES if d>=required-1e-9), None)
        if width is None:
            raise ValueError("Нужен диаметр более 2000 мм. Разделите расход или задайте сечение вручную.")
        kind = "round"
    elif kind in ("round","rect"):
        width = number(options.get("width"),"Ширина или диаметр",10,5000)
    else:
        raise ValueError("Выберите круглое или прямоугольное сечение.")
    w = width/1000
    if kind == "round":
        return dict(shape=kind,width=width,height=0,name=f"Ø{width:g}",area=math.pi*w*w/4,
                    perimeter=math.pi*w,dh=w)
    height = number(options.get("height"),"Высота",10,5000)
    h = height/1000
    return dict(shape=kind,width=width,height=height,name=f"{width:g}×{height:g}",area=w*h,
                perimeter=2*(w+h), dh=2*w*h/(w+h))


def material_list(net, segments):
    by_edge = {s["id"]:s for s in segments}
    lengths,surfaces,fittings = Counter(), Counter(), Counter()
    for row in segments:
        lengths[row["size"]] += row["length"]
        surfaces[row["size"]] += row["surface"]
    for v in net.order:
        neighbors = net.graph[v]
        if v==net.root and net.ports:
            continue
        names = [by_edge[net.edges[v if net.parent.get(v)==u else u]]["size"] for u in neighbors]
        if v==net.root and len(names)>1:
            # There is no modelled inlet. These are separate connections at the source.
            fittings["Узел подключения"," / ".join(sorted(names))]+=1
        elif len(names)==1:
            if v!=net.root:
                fittings["Конечное устройство",names[0]] += 1
        elif len(names)==2:
            angle = net.bend(v)
            if angle>.01:
                fittings["Отвод",f"{names[0]} · {angle:.1f}°"] += 1
            if names[0] != names[1]:
                fittings["Переход"," / ".join(sorted(names))] += 1
        else:
            title = {3:"Тройник",4:"Крестовина"}.get(len(names),"Узел разветвления")
            fittings[title, " / ".join(sorted(names))] += 1
    items = [dict(name="Воздуховод",size=k,unit="м",quantity=lengths[k],surface=surfaces[k])
             for k in sorted(lengths)]
    items.extend(dict(name=name,size=size,unit="шт.",quantity=n,surface=None)
                 for (name,size),n in sorted(fittings.items()))
    return items


def air(net, settings):
    mapping(settings,("medium","system","component","root","flow","limit","density","viscosity","roughness",
                      "size","flows","devices","sizes","zeta","parts"))
    if settings.get("medium","air") != "air":
        raise ValueError("Выберите тип сети.")
    name = text(settings.get("system","В1"))
    common = settings.get("size",{"shape":"auto"})
    if not isinstance(common,dict):
        raise ValueError("Проверьте сечение.")
    limit = number(settings.get("limit",4),"Предельная скорость",.1,100)
    density = number(settings.get("density",1.2),"Плотность",.2,5)
    viscosity = number(settings.get("viscosity",18.1),"Динамическая вязкость",1,150)*1e-6
    roughness = number(settings.get("roughness",.1),"Шероховатость",0,10)/1000
    default = number(settings.get("flow",120),"Расход на одно окончание",.01,1e6)
    section(common,default/3600,limit)
    flows = mapping(settings.get("flows",{}),net.terminals)
    devices = mapping(settings.get("devices",{}),net.terminals)
    sizes = mapping(settings.get("sizes",{}),net.edges.values())
    zetas = mapping(settings.get("zeta",{}),net.edges.values())
    demand = {v:number(flows.get(v,default),f"Расход {v}",.01,1e6) for v in net.terminals}
    totals = net.total_flow(demand)
    rows, warnings = [], []
    losses = {net.root:0.}
    missing = 0
    for i, v in enumerate(net.order[1:],1):
        e, u = net.edges[v], net.parent[v]
        start,end = net.endpoints(v)
        length = math.dist(start,end)/1000
        flow = totals[v]/3600
        options = sizes.get(e,common)
        if not isinstance(options,dict):
            raise ValueError("Проверьте параметры сечения участка.")
        spec = section(options,flow,limit)
        zeta = zetas.get(e)
        if zeta is None or zeta=="":
            missing += 1
            zeta = None
        else:
            zeta = number(zeta,"Сумма местных сопротивлений",0,1e4)
        result = friction(flow,spec["area"],spec["dh"],length,density,viscosity,roughness,zeta or 0)
        losses[v] = losses[u]+result["loss"]
        rows.append(dict(id=e,index=i,start=u,end=v,xyz=[start,end],flow=totals[v],length=length,size=spec["name"],
                         shape=spec["shape"],width=spec["width"],height=spec["height"],
                         dh=spec["dh"]*1000,area=spec["area"],surface=spec["perimeter"]*length,
                         zeta=zeta,over=result["velocity"]>limit+1e-8,**result))
    ends = []
    for v in net.terminals:
        loss = number(devices.get(v,0),"Сопротивление устройства",0,1e6)
        ends.append(dict(id=v,flow=demand[v],device=loss,pressure=losses[v]+loss,path=net.path(v)))
    critical = max(ends,key=lambda e:e["pressure"])
    for row in rows:
        row["critical"] = row["id"] in critical["path"]
    for terminal in ends:
        terminal["balance"] = critical["pressure"]-terminal["pressure"]
    if missing:
        warnings.append("На части участков не заданы местные сопротивления. Потери там рассчитаны только на трение.")
    if net.ports:
        warnings.append("Длины и потери рассчитаны от граней вентблока. Перемычка на схеме в них не входит.")
    elif len(net.branches[net.root])>1:
        warnings.append("У источника несколько ветвей. Уточните состав разветвления и подключение к оборудованию.")
    if any(row["regime"]=="laminar" and "×" in row["size"] for row in rows):
        warnings.append("При ламинарном течении в прямоугольном канале расчёт по гидравлическому диаметру приближённый.")
    if any(row["regime"]=="transition" for row in rows):
        warnings.append("В переходном режиме коэффициент трения оценён приближённо.")
    if any(row["over"] for row in rows):
        warnings.append("Превышено заданное ограничение скорости.")
    if any(len(net.graph[v])>4 for v in net.nodes):
        warnings.append("Проверьте состав сложных разветвлений вручную.")
    return dict(system=name,medium="air",pressure=critical["pressure"],flow=totals[net.root],
                design=dict(limit=limit,density=density,viscosity=viscosity*1e6,roughness=roughness*1000),
                length=sum(r["length"] for r in rows),surface=sum(r["surface"] for r in rows),
                spec=material_list(net,rows),segments=rows,ends=ends,critical=critical["id"],
                missing=missing, warnings=warnings)


def source_data(source):
    if not isinstance(source, dict):
        raise ValueError("Укажите источник сети.")
    origin = source.get("origin","example")
    if origin == "example":
        if source.get("example") == "reference":
            import tgv_reference
            return tgv_reference.networks()
        if source.get("example") == "example":
            import vent_axon
            return vent_axon.EXAMPLE, [[0,0,0]]
        return EXAMPLE, [EXAMPLE[0][0]]
    if origin not in ("manual","selection","last"):
        raise ValueError("Неизвестный источник сети.")
    anchors = source.get("anchorPoints",[])
    if not anchors and source.get("anchorPoint") is not None:
        anchors = [source["anchorPoint"]]
    paths = source.get("paths")
    if (not isinstance(paths,(list,tuple)) or not isinstance(anchors,(list,tuple))
            or any(not isinstance(path,(list,tuple)) for path in paths)):
        raise ValueError("Проверьте состав осей сети.")
    return [[point(p) for p in path] for path in paths],[point(p) for p in anchors]


def guide_ports(source,anchors):
    ports = source.get("guidePorts",[])
    if not isinstance(ports,list) or len(ports)>2*len(anchors):
        raise ValueError("Проверьте привязки осей к граням вентблоков.")
    result = []
    for pair in ports:
        if not isinstance(pair,(tuple,list)) or len(pair)!=2:
            raise ValueError("Не удалось определить грань вентблока.")
        center,face = map(point,pair)
        if center not in anchors or abs(math.dist(center,face)-200)>EPS:
            raise ValueError("Ось не привязана к грани своего вентблока.")
        result.append((center,face))
    return sorted(result)


def apply_ports(net,ports):
    for center,face in ports:
        if not any(math.dist(center,p)<=EPS for p in net.nodes.values()):
            continue
        if math.dist(center,net.nodes[net.root])>EPS:
            raise ValueError("Вентблок должен оставаться точкой подключения сети.")
        hits = [v for v in net.branches[net.root] if position(center,net.nodes[v],face) is not None]
        if len(hits)!=1 or hits[0] in net.ports or math.dist(face,net.nodes[hits[0]])<=EPS:
            raise ValueError("Проверьте участок от грани вентблока до первого ответвления.")
        net.ports[hits[0]] = face
    if ports and len(net.ports)!=len(net.branches[net.root]):
        raise ValueError("Не все оси привязаны к граням вентблока.")


def solve(source,settings):
    if not isinstance(settings,dict):
        raise ValueError("Проверьте параметры расчёта.")
    paths,anchors = source_data(source)
    prepared = geometry(paths,anchors)
    ports = guide_ports(source,anchors)
    def evaluate(part):
        model = tree(paths,prepared=prepared,component=part.get("component",0),root=part.get("root"))
        apply_ports(model,ports)
        return model,air(model,part)
    model,result = evaluate(settings)
    allowed = [str(i) for i in range(len(model.components)) if i!=model.index]
    for key,part in mapping(settings.get("parts",{}),allowed).items():
        if not isinstance(part,dict) or "parts" in part or part.get("component")!=int(key):
            raise ValueError("Проверьте параметры остальных сетей.")
        evaluate(part)
    result["topology"] = model.info()
    result["digest"] = digest(result)
    return result
