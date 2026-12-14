"""Editable main grids from ГОСТ Р 21.101-2026, Appendix Е."""

from itertools import accumulate
from drawing import term


REVISION_WIDTHS = (10, 10, 10, 10, 15, 10)
REVISION_LABELS = ("Изм.", "Кол. уч.", "Лист", "№ док.", "Подп.", "Дата")
PERSON_CELLS = (("role", 0, 20), ("name", 20, 20), ("signature", 40, 15), ("date", 55, 10))
GEOMETRY = {
    4: (REVISION_WIDTHS + (70, 15, 5, 10, 20), (5,) * 11),
    5: (REVISION_WIDTHS + (70, 15, 15, 20), (5,) * 8),
    6: (REVISION_WIDTHS + (110, 10), (5, 2, 3, 5)),
    7: ((12,12,12,12,16,16,20,15,15,15,15,20), (6,) * 11),
    8: ((12,12,12,12,16,16,20,15,15,15,15,20), (7,) * 8),
}
FORM_LABELS = {
    4: "Форма 4. Чертёж строительного изделия",
    5: "Форма 5. Заглавный лист документа",
    6: "Форма 6. Последующий лист документа",
    7: "ISO 7200", 8: "GB/T 10609.1",
}
FORM_FIELD_LABELS = {
    4: {
        "title": "Изделие или документ", "mass": "Масса изделия", "scale": "Масштаб",
        "material": "Обозначение материала",
    },
    5: {"title": "Изделие или документ"},
    6: {},
    7: {"stage":"Статус", "organization":"Правообладатель", "code":"Номер документа", "section":"Раздел"},
    8: {"title":"Наименование", "code":"Обозначение"},
}
FORM_FIELDS = {
    4: ("code", "title", "stage", "mass", "scale", "number", "total", "material", "organization"),
    5: ("code", "title", "stage", "number", "total", "organization"),
    6: ("code", "number"),
    7: ("title","stage","object","section","organization","document_type","code","issued","scale","number","total"),
    8: ("organization","title","code","stage","mass","scale","number","total","issued"),
}
FORM_PEOPLE = {
    4: tuple(range(6)),
    5: (0, 1, 2, 4, 5),
    6: (), 7: tuple(range(6)), 8: (0,1,2,4,5),
}
FORM_REVISIONS = {4: 4, 5: 2, 6: 2, 7: 4, 8: 2}


def _left_cells(add, form, stamp):
    """Revision rows followed by the revision labels and signature rows."""
    revision_count = FORM_REVISIONS[form]
    people, revisions = stamp["people"], stamp["revisions"]
    for column, (left, width) in enumerate(zip(accumulate(REVISION_WIDTHS, initial=0), REVISION_WIDTHS)):
        for row in range(revision_count):
            add(left, row * 5, width, 5, text=revisions[row][column],
                source=["revisions", row, column])
        add(left, revision_count * 5, width, 5, text=REVISION_LABELS[column])
    for row, index in enumerate(FORM_PEOPLE[form], start=revision_count + 1):
        for key, left, width in PERSON_CELLS:
            add(left, row * 5, width, 5, text=people[index][key], source=["people", index, key])


def _form_4(add):
    add(65, 0, 120, 15, key="code")
    add(65, 15, 70, 25, key="title")
    add(65, 40, 70, 15, key="material")
    for left, width, label, key in (
        (135, 15, "Стадия", "stage"), (150, 15, "Масса", "mass"), (165, 20, "Масштаб", "scale"),
    ):
        add(left, 15, width, 5, text=label)
        add(left, 20, width, 15, key=key)
    add(135, 35, 20, 5, key="number", prefix="Лист ")
    add(155, 35, 30, 5, key="total", prefix="Листов ")
    add(135, 40, 50, 15, key="organization")


def _form_5(add):
    add(65, 0, 120, 15, key="code")
    add(65, 15, 70, 25, key="title")
    # ИУС 11-2026 исправляет заголовок графы 6 на «Стадия».
    for left, width, label, key in (
        (135, 15, "Стадия", "stage"), (150, 15, "Лист", "number"), (165, 20, "Листов", "total"),
    ):
        add(left, 15, width, 5, text=label)
        add(left, 20, width, 5, key=key)
    add(135, 25, 50, 15, key="organization")


