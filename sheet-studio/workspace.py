"""Local CAD workspace. No user-supplied path, no project file changes."""
from contextlib import contextmanager, closing
import hashlib
import json
import ntpath
import re
import secrets
import sqlite3
import threading
import uuid

import autocad


@contextmanager
def database(root):
    # The standalone calculator and the palette can run in different processes.
    try:
        with closing(sqlite3.connect(root / "workspace.db", timeout=3)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS drafts (id TEXT PRIMARY KEY, rev INTEGER NOT NULL,"
                       " data TEXT NOT NULL, updated TEXT DEFAULT CURRENT_TIMESTAMP)")
            db.execute("CREATE TABLE IF NOT EXISTS titles (id TEXT PRIMARY KEY, label TEXT NOT NULL)")
            yield db
    except (OSError, sqlite3.Error) as error:
        raise ValueError("Нет доступа к локальным данным. Проверьте место на диске и повторите.") from error


def _variable(doc, name, default=None):
    try:
        return doc.GetVariable(name)
    except Exception:
        return default


def active_drawing():
    """Never bind two open drawings just because their base names match."""
    with autocad.document() as doc:
        hwnd = str(doc.HWND)
        title = str(doc.Name)
        path = str(getattr(doc, "FullName", "") or "")
        saved = bool(_variable(doc, "DWGTITLED", ntpath.isabs(path))) and ntpath.isabs(path)
        try:
            guid = uuid.UUID(str(_variable(doc, "FINGERPRINTGUID")))
            fingerprint = guid.hex if guid.int else ""
        except ValueError:
            fingerprint = ""
        if str(doc.Application.ActiveDocument.HWND) != hwnd:
            raise autocad.CadBusy("Активный чертёж изменился. Повторите.")
        return dict(document=hwnd, drawing=title,
                    path=ntpath.normcase(ntpath.normpath(path)) if saved else "", guid=fingerprint)


PROFILES = ("custom", "pdf", "dwg")
_APT_FIELDS = {"area": 14, "rooms": 2, "bath": 2, "wc": 2}
_SOURCE = re.compile(r"[0-9a-f]{64}")


def check_balance(data):
    """Accept incomplete numeric input. Only air_exchange.preview computes results."""
    invalid = "Проверьте данные расчёта воздухообмена."
    if (not isinstance(data, dict) or set(data) != {"sets", "profile"}
            or data["profile"] not in PROFILES or not isinstance(data["sets"], dict)
            or set(data["sets"]) != set(PROFILES)):
        raise ValueError(invalid)
    for value in data["sets"].values():
        if not isinstance(value, dict) or set(value) != {"index", "floors", "rows"}:
            raise ValueError(invalid)
        rows = value["rows"]
        if (not isinstance(rows, list) or not 1 <= len(rows) <= 100
                or type(value["index"]) is not int or not 0 <= value["index"] < len(rows)
                or not isinstance(value["floors"], str) or len(value["floors"]) > 3):
            raise ValueError(invalid)
        for row in rows:
            if (not isinstance(row, dict) or set(row) - {"type","boost","sources","stove", *_APT_FIELDS}
                    or any(not isinstance(row.get(k), str) or len(row[k]) > n for k, n in _APT_FIELDS.items())
                    or row.get("type", "") not in ("", "1А","2А","3А","1Б","2Б","3Б")
                    or type(row.get("boost")) is not bool or row.get("stove") not in ("gas", "electric")
                    or not isinstance(row.get("sources"), list) or len(row["sources"]) > 30
                    or any(not isinstance(key, str) or not _SOURCE.fullmatch(key) for key in row["sources"])):
                raise ValueError(invalid)
    return data


class Conflict(ValueError):
    pass


class Workspace:
    """Issue opaque, session-scoped handles to drafts. Old tabs save to their own file."""
    def __init__(self, storage):
        self.storage = storage
        self.lock = threading.RLock()
        self.bindings = {}
        self.session = secrets.token_hex(16)

    def favorites(self, allowed, change=None):
        """One command per transaction. Never execute commands read from user data."""
        with database(self.storage.path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS favorites (command TEXT PRIMARY KEY)")
            if change is not None:
                if (not isinstance(change, dict) or set(change) != {"command", "active"}
                        or not isinstance(change["command"], str) or change["command"] not in allowed
                        or type(change["active"]) is not bool):
                    raise ValueError("Выберите команду из списка.")
                if change["active"]:
                    db.execute("INSERT OR IGNORE INTO favorites VALUES (?)", (change["command"],))
                else:
                    db.execute("DELETE FROM favorites WHERE command=?", (change["command"],))
            return [item for item, in db.execute("SELECT command FROM favorites ORDER BY rowid")
                    if item in allowed]

    def identity(self, ref):
        if not ref:
            return "manual"
        if ref["path"]:
            source = ["dwg", ref["path"], ref["guid"]]
        elif ref["guid"]:
            source = ["new", ref["guid"]]
        else:
            source = ["window", self.session, ref["document"], ref["drawing"]]
        return hashlib.sha256(json.dumps(source, ensure_ascii=False).encode()).hexdigest()

    def _slot(self, token):
        if not isinstance(token, str) or token not in self.bindings:
            raise ValueError("Откройте расчёт заново.")
        return self.bindings[token]

    def _get(self, db, key):
        row = db.execute("SELECT rev,data FROM drafts WHERE id=?", (key,)).fetchone()
        if not row:
            return 0, None
        try:
            return row[0], check_balance(json.loads(row[1]))
        except (ValueError, RecursionError) as error:
            raise ValueError("Не удалось прочитать расчёт. Исходная запись сохранена.") from error

    def _write(self, db, key, ref, rev, data):
        label = ref["drawing"] if ref else ""
        if ref and ref["path"]:
            folder = ntpath.basename(ntpath.dirname(ref["path"]))
            if folder:
                label = folder + " / " + label
        db.execute("INSERT OR REPLACE INTO drafts(id,rev,data) VALUES(?,?,?)",
                   (key, rev, json.dumps(data, ensure_ascii=False, separators=(",", ":"))))
        db.execute("INSERT OR REPLACE INTO titles(id,label) VALUES(?,?)", (key, label))

    def recent(self, token, source=None):
        """Only list prior calculator drafts from the same Windows profile."""
        with self.lock:
            target, _ = self._slot(token)
            with database(self.storage.path) as db:
                rows = db.execute("SELECT id,label,datetime(updated,'localtime') FROM drafts JOIN titles USING(id)"
                                  " WHERE id != ? ORDER BY updated DESC LIMIT 50", (target,)).fetchall()
                if source is None:
                    return [{"id": k, "name": label, "time": stamp} for k, label, stamp in rows]
                if not any(k == source for k, _, _ in rows):
                    raise ValueError("Откройте расчёт заново.")
                _, data = self._get(db, source)
                for profile in data["sets"].values():
                    for row in profile["rows"]:
                        row["sources"] = []  # Handle identities are local to the original drawing.
                return {"data": data}

    def open(self, ref, previous=None):
        with self.lock:
            key = self.identity(ref)
            before = self._slot(previous) if previous is not None else None
            token = next((t for t, binding in self.bindings.items() if binding == (key, ref)), None)
            if token is None:
                token = secrets.token_urlsafe(24)
                self.bindings[token] = key, ref
            with database(self.storage.path) as db:
                rev, data = self._get(db, key)
                # First save / Save As. Only inherit from the same live document, never
                # from a similarly named file or over a calculation already at destination.
                if not rev and ref and ref["path"] and ref["guid"]:
                    candidate = self.identity(dict(ref, path=""))
                    if before and before[1] and before[0] != key:
                        old_key, old = before
                        if ref["guid"] == old["guid"] and ref["document"] == old["document"]:
                            candidate = old_key
                    rev, data = self._get(db, candidate)
                    if data is not None:
                        self._write(db, key, ref, rev, data)
            return dict(binding=token, revision=rev, data=data,
                        document=ref["document"] if ref else None,
                        drawing=ref["drawing"] if ref else "", temporary=bool(ref and not ref["path"]))

    def save(self, request):
        with self.lock:
            key, ref = self._slot(request.get("binding"))
            data = check_balance(request.get("data"))
            rev = request.get("revision")
            if type(rev) is not int or rev < 0:
                raise ValueError("Откройте расчёт заново.")
            with database(self.storage.path) as db:
                current, existing = self._get(db, key)
                if data == existing:
                    return {"revision": current}
                if current != rev:
                    raise Conflict("Расчёт изменён в другом окне. Сохраните CSV перед загрузкой.")
                self._write(db, key, ref, rev+1, data)
                return {"revision": rev + 1}

    def area(self, request, capture):
        with self.lock:
            key, ref = self._slot(request.get("binding"))
        if not ref or request.get("document") != ref["document"] or key != self.identity(active_drawing()):
            raise ValueError("В расчёте есть комнаты другого DWG.")
        result = capture(ref["document"])
        handles = sorted(str(h).upper() for h in result["handles"])
        return dict(result, source=hashlib.sha256(json.dumps(handles).encode()).hexdigest())
