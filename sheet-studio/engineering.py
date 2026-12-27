"""Portable engineering models. Only validated inputs are stored. Results are recomputed."""
import math
import re

import coordination as geo
import network_model as n
import network_store as net
import room_geometry as rg


FORMAT="CadStudio.Model.1"
MEDIUM={"air":"Вентиляция","water":"Водоснабжение","drain":"Канализация","heat":"Отопление"}
MAX_SYSTEMS=24
MAX_ROUTES=1200
MAX_ROOMS=160
MAX_DEVICES=500
PROJECT=("format","title","clearance","items","next","assignments")
PROPS=("label","role","shift","cover","material")
EPS=.001


def empty(title):
    return dict(format=FORMAT,title=n.text(title,80),items=[],clearance=50,next=1,assignments={})


def code(item):
    return f"S{item}"


def identifier(value):
    if not isinstance(value,str) or not re.fullmatch(r"S[1-9]\d{0,6}",value,re.ASCII):
        raise ValueError("Укажите систему из списка.")
    return value


def options(raw,kind):
    n.mapping(raw,PROPS)
    label=n.text(raw.get("label"),54)
    role=raw.get("role","")
    if (kind=="air" and role not in ("supply","exhaust","unknown")) or (kind!="air" and role!=""):
        raise ValueError("Укажите направление воздуха.")
    shift=raw.get("shift",[0,0,0])
    if not isinstance(shift,list) or len(shift)!=3:
        raise ValueError("Задайте три смещения в миллиметрах.")
    shift=[n.number(x,"Смещение, мм",-1e9,1e9) for x in shift]
    cover=n.number(raw.get("cover",0),"Добавка к радиусу, мм",0,2000)
    if kind=="heat" and cover:
        raise ValueError("Для радиаторов используются размеры корпуса.")
    material=raw.get("material","")
    return dict(label=label,role=role,shift=shift,cover=cover,
                material=n.text(material,60) if material!="" else "")


def make(medium,copy,result,props=None):
    if medium not in MEDIUM:
        raise ValueError("Неизвестный вид системы.")
    role=""
    if medium=="air":
        role={"П":"supply","В":"exhaust"}.get(result["system"][0].upper(),"unknown")
    default=dict(label=result["system"][:54],material=copy["settings"].get("material",""),
                 role=role,shift=[0,0,0],cover=0)
    settings=options({**default,**(props or {})},medium)
    return dict(medium=medium,model=copy,**settings)


def recalculate(item):
    kind=item["medium"]
    source,settings=net.from_copy(item["model"],kind)
    return net._solve(source,settings,kind)


def inherit(old,entry):
    # Keep manual label, role and material overrides. Automatic values follow the new calculation.
    default=make(old["medium"],old["model"],recalculate(old))
    for key in PROPS:
        if old[key]!=default[key]:
            entry[key]=old[key]


def locations(item):
    if item["medium"]=="heat":
        return {"R"+str(i):n.digest(room) for i,room in enumerate(item["model"]["rooms"],1)}
    info=recalculate(item)["topology"]
    return {p["id"]:n.digest(p["xyz"]) for p in info["nodes"] if p["id"] in info["terminals"]}


def relink(data,key,old,entry):
    if not data["assignments"]:
        return
    previous=locations(old)
    current={value:k for k,value in locations(entry).items()}
    def remap(name):
        if not name.startswith(key+"."):
            return name
        dest=current.get(previous.get(name.split(".",1)[1]))
        return key+"."+dest if dest else None
    links=((remap(k),remap(v)) for k,v in data["assignments"].items())
    data["assignments"]={k:v for k,v in links if k and v}


def add(data,entry,replace=None):
    if replace is not None:
        old=find(data,replace)
        if old["medium"]!=entry["medium"]:
            raise ValueError("Заменить можно только систему того же раздела.")
        data["items"][data["items"].index(old)]=dict(entry,id=replace)
        # A new topology may reuse a node number. Keep manual links by location.
        if old["model"]!=entry["model"]:
            relink(data,replace,old,entry)
        return replace
    if len(data["items"])>=MAX_SYSTEMS:
        raise ValueError("В модели допускается до 24 систем.")
    key=code(data["next"])
    data["items"].append(dict(entry,id=key))
    data["next"]+=1
    return key


def find(data,key):
    key=identifier(key)
    selected=next((x for x in data["items"] if x["id"]==key),None)
    if selected is None:
        raise ValueError("Система уже изменена. Обновите модель.")
    return selected


def clear_links(data,key):
    data["assignments"]={k:v for k,v in data["assignments"].items() if
                         not k.startswith(key+".") and not v.startswith(key+".")}


