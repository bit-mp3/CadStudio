"""Per-DWG network sessions. Only server-captured handles may drive a drawing write."""
from collections import OrderedDict
from contextlib import contextmanager
import json
import secrets
import threading

import autocad
import languages
import nano_pick
import network_cad
import network_model as model
import pipe_model
import service_cad
import service_excel
import heat_model
import heat_cad
import heat_excel
from workspace import database, Conflict


FORMAT = "CadStudio.Network.1"
MEDIA=("air","water","drain","heat")


def _key(source, medium):
    if source.get("origin") not in ("selection","last"):
        return None
    if medium=="heat":
        return model.digest([medium,source["drawingId"],source["groups"],source["rooms"]])
    paths,anchors = model.source_data(source)
    if medium!="air":
        return model.digest([source["drawingId"],sorted(source["axes"]),
                             sorted(min(p,p[::-1]) for p in paths),bool(source.get("invert")),medium])
    return model.digest([source["drawingId"],sorted(source["handles"]),
                         sorted(min(p,p[::-1]) for p in paths),sorted(anchors),
                         model.guide_ports(source,anchors),medium])


def _solve(source,settings,medium):
    if medium=="heat":
        return heat_model.solve(source,settings)
    if medium=="air":
        return model.solve(source,settings)
    return pipe_model.solve(source,settings,medium)


def default_labels(medium,settings,tr):
    """Translate built-in names before applying user edits or DWG markers."""
    if medium=="heat":
        for key in ("system","model"):
            settings[key]=tr(settings[key])
        for room in settings["rooms"]:
            room["name"]=tr(room["name"])
    elif medium in pipe_model.SYSTEMS:
        for key in ("riser","material"):
            settings[key]=tr(settings[key])


def _views(result,storage):
    if result["medium"] in ("air","heat"):
        return {}
    return dict(views=pipe_model.previews(result,languages.translator(storage)))


def _encode(data):
    try:
        value = json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(",",":"))
        if len(value.encode("utf-8"))>300_000:
            raise ValueError()
        return value
    except (ValueError,TypeError,RecursionError) as error:
        raise ValueError("Проверьте размер и формат параметров сети.") from error


def portable(source,settings,medium):
    """Data only. Excludes DWG handles, file paths, access tickets and computed results."""
    if medium=="heat":
        data=dict(format=heat_cad.FORMAT,rooms=source["rooms"],settings=settings)
    else:
        paths,anchors=model.source_data(source if medium=="air" else dict(source,origin="manual"))
        data=dict(format=FORMAT,paths=paths,anchors=anchors,settings=settings)
        if medium!="air":
            data["medium"]=medium
            if source.get("invert"):
                data["invert"]=True
        if source.get("guidePorts"):
            data["guidePorts"]=source["guidePorts"]
    _encode(data)
    return data


def from_copy(data,medium):
    _encode(data)
    if medium=="heat":
        return heat_cad.start(None,dict(origin="manual",model=data))
    if medium not in MEDIA or not isinstance(data,dict) or data.get("format")!=FORMAT:
        raise ValueError("Нужен файл сети CadStudio.")
    model.mapping(data,("format","medium","paths","anchors","guidePorts","invert","settings"))
    if data.get("medium","air")!=medium or medium!="air" and data.get("guidePorts"):
        raise ValueError("Откройте копию в соответствующем разделе CadStudio.")
    source=dict(origin="manual",paths=data.get("paths"),anchorPoints=data.get("anchors"),
                guidePorts=data.get("guidePorts",[]))
    if "invert" in data:
        if medium!="drain" or type(data["invert"]) is not bool:
            raise ValueError("Проверьте тип отметок в файле.")
        source["invert"]=data["invert"]
    return source,data.get("settings")


def _init(db):
    db.execute("CREATE TABLE IF NOT EXISTS networks(id TEXT PRIMARY KEY, rev INTEGER NOT NULL,"
               " data TEXT NOT NULL, updated TEXT DEFAULT CURRENT_TIMESTAMP)")


