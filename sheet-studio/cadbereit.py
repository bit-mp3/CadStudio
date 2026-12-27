"""Data exchange with CADBereit 0.5. No subprocess, input source code or file-system paths."""
from collections import defaultdict
import math
import re

import engineering as eng
import network_model as n
import network_store as net
import pipe_model
import coordination as geo


PIPE_CODES={"В1":1,"Т3":3,"Т4":4,"К1":11,"К2":12}
AIR_ROLES={"unknown":0,"supply":1,"exhaust":-1}


def literal(value):
    # Only plain names. Never interpolate arbitrary strings into the CAD language.
    if not isinstance(value,str):
        raise ValueError("Проверьте название системы.")
    safe="".join(c if c.isalnum() or c in " ._-+()·№" else " " for c in value)
    return '"'+(" ".join(safe.split())[:72] or "CadStudio")+'"'


def num(value):
    if type(value) not in (float,int) or not abs(value)<=1e12:
        raise ValueError("Проверьте координаты перед передачей в CADBereit.")
    result=f"{value:.8f}".rstrip("0").rstrip(".")
    return "0" if result=="-0" else result


def point(coords):
    return "("+",".join(map(num,coords))+")"


def scale(view):
    points=[p for r in view["routes"] for p in r["xyz"]]
    points.extend((*p,r["z"]) for r in view["rooms"] for p in r["path"])
    if not points:
        raise ValueError("Добавьте расчёт в модель перед экспортом.")
    dims=[max(v)-min(v) for v in zip(*points)]
    minimum=max((dims[0]+dims[1])/310,(dims[2]+dims[1]*.6)/175,dims[1]/150)
    return next((s for s in (50,75,100,150,200,250,300,400,500,750,1000,2000,5000) if minimum<=s),
                max(5000,math.ceil(minimum/1000)*1000))


def adjustments(view):
    """Propose downstream reducers only for through runs of orthogonal tees."""
    nodes=defaultdict(list)
    proposals=[]
    warnings=[]
    for i,r in enumerate(view["routes"],1):
        a,b=r["xyz"]
        if r["medium"]!="air":
            continue
        if abs(a[2]-b[2])>n.EPS:
            if math.dist(a[:2],b[:2])>n.EPS:
                warnings.append(r["key"]+" · "+r["part"]+". Наклонный воздуховод.")
            continue
        for side in (0,1):
            u,v=(a,b) if side==0 else (b,a)
            nodes[r["key"],u].append((i,r,side,geo.unit(geo.delta(v,u))))
    for (key,_),items in nodes.items():
        if len(items)<3:
            continue
        label=key+" · "+items[0][1]["part"]
        if len(items)>3:
            warnings.append(label+". Больше трёх присоединений.")
            continue
        pair=next(((a,b,c) for a,b,c in ((items[j],items[j-2],items[j-1]) for j in range(3))
                   if geo.dot(a[3],b[3])<-.99999 and abs(geo.dot(a[3],c[3]))<1e-5),None)
        if not pair:
            warnings.append(label+". Непрямоугольный тройник.")
            continue
        a,b,c=pair
        if a[1]["width"]==b[1]["width"] and a[1]["height"]==b[1]["height"]:
            continue
        if a[2]!=b[2]:
            parent,child=(a,b) if a[2] else (b,a)
        else:
            parent,child=sorted((a,b),key=lambda p:-p[1]["area"] if "area" in p[1] else -p[1]["width"])
        row=child[1]
        old=parent[1]
        size=math.ceil(max(450,c[1]["width"]+310)/10)*10
        if min(row["length"]*1000-size,old["length"]*1000)<=max(300,c[1]["width"]+270):
            warnings.append(label+". Нет запаса под переход у тройника.")
            continue
        proposals.append(dict(index=child[0],side=child[2],key=row["key"],part=row["part"],length=size,
                             old=row["size"],new=old["size"],width=old["width"],height=old["height"]))
    used=defaultdict(float)
    for p in proposals:
        used[p["index"]]+=p["length"]
    if any(view["routes"][i-1]["length"]*1000<length+300 for i,length in used.items()):
        warnings.append("На одном из участков недостаточно места между переходами.")
    if any(s["invert"] for s in view["systems"]):
        notice="Для лотков сохраняются отметки осей. На смене диаметра CADBereit может показать разрыв."
    else:
        notice=""
    return dict(proposals=proposals,warnings=warnings,notice=notice)


