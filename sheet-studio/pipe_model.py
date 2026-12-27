"""Tree calculations in SI for design loads supplied by the user. Coordinates are mm."""
from collections import Counter
import math
import re

import network_model as n
from network_model import number, text, mapping
import pumps
import service_shape


G = 9.80665
# Limit for the shallow-slope approximation in this implementation. With
# i <= 0.10, plan length vs true length differs by less than 0.5 percent.
MAX_GRADE = .1
WATER = "water"
DRAIN = "drain"
SYSTEMS = {WATER:("В1","Т3","Т4"), DRAIN:("К1","К2")}
FIXTURES = {"point":"Точка подключения","basin":"Умывальник","sink":"Мойка","bath":"Ванна",
            "wc":"Унитаз","shower":"Душ","washer":"Стиральная машина","dish":"Посудомоечная машина",
            "tap":"Кран","drain":"Трап","rain":"Воронка","circ":"Циркуляция","custom":"Другое"}
WATER_IDS = "12 16 20 25 32 40 50 65 80 100 125 150 200"
DRAIN_IDS = "40 50 75 90 100 110 125 150 160 200 250 315 400"
EXAMPLE = [
    [[0,0,0],[0,0,3200],[4500,0,3200],[4500,2500,3200],[7200,2500,3200]],
    [[2000,0,3200],[2000,-1900,3200],[3700,-1900,3200]],
    [[4500,1100,3200],[7600,1100,3200]]]
FIELDS = ("medium","system","tag","component","root","flow","fixtures","series","pipes","material",
          "riser","originZ","parts","projection","drawScale")
PRESSURE = ("limit","density","viscosity","roughness","supply","free","equipment","reserve","catalog")
GRAVITY = ("slope","depth","manning","minimum","mode","origins")


def example(medium):
    paths = EXAMPLE
    if medium==DRAIN:
        # The lower point of the riser is the outlet. The branches of this sample
        # are a 2D plan on the next level. The gradient is applied at calculation.
        paths = [[list(p) for p in path] for path in paths]
        for path in paths:
            for p in path:
                p[2] = 3000 if p[2] else 0
    return dict(origin="example",paths=paths,anchorPoints=[paths[0][0]])


def defaults(medium,source,net=None):
    is_pressure = medium==WATER
    common = dict(medium=medium,system=SYSTEMS[medium][0],tag="",component=0,flow=.15 if is_pressure else .7,
                  fixtures={},pipes={},riser="Ст.1",material="Труба",originZ=0,projection="right",drawScale=50)
    if is_pressure:
        return dict(common,series=WATER_IDS,limit=1.5,density=998.2,viscosity=1.002,roughness=.01,
                    supply=0,free=10,equipment=0,reserve=0,catalog="")
    if source.get("origin")!="example" and net is None:
        net=n.tree(source["paths"],anchors=source.get("anchorPoints",[]))
    measured = source.get("invert") or source.get("origin")!="example" and any(
        abs(p[2]-q[2])>n.EPS and math.dist(p[:2],q[:2])>n.EPS
        for p,q in (net.endpoints(v) for v in net.order[1:]))
    return dict(common,series=DRAIN_IDS,slope=.02,depth=.7,manning=.013,minimum=.7,
                mode="check" if measured else "design")


def start(medium,source):
    settings=defaults(medium,source)
    if source.get("origin")=="example":
        net=n.tree(source["paths"],anchors=source["anchorPoints"])
        demand=[.12,.15,.25] if medium==WATER else [.4,.6,1.3]
        for node,kind,value in zip(net.terminals,("basin","sink","shower"),demand):
            settings["fixtures"][node]=dict(kind=kind,flow=value)
    return settings


