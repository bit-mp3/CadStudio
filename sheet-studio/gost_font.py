"""Document-local text styles for newly generated CAD entities."""

from contextlib import contextmanager
from contextvars import ContextVar
from ntpath import normcase
import os
from pathlib import Path
import re


STYLE = "CS_GOST_2304_A"
FILE = "GOST2304A.ttf"
FAMILY = "GOST 2.304 type A"
# Scripts used by the translated drawing templates but absent from GOST2304A.
_FALLBACK = (
    (re.compile(r"[\u3400-\u9fff\uf900-\ufaff]"), "zh"),
    (re.compile(r"[\u0900-\u097f]"), "hi"),
    (re.compile(r"[\u0980-\u09ff]"), "bn"),
    (re.compile(r"[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]"), "ar"),
)


def _file(style):
    # The generated AutoCAD type library spells this property 'fontFile'.
    value = getattr(style, "fontFile", None)
    if not isinstance(value, str):
        value = getattr(style, "FontFile", "")
    return str(value or "")


def _descriptor(style):
    # Early-bound pywin32 returns a tuple. Late binding can require explicit
    # output parameters for the same IAcadTextStyle.GetFont method.
    get_font = getattr(style, "GetFont", None)
    if get_font is None:
        return None
    try:
        values = get_font()
    except Exception as error:
        if not isinstance(error, TypeError) and getattr(error, "hresult", None) not in (
                -2147352562, -2147352572, -2147352571):
            raise
        import pythoncom
        from win32com.client import VARIANT
        args = [VARIANT(pythoncom.VT_BYREF | kind, value) for kind, value in (
            (pythoncom.VT_BSTR, ""), (pythoncom.VT_BOOL, False), (pythoncom.VT_BOOL, False),
            (pythoncom.VT_I4, 0), (pythoncom.VT_I4, 0))]
        get_font(*args)
        values = tuple(arg.value for arg in args)
    if isinstance(values, (tuple, list)) and len(values) >= 3:
        return values[:3]
    return None


def _matches(style, path, family):
    # SAVEAS can clear DXF 3 while preserving the font family in ACAD data.
    # Reject conflicting names or a different location with the same basename.
    file = _file(style)
    if file and normcase(file) not in (normcase(path.name), normcase(str(path))):
        return False
    info = _descriptor(style)
    if info is None:
        return bool(file)
    name, bold, italic = info
    return not bold and not italic and (name.casefold() == family.casefold() if name else bool(file))


def _compatible(style, path, family=FAMILY):
    return (_matches(style, path, family)
            and getattr(style, "Height", 0) == 0
            and abs(getattr(style, "Width", 1) - 1) < 1e-8
            and abs(getattr(style, "ObliqueAngle", 0)) < 1e-8
            and getattr(style, "TextGenerationFlag", 0) == 0
            and not getattr(style, "BigFontFile", ""))


def _configure(style, path, family, charset, pitch):
    try:
        if hasattr(style, "fontFile"):
            style.fontFile = str(path)
        else:
            style.FontFile = str(path)
        style.SetFont(family, False, False, charset, pitch)
        if not _matches(style, path, family):
            raise ValueError(f"AutoCAD не подтвердил файл шрифта {path.name}.")
    except Exception:
        style.Delete()
        raise


# Suggested drawing fonts, not claims that a standard mandates a TTF.
# Only files already installed on the user's computer are referenced.
_PROFILES = {
    "gost": (STYLE, FILE, FAMILY, 204),
    "iso": ("CS_ISO_ISOCPEUR", "isocpeur.ttf", "ISOCPEUR", 0),
    "us": ("CS_US_ROMANS", "romans__.ttf", "RomanS", 0),
    "zh": ("CS_CN_FANGSONG", "simfang.ttf", "FangSong", 134),
    "simhei": ("CS_CN_SIMHEI", "simhei.ttf", "SimHei", 134),
    "indic": ("CS_NIRMALA_UI", "Nirmala.ttc", "Nirmala UI", 1),
    "arial": ("CS_ARIAL", "arial.ttf", "Arial", 0),
}
_SCRIPTS = {"zh": "zh", "hi": "indic", "bn": "indic", "ar": "arial", "ur": "arial"}
_DEFAULTS = {"ru": "gost", "iso": "iso", "br": "iso", "cn": "zh", "us": "us"}
_request_stamp = ContextVar("cadstudio_drawing_font", default=None)


@contextmanager
def drawing_context(stamp):
    """Use one snapshot per request, including room labels and ventilation."""
    token = _request_stamp.set(stamp)
    try:
        yield
    finally:
        _request_stamp.reset(token)