def revision(view):
    value=n.digest([[s[k] for k in ("id","label","shift","digest","role")] for s in view["systems"]])
    return {f"CS_Revision{i+1}":int(value[i*9:(i+1)*9],16) for i in range(3)}


def cut(row,index,plan):
    a,b=row["xyz"][::-1] if row["reverse"] else row["xyz"]
    for change in (p for p in plan if p["index"]==index):
        tail=change["side"]
        p,q=(b,a) if tail else (a,b)
        mid=geo.plus(p,geo.mul(geo.unit(geo.delta(q,p)),change["length"]))
        yield f"stub{index}p{tail}",mid if tail else p,p if tail else mid,change
        if tail:
            b=mid
        else:
            a=mid
    yield f"run{index}",a,b,row


def source(view,*,sheets=False,confirmed=False):
    """Emit the actual active components and per-terminal demand parameters."""
    ratio=scale(view)
    plan=adjustments(view)
    if sheets and plan["warnings"]:
        raise ValueError(plan["warnings"][0]+" Выгрузите модель без листов.")
    if sheets and plan["proposals"] and not confirmed:
        raise ValueError("Подтвердите размещение переходов рядом с тройниками.")
    systems={s["id"]:s for s in view["systems"]}
    labels={key:literal(key+" "+item["label"]) for key,item in systems.items()}
    text=['# CadStudio 3.0 / CADBereit 0.5. Оси в мм. Проверить зазоры, привязки и масштаб.',
          '# Диаметры труб внутренние. Расходы Q в м3/ч, CS_L в л/с. CS_H в м.',
          '# CS_Code и CS_Dir сохраняют тип системы для обратного импорта.',
          'units("mm")']
    def write(name,op):
        text.append(name+" = "+op)
    write("param CS_Version","1")
    write("param CS_Pages",num(int(sheets)))
    for name,value in revision(view).items():
        write("param "+name,num(value))
    for key,s in systems.items():
        if s["medium"]=="air":
            write("param CS_Dir_"+key,num(AIR_ROLES[s["role"]]))
        elif s["medium"] in ("water","drain"):
            write("param CS_Code_"+key,num(PIPE_CODES[s["code"]]))
    levels={}
    frames=defaultdict(list)
    for i,room in enumerate(view["rooms"],1):
        z=room["z"]
        if z not in levels:
            levels[z]="lvl"+str(len(levels)+1)
            write(levels[z],"level(z="+num(z)+")")
        write(f"poly{i}","polygon(["+",".join(map(point,room["path"]))+"])")
        write(f"space{i}",f'room(poly{i},level={levels[z]},name={literal(room["name"])},number="{i}")')
        write(f"param CS_H{i}",num(room["height"]))
        if sheets:
            xs,ys=zip(*room["path"])
            center=((min(xs)+max(xs))/2,(min(ys)+max(ys))/2)
            dims=point((max(xs)-min(xs),max(ys)-min(ys),1))
            outline=",".join(point(geo.delta(p,center)) for p in room["path"])
            write(f"frame{i}",f'block("custom",size={dims},geometry=[polyline([{outline}],closed="yes")])')
            frames[z].append(f"place(frame{i},at={point(center)})")
    if not levels:
        levels[0]="lvl1"
        write("lvl1","level(z=0)")
    for i,dev in enumerate(view["devices"],1):
        x,y=dev["length"]*.5,dev["depth"]*.5
        corners=[(-x,-y),(x,-y),(x,y),(-x,y)]
        geometry=",".join(f"line({point(a)},{point(b)})" for a,b in
                          zip(corners,corners[1:]+corners[:1]))
        size=point((dev["length"],dev["depth"],dev["height"]))
        write(f"body{i}",f'block("custom",size={size},geometry=[{geometry}])')
        write(f"rad{i}",f'insert(body{i},at={point(dev["center"])},rotation={num(dev["angle"]%360)},'
                         f'system={labels[dev["key"]]},mark="")')
    flows={}
    plumbing={}
    for term in view["terminals"]:
        if term["medium"]=="air":
            ident=term["key"]+"_"+term["part"]
            flows[term["key"],term["part"]]=ident
            write("param Q"+ident,num(term["flow"]))
        else:
            plumbing[term["key"],term["part"]]=term
    # Children appear after their parent in the calculation. Define sums bottom-up.
    parts=defaultdict(list)
    for row in reversed(view["routes"]):
        if row["medium"]=="air":
            key=row["key"]
            expr=parts[key,row["end"]] or ["Q"+flows[key,row["end"]]]
            if len(expr)>1:
                name="q"+key+"_"+row["end"]
                write(name,"+".join(expr))
                expr=[name]
            parts[key,row["end"]]=expr
            parts[key,row["start"]].extend(expr)
    for i,row in enumerate(view["routes"],1):
        key=row["key"]
        s=systems[key]
        kind="duct" if row["medium"]=="air" else "pipe"
        flow=",flow_m3h="+"+".join(parts[key,row["end"]]) if kind=="duct" else ""
        prefix="I" if s["invert"] else "U"
        terminal=plumbing.get((key,row["end"]))
        if terminal:
            write(f"param CS_L{i}",num(terminal["flow"]))
            write(f'param CS_F{i}_{terminal["kind"]}',num(terminal["count"]))
        def segment(name,mark,start,end,part):
            dimension=("size="+point((part["width"],part["height"])) if part["height"] else
                       "diameter="+num(part["width"]))
            write(name,f'{kind}([{point(start)},{point(end)}],{dimension},system={labels[key]},'
                       f'mark="{mark}"{flow})')
        for ident,a,b,part in cut(row,i,plan["proposals"] if sheets else []):
            tag=prefix+str(i)
            if part is not row:
                text.append(f'# U{i}. Переход на {num(part["length"])} мм от тройника.')
                tag=f'P{i}.{part["side"]+1}'
            segment(ident,tag,a,b,part)
    if not sheets:
        return "\n".join(text)+"\n"
    names=",".join(labels.values())
    heating=",".join(labels[key] for key,item in systems.items() if item["medium"]=="heat")
    plan_points=[p for r in view["routes"] for p in r["xyz"]]+[p for r in view["rooms"] for p in r["path"]]
    width,height=[max(v)-min(v) for v in zip(*[p[:2] for p in plan_points])]
    needed=max(width/270,height/145)
    plan_ratio=next((x for x in (50,75,100,150,200,250,300,400,500) if needed<=x),ratio)
    for i,(z,level) in enumerate(sorted(levels.items()),1):
        name=literal(f'План · {num(z)} мм')
        outlines="".join(" | "+v for v in frames[z])
        notes=' | labels("rooms")' if not view["routes"] else ""
        write(f"view{i}",f"plan(level={level},cut=1200,title={name}) | systems({names})"+outlines+notes)
        write(f"page{i}",f'sheet("A3",scale={plan_ratio},views=[view{i}],title={name})')
        if frames[z] and view["routes"] and heating:
            name=literal(f'Отопление · {num(z)} мм')
            write(f"heat{i}",f'plan(level={level},cut=1200,title={name}) | systems({heating})'
                            +outlines+' | labels("rooms")')
            write(f"pageH{i}",f'sheet("A3",scale={plan_ratio},views=[heat{i}],title={name})')
    for key,s in systems.items():
        if s["medium"]=="heat":
            continue
        label=labels[key]
        write(f"ax{key}",f"axonometry(system={label},title={label})")
        views="ax"+key
        count=s["count"]+sum(1 for p in plan["proposals"] if p["key"]==key)
        if count<=12:
            schedule="airflow" if s["medium"]=="air" else "pipes"
            write("list"+key,f'schedule("{schedule}",system={label})')
            views+=",list"+key
        write("page"+key,f'sheet("A3",scale={max(ratio,75)},views=[{views}],title={label})')
    return "\n".join(text)+"\n"


