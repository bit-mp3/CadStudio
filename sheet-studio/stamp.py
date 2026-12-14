"""Fields and geometry shared by the editor and AutoCAD."""

import re
import uuid

from drawing import ANSI_PAPER, drawing_settings, term


PAPER = {"A0": (841, 1189), "A1": (594, 841), "A2": (420, 594),
         "A3": (297, 420), "A4": (210, 297), "A5": (148, 210)}
# ГОСТ 2.301-68, таблица 2. Округление задано самим стандартом.
GOST_EXTENDED = {
    "A0": {2: (1189, 1682), 3: (1189, 2523)},
    "A1": {3: (841, 1783), 4: (841, 2378)},
    "A2": {3: (594, 1261), 4: (594, 1682), 5: (594, 2102)},
    "A3": {3: (420, 891), 4: (420, 1189), 5: (420, 1486),
           6: (420, 1783), 7: (420, 2080)},
    "A4": {3: (297, 630), 4: (297, 841), 5: (297, 1051), 6: (297, 1261),
           7: (297, 1471), 8: (297, 1682), 9: (297, 1892)},
}
ISO_PAPER = {
    **PAPER, "A6": (105, 148), "A7": (74, 105), "A8": (52, 74),
    "A9": (37, 52), "A10": (26, 37),
    "B0": (1000, 1414), "B1": (707, 1000), "B2": (500, 707), "B3": (353, 500),
    "B4": (250, 353), "B5": (176, 250), "B6": (125, 176), "B7": (88, 125),
    "B8": (62, 88), "B9": (44, 62), "B10": (31, 44),
}
FIELDS = {
    "code": ("Обозначение документа", 64),
    "object": ("Объект строительства", 160),
    "section": ("Здание или сооружение", 75),
    "title": ("Наименование листа", 100),
    "organization": ("Организация", 60),
    "stage": ("Стадия", 8),
    "number": ("Лист", 8),
    "total": ("Листов", 8),
    "mass": ("Масса изделия", 16),
    "scale": ("Масштаб", 16),
    "material": ("Обозначение материала", 65),
    "issued": ("Дата выпуска", 16),
    "document_type": ("Тип документа", 30),
}
ROLES = ("Разработал", "Проверил", "Нач. отд.", "", "Н. контр.", "ГИП")
REVISION_LABELS = ("Изм.", "Кол. уч.", "Лист", "№ док.", "Подп.", "Дата")
WIDTHS = (10, 10, 10, 10, 15, 10, 70, 15, 15, 20)
HEIGHTS = (5,) * 11


def new_stamp():
    return {
        "id": uuid.uuid4().hex,
        **drawing_settings({}),
        "format": "A3",
        "orientation": "auto",
        "standard": "gost",
        "multiple": 1,
        "custom_width": 420,
        "custom_height": 297,
        "bottom_margin": 5,
        "include_stamp": True,
        "tabular_a4": False,
        "form": 3,
        "fields": {key: "" for key in FIELDS},
        "people": [{"role": role, "name": "", "signature": "", "date": ""} for role in ROLES],
        "revisions": [[""] * 6 for _ in range(4)],
    }


def clean(value, limit):
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(f"Длина поля должна быть до {limit} знаков.")
    if re.search(r"[\x00-\x09\x0b-\x1f\x7f]", value):
        raise ValueError("Поле содержит недопустимый символ.")
    return value


