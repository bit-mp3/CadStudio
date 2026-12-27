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


def _plot_font(data):
    """Only for the Identity-H / PDFAUTOCAD CIDFontType2 subset.

    AutoCAD 2027 writes different Mac Roman cmap entries for identical plots.
    Ignore that independent legacy mapping and its checksums in the comparison
    only. Keep the Unicode map, all glyphs, metrics, and the original PDF.
    """
    import struct
    try:
        version,count=struct.unpack_from(">IH",data)
        if version!=65536 or not 1<=count<=512:
            return data
        tables={}
        for i in range(12,12+16*count,16):
            tag,_,start,length=struct.unpack_from(">4sIII",data,i)
            if tag in tables or start+length>len(data):
                return data
            tables[tag]=(start,start+length,i+4)
        boundary=12+16*count
        for start,end,_ in sorted(tables.values()):
            if start<boundary:
                return data
            boundary=end
        base,end,checksum=tables[b"cmap"]
        head,head_end,_=tables[b"head"]
        if head_end-head!=54 or b"glyf" not in tables or struct.unpack_from(">HH",data,base)!=(0,3):
            return data
        records={struct.unpack_from(">HH",data,i):struct.unpack_from(">I",data,i+4)[0]
                 for i in range(base+4,base+28,8)}
        unicode=base+records[0,3]
        mac=base+records[1,0]
        if unicode!=base+records[3,1] or unicode<base+28:
            return data
        fmt,length=struct.unpack_from(">HH",data,unicode)
        if fmt!=4 or length<24 or unicode+length>mac:
            return data
        fmt,length,language,first,n=struct.unpack_from(">5H",data,mac)
        if fmt!=6 or language!=0 or first+n>256 or length!=10+2*n or mac+length!=end:
            return data
        stable=bytearray(data)
        for offset,size in ((checksum,4),(head+8,4),(mac+10,n*2)):
            stable[offset:offset+size]=bytes(size)
        return bytes(stable)
    except (struct.error,KeyError):
        return data


def _font_context(obj,key,context):
    if (key=="/DescendantFonts" and obj.get("/Subtype")=="/Type0"
            and obj.get("/Encoding")=="/Identity-H"):
        return "identity"
    if (context=="identity" and key=="/FontDescriptor" and obj.get("/Subtype")=="/CIDFontType2"
            and obj.get("/CIDToGIDMap","/Identity")=="/Identity" and "/CIDSystemInfo" in obj
            and getattr(obj["/CIDSystemInfo"],"get",lambda k:None)("/Registry")=="PDFAUTOCAD"):
        return "descriptor"
    if context=="descriptor" and key=="/FontFile2":
        return "subset"
    return ""


def fingerprint(page):
    """Include page resources and content. Ignore PDF container timestamps, file IDs and page-tree links."""
    from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject, StreamObject
    seen = {}
    output = hashlib.sha256()

    def update(value):
        output.update(len(value).to_bytes(8, "big"))
        output.update(value)

    def visit(value, context=""):
        if isinstance(value, IndirectObject):
            key = (value.idnum, value.generation, context)
            if key in seen:
                update(f"ref:{seen[key]}".encode())
                return
            seen[key] = len(seen)
            value = value.get_object()
        update(type(value).__name__.encode())
        if isinstance(value, ArrayObject):
            for member in value:
                visit(member, context)
        elif isinstance(value, DictionaryObject):
            for key in sorted(value):
                # DWG To PDF 2027 writes /LastModfied (sic) for every new print.
                if key in ("/Parent", "/LastModified", "/LastModfied") and str(value.get("/Type")) == "/Page":
                    continue
                update(str(key).encode())
                visit(value.raw_get(key), _font_context(value,key,context))
            if isinstance(value, StreamObject):
                data=value.get_data()
                update(_plot_font(data) if context=="subset" else data)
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
    original = None if cad.is_nano() else active.GetVariable("BACKGROUNDPLOT")
    touched = {}
    try:
        if original is not None and original != 0:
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
            if original is not None and original != 0:
                active.SetVariable("BACKGROUNDPLOT", original)
            if original is not None and active.GetVariable("BACKGROUNDPLOT") != original:
                failed = True
        except Exception:
            failed = True
        if failed:
            if cad.is_nano():
                raise cad.CadError("Проверьте исходные вкладки. nanoCAD не подтвердил восстановление листов.")
            raise cad.CadError(RESTORE)


def emit(active, objects, selected, root, progress):
    if any(not row["pdf"] for row in selected):
        if cad.is_nano():
            raise cad.CadError("Для каждого выбранного листа настройте встроенный принтер PDF в nanoCAD.")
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
                    or (not cad.is_nano() and doc.GetVariable("BACKGROUNDPLOT") != 0)
                    or any(row[k] != v for k,v in release._paper(layout).items())):
                raise cad.CadError(release.STALE)
            path = root / f"{i:04d}.pdf"
            if path.exists() or not doc.Plot.PlotToFile(str(path)) or not path.is_file():
                raise cad.CadError(f'{row["layout"]}. '+cad.host_text("AutoCAD не создал PDF."))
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


def _file_id(path):
    stat=path.stat(follow_symlinks=False)
    return stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns


def _retry_locked(folder, pending):
    # Never close a viewer or remove a document replaced or edited by its user.
    for delay in (1,3,6,*([15]*40)):
        if not pending:
            break
        time.sleep(delay)
        if folder.is_symlink() or getattr(folder,"is_junction",lambda:False)():
            return
        for path,identity in list(pending.items()):
            try:
                if path.parent==folder and not path.is_symlink() and _file_id(path)==identity:
                    path.unlink()
                del pending[path]
            except FileNotFoundError:
                del pending[path]
            except OSError:
                continue
    try:
        folder.rmdir()  # empty only
    except OSError:
        pass


def defer_locked(folder):
    """Track only the completed, numbered spool files of this single job."""
    try:
        pending={p:_file_id(p) for p in folder.iterdir()
                 if re.fullmatch(r"[0-9]{4}\.pdf",p.name) and not p.is_symlink() and p.is_file()}
    except OSError:
        return
    if pending:
        threading.Thread(target=_retry_locked,args=(folder,pending),name="CadStudioSpool",daemon=True).start()


@contextmanager
def plot_folder():
    """Some Windows PDF drivers keep the completed spool file open for a moment."""
    tmp=tempfile.TemporaryDirectory(prefix="CadStudio-PDF-")
    try:
        yield Path(tmp.name)
    finally:
        for delay in (0,.05,.1):
            if delay:
                time.sleep(delay)
            try:
                tmp.cleanup()
                break
            except PermissionError as error:
                if getattr(error,"winerror",None) not in (32,33):
                    raise
                if delay>=.1:
                    # Either CAD host may launch a viewer that holds the spool file open.
                    defer_locked(Path(tmp.name))
                    break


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
            with plot_folder() as root, cad.document() as active:
                data, objects = release.inventory(active, raw, app.key)
                if data["document"] != raw.get("document"):
                    raise cad.CadError(release.STALE)
                rows = release.choose(data, raw)
                if len(rows) > MAX_PAGES:
                    raise ValueError("Выберите до 100 листов для одного выпуска.")
                pages = emit(active, objects, rows, root, self.update)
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