def _label(name):
    return re.sub(r"^S[1-9][0-9]*\s+","",name)[:54] or name[:54]


def metadata(data):
    p=data.get("parameters") if isinstance(data,dict) else None
    return p if isinstance(p,dict) and type(p.get("CS_Version")) in (int,float) and p["CS_Version"]==1 else {}


def decode(value,options,default):
    if type(value) not in (int,float):
        return default
    return next((k for k,v in options.items() if value==v),default)


def groups(data):
    service=data.get("services") if isinstance(data,dict) else None
    routes=service.get("routes") if isinstance(service,dict) else None
    rooms=data.get("rooms",{}) if isinstance(data,dict) else {}
    if (not isinstance(routes,dict) or not isinstance(rooms,dict) or not routes and not rooms
            or len(routes)>eng.MAX_ROUTES or len(rooms)>eng.MAX_ROOMS):
        raise ValueError("Выберите report.json CADBereit с инженерными трассами или помещениями.")
    params=metadata(data)
    fixtures={}
    for k,value in params.items():
        match=re.fullmatch(r"CS_F([1-9]\d{0,6})_([a-z]{1,14})",k)
        if match and match[2] in pipe_model.FIXTURES:
            if match[1] in fixtures:
                raise ValueError("Повтор параметров прибора в report.json.")
            fixtures[match[1]]=(match[2],value)
    source=defaultdict(list)
    for ident,row in routes.items():
        if not isinstance(row,dict) or row.get("kind") not in ("duct","pipe"):
            raise ValueError("Неподдерживаемая трасса CADBereit.")
        name=n.text(row.get("system"),96)
        sid=name.split()[0]
        match=re.fullmatch(r"run([1-9]\d{0,6})",ident)
        index=match[1] if match else ""
        row=dict(row,_code=decode(params.get("CS_Code_"+sid),PIPE_CODES,""),
                 _role=decode(params.get("CS_Dir_"+sid),AIR_ROLES,""),
                 _flow=params.get("CS_L"+index) if index else None,
                 _fixture=fixtures.get(index))
        source[row["kind"],n.text(row.get("system"),96)].append(row)
    if rooms:
        for key,row in rooms.items():
            if not isinstance(row,dict):
                raise ValueError("Проверьте контуры в report.json.")
            match=re.fullmatch(r"space([1-9]\d{0,6})",key)
            source["rooms","Помещения"].append(dict(row,_height=params.get("CS_H"+match[1]) if match else None))
    if len(source)>eng.MAX_SYSTEMS:
        raise ValueError("Разделите отчёт на части. В одной модели допускается до 24 систем.")
    return [(f"G{i}",kind,name,rows) for i,((kind,name),rows) in enumerate(sorted(source.items()),1)]


