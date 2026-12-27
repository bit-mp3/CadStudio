"""Local Windows application for editing and placing AutoCAD title blocks."""

import argparse
import copy
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen
import webbrowser

import autocad
from gost_font import drawing_context
import geometry_tools
import ventilation
import vent_commands
import vent_blocks
import vent_import
import vent_review
import languages
import vent_axon
import room_area
import air_exchange
import workspace
import sheet_plot
import sheet_release
import network_store
import model_store
import nano_pick
from drawing import TERMS, REGIONS, ANSI_PAPER
from stamp import FIELDS, GOST_EXTENDED, ISO_PAPER, PAPER, new_stamp, validate
from stamp_forms import FORM_FIELDS, FORM_FIELD_LABELS, FORM_LABELS, FORM_PEOPLE, FORM_REVISIONS, form_geometry


ROOT = Path(__file__).parent
ASSETS = {"/drawing.js": ("drawing.js", "text/javascript"), "/style.css": ("style.css", "text/css"), "/app.js": ("app.js", "text/javascript")}
ASSETS.update({"/language.js":("language.js","text/javascript"),"/language.css":("language.css","text/css"),
               "/vent-window.js":("vent-window.js","text/javascript"),
               "/vent-check.js":("vent-check.js","text/javascript"),"/vent-check.css":("vent-check.css","text/css"),
               "/room-area.js":("room-area.js","text/javascript"),"/room-area.css":("room-area.css","text/css")})
VENT_AXON_ENABLED = True
VENT_SCRIPTS = (("vent-axon",) if VENT_AXON_ENABLED else ()) + ("air-exchange", "vent-blocks", "ventilation")
HYBRID = ("hybrid", "hybrid-templates", "hybrid-sheets", "release", *VENT_SCRIPTS)
for section in HYBRID:
    for extension, mime in (("js", "text/javascript"), ("css", "text/css")):
        filename = f"{section}.{extension}"
        ASSETS["/" + filename] = (filename, mime)
MAX_POST = 100_000
COMMANDS = ROOT / "AutoCAD/commands.json"
UTILITIES = {"check": (560,760), "room": (540,730), "node": (460,785), "route": (468,790),
             "label": (472,806), "size": (456,652), "balance": (516,818)}
if VENT_AXON_ENABLED:
    UTILITIES["axon"] = (974,726)
UTILITIES["network"] = (1080,770)
UTILITIES["model"] = (1180,820)
ASSETS["/model-scene.js"]=("model-scene.js","text/javascript")
for name in ("model","model-add"):
    ASSETS.update({f"/{name}.js":(name+".js","text/javascript"),f"/{name}.css":(name+".css","text/css")})
SERVICES={"water":"Водоснабжение","drain":"Канализация","heat":"Отопление"}
UTILITIES.update({name:(1130,810) for name in SERVICES})
ASSETS.update({"/services.js":("services.js","text/javascript"),"/services.css":("services.css","text/css")})
ASSETS.update({"/heat.js":("heat.js","text/javascript"),"/heat.css":("heat.css","text/css")})
ASSETS.update({"/network.js":("network.js","text/javascript"),"/network.css":("network.css","text/css")})
ASSETS.update({"/nano.js":("nano.js","text/javascript"),"/nano.css":("nano.css","text/css")})

NANO_COMMANDS=geometry_tools.EDIT_TOOLS|geometry_tools.MEASURE_TOOLS|{
    "CSTSHEETFRAME","CSTSHEETSTAMP","CADSTUDIOBOOK","CSTSHEETNUMBER","CSTSHEETBOOK"}
NANO_TOOLS={"check","room","size","balance","axon","network","water","drain","heat","model","route","node","label"}
NANO_EXCLUDED={"/api/command","/api/cad/cancel","/api/window/pin","/api/ventilation/block-import"}


def enabled_tool(name):
    return name in UTILITIES and (not autocad.is_nano() or name in NANO_TOOLS)


def catalog():
    rows=json.loads(COMMANDS.read_text(encoding="utf-8-sig"))
    return [row for row in rows if row["command"]!="CADSTUDIOOPEN"
            and (not autocad.is_nano() or row["command"] in NANO_COMMANDS)]


def host_page(html):
    if autocad.is_nano():
        names=" ".join(sorted(NANO_TOOLS))
        html=html.replace("<head>",f'<head><meta name="nano-tools" content="{names}">'
                                  '<script defer src="/nano.js"></script>',1)
        html=html.replace("</head>",'<link rel="stylesheet" href="/nano.css"></head>',1)
    return html.encode()


def favorite_keys():
    return {row["command"] for row in catalog()} | {"duct:" + name for name in UTILITIES if enabled_tool(name)}


