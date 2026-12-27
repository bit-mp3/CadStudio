"""Capture actual rooms and place verified radiator references on the current layer."""
import re
import autocad as cad
from autocad import CadError
from gost_font import DrawingFonts
from sheet_release import identity
import heat_model as model
import network_model as n
import network_cad
import room_area
import service_cad as drawing
import service_shape as shape
import ventilation


STALE="Исходный контур, отметка или чертёж изменились. Считайте помещения ещё раз."
FORMAT="CadStudio.Heating.1"


def boundaries(doc,expected,groups):
    drawing.model_space(doc,expected)
    bases=[]
    for group in groups:
        data,_=room_area._snapshot(doc,expected,group,pinned=True)
        if len(data["rings"])!=1:
            raise CadError("Выберите отдельные внутренние контуры помещений, без вложенных границ.")
        bases.append(data)
    return bases


def snapshot_key(bases):
    return n.digest([{k:v for k,v in base.items() if k not in ("geometry","document")}
                     for base in bases])


def capture(raw,session):
    expected=raw.get("document")
    previous=raw.get("last")
    with cad.document() as doc:
        drawing.model_space(doc,expected)
        if previous is not None:
            base=previous.get("base") if isinstance(previous,dict) else None
            if not isinstance(base,dict) or base.get("document")!=expected:
                raise CadError(STALE)
            handles=base.get("handles")
            if (not isinstance(handles,list) or not 1<=len(handles)<=128 or
                    not all(isinstance(h,str) and re.fullmatch(r"[a-fA-F0-9]{1,16}",h) for h in handles) or
                    len(set(handles))!=len(handles)):
                raise CadError(STALE)
            groups=[handles]
        else:
            picked=cad.selection(doc)
            if not 1<=picked.Count<=128:
                raise CadError("Выберите замкнутые контуры помещений в модели.")
            items=[picked.Item(i) for i in range(picked.Count)]
            if any(item.OwnerID!=doc.ModelSpace.ObjectID for item in items):
                raise CadError("Выберите только границы в модели.")
            items.sort(key=lambda i:int(i.Handle,16))
            individual=all(x.ObjectName=="AcDbPolyline" and x.Closed for x in items)
            groups=[[x.Handle] for x in items] if individual else [[x.Handle for x in items]]
            if len(groups)>model.MAX_ROOMS:
                raise CadError(f"За один раз выберите не более {model.MAX_ROOMS} комнат.")
        bases=boundaries(doc,expected,groups)
        if previous is not None:
            if (bases[0]["geometry"]!=base.get("geometry") or
                    room_area.preview(dict(previous,base=bases[0]))["digest"]!=previous.get("digest")):
                raise CadError(STALE)
        elif any(b["suggestedMode"]=="axes" for b in bases):
            raise CadError("Для выступающих осей задайте толщину стен в «Площади комнаты» и откройте отопление оттуда.")
        source=dict(origin="selection",document=expected,drawing=doc.Name,drawingId=identity(doc,session),
                    persistent=snapshot_key(bases),
                    groups=groups,geometry=n.digest(bases),handles=[b.get("boundaryHandle",b["handles"][0]) for b in bases],
                    rooms=model.rooms_data([dict(path=b["rings"][0],z=b["z"]) for b in bases]))
        settings=model.defaults(source)
        if previous:
            source["measurement"]=dict(mode=previous.get("mode","inside"),thickness=previous.get("thickness",0),
                                       exterior=previous.get("exterior") or [])
            if len(model.measure_room(source["rooms"][0],source["measurement"])["insidePath"])!=len(source["rooms"][0]["path"]):
                raise CadError("Объедините отрезки одной прямой стены перед передачей обмера.")
            settings["rooms"][0].update(mode=previous.get("mode","inside"),thickness=previous.get("thickness",0),
                faces={str(i):dict(outer=True,emit=True) for i in previous.get("exterior") or []})
        return source,settings


