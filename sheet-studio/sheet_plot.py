"""Synchronous ActiveX plots. Output is returned to the local UI, never to an input path."""
from contextlib import contextmanager
import hashlib
from io import BytesIO
from pathlib import Path
import re
import tempfile
import threading
import time
from zipfile import ZipFile

import autocad as cad
import sheet_release as release
import workspace


MAX_PAGES = 100
MAX_TOTAL = 96 * 1024 * 1024
MIMES = {"pdf":"application/pdf", "zip":"application/zip"}
STOP = "Выпуск остановлен. Файлы комплекта не созданы."
RESTORE = "Проверьте исходную вкладку и BACKGROUNDPLOT. AutoCAD не подтвердил восстановление настроек."


def _page(pdf, row):
    from pypdf import PdfReader
    try:
        reader = PdfReader(BytesIO(pdf))
        if reader.is_encrypted or len(reader.pages) != 1:
            raise ValueError()
        page = reader.pages[0]
        contents = page.get_contents()
        if contents is None or not re.search(
                rb"(?:^|\s)(?:S|s|f\*?|F|B\*?|b\*?|sh|Do|Tj|TJ|'|\"|BI)(?=\s|$)", contents.get_data()):
            raise ValueError()
        mm = float(page.user_unit) * 25.4 / 72
        width, height = float(page.mediabox.width)*mm, float(page.mediabox.height)*mm
        if page.rotation % 180:
            width, height = height, width
    except Exception as error:
        raise cad.CadError(f'{row["layout"]}. Не удалось проверить страницу PDF.') from error
    if not (abs(width-row["width"]) <= 1.5 and abs(height-row["height"]) <= 1.5):
        raise cad.CadError(f'{row["layout"]}. Размер или ориентация PDF не совпадает с листом.')
    return page


def fingerprint(page):
    """Include page resources and content. Ignore PDF container timestamps, file IDs and page-tree links."""
    from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject, StreamObject
    seen = {}
    output = hashlib.sha256()

    def update(value):
        output.update(len(value).to_bytes(8, "big"))
        output.update(value)

    def visit(value):
        if isinstance(value, IndirectObject):
            key = (value.idnum, value.generation)
            if key in seen:
                update(f"ref:{seen[key]}".encode())
                return
            seen[key] = len(seen)
            value = value.get_object()
        update(type(value).__name__.encode())
        if isinstance(value, ArrayObject):
            for member in value:
                visit(member)
        elif isinstance(value, DictionaryObject):
            for key in sorted(value):
                # DWG To PDF 2027 writes /LastModfied (sic) for every new print.
                if key in ("/Parent", "/LastModified", "/LastModfied") and str(value.get("/Type")) == "/Page":
                    continue
                update(str(key).encode())
                visit(value.raw_get(key))
            if isinstance(value, StreamObject):
                update(value.get_data())
        else:
            update(str(value).encode("utf-8", "surrogatepass"))
        update(b"end")
    visit(page)
    return output.hexdigest()


def caption(row):
    fields = row["fields"]
    name = " ".join(filter(None, (fields.get("number"), fields.get("title") or row["layout"])))
    return " ".join(name.split())[:140]


def archive(entries, mode):
    from pypdf import PdfWriter, PdfReader
    if not entries:
        return b""
    dst = BytesIO()
    if mode == "zip":
        with ZipFile(dst, "w") as z:
            for index, (row, pdf, _) in enumerate(entries, 1):
                name = row["drawing"].rsplit(".", 1)[0] + " " + caption(row)
                safe = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", name).strip(" .")[:140]
                z.writestr(f"{index:03d} {safe}.pdf", pdf)
    elif mode == "pdf":
        writer = PdfWriter()
        group = None
        current = None
        for index, (row, _, page) in enumerate(entries):
            writer.add_page(page)
            if row["document"] != current:
                current = row["document"]
                group = writer.add_outline_item(row["drawing"], index)
            writer.add_outline_item(caption(row), index, parent=group)
        writer.add_metadata({"/Creator": "CadStudio", "/Title": "Комплект чертежей"})
        writer.write(dst)
        dst.seek(0)
        if len(PdfReader(dst).pages) != len(entries):
            raise cad.CadError("В итоговом PDF неверное количество страниц.")
    else:
        raise ValueError("Выберите формат выпуска.")
    if dst.tell() > MAX_TOTAL or dst.getbuffer().nbytes > MAX_TOTAL:
        raise ValueError("Выберите меньше листов. Размер комплекта ограничен 96 МБ.")
    return dst.getvalue()