def series(value):
    if not isinstance(value,str) or len(value)>500:
        raise ValueError("Укажите ряд внутренних диаметров через пробел.")
    numbers=[number(token,"Внутренний диаметр, мм",3,3000)
             for token in re.split(r"[\s;]+",value.strip()) if token]
    if not 1<=len(numbers)<=64 or len(numbers)!=len(set(numbers)):
        raise ValueError("Укажите от 1 до 64 разных внутренних диаметров в мм через пробел.")
    return sorted(numbers)


def optional(raw,name,minimum=0,maximum=100000):
    return None if raw in (None,"") else number(raw,name,minimum,maximum)


def fixtures(net,settings,pressure):
    items = mapping(settings["fixtures"],net.terminals)
    common = number(settings["flow"],"Расчётный расход на точку, л/с",.0001,5000)
    result = {}
    for v in net.terminals:
        raw = mapping(items.get(v,{}),("kind","name","count","flow","free") if pressure else
                      ("kind","name","count","flow"))
        kind = raw.get("kind","point")
        if not isinstance(kind,str) or kind not in FIXTURES:
            raise ValueError("Выберите тип прибора.")
        if settings["system"]=="Т4" and kind not in ("point","circ","custom"):
            raise ValueError("Для Т4 выберите узел циркуляции, свою точку или подключение.")
        if settings["system"]=="К2" and kind not in ("point","rain","drain","custom"):
            raise ValueError("Проверьте тип приёмника для К2.")
        if settings["system"]=="Т3" and kind in ("wc","rain","drain","circ"):
            raise ValueError("Проверьте подключение прибора к Т3.")
        if settings["system"]=="В1" and kind in ("rain","drain","circ"):
            raise ValueError("Проверьте подключение прибора к В1.")
        if not pressure and kind in ("tap","circ"):
            raise ValueError("Проверьте подключение к канализации.")
        name = raw.get("name","")
        if kind=="custom" or name!="":
            name=text(name,40)
        if kind!="custom":
            name=FIXTURES[kind]
        count=number(raw.get("count",1),"Количество",1,10000)
        if count!=int(count):
            raise ValueError("Введите целое количество приборов.")
        flow=optional(raw.get("flow"),"Расход на один прибор, л/с",.0001,5000) or common
        item = dict(id=v,name=name,kind=kind,count=int(count),unitFlow=flow,flow=flow*count,path=net.path(v))
        if pressure:
            head = optional(raw.get("free"),"Напор в точке, м",0,2000)
            item["free"]=number(settings["free"],"Напор в точке, м",0,2000) if head is None else head
        result[v] = item
    return result


def fittings(net,rows,ends,settings):
    sizes = {seg["id"]:seg["size"] for seg in rows}
    points = {seg["id"]:seg["xyz"] for seg in rows}
    lengths,qty=Counter(),Counter()
    for row in rows:
        lengths[row["size"]]+=row["length"]
    for v in net.order:
        neighbors=net.graph[v]
        names=[sizes[net.edges[v if net.parent.get(v)==u else u]] for u in neighbors]
        if v==net.root and len(names)>1:
            qty["Узел подключения"," / ".join(sorted(names))]+=1
        elif len(names)==2:
            directions=[]
            for u in neighbors:
                a,b=points[net.edges[v if net.parent.get(v)==u else u]]
                if net.parent.get(v)==u:
                    a,b=b,a
                directions.append([(y-x)/math.dist(a,b) for x,y in zip(a,b)])
            cosine=-sum(x*y for x,y in zip(*directions))
            angle=math.degrees(math.acos(max(-1,min(1,cosine))))
            if angle>.5:
                qty["Отвод",f"{names[0]} · {angle:.1f}°"]+=1
            if names[0]!=names[1]:
                qty["Переход"," / ".join(sorted(names))]+=1
        elif len(names)>=3:
            label={3:"Тройник",4:"Крестовина"}.get(len(names),"Узел разветвления")
            qty[label," / ".join(sorted(names))]+=1
    for end in ends:
        if end["kind"] not in ("point","circ"):
            qty[end["name"],""]+=end["count"]
    result = [dict(name=settings["material"],size=k,quantity=lengths[k],unit="м",surface=None)
              for k in sorted(lengths)]
    result.extend(dict(name=k,size=s,quantity=count,unit="шт.",surface=None) for (k,s),count in sorted(qty.items()))
    return result


