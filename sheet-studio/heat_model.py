"""Steady room heating loads, rated emitters and simple parallel branch checks."""
import math
from copy import deepcopy

import network_model as n
from network_model import number, text, mapping
import pipe_model as pipes
import room_geometry as rg


MAX_ROOMS=40
MAX_WALLS=350
DEFAULT=dict(medium="heat",system="Отопление",outdoor=-20,supply=75,returnT=65,airRho=1.2,airCp=1005,
             rho=983,cp=4180,viscosity=.47,roughness=.01,limit=.7,series=pipes.WATER_IDS,common=0,
             model="Секционный",nominal=130,width=80,depth=95,gap=50,exponent=1.3,method="mean",
             deviceHeight=500,floorGap=100,topGap=75,reference=50,correction=1,scale=50)
ROOM=dict(height=3,indoor=20,wallU=.4,air=0,infiltration=0,recovery=0,bridges=0,reserve=0,
          floorU=0,floorT=5,ceilingU=0,ceilingT=-10,d="",supplyM=0,returnM=0,zeta="",valve=0,interior=False)
EXAMPLE=[
    dict(path=[[0,0],[6000,0],[6000,4000],[0,4000]],z=0),
    dict(path=[[6240,0],[10240,0],[10240,4000],[6240,4000]],z=0)]
SETTINGS=("mode","thickness","faces","name",*ROOM)
WALL=("outer","u","windows","emit","weight","center","count")
WINDOW=("center","width","height","u","sill")


def rectangle(x,y):
    width=number(x,"Ширина комнаты, мм",400,100000)
    height=number(y,"Длина комнаты, мм",400,100000)
    return dict(path=[[0,0],[width,0],[width,height],[0,height]],z=0)


def rooms_data(rooms):
    if not isinstance(rooms,list) or not 1<=len(rooms)<=MAX_ROOMS:
        raise ValueError(f"Допустимо от 1 до {MAX_ROOMS} помещений.")
    result=[]
    total=0
    for room in rooms:
        mapping(room,("path","z"))
        path=rg._check(rg._vertices(room.get("path")))
        total+=len(path)
        if total>MAX_WALLS or len(path)>128 or any(abs(c)>1e12 for p in path for c in p):
            raise ValueError("Разделите расчёт. Допустимо 128 стен в помещении и 350 в группе.")
        result.append(dict(path=[list(p) for p in path],z=number(room.get("z",0),"Координата Z",-1e10,1e10)))
    return result


def defaults(source):
    rooms=[]
    for i,base in enumerate(source["rooms"]):
        room=dict(ROOM,mode="inside",thickness=0,faces={},name="Помещение "+str(i+1))
        if source.get("origin")=="example":
            window=dict(width=2000 if not i else 1500,height=1500,u=1.25,sill=800,center=3000 if not i else 2000)
            room.update(name="Гостиная" if not i else "Кабинет",air=45 if not i else 30,bridges=1.5,
                        reserve=10,faces={"2":dict(outer=True,emit=True,windows=[window])},
                        supplyM=9 if not i else 14,returnM=9 if not i else 14,zeta=4,valve=6)
            if not i:
                room["faces"]["3"]=dict(outer=True,emit=False)
        rooms.append(room)
    return dict(DEFAULT,rooms=rooms)


def validated(raw):
    mapping(raw,(*DEFAULT,"rooms"))
    s=dict(DEFAULT,**raw)
    if s["medium"]!="heat" or s["method"] not in ("mean","log"):
        raise ValueError("Проверьте вид расчёта и метод температурного напора.")
    for key in ("system","model"):
        s[key]=text(s[key],38)
    ranges=dict(outdoor=(-100,55),supply=(1,180),returnT=(.1,170),airRho=(.2,5),airCp=(100,5000),
                rho=(100,2000),cp=(200,7000),viscosity=(.01,1000),roughness=(0,50),limit=(.01,30),
                common=(0,10000),nominal=(1,100000),width=(10,5000),depth=(1,2000),gap=(1,2000),
                deviceHeight=(10,5000),floorGap=(0,5000),topGap=(0,5000),
                exponent=(.1,5),reference=(.1,180),correction=(.01,5),scale=(.1,1000))
    labels=dict(outdoor="Наружная температура",supply="Подача",returnT="Обратка",airRho="Плотность воздуха",
                airCp="Теплоёмкость воздуха",rho="Плотность теплоносителя",cp="Теплоёмкость теплоносителя",
                viscosity="Вязкость",roughness="Шероховатость",limit="Ограничение скорости",common="Общие потери",
                nominal="Мощность секции",width="Ширина секции",depth="Глубина прибора",gap="Отступ от стены",
                deviceHeight="Высота прибора",floorGap="Зазор от пола",topGap="Верхний зазор",
                exponent="Показатель степени",reference="Паспортный температурный напор",
                correction="Коэффициент установки",scale="Масштаб оформления")
    for key,(a,b) in ranges.items():
        s[key]=number(s[key],labels[key],a,b)
    if s["supply"]-s["returnT"]<.1-1e-9:
        raise ValueError("Подача должна быть выше обратки минимум на 0,1 °C.")
    s["diameters"]=pipes.series(s["series"])
    return s