def _idle(document):
    active = document.Application.ActiveDocument
    if str(active.HWND) != str(document.HWND) or document.GetVariable("CMDNAMES"):
        raise cad.CadBusy("Изменился активный чертёж или запущена команда. Выпуск прерван.")


@contextmanager
def _foreground(active):
    """Restore CTAB, active document and foreground plotting even on failures."""
    _idle(active)
    original = active.GetVariable("BACKGROUNDPLOT")
    touched = {}
    try:
        if original != 0:
            active.SetVariable("BACKGROUNDPLOT", 0)
        yield touched
    finally:
        failed = False
        for doc, original_layout, viewport in reversed(list(touched.values())):
            try:
                if str(active.Application.ActiveDocument.HWND) != str(doc.HWND):
                    doc.Activate()
                if doc.ActiveLayout.Handle != original_layout.Handle:
                    doc.ActiveLayout = original_layout
                if doc.ActiveLayout.Handle != original_layout.Handle:
                    failed = True
                if viewport is not None:
                    doc.MSpace = True
                    doc.ActivePViewport = viewport
                    if not doc.MSpace or doc.ActivePViewport.Handle != viewport.Handle:
                        failed = True
            except Exception:
                failed = True
        try:
            if str(active.Application.ActiveDocument.HWND) != str(active.HWND):
                active.Activate()
            if str(active.Application.ActiveDocument.HWND) != str(active.HWND):
                failed = True
        except Exception:
            failed = True
        try:
            if original != 0:
                active.SetVariable("BACKGROUNDPLOT", original)
            if active.GetVariable("BACKGROUNDPLOT") != original:
                failed = True
        except Exception:
            failed = True
        if failed:
            raise cad.CadError(RESTORE)


def emit(active, objects, selected, root, progress):
    if any(not row["pdf"] for row in selected):
        raise cad.CadError("Для каждого выбранного листа настройте DWG To PDF или AutoCAD PDF.")
    total = 0
    pages = []
    previous = active
    with _foreground(active) as touched:
        for i, row in enumerate(selected):
            progress(i, len(selected), row["layout"])
            doc, layout, _ = objects[row["id"]]
            _idle(previous)
            if str(previous.HWND) != str(doc.HWND):
                doc.Activate()
            _idle(doc)
            previous = doc
            if str(doc.HWND) not in touched:
                layout_before = doc.ActiveLayout
                in_viewport = not layout_before.ModelType and bool(getattr(doc, "MSpace", False))
                viewport = doc.ActivePViewport if in_viewport else None
                touched[str(doc.HWND)] = (doc, layout_before, viewport)
            if not doc.ActiveLayout.ModelType and getattr(doc, "MSpace", False):
                doc.MSpace = False
            if doc.ActiveLayout.Handle != layout.Handle:
                doc.ActiveLayout = layout
            _idle(doc)
            if (doc.ActiveLayout.Handle != layout.Handle or layout.Name != row["layout"]
                    or doc.GetVariable("BACKGROUNDPLOT") != 0
                    or any(row[k] != v for k,v in release._paper(layout).items())):
                raise cad.CadError(release.STALE)
            path = root / f"{i:04d}.pdf"
            if path.exists() or not doc.Plot.PlotToFile(str(path)) or not path.is_file():
                raise cad.CadError(f'{row["layout"]}. AutoCAD не создал PDF.')
            _idle(doc)
            if doc.ActiveLayout.Handle != layout.Handle:
                raise cad.CadError(release.STALE)
            total += path.stat().st_size
            if total > MAX_TOTAL:
                raise ValueError("Выберите меньше листов. Размер комплекта ограничен 96 МБ.")
            pdf = path.read_bytes()
            pages.append((row, pdf, _page(pdf, row)))
        progress(len(selected), len(selected), "")
    return pages