def check_data(data):
    n.mapping(data,PROJECT)
    if data.get("format")!=FORMAT or set(data)!=set(PROJECT):
        raise ValueError("Откройте JSON общей модели CadStudio.")
    if not isinstance(data["items"],list) or len(data["items"])>MAX_SYSTEMS:
        raise ValueError("В модели допускается до 24 систем.")
    if type(data["next"]) is not int or not 1<=data["next"]<=9999999:
        raise ValueError("Проверьте нумерацию систем.")
    data["title"]=n.text(data["title"],80)
    data["clearance"]=n.number(data["clearance"],"Зазор, мм",0,2000)
    ids=set()
    for item in data["items"]:
        n.mapping(item,("id","medium","model",*PROPS))
        kind=item.get("medium")
        key=identifier(item.get("id"))
        if (key in ids or int(key[1:])>=data["next"] or not isinstance(kind,str) or
                kind not in MEDIUM or "model" not in item):
            raise ValueError("Проверьте идентификаторы и типы систем.")
        item.update(options({k:item[k] for k in PROPS if k in item},kind))
        ids.add(key)
    if not isinstance(data.get("assignments"),dict) or len(data["assignments"])>MAX_ROUTES:
        raise ValueError("Проверьте связи оборудования с помещениями.")


def room_at(point,rooms):
    """Do not assign a terminal on a shared wall or overlapping storey by chance."""
    x,y,z=point
    candidates=[]
    near=False
    for room in rooms:
        low=room["z"]
        high=low+1000*room["height"]
        if not low-EPS<=z<=high+EPS:
            continue
        path=room["path"]
        if any(geo.segments((x,y),(x,y),a,b)[0]<=EPS for a,b in rg._edges(path)):
            near=True
        elif any(a<x<b for a,b in rg._spans(path,y)):
            candidates.append(room["id"])
    if near or len(candidates)>1:
        return None,"boundary"
    return (candidates[0],"auto") if candidates else (None,"outside")


def add_heat(item,result,view,solids,materials):
    key=item["id"]
    shift=item["shift"]
    design=result["design"]
    devices=view["devices"]
    for room in result["rooms"]:
        z=room["z"]+shift[2]
        rid=f"{key}.R{room['id']+1}"
        path=[geo.plus(p,shift[:2]) for p in room["path"]]
        view["rooms"].append(dict(id=rid,index=room["id"],key=key,name=room["name"],area=room["area"],
            path=path,z=z,height=room["height"],point=geo.plus(room["point"][:2],shift[:2]),
            air=room["inputs"]["air"],watts=room["watts"],output=room["output"],sections=room["sections"],
            supply=0.,exhaust=0.,unknown=0.,fixtures=0,connections=0,ready=room["ready"]))
        for warning in room["warnings"]:
            view["issues"].append(dict(key=key,part=rid,message=warning))
        for device in room["radiators"]:
            shape=[geo.plus(p,shift[:2]) for p in device["box"]]
            h=design["deviceHeight"]
            bottom=z+design["floorGap"]
            level=bottom+h*.5
            a,b=[(*geo.mul(geo.plus(shape[i],shape[j]),.5),level) for i,j in ((0,3),(1,2))]
            d=design["depth"]
            label=f"R{room['id']+1}.{device['id']}"
            solids.append(geo.solid(key,label,a,b,d,h))
            center=geo.mul(geo.plus(a,b),.5)
            devices.append(dict(id=key+"."+label,key=key,part=label,kind="radiator",room=rid,
                    name=device["model"],center=center,box=shape,z=bottom,height=h,depth=d,
                    angle=math.degrees(math.atan2(b[1]-a[1],b[0]-a[0])),length=device["length"],
                    count=device["count"],power=device["output"]))
            size=(f'{device["count"]} секц. · {device["length"]:g}×{h:g}×{d:g} мм'
                  f' · {design["nominal"]:g} Вт при ΔT {design["reference"]:g} К')
            materials.append(dict(key=key,name=device["model"],size=size,unit="шт.",quantity=1,
                                  surface=None,material=item["material"]))
        circuit=room["circuit"]
        if circuit["active"] and circuit.get("length") and circuit.get("diameter"):
            materials.append(dict(key=key,name="Подводки по введённым длинам",
                size=f'Ø{circuit["diameter"]:g}',unit="м",quantity=circuit["length"],
                surface=None,material=item["material"]))