def temperature(s,inside):
    if not s["outdoor"]<inside<s["returnT"]<s["supply"]:
        raise ValueError("Проверьте температуры. Снаружи должно быть холоднее, чем в комнате, а обратка теплее воздуха в комнате.")
    a,b=s["supply"]-inside,s["returnT"]-inside
    return (a+b)/2 if s["method"]=="mean" else (a-b)/math.log(a/b)


def wall_settings(index,raw,length,height,wall_u):
    mapping(raw,WALL)
    label=f"Стена {index+1}"
    outer=raw.get("outer",False)
    emit=raw.get("emit",outer)
    if type(emit) is not bool or type(outer) is not bool:
        raise ValueError(label+". Проверьте выбор наружной стены.")
    u=number(raw.get("u",wall_u),label+". U",.001,25)
    windows=raw.get("windows",[])
    if not isinstance(windows,list) or len(windows)>12 or (not outer and windows):
        raise ValueError(label+". Проверьте окна в наружной стене.")
    parsed=[]
    for item in windows:
        mapping(item,WINDOW)
        width=number(item.get("width"),label+". Ширина окна, мм",1,length)
        h=number(item.get("height"),label+". Высота окна, мм",1,height*1000)
        center=number(item.get("center",length/2),label+". Центр окна, мм",width/2,length-width/2)
        sill=pipes.optional(item.get("sill"),label+". Подоконник, мм",0,height*1000-h)
        parsed.append(dict(width=width,height=h,sill=sill,center=center,u=number(item.get("u"),label+". U окна",.001,25),
                           area=width*h/1e6))
    parsed.sort(key=lambda x:x["center"])
    if any(a["center"]+a["width"]/2>b["center"]-b["width"]/2+1e-6 for a,b in zip(parsed,parsed[1:])):
        raise ValueError(label+". Проёмы перекрываются.")
    center=pipes.optional(raw.get("center"),label+". Центр прибора, мм",0,length)
    count=pipes.optional(raw.get("count"),label+". Число секций",1,500)
    if count is not None and count!=int(count):
        raise ValueError(label+". Число секций должно быть целым.")
    weight=number(raw.get("weight",1),label+". Доля мощности",.001,10000)
    openings=sum(w["area"] for w in parsed)
    net=(length/1000*height-openings) if outer else 0
    if net < -1e-7:
        raise ValueError(label+". Проверьте размеры проёмов.")
    # With no centre override the radiator is placed below each window.
    centers=([center] if center is not None else ([w["center"] for w in parsed] or [length/2])) if emit else []
    return dict(index=index,length=length,outer=outer,u=u,area=max(0,net),windows=parsed,openings=openings,
                weight=weight,emit=emit,centers=centers,count=count,center=center,height=height*1000)


def overlap(a,b):
    return any(rg._intersect(u,v,x,y) for u,v in rg._edges(a) for x,y in rg._edges(b)) or rg._nested(a,b) or rg._nested(b,a)


def shared_interior(one,two):
    """Adjacent rooms may share an edge. Reject a positive common area."""
    for axis in (0,1):
        if (min(max(p[axis] for p in ring) for ring in (one,two))
                <=max(min(p[axis] for p in ring) for ring in (one,two))+n.EPS):
            return False
    levels=sorted({p[1] for p in one+two})
    for bottom,top in zip(levels,levels[1:]):
        y=(bottom+top)/2
        if any(min(b,d)-max(a,c)>n.EPS for a,b in rg._spans(one,y) for c,d in rg._spans(two,y)):
            return True
    return any(rg._side(a,b,c)*rg._side(a,b,d)<0 and rg._side(c,d,a)*rg._side(c,d,b)<0
               for a,b in rg._edges(one) for c,d in rg._edges(two))