def base_row(net,v,index,flow,diameter,xyz):
    a,b=xyz
    length=math.dist(a,b)/1000
    if length<=n.EPS/1000:
        raise ValueError("Слишком короткий участок. Исправьте оси.")
    return dict(id=net.edges[v],index=index,start=net.parent[v],end=v,xyz=xyz,plan=math.dist(a[:2],b[:2])/1000,
                vertical=math.dist(a[:2],b[:2])<=n.EPS,z0=a[2]/1000,z1=b[2]/1000,length=length,flow=flow,
                diameter=diameter,size=f"Ø{diameter:g}",critical=False,issues=[])


def pressures(net,s,ends,demand,diameters):
    limit=number(s["limit"],"Предел скорости, м/с",.01,30)
    density=number(s["density"],"Плотность, кг/м³",100,2000)
    viscosity=number(s["viscosity"],"Вязкость, мПа·с",.01,1000)*.001
    rough=number(s["roughness"],"Шероховатость, мм",0,50)/1000
    inlet=number(s["supply"],"Гарантированный напор, м",0,2000)
    other=number(s["equipment"],"Потери оборудования, м",0,2000)
    reserve=number(s["reserve"],"Запас к недостающему напору, %",0,100)
    number(s["free"],"Напор в точке, м",0,2000)
    dz=number(s["originZ"],"Смещение отметок, м",-10000,10000)*1000
    rows,missing,warnings=[],0,[]
    losses={net.root:0.}
    circulation=s["system"]=="Т4"
    if circulation:
        inlet=0.
    for i,v in enumerate(net.order[1:],1):
        e,u=net.edges[v],net.parent[v]
        raw=mapping(s["pipes"].get(e,{}),("d","zeta"))
        flow=demand[v]*.001
        desired=1000*math.sqrt(4*flow/(math.pi*limit))
        d=optional(raw.get("d"),"Внутренний диаметр, мм",3,3000)
        if d is None:
            d=next((x for x in diameters if x>=desired-1e-10),diameters[-1])
        zeta=optional(raw.get("zeta"),"Сумма местных сопротивлений",0,1e4)
        if zeta is None:
            missing+=1
        xyz=[(x,y,z+dz) for x,y,z in net.endpoints(v)]
        row=base_row(net,v,i,demand[v],d,xyz)
        hd=d/1000
        data=n.friction(flow,math.pi*hd**2/4,hd,row["length"],density,viscosity,rough,zeta or 0)
        loss=data["loss"]/(density*G)
        losses[v]=losses[u]+loss
        row.update(**data,zeta=zeta,headLoss=loss,accumulated=losses[v])
        if row["velocity"]>limit+1e-9:
            row["issues"].append("Скорость выше заданной")
        rows.append(row)
    for v,item in ends.items():
        static=0. if circulation else (net.nodes[v][2]-net.nodes[net.root][2])/1000
        total=static+item["free"]+other+losses[v]
        item.update(static=static,loss=losses[v],required=total,z=(net.nodes[v][2]+dz)/1000,
                    residual=inlet-losses[v]-static-other)
    worst=max(ends.values(),key=lambda x:x["required"])
    need=max(0.,worst["required"]-inlet)*(1+reserve/100)
    for item in ends.values():
        item["balance"]=worst["required"]-item["required"]
    for row in rows:
        row["critical"]=row["id"] in worst["path"]
    if missing:
        warnings.append("На части участков не заданы местные сопротивления. Потери там рассчитаны только на трение.")
    if any(row["issues"] for row in rows):
        warnings.append("Проверьте диаметры отмеченных участков. Заданный предел скорости превышен.")
    if any(row["regime"]=="transition" for row in rows):
        warnings.append("В переходном режиме коэффициент трения оценён приближённо.")
    if circulation:
        warnings.append("Для замкнутой циркуляции Т4 подъём не суммируется. Задайте потери подающей линии и оборудования отдельно.")
    pump=pumps.select(demand[net.root]*3.6,need,s["catalog"],allow_reference=s["system"]=="В1")
    return dict(segments=rows,critical=worst["id"],required=worst["required"],head=need,missing=missing,
                pump=pump,warnings=warnings,design=dict(limit=limit,density=density,viscosity=viscosity*1000,
                roughness=rough*1000,supply=inlet,equipment=other,reserve=reserve,originZ=dz/1000))