def _recovery(db):
    db.execute("CREATE TABLE IF NOT EXISTS network_recovery(seq INTEGER PRIMARY KEY AUTOINCREMENT,"
               " id TEXT UNIQUE, medium TEXT NOT NULL, name TEXT NOT NULL, data TEXT NOT NULL,"
               " updated TEXT DEFAULT CURRENT_TIMESTAMP)")


class Networks:
    def __init__(self,storage):
        self.storage = storage
        self.lock = threading.Lock()
        self.slots = OrderedDict()

    def open(self,app,raw):
        mode = raw.get("origin","example")
        settings = {}
        medium = raw.get("medium","air")
        if not isinstance(medium,str) or medium not in ("air","heat",*pipe_model.SYSTEMS):
            raise ValueError("Выберите тип сети.")
        pipes = medium in pipe_model.SYSTEMS
        if mode=="manual":
            source,settings=from_copy(raw.get("model"),medium)
        elif medium=="heat":
            source,settings=heat_cad.start(app,raw)
        elif mode == "example":
            if pipes:
                source=pipe_model.example(medium)
                settings=pipe_model.start(medium,source)
            else:
                source = {"origin":"example","example":raw.get("example","network")}
        elif mode == "selection":
            adapter = service_cad if pipes else network_cad
            source = app.read_cad(lambda:adapter.capture(raw,app.key),timeout=0)
            if pipes:
                settings=pipe_model.start(medium,source)
                default_labels(medium,settings,languages.translator(self.storage))
                settings=service_cad.marker_settings(source,settings,pipe_model.SYSTEMS[medium])
        else:
            raise ValueError("Выберите пример или выделите сеть в модели.")
        if mode=="example":
            default_labels(medium,settings,languages.translator(self.storage))
        rev = 0
        key = _key(source,medium)
        if key and autocad.is_nano():
            source["_selection"]=nano_pick.current()
        if key:
            with database(self.storage.path) as db:
                _init(db)
                saved = db.execute("SELECT rev,data FROM networks WHERE id=?",(key,)).fetchone()
            if saved:
                rev = saved[0]
                settings = json.loads(saved[1])
        result = _solve(source,settings,medium)
        extra = _views(result,self.storage)
        if medium=="heat" and rev and "measurement" in source:
            extra["measurement"]=source["measurement"]
        if pipes:
            extra.update(defaults=pipe_model.defaults(medium,source),fixtures=pipe_model.FIXTURES,
                         systems=pipe_model.SYSTEMS[medium],markers=bool(source.get("markers")))
        token = secrets.token_urlsafe(24)
        with self.lock:
            self.slots[token] = (key,source,medium)
            while len(self.slots)>64:
                self.slots.popitem(last=False)
        return dict(token=token,rev=rev,settings=settings,result=result,origin=mode,
                    drawing=source.get("drawing",""),bound=bool(key),restored=bool(rev),**extra)

    def slot(self,raw):
        token=raw.get("token")
        with self.lock:
            if not isinstance(token,str) or token not in self.slots:
                raise ValueError("Сеанс устарел. Откройте расчёт повторно.")
            self.slots.move_to_end(token)
            return self.slots[token]

    def save(self,key,raw,settings):
        rev = raw.get("rev")
        if type(rev) is not int or rev<0 or rev>10**12:
            raise ValueError("Проверьте версию расчёта.")
        if not key:
            return rev
        data = _encode(settings)
        with database(self.storage.path) as db:
            _init(db)
            old = db.execute("SELECT rev,data FROM networks WHERE id=?",(key,)).fetchone()
            if (old[0] if old else 0) != rev:
                raise Conflict("Сеть сохранена в другом окне. Скачайте свою копию и перечитайте оси.")
            if old and old[1]==data:
                return rev
            db.execute("INSERT OR REPLACE INTO networks(id,rev,data) VALUES(?,?,?)",(key,rev+1,data))
        return rev+1

    @contextmanager
    def current(self,key,raw,settings):
        rev = raw.get("rev")
        with database(self.storage.path) as db:
            _init(db)
            saved = db.execute("SELECT rev,data FROM networks WHERE id=?",(key,)).fetchone()
            if (type(rev) is not int or (saved[0] if saved else 0)!=rev or
                    (saved and json.loads(saved[1])!=settings)):
                raise Conflict("Расчёт изменён. Сохраните свою копию и перечитайте оси перед вставкой.")
            yield

    def remember(self,token,medium,name,data):
        # A draft per window. A concurrent editor cannot replace this window's recovery data.
        with database(self.storage.path) as db:
            _recovery(db)
            db.execute("INSERT OR REPLACE INTO network_recovery(id,medium,name,data) VALUES(?,?,?,?)",
                       (model.digest(token),medium,name,_encode(data)))
            db.execute("DELETE FROM network_recovery WHERE medium=? AND seq NOT IN "
                       "(SELECT seq FROM network_recovery WHERE medium=? ORDER BY seq DESC LIMIT 15)",
                       (medium,medium))

    def recent(self,raw):
        medium=raw.get("medium")
        if medium not in MEDIA:
            raise ValueError("Выберите раздел.")
        with database(self.storage.path) as db:
            _recovery(db)
            if "id" not in raw:
                return {"rows":[dict(id=i,name=n,updated=t) for i,n,t in db.execute(
                    "SELECT seq,name,updated FROM network_recovery WHERE medium=? ORDER BY seq DESC LIMIT 15",
                    (medium,))]}
            key=raw["id"]
            if type(key) is not int or not 0<key<2**63:
                raise ValueError("Выберите сохранённую копию.")
            row=db.execute("SELECT data FROM network_recovery WHERE medium=? AND seq=?",(medium,key)).fetchone()
            if not row:
                raise ValueError("Копия устарела. Обновите список.")
            return dict(model=json.loads(row[0]))

    def request(self,app,action,raw):
        if action=="recent":
            return self.recent(raw)
        if action=="open":
            return self.open(app,raw)
        key,source,medium=self.slot(raw)
        settings=raw.get("settings")
        if not isinstance(settings,dict) or settings.get("medium",medium)!=medium:
            raise ValueError("Проверьте тип сети и параметры.")
        refit=raw.get("refit")
        if refit is not None:
            if action!="solve" or medium!="heat":
                raise ValueError("Обновить обмер можно только при расчёте отопления.")
            settings=heat_model.refit(source,settings,refit)
        result=_solve(source,settings,medium)
        if action=="solve":
            extra=_views(result,self.storage)
            if refit is not None:
                extra["settings"]=settings
            saved=bool(key) and raw.get("save") is True
            rev=self.save(key,raw,settings) if raw.get("save") is True else raw.get("rev")
            if not saved and raw.get("recover") is True:
                self.remember(raw["token"],medium,result["system"],portable(source,settings,medium))
                extra["recovered"]=True
            return dict(rev=rev,result=result,**extra)
        if raw.get("digest")!=result["digest"]:
            raise autocad.CadError("Расчёт изменился. Проверьте таблицу ещё раз.")
        if action=="xlsx":
            if medium=="heat":
                return heat_excel.report(result,raw.get("kind"))
            if medium!="air":
                return service_excel.report(result,raw.get("kind"))
            return network_cad.export(result,raw.get("kind"))
        if action=="copy":
            return portable(source,settings,medium)
        if action=="insert":
            if not key:
                raise autocad.CadError("Для вставки выберите оси в DWG.")
            if autocad.is_nano() and source.get("_selection")!=nano_pick.current():
                raise autocad.CadError("Выделение изменилось. Нажмите «Считать DWG» перед вставкой.")
            guard = lambda:self.current(key,raw,settings)
            adapter = {"air":network_cad,"heat":heat_cad}.get(medium,service_cad)
            return app.read_cad(lambda:adapter.insert(source,app.key,result,raw,guard),timeout=0)
        raise ValueError("Действие отсутствует.")