def add_routes(item,result,view,solids,materials):
    key,kind=item["id"],item["medium"]
    shift=item["shift"]
    cover=item["cover"]
    positions={}
    for row in result["segments"]:
        a,b=[geo.plus(p,shift) for p in row["xyz"]]
        positions[row["end"]]=b
        width=row["width"] if kind=="air" else row["diameter"]
        height=row.get("height",0)
        solids.append(geo.solid(key,row["id"],a,b,width,height,cover))
        flow_reverse=result.get("reverse",False)
        view["routes"].append(dict(key=key,part=row["id"],medium=kind,xyz=[a,b],length=row["length"],
            start=row["start"],end=row["end"],width=width,height=height,size=row["size"],cover=cover,
            reverse=flow_reverse,flow=row["flow"],velocity=row["velocity"],slope=row.get("slope")))
        for warning in row.get("issues",[]):
            view["issues"].append(dict(key=key,part=row["id"],message=warning))
    for end in result["ends"]:
        tag=end["id"]
        view["terminals"].append(dict(id=key+"."+tag,key=key,part=tag,medium=kind,role=item["role"],
            point=positions[tag],name=end.get("name","Воздухораспределитель"),kind=end.get("kind","air"),count=end.get("count",1),
            flow=end["flow"]))
    for part in result["spec"]:
        material=item["material"] if part["unit"]!="шт." or part["name"] in (
            "Тройник","Отвод","Крестовина","Переход") else ""
        name="Труба" if kind in ("water","drain") and part["unit"]=="м" and material else part["name"]
        materials.append(dict(part,key=key,material="" if name==material else material,name=name))
    for warning in result["warnings"]:
        view["issues"].append(dict(key=key,part="",message=warning))
    if kind in ("water","drain"):
        view["issues"].append(dict(key=key,part="",message=
            "Внутренний диаметр. Проверьте толщину стенки и изоляцию в добавке к радиусу."))
    parts=result["topology"]["components"]
    if len(parts)>1:
        view["issues"].append(dict(key=key,part="",message="В модель входит только выбранная связная сеть."))


def link_rooms(view,assignments):
    rooms={r["id"]:r for r in view["rooms"]}
    terms={t["id"]:t for t in view["terminals"]}
    for key,value in assignments.items():
        if key not in terms or not isinstance(value,str) or value not in rooms and value!="-":
            raise ValueError("Обновите список связей с помещениями.")
    for term in terms.values():
        assignment=assignments.get(term["id"])
        rid,mode=room_at(term["point"],view["rooms"])
        auto=rid
        if assignment is not None:
            rid=assignment if assignment!="-" else None
            mode="manual" if rid else "skip"
            if rid and rid!=auto:
                view["issues"].append(dict(key=term["key"],part=term["part"],
                    message="Ручная привязка отличается от положения точки. Проверьте помещение и отметку."))
        term.update(room=rid,mode=mode)
        if rid:
            room=rooms[rid]
            if term["medium"]=="air":
                room[term["role"]]+=term["flow"]
            else:
                room["connections"]+=term["count"]
                if term["kind"] not in ("point","circ"):
                    room["fixtures"]+=term["count"]
        elif mode!="skip" and rooms:
            warning="На границе или в нескольких помещениях." if mode=="boundary" else "Вне объёма помещений."
            view["issues"].append(dict(key=term["key"],part=term["part"],message=warning))
    has_supply=any(t["role"]=="supply" for t in terms.values())
    for room in rooms.values():
        room["balance"]=room["supply"]-room["exhaust"]
        if room["unknown"]:
            view["issues"].append(dict(key=room["key"],part=room["id"],message="Уточните направление воздуха."))
        if has_supply and abs(room["supply"]-room["air"])>.01:
            view["issues"].append(dict(key=room["key"],part=room["id"],
                message="Приток отличается от расхода в расчёте отопления. Проверьте учёт наружного воздуха."))


def materials_table(materials):
    grouped={}
    for row in materials:
        key=tuple(row[k] for k in ("key","name","size","unit","material"))
        if key not in grouped:
            grouped[key]=dict(row)
        else:
            grouped[key]["quantity"]+=row["quantity"]
            if row.get("surface") is not None:
                grouped[key]["surface"]=(grouped[key].get("surface") or 0.)+row["surface"]
    for i,row in enumerate(grouped.values(),1):
        row["num"]=i
    return list(grouped.values())


