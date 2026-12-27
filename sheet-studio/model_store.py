"""Revisioned project snapshots. External JSON can never supply a live DWG binding."""
from collections import OrderedDict
from contextlib import contextmanager
import json
import re
import secrets
import threading
import time

import autocad as cad
import engineering as eng
import heat_cad
import languages
import model_excel
import nano_pick
import network_cad
import network_model as n
import network_store as net
import service_cad
from workspace import database, Conflict

STALE="Версия модели изменилась. Обновите её и проверьте изменения ещё раз."
LIMIT=2_400_000
MAX_REVISIONS=10
ACTIONS={"list","open","targets","preview","commit","parse","copy","part","xlsx","ap","ap-info","check","insert"}


def encode(data,limit=LIMIT):
    try:
        text=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(",",":"))
        if len(text.encode("utf-8"))<=limit:
            return text
    except (ValueError,TypeError,OverflowError,RecursionError):
        pass
    raise ValueError("Разделите большую модель на части или проверьте формат исходных данных.")


def initialize(db):
    db.execute("CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, rev INTEGER NOT NULL,"
               " title TEXT NOT NULL, owner TEXT NOT NULL, drawing TEXT NOT NULL,"
               " updated TEXT DEFAULT CURRENT_TIMESTAMP)")
    db.execute("CREATE TABLE IF NOT EXISTS project_versions(id TEXT NOT NULL, rev INTEGER NOT NULL,"
               " text TEXT NOT NULL, links TEXT NOT NULL, action TEXT NOT NULL,"
               " updated TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(id,rev))")
    net._init(db)


def check_id(value):
    if not isinstance(value,str) or not re.fullmatch(r"[a-f0-9]{32}",value):
        raise ValueError("Выберите модель из списка.")
    return value


def new_record(data,action,owner="",drawing=""):
    return dict(id=secrets.token_hex(16),rev=0,owner=owner,drawing=drawing,data=data,links={},action=action)


def current(db,pid,expected=None,version=None):
    row=db.execute("SELECT rev,owner,drawing FROM projects WHERE id=?",(check_id(pid),)).fetchone()
    if not row:
        raise Conflict(STALE)
    rev,owner,drawing=row
    if expected is not None and (type(expected) is not int or expected!=rev):
        raise Conflict(STALE)
    if version is not None and (type(version) is not int or version<=0 or version>rev):
        raise ValueError("Проверьте версию модели.")
    contents=db.execute("SELECT text,links,action FROM project_versions WHERE id=? AND rev=?",
                        (pid,version or rev)).fetchone()
    if not contents:
        raise Conflict("Эта версия уже недоступна. Обновите список.")
    text,links,action=contents
    return dict(id=pid,rev=rev,owner=owner,drawing=drawing,data=json.loads(text),
                links=json.loads(links),action=action)


def active_settings(text,link):
    settings=json.loads(text)
    target=link["component"]
    if link["medium"]=="heat" or settings.get("component",0)==target:
        return settings
    parts=settings.pop("parts",{})
    selected=parts.pop(str(target),None)
    if not selected:
        raise ValueError("Сначала откройте нужную ветвь в расчёте и добавьте её в модель.")
    parts[str(settings.get("component",0))]=settings
    return dict(selected,parts=parts)


def alive(db,link):
    row=db.execute("SELECT rev,data FROM networks WHERE id=?",(link["key"],)).fetchone()
    if (row[0] if row else 0)==link["revision"]:
        return True
    if not row:
        return False
    # One DWG selection shares a revision across branches. Editing B must not invalidate A.
    try:
        settings=active_settings(row[1],link)
        return net._solve(link["source"],settings,link["medium"])["digest"]==link["digest"]
    except (ValueError,TypeError,KeyError,IndexError):
        return False


def read_checked(db,raw):
    if type(raw.get("rev")) is not int:
        raise Conflict(STALE)
    return current(db,raw.get("id"),raw["rev"])