def _registered(path):
    # A loose file in Windows/Fonts is not a usable family. AutoCAD can
    # silently substitute simplex.shx on reopening such a drawing.
    if os.name != "nt":
        return False
    import winreg
    key_name = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts"
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(root, key_name) as key:
                for index in range(winreg.QueryInfoKey(key)[1]):
                    _, value, _ = winreg.EnumValue(key, index)
                    if isinstance(value, str) and normcase(value) in (normcase(path.name), normcase(str(path))):
                        return True
        except OSError:
            continue
    return False


def _path(filename):
    system = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / filename
    if system.is_file() and _registered(system):
        return system
    root = os.environ.get("LOCALAPPDATA")
    if root:
        private = Path(root) / "Microsoft" / "Windows" / "Fonts" / filename
        if private.is_file() and _registered(private):
            return private
    return None


def _style(doc, key):
    styles = getattr(doc, "TextStyles", None)
    if styles is None:
        return None
    base, filename, family, charset = _PROFILES[key]
    path = _path(filename)
    if not path and key == "indic":
        path = _path("Nirmala.ttf")
    if not path:
        return None
    # A missing STYLE and a failed COM request are not equivalent. Before
    # creating a style, enumerate names to exclude a conflicting definition.
    count = getattr(styles, "Count", None)
    try:
        first = styles.Item(base)
    except Exception:
        first = None
    if first is not None and _compatible(first, path, family):
        return base
    if not isinstance(count, int):
        return None
    names = {styles.Item(i).Name.upper() for i in range(count)}
    for index in range(count + 1):
        name = f"{base}_{index}" if index else base
        if name not in names:
            _configure(styles.Add(name), path, family, charset, 34)
            return name
        if _compatible(styles.Item(name), path, family):
            return name


class DrawingFonts:
    """One cache per operation, never shared across drawing documents."""

    def __init__(self, doc, stamp=None):
        self.doc = doc
        self.styles = {}
        if stamp is None:
            stamp = _request_stamp.get()
        self.family = (stamp or {}).get("drawing_profile", "ru")
        self.locale = (stamp or {}).get("drawing_locale", "ru")

    def _select(self, key):
        fallback = {"zh": ("simhei",), "indic": (), "arial": ()}.get(key, ("arial",))
        for candidate in (key, *fallback):
            if candidate not in self.styles:
                try:
                    self.styles[candidate] = _style(self.doc, candidate)
                except Exception:
                    if candidate != "indic":
                        raise
                    # Some old COM servers cannot set a TrueType collection.
                    self.styles[candidate] = None
            if self.styles[candidate]:
                return self.styles[candidate]
        return None

    def for_locale(self, locale=None):
        return self._select(_SCRIPTS.get(locale or self.locale, _DEFAULTS.get(self.family, "gost")))

    def for_text(self, text):
        text = str(text)
        for pattern, locale in _FALLBACK:
            if pattern.search(text):
                return self.for_locale(locale)
        if re.search(r"[\u0400-\u052f]", text):
            return self._select("gost")
        if self.family == "cn" and not text.isascii():
            return self._select("iso")
        if self.family == "us" and not text.isascii():
            return self._select("arial")
        return self.for_locale()

    def set_entity(self, entity, text):
        style = self.for_text(text)
        if style:
            entity.StyleName = style

    def table_style(self, table, locale="ru"):
        style = self.for_locale(locale)
        if style:
            table.SetTextStyle(7, style)
        return style

    def set_cell(self, table, row, col, text, base):
        style = self.for_text(text)
        if style and style != base:
            table.SetCellTextStyle(row, col, style)

    def cell_changes(self, table, entries):
        result = []
        for row, col, value in entries:
            style = self.for_text(value)
            if style:
                old = table.GetCellTextStyle(row, col)
                if old.casefold() != style.casefold():
                    result.append((table.SetCellTextStyle, (row, col), old, style))
        return result

    def attribute_change(self, attr, value):
        style = self.for_text(value)
        if style:
            old = attr.StyleName
            if old.casefold() != style.casefold():
                return [(setattr, (attr, "StyleName"), old, style)]
        return []


def write_styles(changes, undo):
    for set_style, args, old, new in changes:
        undo.append((set_style, args, old))
        set_style(*args, new)


def restore_styles(undo):
    failure = None
    for set_style, args, old in reversed(undo):
        try:
            set_style(*args, old)
        except Exception as error:
            failure = error
    if failure:
        raise failure
