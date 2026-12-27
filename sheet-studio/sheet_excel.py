"""A small, offline XLSX interchange format for the Windows bundle.

Only text values are imported. Engineering reports can export numeric columns.
No evaluating formulas, embedded objects, fetching
relationships, or extracting archives into the user's filesystem on import.
"""
import base64
import binascii
from io import BytesIO
import re
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape, quoteattr
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile
from zlib import error as ZlibError


NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE = "http://schemas.openxmlformats.org/package/2006/relationships"
SHEET = "{%s}" % NS
COLS = (("drawing", "Чертёж", 25), ("layout", "Вкладка", 20), ("number", "Лист", 11),
        ("title", "Наименование", 45), ("code", "Обозначение", 24), ("stage", "Стадия", 12),
        ("total", "Листов", 11), ("organization", "Организация", 26), ("object", "Объект", 35),
        ("section", "Здание", 26), ("paper", "Бумага", 18), ("id", "CadStudio.ID", 15),
        ("revision", "CadStudio.Revision", 15))
EDITABLE = tuple(col[0] for col in COLS[2:10])
MAX_BYTES = 2_500_000
MAX_ROWS = 500
ERROR = "Выберите исходную книгу CadStudio в формате XLSX. Сохраните заголовки и служебные столбцы."
DEC = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
STYLES = f"""<styleSheet xmlns="{NS}">
<fonts count="3">
<font><sz val="10"/><color rgb="FF232B38"/><name val="Segoe UI"/></font>
<font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Segoe UI"/></font>
<font><sz val="10"/><color rgb="FF144683"/><name val="Segoe UI"/></font>
</fonts>
<fills count="5"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FF144683"/><bgColor indexed="64"/></patternFill></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FFF1F3F6"/><bgColor indexed="64"/></patternFill></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FFEAF4FF"/><bgColor indexed="64"/></patternFill></fill></fills>
<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="5"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
<xf numFmtId="49" fontId="1" fillId="2" borderId="0" xfId="0" applyFill="1" applyFont="1" applyAlignment="1"><alignment vertical="center"/></xf>
<xf numFmtId="49" fontId="0" fillId="3" borderId="0" xfId="0" applyNumberFormat="1" applyFill="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>
<xf numFmtId="49" fontId="2" fillId="4" borderId="0" xfId="0" applyNumberFormat="1" applyFill="1" applyFont="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>
<xf numFmtId="0" fontId="0" fillId="3" borderId="0" xfId="0" applyNumberFormat="1" applyFill="1" applyAlignment="1"><alignment vertical="center"/></xf>
</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>"""


def _text(value):
    text = str(value)
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", text):
        raise ValueError("Удалите управляющие символы из текста.")
    # Excel's escaped-looking text must remain literal.
    return escape(re.sub(r"_(?=x[0-9a-fA-F]{4}_)", "_x005F_", text))


def worksheet(columns, body, *, name="Листы", hidden=(), freeze=2, numeric=()):
    """body yields (dict of string values, collection of editable column keys)."""
    if not (1 <= len(columns) <= 26 and 0 <= freeze < len(columns)):
        raise ValueError(ERROR)
    last = chr(64 + len(columns))
    rows = []
    cols = []
    for i, (key, _, width) in enumerate(columns, 1):
        cols.append(f'<col min="{i}" max="{i}" width="{width}" customWidth="1" hidden="{int(key in hidden)}"/>')

    def make_row(n, values, editable):
        cells = []
        height = 24
        for i, (key, title, width) in enumerate(columns):
            style = 1 if n == 1 else 3 if key in editable else 2
            value = title if n == 1 else str(values.get(key, ""))
            if key not in hidden and n != 1:
                height = min(210, max(height, 16 * sum(1 + len(t) // max(1, int(width * .78))
                                                        for t in value.split("\n")) + 6))
            if n>1 and key in numeric and re.fullmatch(r"-?\d+(?:[.,]\d+)?",value):
                cells.append(f'<c r="{chr(65+i)}{n}" s="4" t="n"><v>{value.replace(",",".")}</v></c>')
            else:
                cells.append(f'<c r="{chr(65+i)}{n}" t="inlineStr" s="{style}"><is>'
                             f'<t xml:space="preserve">{_text(value)}</t></is></c>')
        rows.append(f'<row r="{n}" ht="{height}" customHeight="1">' + "".join(cells) + '</row>')

    make_row(1, {}, ())
    for index, (values, editable) in enumerate(body, 2):
        make_row(index, values, editable)
    area = f"A1:{last}{len(rows)}"
    sheet = (f'<worksheet xmlns="{NS}"><sheetPr><pageSetUpPr fitToPage="1"/></sheetPr><dimension ref="{area}"/><sheetViews><sheetView workbookViewId="0">'
             f'<pane xSplit="{freeze}" ySplit="1" topLeftCell="{chr(65+freeze)}2" activePane="bottomRight" state="frozen"/>'
             f'</sheetView></sheetViews><cols>{"".join(cols)}</cols><sheetData>{"".join(rows)}</sheetData>'
             f'<autoFilter ref="{area}"/><pageSetup orientation="landscape" fitToWidth="1" fitToHeight="0"/></worksheet>')
    return name,sheet