def write(db,record):
    pid=record["id"]
    rev=record["rev"]+1
    data=record["data"]
    if rev==1:
        if db.execute("SELECT 1 FROM projects WHERE id=?",(pid,)).fetchone():
            raise Conflict(STALE)
        db.execute("INSERT INTO projects(id,rev,title,owner,drawing) VALUES(?,?,?,?,?)",
                   (pid,rev,data["title"],record["owner"],record["drawing"]))
    elif db.execute("UPDATE projects SET title=?,rev=?,updated=CURRENT_TIMESTAMP WHERE id=? AND rev=?",
                    (data["title"],rev,pid,rev-1)).rowcount!=1:
        raise Conflict(STALE)
    db.execute("INSERT INTO project_versions(id,rev,text,links,action) VALUES(?,?,?,?,?)",
               (pid,rev,encode(data),encode(record["links"],2*LIMIT),record["action"]))
    db.execute("DELETE FROM project_versions WHERE id=? AND rev<=?",(pid,rev-MAX_REVISIONS))


def index_rows(db,owner=None):
    query="SELECT id,rev,title,drawing,updated FROM projects"
    rows=db.execute(query+(" WHERE owner=?" if owner is not None else "")+
                    " ORDER BY updated DESC,rowid DESC",() if owner is None else (owner,))
    return [dict(id=i,rev=r,title=t,drawing=d,updated=u) for i,r,t,d,u in rows]


def assess(record,db):
    view=eng.evaluate(record["data"])
    links=record["links"]
    for s in view["systems"]:
        link=links.get(s["id"])
        s["linked"]=bool(link)
        s["outdated"]=bool(link and not alive(db,link))
        s["override"]=bool(link and s["digest"]!=link["digest"])
        if s["outdated"]:
            view["issues"].append(dict(key=s["id"],part="",message="Появился более новый расчёт. Обновите систему."))
        elif s["override"]:
            view["issues"].append(dict(key=s["id"],part="",message="В модели учтены изменения к расчёту DWG."))
    view["drawing"]=record["drawing"]
    view["bound"]=bool(record["owner"] and links)
    view["digest"]=n.digest(view)
    return view


def cad_check(doc,link,session):
    source=dict(link["source"],document=str(doc.HWND),reopened=True)
    kind=link["medium"]
    routine={"air":network_cad,"heat":heat_cad}.get(kind,service_cad)
    result=routine.check(doc,source,session)
    return result[1] if kind=="air" else result


def active_objects(source,result,kind):
    """Only handles used by the active component. The selection can contain other branches."""
    if kind=="heat":
        return sorted(source["handles"])
    info=result["topology"]
    paths,_=n.source_data(source)
    if kind!="air":
        handles=list(source["axes"])
    elif source.get("pathGroups"):
        handles=[h for h,count in zip(source["handles"],source["pathGroups"]) for _ in range(count)]
    elif source.get("source") in ("plan","blocks") or len(paths)!=len(source["handles"]):
        # A restored plan may not have a one-to-one relationship between paths and objects.
        return []
    else:
        handles=source["handles"]
    nodes=[v["xyz"] for v in info["nodes"]]
    return sorted({h for h,path in zip(handles,paths)
                   if any(sum((x-y)**2 for x,y in zip(path[0],p))<=n.EPS**2 for p in nodes)})


def source_shape(result,kind):
    if kind=="heat":
        return n.digest(sorted(n.digest([r["path"],r["z"]]) for r in result["rooms"]))
    nodes={v["id"]:v["xyz"] for v in result["topology"]["nodes"]}
    return n.digest(sorted(sorted((nodes[r["start"]],nodes[r["end"]])) for r in result["segments"]))


def verify_links(app,links):
    def operation():
        with cad.document() as doc:
            for link in links:
                cad_check(doc,link,app.key)
    if links:
        app.read_cad(operation,timeout=0)


def table(app,record,view,scale,db_guard):
    if not view["bound"] or not all(item["linked"] for item in view["systems"]):
        raise ValueError("Вставка доступна только для систем из одного DWG.")
    if any(s["outdated"] or not s["canSchedule"] for s in view["systems"]):
        raise ValueError("Обновите расчёты, устраните ошибки и проверьте стояки и размещение приборов.")
    if not 1<=len(view["materials"])<=500:
        raise ValueError("Для DWG допустимо от 1 до 500 строк. Разделите модель или выгрузите Excel.")
    title=eng.valid_table(view["title"])
    rows=eng.schedule(view)
    def operation():
        with cad.document() as doc:
            def check():
                layers={cad_check(doc,link,app.key) for link in record["links"].values()}
                if len(layers)!=1 or not doc.ActiveLayer.Plottable:
                    raise cad.CadError("Проверьте видимость и доступность текущего слоя.")
                return layers.pop()
            layer=check()
            with db_guard():
                pass
            point=network_cad.pick(doc)
            if check()!=layer:
                raise cad.CadError("Слой изменился. Укажите точку повторно.")
            with db_guard():
                heading="Предварительная спецификация" if view["preliminary"] else "Сводная спецификация"
                return network_cad.add_table(doc,point,dict(system=title),scale,rows,heading)
    return app.read_cad(operation,timeout=0)