def radiator_box(path,edge,center,length,gap,depth):
    a,b=path[edge],path[(edge+1)%len(path)]
    distance=math.dist(a,b)
    ux,uy=(b[0]-a[0])/distance,(b[1]-a[1])/distance
    sign=1 if rg._twice_area(path)>0 else -1
    nx,ny=-uy*sign,ux*sign
    def at(s,t):
        return [a[0]+s*ux+t*nx,a[1]+s*uy+t*ny]
    lo,hi=center-length/2,center+length/2
    return [at(lo,gap),at(hi,gap),at(hi,gap+depth),at(lo,gap+depth)]


def emitters(path,walls,power,delta,s):
    ratings=s["nominal"]*(delta/s["reference"])**s["exponent"]*s["correction"]
    if not math.isfinite(ratings) or ratings<=0:
        raise ValueError("Уточните паспортную мощность и температурный напор.")
    weight=sum(w["weight"]*len(w["centers"]) for w in walls)
    radiators=[]
    for wall in walls:
        for center in wall["centers"]:
            demand=power*wall["weight"]/weight
            suggested=max(1,math.ceil(demand/ratings-1e-10)) if demand>0 else 0
            count=int(wall["count"]) if wall["count"] is not None else suggested
            if count<=0:
                continue
            if count>500:
                raise ValueError("На один прибор требуется более 500 секций. Уточните температуры и мощность.")
            length=count*s["width"]
            shape=radiator_box(path,wall["index"],center,length,s["gap"],s["depth"])
            problems=[]
            if (center-length/2<0 or center+length/2>wall["length"] or not rg._nested(shape,path)):
                problems.append("Прибор выходит за границу помещения")
            needed=s["floorGap"]+s["deviceHeight"]+s["topGap"]
            if needed>wall["height"]+n.EPS:
                problems.append("Недостаточно места по высоте комнаты")
            for opening in wall["windows"]:
                if abs(opening["center"]-center)>=(opening["width"]+length)/2-n.EPS:
                    continue
                available=opening["sill"] if opening["sill"] is not None else wall["height"]-opening["height"]
                if needed>available+n.EPS:
                    problems.append("Прибор с зазорами не помещается под окном")
                    break
            if count*ratings<demand-1e-6:
                problems.append("Недостаточная мощность")
            for other in radiators:
                if overlap(shape,other["box"]):
                    msg="Приборы пересекаются"
                    if msg not in problems:problems.append(msg)
                    if msg not in other["problems"]:other["problems"].append(msg)
            radiators.append(dict(id=len(radiators)+1,wall=wall["index"],center=center,
                                  count=count,required=demand,output=count*ratings,recommended=suggested,
                                  model=s["model"],length=length,box=shape,problems=problems))
    return ratings,radiators


def hydraulics(room,power,s):
    mass=power/(s["cp"]*(s["supply"]-s["returnT"]))
    volume=mass/s["rho"]
    diameter=pipes.optional(room["d"],"Внутренний диаметр, мм",3,3000)
    zeta=pipes.optional(room["zeta"],"Сумма местных сопротивлений",0,10000)
    if not volume:
        # Keep entered lengths in inputs. Do not select or order a pipe for zero load.
        return dict(active=False,flow=0.,mass=0.,diameter=None,length=0.,velocity=0.,over=False,
                    linear=0.,local=0.,loss=0.,valve=0.,zeta=zeta,incomplete=False)
    if diameter is None:
        desired=1000*math.sqrt(4*volume/(math.pi*s["limit"]))
        diameter=next((d for d in s["diameters"] if d>=desired),s["diameters"][-1])
    d=diameter/1000
    length=room["supplyM"]+room["returnM"]
    velocity=volume/(math.pi*d**2/4)
    flow=n.friction(volume,math.pi*d**2/4,d,length or 1,s["rho"],s["viscosity"]*.001,s["roughness"]*.001,zeta or 0)
    linear=flow["rate"]*length
    local=flow["local"]
    return dict(active=True,flow=volume*3.6e6,mass=mass*3600,diameter=diameter,length=length,
                velocity=velocity,over=velocity>s["limit"]+1e-8,linear=linear/1000,local=local/1000,
                loss=(linear+local)/1000+room["valve"],valve=room["valve"],zeta=zeta,
                incomplete=not room["returnM"] or not room["supplyM"] or zeta is None)


def measure_room(geometry,data):
    mode=data.get("mode","inside")
    if mode not in ("inside","axes"):
        raise ValueError("Выберите внутренний контур или оси.")
    widths=data.get("thickness",0)
    if isinstance(widths,list):
        widths=[number(v,"Толщина стены, мм",1,5000) for v in widths]
    else:
        widths=number(widths,"Толщина стены, мм",0,5000)
    if not widths and mode=="axes":
        raise ValueError("Задайте толщину стен для обмера по осям.")
    return rg.measure(geometry["path"],mode,widths)


