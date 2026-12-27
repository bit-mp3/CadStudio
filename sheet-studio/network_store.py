"""Per-DWG network sessions. Only server-captured handles may drive a drawing write."""
from collections import OrderedDict
from contextlib import contextmanager
import json
import secrets
import threading

import autocad
import network_cad
import network_model as model
from workspace import database, Conflict


FORMAT = "CadStudio.Network.1"


def _key(source, medium):
    if source.get("origin") not in ("selection","last"):
        return None
    paths,anchors = model.source_data(source)
    return model.digest([source["drawingId"],sorted(source["handles"]),
                         sorted(min(p,p[::-1]) for p in paths),sorted(anchors),
                         model.guide_ports(source,anchors),medium])


def _encode(data):
    try:
        value = json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(",",":"))
        if len(value.encode("utf-8"))>300_000:
            raise ValueError()
        return value
    except (ValueError,TypeError,RecursionError) as error:
        raise ValueError("Проверьте размер и формат параметров сети.") from error


def _init(db):
    db.execute("CREATE TABLE IF NOT EXISTS networks(id TEXT PRIMARY KEY, rev INTEGER NOT NULL,"
               " data TEXT NOT NULL, updated TEXT DEFAULT CURRENT_TIMESTAMP)")


class Networks:
    def __init__(self,storage):
        self.storage = storage
        self.lock = threading.Lock()
        self.slots = OrderedDict()

    def open(self,app,raw):
        mode = raw.get("origin","example")
        settings = {}
        medium = raw.get("medium","air")
        if medium!="air":
            raise ValueError("Выберите сеть вентиляции.")
        if mode == "example":
            source = {"origin":"example","example":raw.get("example","network")}
        elif mode == "manual":
            data = raw.get("model")
            if not isinstance(data,dict) or data.get("format") != FORMAT:
                raise ValueError("Нужен файл сети CadStudio.")
            source = dict(origin="manual",paths=data.get("paths"),anchorPoints=data.get("anchors"),
                          guidePorts=data.get("guidePorts",[]))
            settings = data.get("settings")
            _encode(data)
        elif mode == "selection":
            source = app.read_cad(lambda:network_cad.capture(raw,app.key),timeout=0)
        else:
            raise ValueError("Выберите пример или выделите сеть в модели.")
        rev = 0
        key = _key(source,medium)
        if key:
            with database(self.storage.path) as db:
                _init(db)
                saved = db.execute("SELECT rev,data FROM networks WHERE id=?",(key,)).fetchone()
            if saved:
                rev = saved[0]
                settings = json.loads(saved[1])
        result = model.solve(source,settings)
        token = secrets.token_urlsafe(24)
        with self.lock:
            self.slots[token] = (key,source,medium)
            while len(self.slots)>64:
                self.slots.popitem(last=False)
        return dict(token=token,rev=rev,settings=settings,result=result,origin=mode,
                    drawing=source.get("drawing",""),bound=bool(key),restored=bool(rev))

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

    def request(self,app,action,raw):
        if action=="open":
            return self.open(app,raw)
        key,source,medium=self.slot(raw)
        settings=raw.get("settings")
        if not isinstance(settings,dict) or settings.get("medium","air")!=medium:
            raise ValueError("Проверьте тип сети и параметры.")
        result=model.solve(source,settings)
        if action=="solve":
            rev=self.save(key,raw,settings) if raw.get("save") is True else raw.get("rev")
            return dict(rev=rev,result=result)
        if raw.get("digest")!=result["digest"]:
            raise autocad.CadError("Расчёт изменился. Проверьте таблицу ещё раз.")
        if action=="xlsx":
            return network_cad.export(result,raw.get("kind"))
        if action=="copy":
            paths,anchors=model.source_data(source)
            data = dict(format=FORMAT,paths=paths,anchors=anchors,settings=settings)
            if source.get("guidePorts"):
                data["guidePorts"]=source["guidePorts"]
            return data
        if action=="insert":
            if not key:
                raise autocad.CadError("Для вставки выберите оси в DWG.")
            guard = lambda:self.current(key,raw,settings)
            return app.read_cad(lambda:network_cad.insert(source,app.key,result,raw,guard),timeout=0)
        raise ValueError("Действие отсутствует.")