class Models:
    def __init__(self,storage):
        self.storage=storage
        self.lock=threading.Lock()
        self.pending=OrderedDict()

    @contextmanager
    def db(self):
        with database(self.storage.path) as db:
            initialize(db)
            yield db

    def inspect(self,pid):
        with self.db() as db:
            rec=current(db,pid)
            versions=[dict(rev=r,action=a,updated=u) for r,a,u in db.execute(
                "SELECT rev,action,updated FROM project_versions WHERE id=? ORDER BY rev DESC",(pid,))]
            return dict(id=pid,rev=rec["rev"],view=assess(rec,db),versions=versions)

    def offer(self,app,request):
        key,source,kind=app.networks.slot(request)
        model=app.networks.request(app,"copy",request)
        settings=request.get("settings")
        result=net._solve(source,settings,kind)
        if key and cad.is_nano() and source.get("_selection")!=nano_pick.current():
            raise cad.CadError("Выделение изменилось. Нажмите «Считать DWG» перед добавлением.")
        if request.get("digest")!=result["digest"]:
            raise Conflict(STALE)
        link=None
        if key:
            if type(request.get("rev")) is not int:
                raise Conflict(STALE)
            with app.networks.current(key,request,settings):
                pass
            detail={k:v for k,v in source.items() if k in ("drawingId","origin","handles","groups","geometry","persistent",
                "guidePorts","paths","anchorPoints","anchorPoint","rooms","invert")}
            link=dict(source=detail,revision=request["rev"],key=key,
                      objects=active_objects(source,result,kind),shape=source_shape(result,kind),
                      digest=result["digest"],medium=kind,component=result.get("topology",{}).get("component",0))
        owner=source.get("drawingId","") if key else ""
        entry=eng.make(kind,model,result)
        return owner,source.get("drawing","") if key else "",entry,link

    def targets(self,app,request):
        owner,drawing,entry,link=self.offer(app,request)
        with self.db() as db:
            rows=index_rows(db,owner)
            for row in rows:
                rec=current(db,row["id"])
                row["items"]=[{k:i[k] for k in ("id",*eng.PROPS)} for i in rec["data"]["items"] if
                              i["medium"]==entry["medium"]]
                row["match"]=self.match(rec,link)
        return dict(rows=rows,drawing=drawing,medium=entry["medium"],label=entry["label"],role=entry["role"],
                    material=entry["material"],bound=bool(owner))

    @staticmethod
    def match(rec,link):
        if link:
            for k,old in rec["links"].items():
                if old["medium"]!=link["medium"]:
                    continue
                if old["key"]==link["key"] and old["component"]==link["component"]:
                    return k
                if old["objects"] and old["objects"]==link["objects"]:
                    return k
                if (not old["objects"] or not link["objects"]) and old["shape"]==link["shape"] and (
                        set(old["source"]["handles"]) & set(link["source"]["handles"])):
                    return k
        return None

    def attach(self,app,raw):
        request=raw.get("calculation")
        if not isinstance(request,dict):
            raise ValueError("Откройте расчёт повторно.")
        owner,drawing,entry,link=self.offer(app,request)
        before=None
        if raw.get("id"):
            with self.db() as db:
                rec=read_checked(db,raw)
                before=assess(rec,db)
            if owner!=rec["owner"]:
                raise ValueError("Объединяйте расчёты одного чертежа. Для независимой модели откройте копии JSON.")
        else:
            rec=new_record(eng.empty(raw.get("title")),"Создание",owner,drawing)
        target=raw.get("replace") or None
        match=self.match(rec,link)
        if match and target!=match:
            raise ValueError("Эти оси уже в модели. Обновите существующую систему.")
        if link:
            for k,old in rec["links"].items():
                if k!=target and old["medium"]==link["medium"] and set(old["objects"]) & set(link["objects"]):
                    raise ValueError(f"Часть объектов уже учтена в {k}. Проверьте состав выделения.")
        if target:
            old=eng.find(rec["data"],target)
            if old["medium"]!=entry["medium"] or link and target!=match:
                raise ValueError("Для другого набора осей добавьте отдельную систему.")
            eng.inherit(old,entry)
        props=n.mapping(raw.get("props",{}),eng.PROPS)
        entry.update(eng.options({**{k:entry[k] for k in eng.PROPS},**props},entry["medium"]))
        key=eng.add(rec["data"],entry,target)
        if link:
            rec["links"][key]=link
        rec["action"]=("Обновление " if target else "Добавление ")+key+" · "+entry["label"]
        return rec,before,[key] if link else []


    def change(self,raw):
        action=raw.get("operation")
        if action=="create":
            return new_record(eng.empty(raw.get("title")),"Создание"),None,[]
        if action=="example":
            return new_record(eng.example(languages.translator(self.storage)),"Учебный пример"),None,[]
        if action=="import":
            data=raw.get("data")
            encode(data)
            eng.check_data(data)
            # Always create an independent, offline copy. No paths or prior revisions are read.
            return new_record(data,"Из файла CadStudio"),None,[]
        if action=="cadbereit":
            import cadbereit
            data=cadbereit.from_report(raw.get("data"),raw.get("routes"),raw.get("title"))
            return new_record(data,"Из отчёта CADBereit"),None,[]
        with self.db() as db:
            rec=read_checked(db,raw)
            before=assess(rec,db)
            if action=="restore":
                version=raw.get("version")
                if type(version) is not int or version>=rec["rev"]:
                    raise ValueError("Выберите предыдущую версию.")
                prior=current(db,raw["id"],rec["rev"],version)
                prior["action"]=f"Возврат к версии {version}"
                return prior,before,[]
        data=rec["data"]
        checked=[]
        if action=="sync":
            import cadbereit
            rec["data"],rec["changes"]=cadbereit.update_flows(data,raw.get("data"))
            rec["action"]="Расходы из CADBereit"
        elif action=="settings":
            data.update(title=raw.get("title"),clearance=raw.get("clearance"))
            rec["action"]="Параметры модели"
        elif action=="assign":
            data["assignments"]=raw.get("assignments")
            rec["action"]="Связи помещений"
        elif action=="air":
            room=eng.apply_air(data,raw.get("room"),raw.get("method"))
            rec["action"]="Воздухообмен · "+room["name"]
        elif action in ("edit","remove","refresh"):
            key=raw.get("key")
            entry=eng.find(data,key)
            if action=="edit":
                entry.update(eng.options(raw.get("props"),entry["medium"]))
                rec["action"]="Параметры "+key
            elif action=="remove":
                data["items"].remove(entry)
                eng.clear_links(data,key)
                rec["links"].pop(key,None)
                rec["action"]="Исключение "+key
            else:
                link=rec["links"].get(key)
                if not link:
                    raise ValueError("Для обновления добавьте расчёт из DWG.")
                with self.db() as db:
                    new=db.execute("SELECT rev,data FROM networks WHERE id=?",(link["key"],)).fetchone()
                if not new:
                    raise ValueError("Сохранённый расчёт отсутствует. Обновите систему в её разделе.")
                settings=active_settings(new[1],link)
                model=dict(entry["model"],settings=settings)
                result=eng.recalculate(dict(entry,model=model))
                updated=eng.make(entry["medium"],model,result)
                eng.inherit(entry,updated)
                eng.add(data,updated,key)
                link.update(revision=new[0],digest=result["digest"])
                checked=[key]
                rec["action"]="Обновление расчёта "+key
        else:
            raise ValueError("Выберите действие с моделью.")
        return rec,before,checked

    def preview(self,app,raw):
        rec,before,checked=(self.attach(app,raw) if raw.get("operation")=="add" else self.change(raw))
        encode(rec["data"])
        encode(rec["links"],2*LIMIT)
        verify_links(app,[rec["links"][k] for k in checked])
        with self.db() as db:
            view=assess(rec,db)
        if before and before["digest"]==view["digest"]:
            # Settings such as flow inputs or valve coefficients can change without altering a visible total.
            with self.db() as db:
                original=current(db,rec["id"],rec["rev"])
            if original["data"]==rec["data"] and original["links"]==rec["links"]:
                raise ValueError("Изменений нет.")
        def stats(value):
            if not value:
                return None
            return dict(systems=len(value["systems"]),conflicts=value["totalConflicts"],
                        materials=len(value["materials"]),remarks=len(value["issues"]),
                        assignments=len(value["assignments"]),**value["total"])
        if before and raw.get("operation") in ("refresh","restore","add"):
            old={v["id"]:v for v in before["terminals"]}
            rec["changes"]=[dict(id=t["id"],name=t["name"],before=old[t["id"]]["flow"],
                after=t["flow"],unit="м³/ч" if t["medium"]=="air" else "л/с") for t in view["terminals"]
                if t["id"] in old and abs(t["flow"]-old[t["id"]]["flow"])>1e-7]
        ticket=secrets.token_urlsafe(24)
        watch=bool(checked and raw.get("operation")=="add" and cad.is_nano())
        selection=nano_pick.current() if watch else None
        with self.lock:
            self.pending[ticket]=(time.monotonic(),rec,view["digest"],checked,watch,selection)
            while len(self.pending)>12:
                self.pending.popitem(last=False)
        return dict(ticket=ticket,id=rec["id"],rev=rec["rev"],action=rec["action"],
                    before=stats(before),after=stats(view),title=view["title"],drawing=view["drawing"],
                    changes=rec.get("changes",[]),operation=raw.get("operation"),
                    labels=[r["id"]+" · "+r["label"] for r in view["systems"]])

    def commit(self,app,raw):
        token=raw.get("ticket")
        if not isinstance(token,str) or raw.get("confirm") is not True:
            raise ValueError("Подтвердите изменения после просмотра.")
        with self.lock:
            state=self.pending.pop(token,None)
        if not state or time.monotonic()-state[0]>600:
            raise Conflict("Предпросмотр устарел. Повторите проверку модели.")
        _,rec,digest,checked,watch,selection=state
        if watch and selection!=nano_pick.current():
            raise cad.CadError("Выделение изменилось. Нажмите «Считать DWG» перед добавлением.")
        verify_links(app,[rec["links"][k] for k in checked])
        with self.db() as db:
            if (any(not alive(db,rec["links"][k]) for k in checked) or
                    assess(rec,db)["digest"]!=digest):
                raise Conflict(STALE)
            write(db,rec)
        return self.inspect(rec["id"])

    def request(self,app,action,raw):
        if action=="list":
            with self.db() as db:
                return dict(rows=index_rows(db))
        if action=="open":
            return self.inspect(raw.get("id"))
        if action=="targets":
            return self.targets(app,raw)
        if action=="preview":
            return self.preview(app,raw)
        if action=="commit":
            return self.commit(app,raw)
        if action=="parse":
            import cadbereit
            return dict(rows=cadbereit.describe(raw.get("data")))
        with self.db() as db:
            rec=read_checked(db,raw)
            view=assess(rec,db)
        if raw.get("digest")!=view["digest"]:
            raise Conflict(STALE)
        if action=="copy":
            return rec["data"]
        if action=="part":
            item=eng.find(rec["data"],raw.get("key"))
            return dict(medium=item["medium"],model=item["model"])
        if action=="xlsx":
            return model_excel.report(view)
        if action in ("ap","ap-info"):
            import cadbereit
            if action=="ap-info":
                return cadbereit.adjustments(view)
            return cadbereit.source(view,sheets=raw.get("sheets") is True,
                                    confirmed=raw.get("confirm") is True).encode("utf-8")
        if action=="check":
            if not view["bound"]:
                raise ValueError("У локальной копии нет привязки к DWG.")
            verify_links(app,list(rec["links"].values()))
            return dict(count=len(rec["links"]),outdated=[s["id"] for s in view["systems"] if s["outdated"]])
        if action=="insert":
            if raw.get("confirm") is not True:
                raise ValueError("Проверьте параметры вставки.")
            @contextmanager
            def guard():
                with self.db() as db:
                    read_checked(db,raw)
                    if any(not alive(db,link) for link in rec["links"].values()):
                        raise Conflict(STALE)
                    yield
            return table(app,rec,view,n.number(raw.get("scale"),"Масштаб",.1,1000),guard)
        raise ValueError("Выберите действие с моделью.")