def utility_page(key, tool):
    if tool not in UTILITIES:
        tool = "node"
    title = {"check":"Проверка трасс","room":"Площадь комнаты","axon":"Аксонометрия"}.get(tool,"Вентиляция")
    if tool=="model":
        title="Инженерная модель"
        css,js,content=["network","model-add","model"],["model-add","model-scene","model"],'<main id="model-root"></main>'
    elif tool=="heat":
        title=SERVICES[tool]
        css,js,content=["network","services","heat"],["heat"],'<main id="network-root"></main>'
    elif tool in SERVICES:
        title=SERVICES[tool]
        css,js,content=["network","services"],["services"],'<main id="network-root"></main>'
    elif tool == "network":
        title = "Аэродинамика и спецификация"
        css, js, content = ["network"], ["network"], '<main id="network-root"></main>'
    elif tool == "check":
        css, js, content = ["vent-check"], ["vent-check"], '<main id="route-review"></main>'
    elif tool == "room":
        css, js, content = ["room-area"], ["room-area"], '<main id="room-root"></main>'
    else:
        css, js = reversed(VENT_SCRIPTS), VENT_SCRIPTS
        content = '<button id="open-vent">Открыть вентиляцию</button>'
    if tool in (*SERVICES,"network"):
        css.append("model-add")
        js.insert(0,"model-add")
    assets = "".join(f'<link rel="stylesheet" href="/{item}.css">' for item in ["style",*css,"language"])
    assets += "".join(f'<script defer src="/{item}.js"></script>' for item in ["language",*js,"vent-window"])
    return host_page(f'<!doctype html><html lang="ru"><head><meta charset="utf-8"><title>{title}</title>'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<meta name="local-token" content="{key}">{assets}</head>'
            f'<body class="vent-window">{content}</body></html>')


def utility_request(app, raw):
    """Only allow local tool names. Handoffs stay in memory and expire after a minute."""
    tool = raw.get("tool")
    if not isinstance(tool,str) or not enabled_tool(tool):
        raise ValueError("Выбери инструмент.")
    ticket = secrets.token_urlsafe(16)
    with app.cad_lock:
        now = time.monotonic()
        pending = {key:value for key,value in getattr(app,"handoffs",{}).items() if now-value[0]<60}
        if len(pending)>=12:
            raise ValueError("Слишком много открывающихся окон. Подожди минуту.")
        pending[ticket] = now, {"last":raw.get("last") if tool in ("axon","network","heat","model") else None,
                                "air": "supply" if raw.get("air")=="supply" else "exhaust"}
        app.handoffs = pending
    open_window(app.origin+"/utility?"+urlencode({"tool":tool,"ticket":ticket}))
    return {"opened":True}


class Storage:
    def __init__(self, path):
        self.path = path
        path.mkdir(parents=True, exist_ok=True)

    def read(self, name, default):
        try:
            return json.loads((self.path / f"{name}.json").read_text(encoding="utf-8"))
        except FileNotFoundError:
            return default

    def write(self, name, data):
        target = self.path / f"{name}.json"
        temporary = target.with_name(f"{target.name}.{secrets.token_hex(6)}.tmp")
        try:
            with temporary.open("x", encoding="utf-8") as file:
                json.dump(data, file, ensure_ascii=False, indent=2)
                file.flush()
                os.fsync(file.fileno())
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)