def _form_6(add):
    add(65, 0, 110, 15, key="code")
    add(175, 0, 10, 7, text="Лист")
    add(175, 7, 10, 8, key="number")


def _international(stamp, form):
    # Original editable layouts. ISO 7200 defines the fields, not one fixed grid.
    widths, heights = GEOMETRY[form]
    cells = []

    def put(r, c, right, label="", *, key="", source=None, bottom=None, language=False):
        if source:
            area, i, name = source
            text = stamp[area][i][name]
        elif key:
            text = stamp["fields"].get(key, "")
        elif language:
            text = stamp.get("drawing_locale", "ru").upper()
        else:
            text = term(stamp, label)
        item = dict(r=r, r2=r if bottom is None else bottom, c=c, c2=right, key=key, text=text)
        if source:
            item["source"] = source
        if language:
            item["language"] = True
        cells.append(item)

    revs = FORM_REVISIONS[form]
    for col, label in enumerate(REVISION_LABELS):
        for row in range(revs):
            put(row, col, col, source=["revisions", row, col])
        put(revs, col, col, label)
    for row, index in enumerate(FORM_PEOPLE[form], start=revs+1):
        for key, first, last in (("role",0,1), ("name",2,3), ("signature",4,4), ("date",5,5)):
            put(row, first, last, source=["people", index, key])

    def pair(line, first, last, label, key, rows=1):
        put(line, first, last, label)
        put(line+1, first, last, key=key, bottom=line+rows)

    if form == 7:
        pair(0,6,9,"Наименование листа","title",2)
        pair(0,10,11,"Статус","stage",2)
        pair(3,6,9,"Проект","object")
        pair(3,10,11,"Раздел","section")
        pair(5,6,8,"Правообладатель","organization")
        pair(5,9,11,"Тип документа","document_type")
        pair(7,6,9,"Номер документа","code")
        pair(7,10,11,"Дата выпуска","issued")
        pair(9,6,7,"Масштаб","scale")
        put(9,8,8,"Язык")
        put(10,8,8,language=True)
        pair(9,9,9,"Лист","number")
        pair(9,10,11,"Листов","total")
    else:
        pair(0,6,8,"Организация","organization",2)
        pair(0,9,11,"Наименование","title",2)
        pair(3,6,8,"Обозначение","code",2)
        pair(3,9,11,"Дата выпуска","issued",2)
        for col, label, key in ((6,"Стадия","stage"), (7,"Масса","mass"), (8,"Масштаб","scale"),
                                 (9,"Лист","number"), (10,"Листов","total")):
            pair(6,col,11 if col == 10 else col,label,key)
    return dict(widths=widths, heights=heights, cells=cells)


def form_geometry(stamp):
    """Return widths, heights, and inclusive cell coordinates in AutoCAD order."""
    form = int(stamp.get("form", 3))
    if form in (7, 8):
        return _international(stamp, form)
    if form == 3:
        from stamp import HEIGHTS, WIDTHS, cells

        return {"widths": WIDTHS, "heights": HEIGHTS, "cells": cells(stamp)}
    widths, heights = GEOMETRY[form]
    columns = {offset: index for index, offset in enumerate(accumulate(widths, initial=0))}
    rows = {offset: index for index, offset in enumerate(accumulate(heights, initial=0))}
    cells_out = []

    def add(left, top, width, height, *, text="", key="", source=None, prefix=""):
        if prefix:
            prefix = term(stamp, prefix.rstrip()) + " "
        if source is None and not key:
            text = term(stamp, text)
        if key:
            value = stamp["fields"].get(key, "")
            text = prefix + value if value else prefix.rstrip()
        cell = {
            "r": rows[top], "c": columns[left],
            "r2": rows[top + height] - 1, "c2": columns[left + width] - 1,
            "text": text, "key": key,
        }
        if source is not None:
            cell["source"] = source
        if prefix:
            cell["prefix"] = prefix
        cells_out.append(cell)

    _left_cells(add, form, stamp)
    {4: _form_4, 5: _form_5, 6: _form_6}[form](add)
    return {"widths": widths, "heights": heights, "cells": cells_out}