def _history(storage, values=None):
    with workspace.database(storage.path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS issued(id TEXT PRIMARY KEY, digest TEXT NOT NULL,"
                   " updated TEXT DEFAULT CURRENT_TIMESTAMP)")
        if values is not None:
            db.executemany("INSERT OR REPLACE INTO issued(id,digest) VALUES(?,?)", values.items())
            db.execute("DELETE FROM issued WHERE id IN (SELECT id FROM issued ORDER BY updated DESC LIMIT -1 OFFSET 10000)")
        else:
            return dict(db.execute("SELECT id,digest FROM issued"))


class Jobs:
    """One print transaction per Studio, with explicit receipt before marking pages as issued."""

    def __init__(self):
        self.lock = threading.Lock()
        self.pending = {}
        self.job = None

    def control(self, storage, raw, action):
        token = raw.get("job")
        with self.lock:
            if action == "accept":
                receipt = self.pending.get(token) if isinstance(token, str) else None
                if not receipt or receipt[0] < time.monotonic() - 1800:
                    raise ValueError("Подтверждение устарело. Повторите выпуск.")
                _history(storage, receipt[1])
                del self.pending[token]
                return {"count":len(receipt[1])}
            if not self.job or self.job["id"] != token:
                return {"idle": True}
            if action == "cancel":
                self.job["cancelled"] = True
            return dict(self.job)

    def update(self, done, count, layout):
        with self.lock:
            if self.job["cancelled"]:
                raise cad.CadError(STOP)
            self.job.update(done=done, count=count, layout=layout)

    def run(self, app, raw):
        from pypdf.errors import PdfReadError
        mode, token = raw.get("mode"), raw.get("job")
        if (not isinstance(token, str) or not re.fullmatch(r"[a-f0-9]{32}", token)
                or mode not in ("pdf","zip") or raw.get("confirm") is not True):
            raise ValueError("Подтвердите параметры выпуска.")
        with self.lock:
            if self.job or token in self.pending:
                raise cad.CadBusy("Выпуск уже выполняется.")
            self.job = dict(id=token, done=0, count=0, cancelled=False, layout="")
        try:
            previous = _history(app.storage) if raw.get("changed") is True else {}
            with cad.document() as active, tempfile.TemporaryDirectory(prefix="CadStudio-PDF-") as root:
                data, objects = release.inventory(active, raw, app.key)
                if data["document"] != raw.get("document"):
                    raise cad.CadError(release.STALE)
                rows = release.choose(data, raw)
                if len(rows) > MAX_PAGES:
                    raise ValueError("Выберите до 100 листов для одного выпуска.")
                pages = emit(active, objects, rows, Path(root), self.update)
            kept, checks = [], {}
            for row, pdf, page in pages:
                self.update(len(rows), len(rows), "")
                signature = fingerprint(page)
                if previous.get(row["id"]) != signature:
                    kept.append((row, pdf, page))
                    checks[row["id"]] = signature
            result = archive(kept, mode)
            with self.lock:
                if self.job["cancelled"]:
                    raise cad.CadError(STOP)
                if kept:
                    while len(self.pending) >= 8:
                        del self.pending[next(iter(self.pending))]
                    self.pending[token] = time.monotonic(), checks
            return result, MIMES[mode], len(kept)
        except (OSError, PdfReadError) as error:
            raise cad.CadError("Проверьте PDF-плоттер и свободное место во временной папке.") from error
        finally:
            with self.lock:
                self.job = None