def circular(d,fill,slope,rough):
    """Uniform free surface in a circular conduit. d in m, result in l/s and m/s."""
    if not (0<fill<=1 and d>0 and slope>0 and rough>0):
        raise ValueError("Проверьте диаметр, наполнение, уклон и коэффициент Маннинга.")
    theta=2*math.acos(1-2*fill)
    area=d*d*(theta-math.sin(theta))/8
    perimeter=d*theta/2
    velocity=(area/perimeter)**(2/3)*math.sqrt(slope)/rough
    return 1000*area*velocity,velocity


def normal_depth(d,flow,slope,rough,ceiling):
    # Q(h/D) increases monotonically up to the permitted ceiling of 0.90.
    capacity,_=circular(d,ceiling,slope,rough)
    if flow>capacity+1e-10:
        return capacity,None,None
    lo,hi=0.,ceiling
    for _ in range(50):
        mid=(lo+hi)/2
        if circular(d,mid,slope,rough)[0]<flow:
            lo=mid
        else:
            hi=mid
    _,speed=circular(d,hi,slope,rough)
    return capacity,hi,speed


def drainage(net,s,ends,demand,diameters,*,invert=False):
    mode=s["mode"]
    if mode not in ("check","design"):
        raise ValueError("Выберите расчёт отметок или проверку готовых уклонов.")
    for level in mapping(s.get("origins",{}),("check","design")).values():
        number(level,"Сохранённая отметка, м",-10000,10000)
    target=number(s["slope"],"Расчётный уклон, м/м",.00001,1)
    ceiling=number(s["depth"],"Предел h/D",.05,.9)
    rough=number(s["manning"],"Коэффициент Маннинга",.001,.25)
    minimum=number(s["minimum"],"Ориентир скорости, м/с",0,15)
    shift=number(s["originZ"],"Отметка выпуска или смещение, м",-10000,10000)
    selected,rows,sections={},[],{}
    issues,warnings=[],[]
    required=0
    z={net.root:shift if mode=="design" else net.nodes[net.root][2]/1000+shift}
    for v in reversed(net.order[1:]):
        e,u=net.edges[v],net.parent[v]
        raw=mapping(s["pipes"].get(e,{}),("d","slope"))
        a,b=net.endpoints(v)
        run=math.dist(a[:2],b[:2])/1000
        dz=(b[2]-a[2])/1000
        vertical=run<=n.EPS/1000
        assigned=optional(raw.get("slope"),"Уклон участка, м/м",.00001,1)
        slope=None if vertical else (dz/run if mode=="check" else assigned or target)
        d=optional(raw.get("d"),"Внутренний диаметр, мм",3,3000)
        child=max((selected[w] for w in net.branches[v]),default=0)
        if d is None:
            options=[x for x in diameters if x>=child] or [diameters[-1]]
            if vertical or slope>MAX_GRADE:
                d=next((x for x in options if x>=100),options[-1])
            elif slope>0:
                d=next((x for x in options if circular(x/1000,ceiling,slope,rough)[0]>=demand[v]),options[-1])
            else:
                d=options[0]
        selected[v]=d
        sections[v]=(run,dz,slope,child,assigned,raw.get("d") in (None,""))
    for i,v in enumerate(net.order[1:],1):
        u,d=net.parent[v],selected[v]
        a,b=net.endpoints(v)
        run,dz,slope,child,assigned,auto=sections[v]
        if mode=="design" and slope is not None:
            z[v]=z[u]+slope*run
        else:
            z[v]=z[u]+dz
        # The design reference is the invert. Existing CAD axes are pipe centrelines.
        offset=d/2000 if mode=="design" or invert else 0
        xyz=[(a[0],a[1],(z[u]+offset)*1000),(b[0],b[1],(z[v]+offset)*1000)]
        row=base_row(net,v,i,demand[v],d,xyz)
        row.update(slope=slope,invertOut=row["z0"]-d/2000,invertIn=row["z1"]-d/2000,
                   capacity=None,depth=None,velocity=None,blocked=False)
        if d<child:
            row["issues"].append("Диаметр уменьшается по ходу стока")
            row["blocked"]=True
        if slope is None:
            if dz<=0:
                row["issues"].append("Стояк направлен вверх по ходу стока")
                row["blocked"]=True
            if auto:
                required+=1
                row["issues"].append("Уточните диаметр стояка")
        elif slope<=0:
            row["issues"].append("Обратный уклон" if slope<0 else "Нет уклона")
            row["blocked"]=True
        elif slope>MAX_GRADE:
            row["issues"].append("Крутой участок. Требуется отдельный расчёт")
            required+=1
        else:
            capacity,fill,speed=normal_depth(d/1000,demand[v],slope,rough,ceiling)
            row.update(capacity=capacity,depth=fill,velocity=speed)
            if fill is None:
                row["issues"].append("Расход выше допустимого при заданном h/D")
                row["blocked"]=True
            elif speed<minimum:
                row["issues"].append("Скорость ниже заданной")
            if mode=="check" and slope+1e-9<(assigned or target):
                row["issues"].append("Уклон ниже заданного")
            if mode=="design" and abs(dz)>1e-6 and abs(dz-run*slope)>1e-6:
                row["issues"].append("Проектный уклон отличается от исходной оси")
        if row["blocked"]:
            issues.append(row["id"])
        rows.append(row)
    by_node={r["end"]:r for r in rows}
    for v,item in ends.items():
        item.update(z=by_node[v]["invertIn"],blocked=any(e in issues for e in item["path"]))
    if issues:
        warnings.append("Исправьте участки с обратным или нулевым уклоном, сужением либо недостаточной пропускной способностью.")
    if any(r["vertical"] for r in rows):
        warnings.append("Стояки учтены по длине. Их пропускная способность, вентиляция и присоединения проверяются отдельно.")
    if any(row["slope"] is not None and row["slope"]>MAX_GRADE for row in rows):
        warnings.append("При уклоне выше 0,10 модель самотёка пропускает расчёт пропускной способности. Проверьте крутой участок отдельно.")
    if any("Уточните диаметр стояка" in row["issues"] for row in rows):
        warnings.append("Диаметр стояка показан для компоновки. Задайте проверенное значение вручную.")
    if any(r["issues"] and not r["blocked"] for r in rows):
        warnings.append("Проверьте предупреждения в таблице участков.")
    if mode=="check":
        for v in net.order[1:]:
            if any(by_node[v]["invertIn"]>by_node[w]["invertOut"]+.0001 for w in net.branches[v]):
                by_node[v]["issues"].append("Подъём лотка в узле")
                by_node[v]["blocked"]=True
                if by_node[v]["id"] not in issues:
                    issues.append(by_node[v]["id"])
        for item in ends.values():
            item["blocked"]=any(e in issues for e in item["path"])
    if any("Подъём лотка в узле" in row["issues"] for row in rows):
        warnings.append("Лоток поднимается по ходу движения стока в узле. Уточните увязку диаметров и отметок.")
    for row in rows:
        row["critical"]=row["blocked"]
    return dict(segments=rows,critical=None,problems=len(issues),pending=required,
                warnings=warnings,design=dict(mode=mode,invert=invert,originZ=shift,slope=target,depth=ceiling,
                minimum=minimum,manning=rough),outlet=min(r["invertOut"] for r in rows if r["start"]==net.root))