def evaluate(data):
    check_data(data)
    view=dict(title=data["title"],clearance=data["clearance"],systems=[],routes=[],devices=[],rooms=[],
              terminals=[],issues=[],assignments=data["assignments"])
    solids=[]
    materials=[]
    for item in data["items"]:
        key,kind=item["id"],item["medium"]
        result=recalculate(item)
        record={k:item[k] for k in ("id","medium",*PROPS)}
        unit={"air":"м³/ч","heat":"л/ч"}.get(kind,"л/с")
        can_schedule=bool(result.get("ready",True) and not (result.get("problems") or result.get("pending")))
        unresolved=(result.get("missing") or result.get("incomplete")
                    or any(row.get("over") or row.get("issues") for row in result.get("segments",[]))
                    or any(room["circuit"]["over"] for room in result.get("rooms",[]))
                    or any(row["name"]=="Узел подключения" for row in result.get("spec",[])))
        record.update(system=result["system"],length=result.get("length",0),flow=result["flow"],unit=unit,
                      code=result.get("code",""),invert=bool(kind=="drain" and (
                          result["design"]["mode"]=="design" or result["design"].get("invert"))),
                      watts=result.get("watts"),sections=result.get("sections"),
                      canSchedule=can_schedule,ready=can_schedule and not unresolved,
                      count=len(result["rooms"] if kind=="heat" else result["segments"]),
                      digest=result["digest"])
        view["systems"].append(record)
        default=make(kind,item["model"],result)
        if kind=="air" and default["role"]!="unknown" and item["role"]!=default["role"]:
            view["issues"].append(dict(key=key,part="",message="Проверьте направление воздуха. Оно отличается от обозначения системы."))
        if kind in ("water","drain") and item["material"]!=default["material"]:
            view["issues"].append(dict(key=key,part="",message="Материал в модели отличается от исходного расчёта."))
        if kind=="heat":
            add_heat(item,result,view,solids,materials)
        else:
            add_routes(item,result,view,solids,materials)
        if len(view["routes"])>MAX_ROUTES or len(view["rooms"])>MAX_ROOMS or len(view["devices"])>MAX_DEVICES:
            raise ValueError("Разделите модель. Допустимо 1200 участков, 160 комнат и 500 радиаторов.")
    link_rooms(view,data["assignments"])
    view["materials"]=materials_table(materials)
    view["conflicts"],view["totalConflicts"]=geo.conflicts(solids,data["clearance"])
    view["preliminary"]=bool(view["totalConflicts"] or any(not s["ready"] for s in view["systems"]))
    view["total"]=dict(length=math.fsum(r["length"] for r in view["routes"]),
                       area=math.fsum(r["area"] for r in view["rooms"]),
                       watts=math.fsum(r["watts"] for r in view["rooms"]),
                       sections=sum(r["sections"] for r in view["rooms"]))
    view["digest"]=n.digest(view)
    return view


def example(tr=str):
    import heat_model
    import pipe_model
    data=empty(tr("Учебный корпус"))
    for kind in net.MEDIA:
        if kind=="air":
            source=dict(origin="example")
            settings=dict(system="П1")
            props=dict(shift=[750,2000,2700],role="supply",label=tr(settings["system"]))
        elif kind=="heat":
            source=dict(origin="example",rooms=heat_model.EXAMPLE)
            settings=heat_model.defaults(source)
            props={}
        else:
            source=pipe_model.example(kind)
            settings=pipe_model.start(kind,source)
            props=(dict(shift=[1000,300,0],cover=9,material=tr("Сталь")) if kind=="water" else
                   dict(shift=[1200,480,0],cover=6,material=tr("Полимер")))
            props["label"]=tr(settings["system"])
        net.default_labels(kind,settings,tr)
        model=net.portable(source,settings,kind)
        add(data,make(kind,model,net._solve(source,settings,kind),props))
    return data


def apply_air(data,rid,method):
    """Update only a named project snapshot. Never change the original room calculation."""
    view=evaluate(data)
    row=next((x for x in view["rooms"] if x["id"]==rid),None)
    if row is None or method not in ("supply","exhaust","max") or row["unknown"]>0:
        raise ValueError("Уточните помещение и направления всех воздухораспределителей.")
    flow=max(row["supply"],row["exhaust"]) if method=="max" else row[method]
    if flow<=0:
        raise ValueError("Нет назначенных окончаний с выбранным направлением.")
    item=find(data,row["key"])
    item["model"]["settings"]["rooms"][row["index"]]["air"]=round(flow,6)
    return row


def valid_table(value):
    # CAD text should not be evaluated as fields or MTEXT escape sequences.
    value=str(value)
    if len(value)>200 or any(c in value for c in ("\r","\n","\0","%<","%%","\\","{","}")):
        raise ValueError("Проверьте подписи. Уберите управляющие последовательности и поля перед вставкой.")
    return value


def schedule(view):
    columns=(("num","Поз.",10),("system","Система",28),("name","Наименование",41),
             ("size","Параметры",51),("unit","Ед.",11),("quantity","Кол-во",17))
    systems={item["id"]:item for item in view["systems"]}
    rows=[]
    for part in view["materials"]:
        s=systems[part["key"]]
        text=part["name"]+(" · "+part["material"] if part["material"] else "")
        rows.append(dict(num=str(part["num"]),system=valid_table(s["id"]+" · "+s["label"]),
                         name=valid_table(text),size=valid_table(part["size"]),unit=part["unit"],
                         quantity=f'{part["quantity"]:.3f}'.rstrip("0").rstrip(".").replace(".",",")))
    return columns,rows