def describe(data):
    result=[]
    for ident,kind,name,rows in groups(data):
        label=_label(name)
        required=False
        common=False
        role=""
        height=False
        if kind=="duct":
            code="air"
            role=rows[0]["_role"] or {"П":"supply","В":"exhaust"}.get(label[0].upper(),"unknown")
            required=any(row.get("flow_m3h") is None for row in rows)
        elif kind=="pipe":
            match=re.match(r"^(Т3|Т4|К1|К2|В1)(?=$|[\s._·()+-])",label.upper())
            code=rows[0]["_code"] or (match[1] if match else "")
            required=not any(r["_flow"] is not None for r in rows)
            common=(code in ("К1","К2") and all(isinstance(r.get("mark"),str)
                    and re.fullmatch("I[0-9]+",r["mark"]) for r in rows))
        else:
            code="heat"
            height=any(r["_height"] is None for r in rows)
        result.append(dict(id=ident,kind=kind,label=label,code=code,count=len(rows),flow=required,
                           role=role,height=height,invert=common))
    return result


def _room_model(data,rows,choice):
    import heat_model
    if len(rows)>heat_model.MAX_ROOMS:
        raise ValueError("Разделите отчёт. В одном расчёте допускается до 40 помещений.")
    levels=data.get("levels")
    outlines=[]
    names=[]
    heights=[]
    for i,room in enumerate(rows,1):
        region=room.get("region") if isinstance(room,dict) else None
        if (not isinstance(region,list) or len(region)!=1 or not isinstance(region[0],list)
                or len(region[0])!=1 or not isinstance(region[0][0],list)
                or not isinstance(levels,dict) or not isinstance(room.get("level"),str)
                or room["level"] not in levels):
            raise ValueError("Для отопления нужны отдельные замкнутые комнаты без отверстий с отметкой этажа.")
        loop=region[0][0]
        if len(loop)>1 and loop[0]==loop[-1]:
            loop=loop[:-1]
        outlines.append(dict(path=loop,z=levels[room["level"]]))
        names.append(n.text(room.get("name") or f"Помещение {i}",40))
        heights.append(room["_height"])
    source=dict(origin="manual",rooms=heat_model.rooms_data(outlines))
    settings=heat_model.defaults(source)
    floors=sorted(set(r["z"] for r in source["rooms"]))
    for r,name,h,outline in zip(settings["rooms"],names,heights,source["rooms"]):
        if h is None:
            h=choice.get("height")
            if h in (None,""):
                h=min([3.]+[(z-outline["z"])/1000 for z in floors if z>outline["z"]])
        r.update(name=name,height=n.number(h,"Высота помещения, м",.4,50))
    # No U-values, external walls, equipment or air rates are inferred from room areas.
    return eng.make("heat",net.portable(source,settings,"heat"),heat_model.solve(source,settings),
                    dict(label="Помещения CADBereit"))