def start(app,raw):
    mode=raw.get("origin","example")
    if mode=="selection":
        return app.read_cad(lambda:capture(raw,app.key),timeout=0)
    if mode=="example":
        source=dict(origin=mode,rooms=model.EXAMPLE)
    elif mode=="rectangle":
        source=dict(origin=mode,rooms=[model.rectangle(raw.get("width"),raw.get("length"))])
    elif mode=="manual":
        data=n.mapping(raw.get("model"),("format","rooms","settings"))
        if data.get("format")!=FORMAT:
            raise ValueError("Откройте копию расчёта отопления CadStudio.")
        source=dict(origin=mode,rooms=model.rooms_data(data.get("rooms")))
        settings=n.mapping(data.get("settings"),(*model.DEFAULT,"rooms"))
        if not isinstance(settings.get("rooms"),list):
            raise ValueError("Не заданы параметры помещений.")
        settings=dict(model.DEFAULT,**settings)
        settings["rooms"]=[dict(model.ROOM,**n.mapping(r,model.SETTINGS)) for r in settings["rooms"]]
        return source,settings
    else:
        raise ValueError("Укажите источник контуров.")
    return source,model.defaults(source)


def check(doc,source,session):
    if source.get("origin")!="selection" or identity(doc,session)!=source["drawingId"]:
        raise CadError(STALE)
    bases=boundaries(doc,source["document"],source["groups"])
    same=(snapshot_key(bases)==source["persistent"] if source.get("reopened") else
          n.digest(bases)==source["geometry"])
    if not same:
        raise CadError(STALE)
    if doc.GetVariable("CMDNAMES"):
        raise cad.CadBusy("Завершите текущую команду.")
    layer=ventilation._layer(doc)
    if not doc.ActiveLayer.Plottable:
        raise CadError("Выберите печатаемый слой для новых объектов.")
    return layer


def symbol(item):
    """The preview and the inserted block share the exact same outside rectangle."""
    center=[sum(p[i] for p in item["box"])/4 for i in (0,1)]
    points=[shape.point(x-center[0],y-center[1]) for x,y in item["box"]]
    result=[shape.line(a,b) for a,b in zip(points,points[1:]+points[:1])]
    a,b,c,d=points
    def at(m,j,k):
        return [v+(w-v)*m for v,w in zip(j,k)]
    for i in range(1,item["count"]):
        result.append(shape.line(at(i/item["count"],a,b),at(i/item["count"],d,c)))
    return center,result


def add_radiators(doc,source,result,layer):
    if not result["ready"]:
        raise CadError("Уточните наружные стены, размеры и мощность приборов перед расстановкой.")
    if result["sections"]>5000:
        raise CadError("Разделите вставку на группы до 5000 секций.")
    fonts,handles=DrawingFonts(doc),[]
    blocks={}
    with drawing.changes(doc) as made:
        for i,room in enumerate(result["rooms"]):
            for item in room["radiators"]:
                center,outline=symbol(item)
                key=n.digest(outline)
                if key not in blocks:
                    blocks[key]=drawing.block(doc,outline,"RAD",made,fonts)
                ref=drawing.reference(doc,blocks[key],(*center,room["z"]),layer,made)
                drawing.attach(ref,"HEAT","radiator","radiator",source["handles"][i],
                               count=item["count"],flow=item["output"],name=item["model"])
                handles.append(str(ref.Handle))
    return dict(count=len(handles),handles=handles)


def schedule(result):
    fields=(("position","Поз.",10),("name","Помещение",30),("model","Прибор",26),
            ("count","Секций",13),("length","Длина, мм",18),("power","Мощность, Вт",19))
    rows=[]
    for room in result["rooms"]:
        for item in room["radiators"]:
            rows.append(dict(position=str(len(rows)+1),name=room["name"],model=item["model"],
                             count=str(item["count"]),length=network_cad._value(item["length"],2),
                             power=network_cad._value(item["output"],1)))
    return fields,rows


def insert(source,session,result,raw,guard):
    kind=raw.get("kind")
    if raw.get("confirm") is not True or kind not in ("spec","radiators") or not result["ready"]:
        raise CadError("Подтвердите параметры отопления и исправьте замечания по размещению.")
    with cad.document() as doc:
        layer=check(doc,source,session)
        with guard():
            pass
        if kind=="spec":
            point=network_cad.pick(doc)
        if layer!=check(doc,source,session):
            raise CadError(STALE)
        with guard():
            if kind=="spec":
                return network_cad.add_table(doc,point,result,result["design"]["scale"],
                                             schedule(result),"Радиаторы")
            return add_radiators(doc,source,result,layer)
