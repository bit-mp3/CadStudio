"""Editable main grids from ГОСТ Р 21.101-2026, Appendix Е."""

from itertools import accumulate


REVISION_WIDTHS = (10, 10, 10, 10, 15, 10)
REVISION_LABELS = ("Изм.", "Кол. уч.", "Лист", "№ док.", "Подп.", "Дата")
PERSON_CELLS = (("role", 0, 20), ("name", 20, 20), ("signature", 40, 15), ("date", 55, 10))
GEOMETRY = {
    4: (REVISION_WIDTHS + (70, 15, 5, 10, 20), (5,) * 11),
    5: (REVISION_WIDTHS + (70, 15, 15, 20), (5,) * 8),
    6: (REVISION_WIDTHS + (110, 10), (5, 2, 3, 5)),
}
FORM_LABELS = {
    4: "Форма 4. Чертёж строительного изделия",
    5: "Форма 5. Заглавный лист документа",
    6: "Форма 6. Последующий лист документа",
}
FORM_FIELD_LABELS = {
    4: {
        "title": "Изделие или документ", "mass": "Масса изделия", "scale": "Масштаб",
        "material": "Обозначение материала",
    },
    5: {"title": "Изделие или документ"},
    6: {},
}
FORM_FIELDS = {
    4: ("code", "title", "stage", "mass", "scale", "number", "total", "material", "organization"),
    5: ("code", "title", "stage", "number", "total", "organization"),
    6: ("code", "number"),
}
FORM_PEOPLE = {
    4: tuple(range(6)),
    5: (0, 1, 2, 4, 5),
    6: (),
}
FORM_REVISIONS = {4: 4, 5: 2, 6: 2}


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


def form_geometry(stamp):
    """Return widths, heights, and inclusive cell coordinates in AutoCAD order."""
    form = int(stamp.get("form", 3))
    if form == 3:
        from stamp import HEIGHTS, WIDTHS, cells

        return {"widths": WIDTHS, "heights": HEIGHTS, "cells": cells(stamp)}
    widths, heights = GEOMETRY[form]
    columns = {offset: index for index, offset in enumerate(accumulate(widths, initial=0))}
    rows = {offset: index for index, offset in enumerate(accumulate(heights, initial=0))}
    cells_out = []

    def add(left, top, width, height, *, text="", key="", source=None, prefix=""):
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