def _parts(rows,kind,invert):
    pieces=[]
    paths=[]
    for row in rows:
        path=row.get("points")
        if not isinstance(path,list) or not 2<=len(path)<=201:
            raise ValueError("Проверьте вершины участков в report.json.")
        coords=list(map(n.point,path))
        width=n.number(row.get("width"),"Ширина или диаметр",10 if kind=="duct" else 3,
                       5000 if kind=="duct" else 3000)
        if type(row.get("round")) is not bool or kind=="pipe" and not row["round"]:
            raise ValueError("Для труб поддерживается только круглое сечение.")
        height=0. if row["round"] else n.number(row.get("height"),"Высота",10,5000)
        if invert:
            coords=[(x,y,z-width/2) for x,y,z in coords]
        flow=row.get("flow_m3h") if kind=="duct" else row["_flow"]
        if flow is not None:
            flow=(n.number(flow,"Расход воздуха",.01,1e6) if kind=="duct" else
                  n.number(flow,"Расход в точке, л/с",.0001,100000))
        for a,b in zip(coords,coords[1:]):
            pieces.append((a,b,width,height,flow,row["_fixture"]))
        paths.append(coords)
    return paths,pieces


def _axis(tree,edge,pieces):
    a,b=tree.endpoints(edge)
    def includes(p,q,v):
        return min(math.dist(p,v),math.dist(q,v))<=n.EPS or n.position(p,q,v) is not None
    hits=[part for part in pieces if all(includes(*part[:2],v) for v in (a,b))]
    if len(hits)!=1:
        raise ValueError("Не удалось сопоставить сечение с участком. Проверьте наложения.")
    p,q,*other=hits[0]
    forward=geo.dot(geo.delta(q,p),geo.delta(b,a))>0
    return forward,*other


def _network(kind,label,rows,choice):
    code=choice.get("code")
    if kind=="duct" and code=="air":
        medium="air"
    elif kind=="pipe" and code in ("В1","Т3","Т4","К1","К2"):
        medium="water" if code in pipe_model.SYSTEMS["water"] else "drain"
    else:
        raise ValueError("Уточните тип каждой импортируемой системы.")
    invert=choice.get("invert") is True
    if invert and medium!="drain":
        raise ValueError("Привязка по лоткам доступна только для канализации.")
    paths,pieces=_parts(rows,kind,invert)
    data=n.geometry(paths)
    tree=n.tree(paths,prepared=data)
    if len(tree.components)!=1:
        raise ValueError("Сеть разделена. Проверьте XYZ соединений и режим лотков при смене диаметра.")
    root=choice.get("root") or None
    if root is None:
        reverse=medium=="drain" or code=="Т4"
        # Determine a unique source or sink from route direction including split tee edges.
        incoming=set()
        for edge in tree.order[1:]:
            forward,*_=_axis(tree,edge,pieces)
            incoming.add(edge if forward!=reverse else tree.parent[edge])
        starts=set(tree.nodes)-incoming
        if len(starts)!=1:
            raise ValueError("Не удалось выбрать начало по направлениям трасс. Укажите номер корневого узла.")
        root=starts.pop()
    tree=n.tree(paths,root=root,prepared=data)
    source=dict(origin="manual",paths=paths,anchorPoints=[tree.nodes[tree.root]])
    if invert:
        source["invert"]=True
    assigned={v:_axis(tree,v,pieces) for v in tree.order[1:]}
    if medium=="air":
        sizes={tree.edges[v]:dict(shape="rect" if h else "round",width=w,height=h)
               for v,(_,w,h,_,_) in assigned.items()}
        flows={v:assigned[v][3] if assigned[v][3] is not None else
               n.number(choice.get("flow"),"Расход на окончание, м³/ч",.01,1e6) for v in tree.terminals}
        settings=dict(medium="air",system=label[:48],sizes=sizes,flows=flows)
        result=n.solve(source,settings)
        for row in result["segments"]:
            given=assigned[row["end"]][3]
            if given is not None and abs(given-row["flow"])>.01:
                raise ValueError("Расходы на ветвях не сходятся с расходом магистрали. Проверьте report.json.")
    else:
        settings=pipe_model.defaults(medium,source,tree)
        fixtures={}
        for v in tree.terminals:
            flow,fixture=assigned[v][3:]
            kind_name,count=fixture or ("point",1)
            count=n.number(count,"Количество приборов",1,10000)
            if flow is None:
                flow=n.number(choice.get("flow"),"Расход на точку, л/с",.0001,5000)
            fixtures[v]=dict(kind="point" if kind_name=="custom" else kind_name,count=count,flow=flow/count)
        settings.update(system=code,flow=next(iter(fixtures.values()))["flow"],fixtures=fixtures,
                        pipes={tree.edges[v]:dict(d=w) for v,(_,w,_,_,_) in assigned.items()})
        if code=="Т4":
            settings.update(free=0,supply=0)
        if medium=="drain":
            settings.update(mode="check")
        result=pipe_model.solve(source,settings,medium)
    props=dict(label=label)
    if medium=="air" and (choice.get("role") or rows[0]["_role"]):
        props["role"]=choice.get("role") or rows[0]["_role"]
    return eng.make(medium,net.portable(source,settings,medium),result,props)