def refit(source,settings,previous):
    """Keep the plan station of existing windows and explicitly positioned emitters."""
    mapping(previous,("index","mode","thickness"))
    i=previous.get("index")
    if (type(i) is not int or not isinstance(settings.get("rooms"),list) or
            len(settings["rooms"])!=len(source["rooms"]) or not 0<=i<len(source["rooms"])):
        raise ValueError("Уточните номер помещения для обмера.")
    candidate=deepcopy(settings)
    room=mapping(candidate["rooms"][i],SETTINGS)
    before=measure_room(source["rooms"][i],previous)["insidePath"]
    after=measure_room(source["rooms"][i],room)["insidePath"]
    if len(before)!=len(after):
        raise ValueError("Изменилось число граней. Объедините деления прямой стены перед обмером.")
    faces=mapping(room.get("faces",{}),[str(k) for k in range(len(after))])
    for key,face in faces.items():
        mapping(face,WALL)
        j=int(key)
        p,q=before[j],before[(j+1)%len(before)]
        length=math.dist(p,q)
        offset=sum((a-b)*(c-a) for a,b,c in zip(p,after[j],q))/length
        if abs(offset)<1e-8:
            continue
        def shift(center):
            return round(number(center,"Центр, мм",0,length)+offset,8)
        if face.get("center") not in ("",None):
            face["center"]=shift(face["center"])
        windows=face.get("windows",[])
        if not isinstance(windows,list) or len(windows)>12:
            raise ValueError("Проверьте окна в наружной стене.")
        for w in windows:
            mapping(w,WINDOW)
            w["center"]=shift(w.get("center",length/2))
    return candidate


def room_load(geometry,raw,s,index):
    mapping(raw,SETTINGS)
    data={**ROOM,**raw}
    name=text(data.get("name",f"Помещение {index+1}"),48)
    if type(data["interior"]) is not bool:
        raise ValueError("Уточните статус внутреннего помещения.")
    measure=measure_room(geometry,data)
    path=measure["insidePath"]
    keys=[str(i) for i in range(len(path))]
    faces=mapping(data.get("faces",{}),keys)
    limits=dict(height=(.4,50),indoor=(-40,55),wallU=(.001,25),air=(0,1e6),infiltration=(0,1e6),
                recovery=(0,100),bridges=(0,1e5),reserve=(0,100),floorU=(0,25),floorT=(-100,100),
                ceilingU=(0,25),ceilingT=(-100,100),supplyM=(0,100000),returnM=(0,100000),valve=(0,10000))
    labels=dict(height="Высота",indoor="Внутренняя температура",wallU="U стены",air="Наружный воздух",
                infiltration="Инфильтрация",recovery="Рекуперация",bridges="Мостики холода",reserve="Запас",
                floorU="U пола",floorT="Температура снизу",ceilingU="U потолка",ceilingT="Температура сверху",
                supplyM="Длина подачи",returnM="Длина обратки",valve="Потери арматуры")
    for key,limits_pair in limits.items():
        data[key]=number(data[key],labels[key],*limits_pair)
    inside=data["indoor"]
    delta=temperature(s,inside)
    diff=inside-s["outdoor"]
    walls=[]
    for i,(a,b) in enumerate(rg._edges(path)):
        wall=wall_settings(i,faces.get(str(i),{}),math.dist(a,b),data["height"],data["wallU"])
        wall["wallW"]=wall["u"]*wall["area"]*diff
        wall["windowW"]=sum(w["area"]*w["u"]*diff for w in wall["windows"])
        walls.append(wall)
    if sum(len(w["centers"]) for w in walls)>48:
        raise ValueError("Разделите расчёт. Допустимо до 48 приборов на одну комнату.")
    exterior=any(w["outer"] for w in walls)
    if data["interior"] and exterior:
        raise ValueError("Для внутренней комнаты снимите отметки наружных стен.")
    area=measure["inside"]
    air=s["airRho"]*s["airCp"]*diff/3600
    details=dict(wall=sum(w["wallW"] for w in walls),window=sum(w["windowW"] for w in walls),
                 floor=data["floorU"]*area*max(0,inside-data["floorT"]),
                 ceiling=data["ceilingU"]*area*max(0,inside-data["ceilingT"]),
                 bridges=data["bridges"]*diff,
                 air=air*data["air"]*(1-data["recovery"]/100),infiltration=air*data["infiltration"])
    base=math.fsum(details.values())
    details["reserve"]=base*data["reserve"]/100
    watts=base+details["reserve"]
    if watts>1e8:
        raise ValueError("Проверьте площадь, высоту, расход и температуры помещения.")
    rating,devices=emitters(path,walls,watts,delta,s)
    circuit=hydraulics(data,watts,s)
    warnings=[]
    if not exterior and not data["interior"]:
        warnings.append("Выберите наружные стены или подтвердите внутреннее помещение.")
    if not data["air"] and not data["infiltration"]:
        warnings.append("Потери на нагрев воздуха не учтены.")
    if not devices and watts>0:
        warnings.append("Выберите хотя бы одну стену для установки прибора.")
    if any(w["sill"] is None for wall in walls for w in wall["windows"]):
        warnings.append("Не все высоты подоконников заданы. Проверьте зазоры под окнами.")
    if circuit["over"]:
        warnings.append("Превышено заданное ограничение скорости.")
    if not circuit["active"] and (data["supplyM"] or data["returnM"]):
        warnings.append("Нет нагрузки. Подводки не включены в спецификацию. Введённые длины сохранены.")
    if circuit["incomplete"]:
        warnings.append("Укажите длины подачи, обратки и сумму местных сопротивлений.")
    output=sum(item["output"] for item in devices)
    return dict(id=index,name=name,area=area,volume=area*data["height"],z=geometry["z"],path=path,point=measure["point"],
                walls=walls,wallArea=sum(w["area"] for w in walls),windows=sum(w["openings"] for w in walls),
                indoor=inside,height=data["height"],delta=delta,details=details,base=base,watts=watts,rating=rating,
                radiators=devices,output=output,sections=sum(d["count"] for d in devices),circuit=circuit,warnings=warnings,
                inputs={k:data[k] for k in ROOM},verifiedExterior=exterior or data["interior"])