class Studio:
    def __init__(self, storage, origin):
        self.storage = storage
        self.language_store = storage
        self.workspace = workspace.Workspace(storage)
        self.print_jobs = sheet_plot.Jobs()
        self.networks = network_store.Networks(storage)
        self.models = model_store.Models(storage)
        self.nano_picks = nano_pick.Tickets()
        self.origin = origin
        self.host = urlsplit(origin).netloc
        self.key = secrets.token_urlsafe(32)
        self.lock = threading.RLock()
        self.cad_lock = threading.Lock()
        self.state = storage.read("stamp", {"stamp": new_stamp(), "revision": 0})
        self.state["stamp"] = validate(self.state["stamp"], self.state["stamp"]["id"])
        storage.write("stamp", self.state)

    def public_state(self, *, all_forms=False):
        with self.lock:
            stamp = copy.deepcopy(self.state["stamp"])
            return {
                **copy.deepcopy(self.state), **form_geometry(stamp), "fields": FIELDS,
                **({"drawing": {"terms": TERMS, "regions": REGIONS, "ui": languages.current(self.language_store)},
                    "geometries": {n: form_geometry({**stamp, "drawing_locale": "ru", "form": n})
                                   for n in (3, *FORM_LABELS)}}
                   if all_forms else {}),
                "placementContents": ["frame", "stamp", "frame_stamp"],
                "placementPdfSetup": True,
                "nextSheetFromPrevious": True,
                "chooseInheritedPeople": True,
                "cadCancel": not autocad.is_nano(), "cadHost": autocad.CAD_HOST,
                "papers": {"gost": PAPER, "iso": ISO_PAPER, "ansi": ANSI_PAPER, "extended": GOST_EXTENDED},
                "forms": {
                    "labels": {3: "Форма 3. Рабочие чертежи", **FORM_LABELS},
                    "fields": {3: list(FIELDS)[:8], **FORM_FIELDS}, "fieldLabels": FORM_FIELD_LABELS,
                    "people": {3: list(range(6)), **FORM_PEOPLE},
                    "revisions": {3: 4, **FORM_REVISIONS},
                },
            }

    def save(self, raw):
        with self.lock:
            current = self.state["stamp"]
            stamp = validate(raw, current["id"])
            if stamp != current:
                if raw.get("revision") != self.state["revision"]:
                    raise ValueError("Штамп изменился в другом окне. Обнови страницу перед редактированием.")
                pending = {**self.state, "stamp": stamp, "revision": self.state["revision"] + 1}
                try:
                    self.storage.write("stamp", pending)
                except OSError as error:
                    raise ValueError("Штамп не сохранён. Проверь свободное место и доступ к папке приложения.") from error
                self.state = pending
            return self.public_state()

    def read_cad(self, operation, *, timeout=-1):
        if not self.cad_lock.acquire(timeout=timeout):
            raise autocad.CadBusy("Дождись завершения текущей операции AutoCAD.")
        try:
            return operation()
        finally:
            self.cad_lock.release()

    def apply_people(self, raw, *, preview=False):
        handles, document = raw.get("handles"), raw.get("document")
        requested, fields = raw.get("stamp"), raw.get("fields", [])
        if (not isinstance(document, str) or not document.isascii() or not document.isdecimal()
                or not isinstance(handles, list) or not 1 <= len(handles) <= 500
                or any(not isinstance(h, str) or not h for h in handles)
                or len(set(handles)) != len(handles) or not isinstance(requested, dict)
                or not isinstance(fields, list) or any(k not in ("code", "object", "section", "organization", "stage")
                                                      for k in fields)):
            raise ValueError("Проверь выбранные листы и общие поля.")
        options = {}
        if preview or any(k in raw for k in ("columns", "skipEmpty", "review")):
            columns, skip = raw.get("columns"), raw.get("skipEmpty")
            if (not isinstance(columns, list) or not (columns or fields)
                    or any(not isinstance(k, str) or k not in autocad.SIGNER_COLUMNS for k in columns)
                    or len(set(columns)) != len(columns) or type(skip) is not bool):
                raise ValueError("Выберите графы для замены.")
            if preview:
                options["preview"] = True
            else:
                digest = raw.get("review")
                if not isinstance(digest, str) or len(digest) != 64:
                    raise ValueError("Сначала проверьте изменения.")
                options["review"] = digest
            options.update(columns=columns, skip_empty=skip)
        if "targets" in raw:
            targets = raw["targets"]
            if (not isinstance(targets, dict) or set(targets) != set(handles)
                    or any(not isinstance(row, dict) or set(row) != {"form", "stampHandle"}
                           or type(row["form"]) is not int or row["form"] not in (3, 4, 5, 7, 8)
                           or not isinstance(row["stampHandle"], str) or not row["stampHandle"].strip()
                           for row in targets.values())):
                raise ValueError("Обнови список штампов и выбери листы заново.")
            options["targets"] = targets

        def apply():
            with self.lock:
                current = self.state["stamp"]
                stamp = validate(requested, current["id"])
                if requested.get("id") != current["id"] or stamp != current:
                    raise ValueError("Данные штампа изменились. Проверь их перед повторной записью.")
            return autocad.bulk_people(handles, document, stamp, fields=fields, **options)
        return self.read_cad(apply, timeout=0)

    def apply_to_cad(self, raw):
        mode, content = raw.get("mode"), raw.get("content")
        page_setup = raw.get("pageSetup")
        inherit_previous = raw.get("inheritPrevious", False)
        inherit_people = raw.get("inheritPeople", True)
        if mode not in ("current", "new", "selected", "configured"):
            raise ValueError("Выбери действие для AutoCAD.")
        if content not in (None, "frame", "stamp", "frame_stamp"):
            raise ValueError("Выбери инструмент для AutoCAD.")
        if page_setup is not None and (page_setup != "pdf" or content not in autocad.FRAME_CONTENTS
                                       or mode not in ("current", "configured")):
            raise ValueError("PDF без полей настраивается при вставке рамки на текущий лист.")
        if type(inherit_previous) is not bool or type(inherit_people) is not bool or (not inherit_people and not inherit_previous):
            raise ValueError("Проверь настройку автозаполнения нового листа.")
        if inherit_previous and (mode != "new" or content != "frame_stamp"):
            raise ValueError("Автозаполнение доступно при создании нового листа с рамкой и штампом.")
        if not self.cad_lock.acquire(blocking=False):
            raise autocad.CadBusy("Дождись завершения текущей операции AutoCAD.")
        try:
            with self.lock:
                if "revision" in raw and raw["revision"] != self.state["revision"]:
                    raise ValueError("Штамп изменился в другом окне. Открой редактор заново и проверь данные.")
                stamp = copy.deepcopy(self.state["stamp"])
            if not isinstance(raw.get("document"), str):
                raise ValueError("Обнови текущий чертёж в редакторе.")
            result = autocad.apply(stamp, mode, raw.get("target"), raw["document"], content=content,
                                   page_setup=page_setup, inherit_previous=inherit_previous, inherit_people=inherit_people)
            with self.lock:
                if self.state.get("cad") != result:
                    pending = {**self.state, "cad": result}
                    try:
                        self.storage.write("stamp", pending)
                    except OSError:
                        # The drawing has already changed. Never suggest repeating the insertion.
                        return {**result, "warning": "Сведения о последней вставке не сохранены. Повторять вставку не нужно."}
                    self.state = pending
                return result
        finally:
            self.cad_lock.release()