def from_report(data,choices,title):
    catalog=groups(data)
    if not isinstance(choices,dict) or not choices or set(choices)-{i for i,*_ in catalog}:
        raise ValueError("Отметьте хотя бы одну систему CADBereit.")
    result=eng.empty(title)
    for key,kind,name,rows in catalog:
        if key not in choices:
            continue
        choice=n.mapping(choices[key],("code","invert","flow","root","role","height"))
        try:
            if kind=="rooms":
                entry=_room_model(data,rows,choice)
            else:
                entry=_network(kind,_label(name),rows,choice)
            eng.add(result,entry)
        except (ValueError,TypeError,KeyError,IndexError) as error:
            reason=str(error) if isinstance(error,ValueError) else "Проверьте состав report.json."
            raise ValueError(name+". "+reason) from error
    return result


def update_flows(data,report):
    """Only import terminal duties from our matching AP issue. Never overwrite room or pipe geometry."""
    from copy import deepcopy
    changed=deepcopy(data)
    view=eng.evaluate(changed)
    params=metadata(report)
    mismatch="Отчёт другой версии модели. Повторите экспорт или откройте отчёт отдельно."
    if any(params.get(k)!=v for k,v in revision(view).items()):
        raise ValueError(mismatch)
    service=report.get("services")
    routes=service.get("routes") if isinstance(service,dict) else None
    if not isinstance(routes,dict) or not routes:
        raise ValueError("В отчёте нет инженерных трасс.")
    plan=adjustments(view)["proposals"] if params.get("CS_Pages")==1 else []
    ends={(t["key"],t["part"]):t for t in view["terminals"]}
    labels={s["id"]:literal(s["id"]+" "+s["label"])[1:-1] for s in view["systems"]}
    seen=set()
    expected_flows=[]
    changes=[]
    for i,route in enumerate(view["routes"],1):
        key=route["key"]
        air=route["medium"]=="air"
        for ident,a,b,part in cut(route,i,plan):
            r=routes.get(ident)
            if (not isinstance(r,dict) or r.get("kind")!=("duct" if air else "pipe") or
                    r.get("system")!=labels[key] or not isinstance(r.get("points"),list) or
                    len(r["points"])!=2 or abs(n.number(r.get("width"),"Диаметр",.1)-part["width"])>n.EPS or
                    r.get("round") is not (not part["height"]) or
                    part["height"] and abs(n.number(r.get("height"),"Высота",.1)-part["height"])>n.EPS or
                    any(math.dist(n.point(p),s)>n.EPS for p,s in zip(r["points"],(a,b)))):
                raise ValueError(mismatch)
            seen.add(ident)
            if air:
                expected_flows.append((i-1,n.number(r.get("flow_m3h"),"Расход воздуха",.01,1000000000)))
        v=route["end"]
        end=ends.get((key,v))
        if not end:
            continue
        old=end["flow"]
        value=expected_flows[-1][1] if air else n.number(params.get(f"CS_L{i}"),"Расход на точку, л/с",.0001,100000)
        if abs(old-value)<1e-7:
            continue
        settings=eng.find(changed,key)["model"]["settings"]
        if air:
            settings.setdefault("flows",{})[v]=value
        else:
            settings.setdefault("fixtures",{}).setdefault(v,{})["flow"]=value/end["count"]
        changes.append(dict(id=end["id"],name=end["name"],before=old,after=value,unit="м³/ч" if air else "л/с"))
    if seen!=set(routes):
        raise ValueError(mismatch)
    after=eng.evaluate(changed)
    if any(abs(after["routes"][index]["flow"]-flow)>.0001 for index,flow in expected_flows):
        raise ValueError("Расходы на ветвях не сходятся с расходом магистрали. Проверьте report.json.")
    if not changes:
        raise ValueError("Расходы в отчёте и в модели совпадают.")
    return changed,changes