def solve(source,settings,medium):
    if medium not in SYSTEMS or not isinstance(settings,dict):
        raise ValueError("Выберите систему трубопроводов.")
    paths,anchors=n.source_data(dict(source,origin="manual"))
    prepared=n.geometry(paths,anchors)
    pressure=medium==WATER
    def evaluate(part):
        mapping(part,FIELDS+(PRESSURE if pressure else GRAVITY))
        net=n.tree(paths,prepared=prepared,component=part.get("component",0),root=part.get("root"))
        base=defaults(medium,source,net)
        s={**base,**part}
        if s["system"]=="Т4" and "free" not in part:
            s["free"]=0
        if s["medium"]!=medium or s["system"] not in SYSTEMS[medium]:
            raise ValueError("Проверьте обозначение системы и тип расчёта.")
        if not s.get("root") and not any(math.dist(a,p)<=n.EPS for a in anchors for p in net.nodes.values()):
            lowest=min((v for v in net.order if len(net.graph[v])==1),key=lambda v:(net.nodes[v][2],net.nodes[v]))
            if lowest!=net.root:
                net=n.tree(paths,prepared=prepared,component=s["component"],root=lowest)
        mapping(s["pipes"],net.edges.values())
        if s["projection"] not in ("right","left"):
            raise ValueError("Выберите сторону проекции.")
        if s["tag"]!="":
            s["tag"]=text(s["tag"],28)
        system=s["system"]+(" · "+s["tag"] if s["tag"] else "")
        s["material"]=text(s["material"],40)
        s["riser"]=text(s["riser"],24)
        diameters=series(s["series"])
        ends=fixtures(net,s,pressure)
        demand=net.total_flow({v:t["flow"] for v,t in ends.items()})
        if demand[net.root]>100000:
            raise ValueError("Проверьте суммарный расход и количество подключений.")
        if pressure:
            result=pressures(net,s,ends,demand,diameters)
        else:
            result=drainage(net,s,ends,demand,diameters,invert=bool(source.get("invert")))
        rows=result["segments"]
        terminals=list(ends.values())
        vertical=sum(r["length"] for r in rows if r["vertical"])
        result.update(topology=net.info(),system=system,code=s["system"],medium=medium,ends=terminals,
                      riser=s["riser"],flow=demand[net.root],length=sum(r["length"] for r in rows),
                      vertical=vertical,reverse=not pressure or s["system"]=="Т4",
                      spec=fittings(net,rows,terminals,s),projection=s["projection"],
                      drawScale=number(s["drawScale"],"Масштаб оформления",.1,1000))
        if any(len(net.graph[v])>4 for v in net.nodes):
            result["warnings"].append("Проверьте состав сложных разветвлений вручную.")
        if len(net.branches[net.root])>1:
            result["warnings"].append("В точке подключения несколько ветвей. Уточните состав разветвления вручную.")
        return result
    result=evaluate(settings)
    t=result["topology"]
    allowed=[str(i) for i in range(len(t["components"])) if i!=t["component"]]
    for key,part in mapping(settings.get("parts",{}),allowed).items():
        if not isinstance(part,dict) or "parts" in part or part.get("component")!=int(key):
            raise ValueError("Проверьте параметры остальных сетей.")
        evaluate(part)
    result["digest"]=n.digest(result)
    return result


def previews(result,tr=str):
    return {view:service_shape.diagram(result,view,result["drawScale"],tr=tr) for view in ("plan","axon")}