class LocalApp(ThreadingHTTPServer):
    # Windows SO_REUSEADDR may allow two independent draft stores on one port.
    allow_reuse_address = os.name != "nt"
    daemon_threads = True
    app: Studio


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def respond(self, code, body, mime, *, sheet_count=None):
        self.send_response(code)
        self.send_header("Content-Type", mime + ("; charset=utf-8" if mime.startswith("text/") or mime == "application/json" else ""))
        if sheet_count is not None:
            self.send_header("X-Sheet-Count", str(sheet_count))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; style-src 'self'; script-src 'self'; "
                         "img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        # A WebView navigation can cancel an in-flight preview. Only ignore
        # disconnects on the response socket, never storage or CAD failures.
        try:
            self.end_headers()
            self.wfile.write(body)
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            self.close_connection = True

    def send_json(self, payload, code=200):
        if code>=400 and isinstance(payload,dict) and isinstance(payload.get("error"),str):
            payload=dict(payload,error=autocad.host_text(payload["error"]))
        self.respond(code, json.dumps(payload, ensure_ascii=False).encode(), "application/json")

    def allowed_host(self):
        return self.headers.get("Host", "") == self.server.app.host

    def authorized(self):
        origin = self.headers.get("Origin")
        return ((not origin or origin == self.server.app.origin)
                and secrets.compare_digest(self.headers.get("X-Local-Token", ""), self.server.app.key))

    def do_GET(self):
        if not self.allowed_host():
            return self.send_json({"error": "Используй локальный адрес приложения."}, 403)
        url = urlsplit(self.path)
        app = self.server.app
        if url.path == "/utility":
            from urllib.parse import parse_qs
            tool = parse_qs(url.query).get("tool",[""])[0]
            if not enabled_tool(tool):
                return self.send_json({},404)
            return self.respond(200,utility_page(app.key,tool),"text/html")
        if url.path == "/":
            page = (ROOT / "index.html").read_text(encoding="utf-8").replace("__LOCAL_TOKEN__", app.key)
            page = page.replace("<!--STAMP_ASSETS-->", "\n".join(
                f'<link rel="stylesheet" href="/{part}.css"><script defer src="/{part}.js"></script>'
                for part in HYBRID))
            return self.respond(200, host_page(page), "text/html")
        if url.path in ASSETS:
            name, mime = ASSETS[url.path]
            return self.respond(200, (ROOT / name).read_bytes(), mime)
        if url.path == "/health":
            return self.send_json({"app": "sheet-studio", "version": "3.0.0", "ownerPid": autocad.OWNER_PID, "paperRepair": True, "placementPdfSetup": True,
                                   "newViewportNoPlot": True, "gostAutoFit": True, "frameStamp": True,
                                   "nextSheetFromPrevious": True, "cadCancel": not autocad.is_nano(), "stampRibbon": not autocad.is_nano(),
                                   "cadHost":autocad.CAD_HOST, "interactivePath":not autocad.is_nano(),
                                   "externalBlocks":not autocad.is_nano(),
                                   "ventilation": True, "ventBlocks": True, "ventCheck": True, "autoStampAnchor": True, "ventRoutes": True, "ventTgv": True,
                                   "ventRoundMarks": True, "ventAxon": VENT_AXON_ENABLED, "ventSystems":True, "roomArea":True,
                                   "ventGuides":True, "airExchange":True, "roomThermal":True})
        if url.path == "/favicon.ico":
            return self.respond(204, b"", "image/x-icon")
        if not self.authorized():
            return self.send_json({"error": "Открой редактор заново."}, 403)
        if url.path == "/api/language":
            from urllib.parse import parse_qs
            known = parse_qs(url.query, keep_blank_values=True).get("known", [None])[0]
            return self.send_json(languages.preference(app.language_store, known=known))
        if url.path == "/api/pulse":
            if hasattr(app,"last_seen"):
                app.last_seen = time.monotonic()
            return self.send_json({"ready":True})
        if url.path == "/api/state":
            return self.send_json(app.public_state(all_forms=True))
        if url.path == "/api/favorites":
            try:
                return self.send_json(app.workspace.favorites(favorite_keys()))
            except ValueError as error:
                return self.send_json({"error": str(error)}, 409)
        if url.path == "/api/commands":
            return self.send_json(catalog())
        if url.path == "/api/cad":
            try:
                return self.send_json(app.read_cad(autocad.status, timeout=0))
            except autocad.CadBusy as error:
                return self.send_json({"error": str(error), "code": "cad_busy"}, 409)
            except autocad.CadError as error:
                return self.send_json({"error": str(error)}, 409)
            except Exception:
                return self.send_json({"error": "Не удалось прочитать параметры текущего листа AutoCAD."}, 409)
        if url.path == "/api/book":
            try:
                return self.send_json(app.read_cad(autocad.book, timeout=0))
            except autocad.CadBusy as error:
                return self.send_json({"error": str(error), "code": "cad_busy"}, 409)
            except autocad.CadError as error:
                return self.send_json({"error": str(error)}, 409)
            except Exception:
                return self.send_json({"error": "Не удалось получить ведомость листов."}, 409)
        if url.path == "/api/stamp":
            try:
                return self.send_json(app.read_cad(autocad.read_stamp))
            except autocad.CadError as error:
                return self.send_json({"error": str(error)}, 409)
            except Exception:
                return self.send_json({"error": "Не удалось прочитать поля штампа на текущем листе."}, 409)
        return self.send_json({"error": "Страница не найдена."}, 404)

    def do_POST(self):
        if not self.allowed_host() or not self.authorized():
            return self.send_json({"error": "Открой редактор заново."}, 403)
        app = self.server.app
        # The standalone ventilation session has a language store, but no stamp store.
        stamp = getattr(app, "state", {}).get("stamp")
        if stamp is None and self.path in ("/api/room/insert", "/api/ventilation/draw"):
            code = languages.current(app.language_store) or "ru"
            stamp = {"drawing_locale": code, "drawing_profile": {"ru": "ru", "zh": "cn"}.get(code, "iso")}
        with drawing_context(stamp):
            if autocad.is_nano():
                if self.path in NANO_EXCLUDED:
                    return self.send_json({"error":"Эта команда недоступна в nanoCAD."},409)
                with app.nano_picks.use(self.headers.get("X-Cad-Selection")):
                    return self._post()
            return self._post()

    def _post(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            limit = 1_000_000 if self.path in ("/api/ventilation/balance-save", "/api/ventilation/balance-import") else MAX_POST
            if self.path in ("/api/release/import", "/api/release/preview"):
                limit = 3_500_000
            if self.path.startswith("/api/network/"):
                limit = 400_000
            if self.path.startswith("/api/model/"):
                limit = 5_000_000
            if not 0 < length <= limit:
                raise ValueError("Размер данных превышает допустимый.")
            try:
                raw = json.loads(self.rfile.read(length))
            except RecursionError as error:
                raise ValueError("Слишком много уровней вложенности в JSON.") from error
            if not isinstance(raw, dict):
                raise ValueError("Формат данных не распознан.")
            app = self.server.app
            if self.path == "/api/nano/select" and autocad.is_nano():
                selected=app.read_cad(lambda:nano_pick.on_screen(raw.get("document")),timeout=0)
                return self.send_json(app.nano_picks.add(selected))
            if self.path.startswith("/api/model/"):
                action=self.path[len("/api/model/"):]
                if action not in model_store.ACTIONS:
                    return self.send_json({"error":"Действие отсутствует."},404)
                try:
                    result=app.models.request(app,action,raw)
                except (ValueError,autocad.CadError,workspace.Conflict):
                    raise
                except Exception as error:
                    raise autocad.CadError("Проверьте состав модели и активный DWG.") from error
                if isinstance(result,bytes):
                    mime=("text/plain" if action=="ap" else
                          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                    return self.respond(200,result,mime)
                return self.send_json(result)
            if self.path.startswith("/api/network/"):
                try:
                    result = app.networks.request(app,self.path[len("/api/network/"):],raw)
                except (ValueError, autocad.CadError, workspace.Conflict):
                    raise
                except Exception as error:
                    raise autocad.CadError("Не удалось обработать сеть. Проверьте исходные оси и активный DWG.") from error
                if isinstance(result,bytes):
                    return self.respond(200,result,"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                return self.send_json(result)
            if self.path.startswith("/api/release/") and hasattr(app, "print_jobs"):
                action = self.path[len("/api/release/"):]
                if action in ("progress", "cancel", "accept"):
                    return self.send_json(app.print_jobs.control(app.storage, raw, action))
                try:
                    if action == "print":
                        result, mime, count = app.read_cad(lambda: app.print_jobs.run(app, raw), timeout=0)
                        return self.respond(200, result, mime, sheet_count=count)
                    result = app.read_cad(lambda: sheet_release.perform(app, action, raw), timeout=0)
                except (ValueError, autocad.CadError):
                    raise
                except Exception as error:
                    raise autocad.CadError("Не удалось выполнить операцию. Проверьте чертежи и обновите комплект.") from error
                if action == "export":
                    return self.respond(200, result, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                return self.send_json(result)
            if self.path == "/api/favorites":
                return self.send_json(app.workspace.favorites(favorite_keys(), raw))
            if self.path == "/api/language":
                try:
                    return self.send_json(languages.preference(app.language_store, raw))
                except OSError:
                    return self.send_json({"error": "Не удалось сохранить язык. Повторите попытку."}, 503)
            if self.path == "/api/window/utility":
                return self.send_json(utility_request(app,raw))
            if self.path == "/api/window/source":
                ticket = raw.get("ticket")
                if not isinstance(ticket,str):
                    raise ValueError("Открой инструмент заново.")
                with app.cad_lock:
                    stamp, opts = getattr(app,"handoffs",{}).pop(ticket,(0,{}))
                return self.send_json(opts if time.monotonic()-stamp < 60 else {})
            if self.path == "/api/room/read":
                return self.send_json(app.read_cad(lambda: room_area.capture(raw.get("document")),timeout=0))
            if self.path == "/api/ventilation/balance":
                return self.send_json(air_exchange.preview(raw))
            if self.path == "/api/ventilation/balance-open":
                ref = None
                if raw.get("manual") is not True:
                    try:
                        ref = app.read_cad(workspace.active_drawing, timeout=0)
                    except (autocad.CadError, autocad.CadBusy):
                        raise
                    except Exception as error:
                        raise ValueError("Не удалось прочитать параметры текущего листа AutoCAD.") from error
                return self.send_json(app.workspace.open(ref, raw.get("previous")))
            if self.path == "/api/ventilation/balance-recent":
                return self.send_json(app.workspace.recent(raw.get("binding"), raw.get("source")))
            if self.path == "/api/ventilation/balance-import":
                data = workspace.check_balance(raw.get("data"))
                for profile in data["sets"].values():
                    for row in profile["rows"]:
                        row["sources"] = []
                return self.send_json({"data": data})
            if self.path == "/api/ventilation/balance-save":
                return self.send_json(app.workspace.save(raw))
            if self.path == "/api/ventilation/living-area":
                if "binding" in raw:
                    return self.send_json(app.read_cad(lambda: app.workspace.area(raw, air_exchange.read_area), timeout=0))
                return self.send_json(app.read_cad(lambda: air_exchange.read_area(raw.get("document")),timeout=0))
            if self.path == "/api/room/preview":
                return self.send_json(room_area.preview(raw))
            if self.path == "/api/room/insert":
                return self.send_json(app.read_cad(lambda: room_area.insert(raw),timeout=0))
            if self.path == "/api/save":
                return self.send_json(app.save(raw))
            if self.path == "/api/place":
                return self.send_json(app.apply_to_cad(raw))
            if self.path == "/api/book/people/preview":
                return self.send_json(app.apply_people(raw, preview=True))
            if self.path == "/api/book/people":
                return self.send_json(app.apply_people(raw))
            if self.path == "/api/ventilation/check-layers":
                return self.send_json(app.read_cad(lambda: vent_review.layers(raw), timeout=0))
            if self.path == "/api/ventilation/check":
                return self.send_json(app.read_cad(lambda: vent_review.scan(app, raw), timeout=0))
            if self.path == "/api/ventilation/check-locate":
                return self.send_json(app.read_cad(lambda: vent_review.locate(app, raw), timeout=0))
            if self.path == "/api/ventilation/context":
                return self.send_json(app.read_cad(lambda: ventilation.context(raw.get("document"), preview=raw.get("preview") is True), timeout=0))
            if not VENT_AXON_ENABLED and self.path.startswith("/api/ventilation/axon-"):
                return self.send_json({"error":"Инструмент временно отключён."}, 404)
            if self.path == "/api/ventilation/axon-read":
                return self.send_json(app.read_cad(lambda: vent_axon.capture(raw.get("document")),timeout=0))
            if self.path == "/api/ventilation/axon-preview":
                return self.send_json(vent_axon.preview(raw))
            if self.path == "/api/ventilation/axon-insert":
                return self.send_json(app.read_cad(lambda: vent_axon.insert(raw),timeout=0))
            if self.path == "/api/ventilation/preview":
                return self.send_json(ventilation.preview(raw))
            if self.path == "/api/ventilation/designs":
                options = {k: raw[k] for k in ("kind", "style") if k in raw}
                return self.send_json({"designs": [vent_commands.symbol(dict(options, design=i)) for i in range(5)]})
            if self.path == "/api/ventilation/blocks":
                return self.send_json(app.read_cad(lambda: vent_blocks.listing(raw), timeout=0))
            if self.path == "/api/ventilation/block-preview":
                return self.send_json(app.read_cad(lambda: vent_blocks.preview(raw), timeout=0))
            if self.path == "/api/ventilation/block-insert":
                return self.send_json(app.read_cad(lambda: vent_blocks.insert(raw), timeout=0))
            if self.path == "/api/ventilation/block-import":
                return self.send_json(app.read_cad(lambda: vent_import.start(raw), timeout=0))
            if self.path == "/api/ventilation/symbol":
                return self.send_json(vent_commands.symbol(raw))
            if self.path == "/api/ventilation/start":
                return self.send_json(app.read_cad(lambda: vent_commands.start(raw), timeout=0))
            if self.path == "/api/ventilation/draw":
                return self.send_json(app.read_cad(lambda: ventilation.draw(raw), timeout=0))
            if self.path == "/api/cad/cancel":
                expected = raw.get("document")
                if expected is not None and (not isinstance(expected, str) or not expected.isascii()
                                             or not expected.isdecimal() or len(expected) > 20):
                    raise ValueError("Обнови текущий чертёж в редакторе.")
                return self.send_json(app.read_cad(lambda: autocad.cancel_command(expected), timeout=1.2))
            if self.path == "/api/selection":
                with app.cad_lock:
                    result = geometry_tools.inspect_selection(raw.get("document"))
                return self.send_json(result)
            if self.path == "/api/operation":
                if not isinstance(raw.get("options"), dict) or not isinstance(raw.get("document"), str):
                    raise ValueError("Считай выделение AutoCAD перед применением.")
                with app.cad_lock:
                    return self.send_json(geometry_tools.run(raw.get("command"), raw["options"], raw["document"]))
            if self.path == "/api/command":
                command = raw.get("command")
                commands = json.loads(COMMANDS.read_text(encoding="utf-8"))
                if command not in {item["command"] for item in commands if item["command"] != "CADSTUDIOOPEN"}:
                    raise ValueError("Команда не входит в набор приложения.")
                with app.cad_lock:
                    autocad.run_command(command, raw.get("document"))
                return self.send_json({"started": True})
            if self.path == "/api/book/renumber":
                handles, first = raw.get("handles"), raw.get("first")
                kind = raw.get("kind", "stamp")
                if (not isinstance(handles, list) or not handles or len(handles) > 500
                        or any(not isinstance(value, str) for value in handles) or type(first) is not int
                        or not 1 <= first <= 9999):
                    raise ValueError("Отметь листы и укажи начальный номер от 1 до 9999.")
                if kind not in ("stamp", "volume"):
                    raise ValueError("Выбери поле для нумерации.")
                if kind == "volume" and first + len(handles) - 1 > 9999:
                    raise ValueError("Последний номер в томе должен быть не больше 9999.")
                with app.cad_lock:
                    return self.send_json(autocad.renumber(handles, first, raw.get("target"), kind=kind))
            if self.path == "/api/book/insert":
                with app.cad_lock:
                    saved = app.state["stamp"]
                    locale = saved.get("drawing_language", "auto")
                    if locale == "auto":
                        locale = languages.current(app.language_store) or saved.get("drawing_locale", "ru")
                    count = autocad.insert_register(raw.get("target"), raw.get("layoutTarget"),
                                                   stamp={**saved, "drawing_locale": locale})
                return self.send_json({"count": count})
            if self.path == "/api/window/pin":
                return self.send_json(pin_window(raw.get("enabled") is True))
            return self.send_json({"error": "Действие отсутствует."}, 404)
        except autocad.CadBusy as error:
            return self.send_json({"error": str(error), "code": "cad_busy"}, 409)
        except workspace.Conflict as error:
            return self.send_json({"error": str(error), "code": "conflict"}, 409)
        except (ValueError, autocad.CadError) as error:
            return self.send_json({"error": str(error)}, 409)


def open_window(url):
    edge = shutil.which("msedge")
    if not edge and os.name == "nt":
        for root in (os.getenv("ProgramFiles"), os.getenv("ProgramFiles(x86)")):
            if root:
                candidate = Path(root) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
                if candidate.is_file():
                    edge = str(candidate)
                    break
    if edge:
        from urllib.parse import parse_qs
        tool = parse_qs(urlsplit(url).query).get("tool",[""])[0]
        args = [edge,"--app="+url]
        if tool in UTILITIES:
            w,h = UTILITIES[tool]
            args.append(f"--window-size={w},{h}")
        subprocess.Popen(args)
    else:
        webbrowser.open(url)


def pin_window(enabled):
    try:
        import win32con
        import win32gui
    except ImportError as error:
        raise ValueError("Закрепление доступно в отдельном окне Windows.") from error
    window = win32gui.GetForegroundWindow()
    if (win32gui.GetWindowText(window) != "Листы и штампы"
            or win32gui.GetClassName(window) != "Chrome_WidgetWin_1"):
        raise ValueError("Открой отдельное окно редактора через Запустить.cmd, чтобы закрепить его.")
    win32gui.SetWindowPos(window, win32con.HWND_TOPMOST if enabled else win32con.HWND_NOTOPMOST,
                         0, 0, 0, 0, win32con.SWP_NOSIZE | win32con.SWP_NOMOVE | win32con.SWP_NOACTIVATE)
    return {"enabled": enabled}


def live_cad(pid, image):
    """Query the image and liveness on one handle, without access to process memory."""
    import ctypes
    from ctypes import wintypes
    import win32api
    import win32con
    import win32event

    try:
        # The independent shutdown watch needs SYNCHRONIZE only, even if this query fails.
        access = win32con.PROCESS_QUERY_LIMITED_INFORMATION | win32con.SYNCHRONIZE
        owner = win32api.OpenProcess(access, False, pid)
        try:
            query = ctypes.WinDLL("kernel32").QueryFullProcessImageNameW
            query.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD))
            query.restype = wintypes.BOOL
            path = ctypes.create_unicode_buffer(32768)
            length = wintypes.DWORD(len(path))
            return (bool(query(int(owner), 0, path, ctypes.byref(length)))
                    and Path(path.value).name.casefold() == image
                    and win32event.WaitForSingleObject(owner, 0) == win32event.WAIT_TIMEOUT)
        finally:
            owner.Close()
    except win32api.error:
        return False


def live_autocad(pid):
    return live_cad(pid,"acad.exe")


def start_packaged_tray(pid):
    """Optional tray companion. Never let a failed start delay the editor."""
    contents = ROOT.parent
    if (not pid or pid < 0 or ROOT.name.casefold() != "app" or contents.name.casefold() != "contents"
            or Path(sys.executable) != contents / "runtime" / "pythonw.exe"):
        return
    tray = contents / "tray" / "CadStudio.Tray.exe"
    try:
        if tray.is_file() and live_autocad(pid):
            subprocess.Popen([str(tray), "--tray"], cwd=str(tray.parent),
                             creationflags=subprocess.CREATE_NO_WINDOW,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (ImportError, OSError):
        pass


def watch_owner(server, pid):
    """Stop only this local server when the AutoCAD process that started it exits."""
    import win32api
    import win32event
    if pid <= 0:
        raise ValueError("Invalid AutoCAD process id")
    owner = win32api.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE only

    def wait_for_exit():
        try:
            if win32event.WaitForSingleObject(owner, win32event.INFINITE) == win32event.WAIT_OBJECT_0:
                server.shutdown()
        finally:
            owner.Close()

    threading.Thread(target=wait_for_exit, name="CadStudioOwner", daemon=True).start()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int)
    parser.add_argument("--host-cad", choices=("autocad","nanocad"),default="autocad")
    parser.add_argument("--owner-pid", type=int)
    parser.add_argument("--data", type=Path,
                        default=Path(os.environ.get("LOCALAPPDATA", Path.home())) / "SheetStudio")
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--tool")
    args = parser.parse_args()
    if args.host_cad=="nanocad":
        if not args.owner_pid or args.owner_pid<=0 or not live_cad(args.owner_pid,"ncad.exe"):
            parser.error("Укажите PID работающего nanoCAD.")
        if args.port not in (None,8767):
            parser.error("Для nanoCAD используется отдельный порт 8767.")
        args.data=args.data/"nanoCAD"
        args.port=8767
    elif args.port is None:
        args.port=8765
    elif args.port==8767:
        parser.error("Порт 8767 зарезервирован для nanoCAD.")
    autocad.CAD_HOST=args.host_cad
    url = f"http://127.0.0.1:{args.port}"
    entry = url + ("/?" + urlencode({"tool": args.tool}) if args.tool else "/")
    try:
        server = LocalApp(("127.0.0.1", args.port), Handler)
    except OSError:
        if args.open:
            with urlopen(url + "/health", timeout=1) as response:
                info=json.load(response)
                if (info.get("app")=="sheet-studio" and info.get("cadHost")==args.host_cad
                        and info.get("ownerPid")==args.owner_pid):
                    open_window(entry)
                    return
        raise
    autocad.OWNER_PID = args.owner_pid
    server.app = Studio(Storage(args.data), url)
    print(url, flush=True)
    if args.open:
        open_window(entry)
    with server:
        if args.owner_pid is not None:
            watch_owner(server, args.owner_pid)
            if not autocad.is_nano():
                threading.Thread(target=start_packaged_tray, args=(args.owner_pid,),
                                 name="CadStudioTray", daemon=True).start()
        server.serve_forever()


if __name__ == "__main__":
    main()