def workbook(columns,body,**options):
    return book([worksheet(columns,body,**options)])


def book(sheets):
    if not 1<=len(sheets)<=20:
        raise ValueError(ERROR)
    content = "application/vnd.openxmlformats-officedocument.spreadsheetml."
    overrides,listing,relations = [],[],[]
    used = set()
    for i,(name,_) in enumerate(sheets,1):
        if (not name or len(name)>31 or re.search(r"[\x00-\x1f\\/?*:\[\]]",name)
                or name.casefold() in used):
            raise ValueError(ERROR)
        used.add(name.casefold())
        overrides.append(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="{content}worksheet+xml"/>')
        listing.append(f'<sheet name={quoteattr(name)} sheetId="{i}" r:id="rId{i}"/>')
        relations.append(f'<Relationship Id="rId{i}" Type="{REL}/worksheet" Target="worksheets/sheet{i}.xml"/>')
    stream = BytesIO()
    with ZipFile(stream, "w", ZIP_DEFLATED) as z:
        def put(path, xml):
            z.writestr(path, (DEC + xml).encode("utf-8"))

        put("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            f'<Override PartName="/xl/workbook.xml" ContentType="{content}sheet.main+xml"/>'
            f'{"".join(overrides)}'
            f'<Override PartName="/xl/styles.xml" ContentType="{content}styles+xml"/></Types>')
        put("_rels/.rels", f'<Relationships xmlns="{PACKAGE}"><Relationship Id="rId1" Type="{REL}/officeDocument"'
            ' Target="xl/workbook.xml"/></Relationships>')
        put("xl/workbook.xml", f'<workbook xmlns="{NS}" xmlns:r="{REL}"><sheets>{"".join(listing)}</sheets></workbook>')
        put("xl/_rels/workbook.xml.rels", f'<Relationships xmlns="{PACKAGE}">{"".join(relations)}'
            f'<Relationship Id="rId{len(sheets)+1}"'
            f' Type="{REL}/styles" Target="styles.xml"/></Relationships>')
        put("xl/styles.xml", STYLES)
        for i,(_,sheet) in enumerate(sheets,1):
            put(f"xl/worksheets/sheet{i}.xml", sheet)
    return stream.getvalue()


def export(rows):
    if not 1 <= len(rows) <= MAX_ROWS:
        raise ValueError("Выберите от 1 до 500 листов.")
    return workbook(COLS, (({**row, **row["fields"]}, row["editable"]) for row in rows),
                    hidden=("id", "revision"))


def _xml(z, name):
    data = z.read(name)
    if b"\x00" in data or b"<!" in data or data.count(b"<") > 160_000:
        raise ValueError(ERROR)
    return ET.fromstring(data.decode("utf-8-sig"))


def _string(item):
    if item is None:
        return ""
    text = "".join(t.text or "" for t in item.iter(SHEET + "t"))
    if len(text) > 1024:
        raise ValueError("В книге слишком длинная строка.")
    value = re.sub(r"_x([0-9A-Fa-f]{4})_", lambda m: chr(int(m.group(1), 16)), text)
    _text(value)
    return value.replace("\r\n", "\n").replace("\r", "\n")


def _rows(z):
    names = z.namelist()
    if (len(names) > 100 or len(set(names)) != len(names)
            or sum(v.file_size for v in z.infolist()) > 10_000_000
            or any(v.flag_bits & 1 or v.compress_type not in (0, ZIP_DEFLATED) for v in z.infolist())
            or any(n.lower().endswith(".bin") or n.startswith(("xl/externalLinks/", "xl/embeddings/"))
                   for n in names)):
        raise ValueError(ERROR)
    sheets = _xml(z, "xl/workbook.xml").findall(f"{SHEET}sheets/{SHEET}sheet")
    if len(sheets) != 1 or sheets[0].get("state","visible") != "visible":
        raise ValueError(ERROR)
    rid = sheets[0].get(f"{{{REL}}}id")
    targets = [e for e in _xml(z,"xl/_rels/workbook.xml.rels")
               if e.tag == f"{{{PACKAGE}}}Relationship" and e.get("Id") == rid]
    if (not rid or len(targets) != 1 or targets[0].get("Type") != REL+"/worksheet"
            or targets[0].get("TargetMode","Internal") != "Internal"
            or targets[0].get("Target") not in ("worksheets/sheet1.xml", "/xl/worksheets/sheet1.xml")):
        raise ValueError(ERROR)
    strings = []
    if "xl/sharedStrings.xml" in names:
        strings = [_string(item) for item in _xml(z, "xl/sharedStrings.xml").findall(SHEET + "si")]
    sheet = _xml(z, "xl/worksheets/sheet1.xml")
    if any(True for _ in sheet.iter(SHEET + "f")):
        raise ValueError("В книге есть формулы. Вставьте их результаты как значения.")
    result, seen = [], set()
    rows = sheet.findall(f"{SHEET}sheetData/{SHEET}row")
    if not 2 <= len(rows) <= MAX_ROWS + 1:
        raise ValueError(ERROR)
    highest = 0
    for row in rows:
        number = row.get("r", "")
        if not re.fullmatch(r"[1-9]\d{0,3}", number) or int(number) <= highest:
            raise ValueError(ERROR)
        highest = int(number)
        values = {}
        for cell in row.findall(SHEET + "c"):
            addr = cell.get("r", "")
            if len(addr) < 2 or addr[1:] != number or not "A" <= addr[0] <= chr(64+len(COLS)):
                raise ValueError(ERROR)
            key = COLS[ord(addr[0])-65][0]
            if key in values:
                raise ValueError(ERROR)
            kind = cell.get("t", "n")
            value = cell.findtext(SHEET + "v", "")
            if kind == "s":
                if not re.fullmatch(r"\d{1,6}", value) or int(value) >= len(strings):
                    raise ValueError(ERROR)
                value = strings[int(value)]
            elif kind == "inlineStr":
                value = _string(cell.find(SHEET + "is"))
            elif kind not in ("str", "n") or len(value) > 1024:
                raise ValueError(ERROR)
            values[key] = value
        if highest == 1:
            if values != {k: label for k, label, _ in COLS}:
                raise ValueError(ERROR)
            continue
        if not any(values.values()):
            continue
        for key in ("id", "revision"):
            if not re.fullmatch("[0-9a-f]{64}", values.get(key, "")):
                raise ValueError(ERROR)
        if values["id"] in seen:
            raise ValueError("Лист повторяется в книге. Удалите повтор и проверьте данные.")
        seen.add(values["id"])
        result.append(values)
    if not result or rows[0].get("r") != "1":
        raise ValueError(ERROR)
    return result


def read(encoded):
    if not isinstance(encoded, str) or len(encoded) > MAX_BYTES * 4 // 3 + 4:
        raise ValueError(ERROR)
    try:
        data = base64.b64decode(encoded, validate=True)
        if not 0 < len(data) <= MAX_BYTES:
            raise ValueError(ERROR)
        with ZipFile(BytesIO(data)) as z:
            return _rows(z)
    except (BadZipFile, binascii.Error, KeyError, ET.ParseError, UnicodeError, ZlibError,
            EOFError, RuntimeError, OverflowError) as error:
        raise ValueError(ERROR) from error