def solve(source,settings):
    s=validated(settings)
    geometries=rooms_data(source.get("rooms"))
    if not isinstance(s.get("rooms"),list) or len(s["rooms"])!=len(geometries):
        raise ValueError("Состав помещений изменился. Обновите контуры.")
    rooms=[]
    for i,(geom,room) in enumerate(zip(geometries,s["rooms"])):
        try:
            item=room_load(geom,room,s,i)
        except ValueError as exc:
            raise ValueError(f"Помещение {i+1}. {exc}") from exc
        for other in rooms:
            if min(r["z"]+1000*r["height"] for r in (item,other))<=max(item["z"],other["z"])+n.EPS:
                continue
            if shared_interior(other["path"],item["path"]):
                raise ValueError("В выборке есть совпадающие или перекрывающиеся помещения.")
            for first in other["radiators"]:
                for second in item["radiators"]:
                    if overlap(first["box"],second["box"]):
                        for device in (first,second):
                            if "Приборы пересекаются" not in device["problems"]:
                                device["problems"].append("Приборы пересекаются")
        rooms.append(item)
    worst=max((r["circuit"]["loss"] for r in rooms if r["circuit"]["flow"]),default=0)
    for room in rooms:
        room["circuit"]["balance"]=worst-room["circuit"]["loss"] if room["circuit"]["flow"] else 0
        for d in room["radiators"]:
            if d["problems"]:
                room["warnings"].append(f"Прибор {d['id']}. "+", ".join(d["problems"])+".")
        room["ready"]=bool(room["verifiedExterior"] and (room["watts"]<=0 or room["radiators"])
                           and not any(d["problems"] for d in room["radiators"]))
    if sum(len(r["radiators"]) for r in rooms)>240:
        raise ValueError("Допустимо не более 240 приборов в одном расчёте.")
    total={k:math.fsum(r[k] for r in rooms) for k in ("area","volume","watts","output","base")}
    count=sum(len(r["radiators"]) for r in rooms)
    flow=math.fsum(r["circuit"]["flow"] for r in rooms)
    loss=worst+s["common"] if flow else 0
    result=dict(medium="heat",system=s["system"],rooms=rooms,**total,devices=count,
                sections=sum(r["sections"] for r in rooms),flow=flow,loss=loss,
                head=loss*1000/(s["rho"]*pipes.G),
                ready=bool(count and all(r["ready"] for r in rooms)),
                incomplete=any(r["circuit"]["incomplete"] for r in rooms),
                design={k:v for k,v in s.items() if k not in ("diameters","rooms")})
    result["digest"]=n.digest(result)
    return result