def validate(raw, stamp_id):
    paper = raw.get("format")
    orientation = raw.get("orientation")
    standard = raw.get("standard", "gost")
    multiple = raw.get("multiple", 1)
    settings = drawing_settings(raw)
    if standard not in ("gost", "iso", "manual", "ansi"):
        raise ValueError("Выбери стандарт формата или ручной размер.")
    allowed = {"gost": PAPER, "ansi": ANSI_PAPER, "iso": ISO_PAPER}.get(standard, {**ISO_PAPER, **ANSI_PAPER})
    if not isinstance(paper, str) or paper not in allowed or orientation not in ("auto", "landscape", "portrait"):
        raise ValueError("Укажи формат и ориентацию листа.")
    if type(multiple) is not int or (multiple != 1 and
                                    (standard != "gost" or multiple not in GOST_EXTENDED.get(paper, {}))):
        raise ValueError("Для этого формата такой кратности нет в таблице 2 ГОСТ 2.301-68.")
    custom_width, custom_height = raw.get("custom_width", 420), raw.get("custom_height", 297)
    if any(type(size) not in (int, float) or not 26 <= size <= 5000 for size in (custom_width, custom_height)):
        raise ValueError("Размеры рамки должны быть от 26 до 5000 мм.")
    bottom_margin = raw.get("bottom_margin", 5)
    if bottom_margin not in (5, 10, 15, 20):
        raise ValueError("Выбери нижнее поле рамки.")
    if standard == "gost" and bottom_margin not in (5, 10):
        bottom_margin = 5
    form = raw.get("form", 3)
    if type(form) is not int or form not in (3, 4, 5, 6, 7, 8):
        raise ValueError("Выбери форму основной надписи.")
    fields = raw.get("fields")
    people = raw.get("people")
    revisions = raw.get("revisions")
    if (not isinstance(fields, dict) or not isinstance(people, list) or len(people) != 6
            or not isinstance(revisions, list) or len(revisions) != 4):
        raise ValueError("Состав полей штампа не совпадает с формой.")
    checked_people = []
    for row in people:
        if not isinstance(row, dict):
            raise ValueError("Проверь строки подписей.")
        checked_people.append({k: clean(row.get(k, ""), n)
                               for k, n in (("role", 30), ("name", 40), ("signature", 16), ("date", 20))})
    checked_revisions = []
    for row in revisions:
        if not isinstance(row, list) or len(row) != 6:
            raise ValueError("Проверь строки изменений.")
        checked_revisions.append([clean(value, 24) for value in row])
    return {
        "id": stamp_id,
        **settings,
        "format": paper,
        "orientation": orientation,
        "standard": standard,
        "multiple": multiple,
        "custom_width": custom_width,
        "custom_height": custom_height,
        "bottom_margin": bottom_margin,
        "include_stamp": raw.get("include_stamp", True) is True,
        "tabular_a4": raw.get("tabular_a4", False) is True,
        "form": form,
        "fields": {key: clean(fields.get(key, ""), limit) for key, (_, limit) in FIELDS.items()},
        "people": checked_people,
        "revisions": checked_revisions,
    }


def paper_size(stamp, active=None):
    paper, orientation, standard = stamp["format"], stamp["orientation"], stamp.get("standard", "gost")
    if standard == "manual":
        return stamp["custom_width"], stamp["custom_height"]
    multiple = stamp.get("multiple", 1)
    small, large = GOST_EXTENDED[paper][multiple] if multiple > 1 else (ANSI_PAPER if standard == "ansi" else ISO_PAPER)[paper]
    landscape = orientation == "landscape" or (orientation == "auto" and (active == "landscape"
                                  if active else paper not in ("A4", "A5", "ANSI A")))
    return (large, small) if landscape else (small, large)


def cells(stamp):
    """Return all visible cells with inclusive row and column limits."""
    f = stamp["fields"]
    out = []

    def cell(r, c, text, bottom=None, right=None, key=""):
        out.append({"r": r, "c": c, "r2": r if bottom is None else bottom,
                    "c2": c if right is None else right, "text": text, "key": key})

    for r, revision in enumerate(stamp["revisions"]):
        for c, value in enumerate(revision):
            cell(r, c, value)
    for c, label in enumerate(REVISION_LABELS):
        cell(4, c, term(stamp, label))
    for r, person in enumerate(stamp["people"], 5):
        cell(r, 0, person["role"], right=1)
        cell(r, 2, person["name"], right=3)
        cell(r, 4, person["signature"])
        cell(r, 5, person["date"])
    cell(0, 6, f["code"], 1, 9, "code")
    cell(2, 6, f["object"], 4, 9, "object")
    cell(5, 6, f["section"], 7, 6, "section")
    cell(8, 6, f["title"], 10, 6, "title")
    cell(8, 7, f["organization"], 10, 9, "organization")
    for c, key in enumerate(("stage", "number", "total"), 7):
        cell(5, c, term(stamp, FIELDS[key][0]))
        cell(6, c, f[key], 7, c, key)
    return out

