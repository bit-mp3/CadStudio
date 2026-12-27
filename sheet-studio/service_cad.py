"""Read physical axes and add verified service objects. Never replace the selection."""
from contextlib import contextmanager
import math
import re
import secrets

import autocad as cad
from autocad import CadError
from gost_font import DrawingFonts
from sheet_release import identity
import network_model as n
import network_cad
import service_shape as drawing
import service_excel
import ventilation


APP="CST_SERVICES_V1"
STALE="Исходный DWG или оси изменились. Считайте сеть заново."


def model_space(doc,expected):
    if (str(doc.HWND)!=expected or doc.GetVariable("CVPORT")<=1 or
        getattr(doc,"Application",None) is not None and str(doc.Application.ActiveDocument.HWND)!=expected):
        raise CadError("Перейдите в модель исходного чертежа.")
    if doc.GetVariable("INSUNITS")!=4:
        raise CadError("Для расчёта по осям подтвердите миллиметры в DWG (INSUNITS = 4).")


def axis(item):
    if item.ObjectName=="AcDbLine":
        return [n.point(item.StartPoint),n.point(item.EndPoint)]
    if item.ObjectName=="AcDbPolyline":
        if item.Closed or math.dist(item.Normal,(0,0,1))>1e-8:
            raise CadError("Выберите открытую полилинию в плоскости XY.")
        coords=item.Coordinates
        if not 4<=len(coords)<=2*(n.MAX_SEGMENTS+1) or len(coords)%2:
            raise CadError("Проверьте вершины оси.")
        if any(abs(item.GetBulge(i))>1e-10 for i in range(len(coords)//2-1)):
            raise CadError("Разбейте дуги на прямые оси до расчёта.")
        return [n.point((x,y,item.Elevation)) for x,y in zip(coords[::2],coords[1::2])]
    if item.ObjectName=="AcDb3dPolyline":
        coords=item.Coordinates
        if (item.Closed or getattr(item,"Type",0)!=0 or len(coords)%3
                or not 6<=len(coords)<=3*(n.MAX_SEGMENTS+1)):
            raise CadError("Выберите открытую 3D-полилинию без сглаживания.")
        return [n.point(coords[i:i+3]) for i in range(0,len(coords),3)]
    raise CadError("Выделите прямые оси, открытые полилинии или 3D-полилинии в модели.")


def read_tag(obj,*,optional=False):
    if optional and not hasattr(obj,"GetXData"):
        return None
    if hasattr(obj,"_oleobj_"):
        import pythoncom
        from win32com.client import VARIANT
        types,values=(VARIANT(pythoncom.VT_BYREF|pythoncom.VT_VARIANT,None) for _ in range(2))
        try:
            pair=obj.GetXData(APP,types,values)
        except TypeError:
            pair=obj.GetXData(APP)
        codes,items=(types.value,values.value) if pair is None else pair
    else:
        pair=obj.GetXData(APP)
        codes,items=pair or (None,None)
    if optional and not codes and not items:
        return None
    if not codes or not items or list(codes)!=[1001,1000,1000,1000,1005,1040,1040,1000] or items[0]!=APP:
        raise CadError("Блок без данных CadStudio. Выберите только оси и созданные для них приборы.")
    return dict(code=items[1],role=items[2],kind=items[3],reference=items[4].upper(),
                count=items[5],flow=items[6],name=items[7])


def attach(obj,code,role,kind,handle,count=1,flow=0.,name=""):
    codes=[1001,1000,1000,1000,1005,1040,1040,1000]
    values=[APP,code,role,kind,handle,float(count),float(flow),name]
    if hasattr(obj,"_oleobj_"):
        import pythoncom
        codes=cad.array(codes,pythoncom.VT_I2)
        values=cad.array(values,pythoncom.VT_VARIANT)
    obj.SetXData(codes,values)
    if read_tag(obj)!=dict(code=code,role=role,kind=kind,reference=handle.upper(),count=count,flow=flow,name=name):
        raise CadError("Не удалось подтвердить связь объекта с осью.")


def snapshot(doc,expected,handles=None):
    model_space(doc,expected)
    owner=doc.ModelSpace.ObjectID
    if handles is None:
        selected=doc.PickfirstSelectionSet
        if not 1<=selected.Count<=2*n.MAX_SEGMENTS+2:
            raise CadError("Выделите оси одной системы в пространстве модели.")
        items=[selected.Item(i) for i in range(selected.Count)]
    else:
        try:
            items=[doc.HandleToObject(h) for h in handles]
            if any(item.Handle!=h for item,h in zip(items,handles)):
                raise CadError(STALE)
        except Exception as error:
            raise CadError(STALE) from error
    records,markers,axes,grades=[],[],{},{}
    for item in sorted(items,key=lambda o:o.Handle):
        h=item.Handle
        if item.OwnerID!=owner or not re.fullmatch(r"[a-fA-F0-9]{1,16}",h):
            raise CadError(STALE)
        if item.ObjectName=="AcDbBlockReference":
            info=read_tag(item)
            if (info["role"] not in ("riser","fixture") or not item.Name.startswith("CST_SVC_")
                    or any(abs(x-1)>1e-8 for x in (item.XScaleFactor,item.YScaleFactor,item.ZScaleFactor))
                    or math.dist(item.Normal,(0,0,1))>1e-8 or not item.Visible):
                raise CadError("Проверьте тип и масштаб блока прибора или стояка.")
            data=dict(info,point=n.point(item.InsertionPoint),rotation=item.Rotation,block=item.Name)
            markers.append(data)
        else:
            data=axis(item)
            axes[h]=data
            tag=read_tag(item,optional=True)
            if tag and tag["role"]=="axis" and tag["kind"]=="invert":
                grades[h]=tag
        records.append((h,item.ObjectName,item.Layer,data))
    if not axes or len(set(r[0] for r in records))!=len(records):
        raise CadError("Выберите оси вместе с приборами.")
    if grades and len(grades)!=len(axes):
        raise CadError("Выберите линии лотков отдельно от обычных осей.")
    for m in markers:
        path=axes.get(m["reference"])
        if not path or not any(on_axis(a,b,m["point"]) for a,b in zip(path,path[1:])):
            raise CadError("У прибора нет исходной оси или точка привязки сместилась.")
    model_space(doc,expected)
    return dict(document=expected,handles=[r[0] for r in records],axes=axes,paths=list(axes.values()),
                markers=markers,anchorPoints=[m["point"] for m in markers if m["role"]=="riser"],
                invert=bool(grades),grades=grades,geometry=n.digest([records,grades]))


def marker_settings(source,settings,systems):
    grades=source.get("grades",{})
    if not source.get("markers") and not grades:
        return settings
    codes={item["code"] for item in [*source["markers"],*grades.values()]}
    if len(codes)!=1 or not codes.issubset(systems):
        raise CadError("Выберите приборы одной системы и подходящий раздел палитры.")
    settings=dict(settings,system=codes.pop())
    if settings["system"]=="Т4":
        settings.update(free=0,supply=0)
    net=n.tree(source["paths"],anchors=source["anchorPoints"])
    if len(net.components)!=1:
        raise CadError("Для восстановления приборов выберите одну связную сеть.")
    if grades:
        if not source["anchorPoints"]:
            root=min((v for v in net.nodes if len(net.graph[v])==1),key=lambda v:(net.nodes[v][2],net.nodes[v]))
            net=n.tree(source["paths"],root=root)
        for node in net.order[1:]:
            meta=grades[source_handle(source,net.endpoints(node))]
            diameter=meta["name"].removeprefix("Ø")
            settings["pipes"][net.edges[node]]={"d":n.number(diameter,"Внутренний диаметр, мм",3,3000)}
            if node in net.terminals:
                settings["fixtures"][node]={"flow":meta["flow"]}
    occupied=set()
    for data in source["markers"]:
        nodes=[v for v,p in net.nodes.items() if close(data["point"],p)]
        if len(nodes)!=1 or nodes[0] in occupied:
            raise CadError("Проверьте дубли и положение приборов на концах осей.")
        node=nodes[0]
        occupied.add(node)
        if data["role"]=="riser":
            settings.update(root=node,riser=data["name"])
            continue
        if node not in net.terminals:
            raise CadError("Вместе с приборами выберите стояк и оси до окончаний.")
        settings["fixtures"][node]=dict(kind=data["kind"],name=data["name"],count=data["count"],flow=data["flow"])
    return settings


def capture(raw,session):
    expected=raw.get("document")
    with cad.document() as doc:
        data=snapshot(doc,expected)
        return dict(data,origin="selection",drawing=doc.Name,drawingId=identity(doc,session))


def check(doc,source,session):
    if source.get("origin")!="selection" or identity(doc,session)!=source["drawingId"]:
        raise CadError(STALE)
    model_space(doc,source["document"])
    if doc.GetVariable("CMDNAMES"):
        raise cad.CadBusy("Завершите команду в модели и повторите вставку.")
    layer=ventilation._layer(doc)
    if not doc.ActiveLayer.Plottable:
        raise CadError("Выберите печатаемый слой для новых объектов.")
    if snapshot(doc,source["document"],source["handles"])["geometry"]!=source["geometry"]:
        raise CadError(STALE)
    return layer


def close(a,b):
    return len(a)==len(b) and math.dist(a,b)<=n.EPS


def on_axis(a,b,p):
    return close(a,p) or close(b,p) or n.position(a,b,p) is not None


def source_handle(source,points):
    found=[h for h,line in source["axes"].items() if any(
        all(on_axis(a,b,p) for p in points) for a,b in zip(line,line[1:]))]
    if len(found)!=1:
        raise CadError("Не удалось однозначно определить исходную ось участка.")
    return found[0]


@contextmanager
def changes(doc):
    made=[]
    doc.StartUndoMark()
    try:
        if cad.get_item(doc.RegisteredApplications,APP) is None:
            made.append(doc.RegisteredApplications.Add(APP))
        yield made
        doc.Regen(1)
    except BaseException as error:
        failed=False
        for item in reversed(made):
            try:
                item.Delete()
            except Exception:
                failed=True
        if failed:
            raise CadError("Проверьте последнюю вставку в модели. Не все новые объекты удалось убрать.") from error
        if isinstance(error,(CadError,ValueError)):
            raise
        raise CadError("Создание объектов прервано. Проверьте текущий слой и доступ к модели.") from error
    finally:
        doc.EndUndoMark()


def primitive(space,item,fonts,made,layer):
    kind=item["shape"]
    p=cad.array(item["a"])
    if kind=="line":
        obj=space.AddLine(p,cad.array(item["b"]))
    elif kind=="circle":
        obj=space.AddCircle(p,item["radius"])
    elif kind=="text":
        text=item["value"]
        if len(text)>200 or any(c in text for c in ("\n","\r","\0","%<","%%")):
            raise CadError("Проверьте подписи и уберите управляющие последовательности CAD.")
        obj=space.AddText(text,p,item["height"])
    else:
        raise ValueError("Неподдерживаемый элемент схемы.")
    made.append(obj)
    obj.Layer=layer
    if kind=="text":
        fonts.set_entity(obj,item["value"])
    if (not obj.Visible or obj.Layer!=layer or
            kind=="line" and (not close(obj.StartPoint,item["a"]) or not close(obj.EndPoint,item["b"])) or
            kind=="circle" and (not close(obj.Center,item["a"]) or abs(obj.Radius-item["radius"])>n.EPS) or
            kind=="text" and (obj.TextString!=item["value"] or not close(obj.InsertionPoint,item["a"]))):
        raise CadError("Чертёж не подтвердил геометрию или подпись.")
    return obj


def block(doc,entities,name,made,fonts):
    unique="CST_SVC_"+name.upper()+"_"+secrets.token_hex(5).upper()
    if cad.get_item(doc.Blocks,unique) is not None:
        raise CadError("Не удалось создать уникальное имя блока.")
    definition=doc.Blocks.Add(cad.array((0,0,0)),unique)
    made.append(definition)
    for item in entities:
        primitive(definition,item,fonts,made,"0")
    if definition.Count!=len(entities):
        raise CadError("Число элементов блока изменилось.")
    return unique


def reference(doc,name,position,layer,made):
    obj=doc.ModelSpace.InsertBlock(cad.array(position),name,1.,1.,1.,0.)
    made.append(obj)
    obj.Layer=layer
    if (obj.Name!=name or obj.Layer!=layer or not obj.Visible or not close(obj.InsertionPoint,position)
        or obj.OwnerID!=doc.ModelSpace.ObjectID or abs(obj.Rotation)>1e-8
        or any(abs(val-1)>1e-8 for val in (obj.XScaleFactor,obj.YScaleFactor,obj.ZScaleFactor))):
        raise CadError("Чертёж не подтвердил вставку блока.")
    return obj


def pick(doc):
    import pythoncom
    try:
        return n.point(doc.Utility.GetPoint(pythoncom.Missing,"\nCadStudio. Укажите точку привязки схемы: "))
    except Exception as error:
        raise CadError("Точка не выбрана. Вставка отменена.") from error


def axis_output(result,row):
    a,b=row["xyz"]
    if result["medium"]=="drain" and (result["design"]["mode"]=="design" or result["design"]["invert"]):
        return "invert",(*a[:2],row["invertOut"]*1000),(*b[:2],row["invertIn"]*1000)
    return "pipe",a,b


def geometry(doc,source,result,kind,scale,origin,layer):
    positions={v["id"]:v["xyz"] for v in result["topology"]["nodes"]}
    root=result["topology"]["root"]
    refs={row["end"]:source_handle(source,[positions[row["start"]],positions[row["end"]]])
          for row in result["segments"]}
    refs[root]=refs[result["segments"][0]["end"]]
    handles=[]
    fonts=DrawingFonts(doc)
    code=result["code"]
    with changes(doc) as made:
        if kind in ("plan","axon"):
            shape=drawing.diagram(result,kind,scale)
            name=block(doc,shape["entities"],kind,made,fonts)
            obj=reference(doc,name,origin,layer,made)
            attach(obj,code,"diagram",kind,refs[root],name=result["riser"])
            handles.append(str(obj.Handle))
        elif kind=="markers":
            if source.get("markers"):
                raise CadError("В выборке уже есть приборы. Для повторной расстановки выберите только оси.")
            marks=[dict(id=root,kind="riser",name=result["riser"],count=1,unitFlow=0.),*result["ends"]]
            symbols={}
            for item in marks:
                key=item["kind"]
                if key not in symbols:
                    outline=drawing.symbol(key,drawing.point(0,0),2.5*scale)
                    symbols[key]=block(doc,outline,key,made,fonts)
                node=item["id"]
                obj=reference(doc,symbols[key],positions[node],layer,made)
                attach(obj,code,"riser" if node==root else "fixture",key,refs[node],
                       count=item["count"],flow=item["unitFlow"],name=item["name"])
                handles.append(str(obj.Handle))
        elif kind=="axes":
            for row in result["segments"]:
                role,a,b=axis_output(result,row)
                obj=primitive(doc.ModelSpace,drawing.line(a,b),fonts,made,layer)
                attach(obj,code,"axis",role,refs[row["end"]],flow=row["flow"],name=row["size"])
                handles.append(str(obj.Handle))
        else:
            raise ValueError("Выберите вариант вставки.")
    return dict(count=len(handles),handles=handles)


def insert(source,session,result,raw,guard):
    if source.get("origin")!="selection" or raw.get("confirm") is not True:
        raise CadError("Считайте исходные оси и подтвердите вставку в модель.")
    kind=raw.get("kind")
    if kind not in ("spec","plan","axon","markers","axes"):
        raise ValueError("Выберите вариант вставки.")
    scale=result["drawScale"]
    with cad.document() as doc:
        before=check(doc,source,session)
        with guard():
            pass
        origin=None
        if kind=="spec":
            origin=network_cad.pick(doc)
        elif kind in ("plan","axon"):
            origin=pick(doc)
        if before!=check(doc,source,session):
            raise CadError(STALE)
        with guard():
            if kind=="spec":
                return network_cad.add_table(doc,origin,result,scale,service_excel.schedule(result))
            return geometry(doc,source,result,kind,scale,origin,before)
