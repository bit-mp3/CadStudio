"""One target per air system. Neither the active layer nor old drawings are changed."""

from pathlib import Path
from typing import NamedTuple

from autocad import CadError


EXHAUST = "Вентиляция - Вытяжка"
SUPPLY = "Вентиляция - Приток"
GUIDES = "Вентиляция - Оси"
SYSTEMS = {"exhaust": EXHAUST, "supply": SUPPLY}
AIR_BY_LAYER = {name.casefold(): air for air, name in SYSTEMS.items()}

# Old layers are read-only inputs for axonometry.
OUTLINE = "Вентиляция"
AXIS = "Для СВ"
SHADOW = "ТГВ - Тени"
AXIS_TYPE = "ГОСТ 2.303 4"
LOCAL_TYPE = "CST_TGV_AXIS"
LIN_FILE = Path(__file__).resolve().with_name("tgv_axis.lin")


class Target(NamedTuple):
    outline: str
    axis: str
    shade: str
    axis_type: str


def system(air):
    if not isinstance(air, str) or air not in SYSTEMS:
        raise CadError("Выбери вытяжку или приток.")
    return SYSTEMS[air]


def selected_air(names):
    known = {AIR_BY_LAYER[name.casefold()] for name in names if name.casefold() in AIR_BY_LAYER}
    return {"air": known.pop()} if len(known) == 1 else {}


def _find(table, name):
    try:
        return table.Item(name)
    except Exception:
        # A missing name and an interrupted COM call can both raise com_error.
        # Confirm absence before Add, which might otherwise return an existing layer.
        return next((entry for entry in table if entry.Name.casefold() == name.casefold()), None)


def _available(layer):
    if layer.Lock:
        problem = "заблокирован"
    elif layer.Freeze:
        problem = "заморожен"
    elif not layer.LayerOn:
        problem = "выключен"
    elif not layer.Plottable:
        problem = "не выводится на печать"
    else:
        return
    raise CadError(f"Слой «{layer.Name}» {problem}. Исправь его свойства в диспетчере слоёв.")


def _axis_type(types, created):
    for name in (AXIS_TYPE, LOCAL_TYPE):
        existing = _find(types, name)
        if existing is not None:
            return existing.Name
    if not LIN_FILE.is_file():
        raise CadError(f"Не найден файл {LIN_FILE.name} для осевой линии.")
    try:
        types.Load(LOCAL_TYPE, str(LIN_FILE))
        # ActiveX Load returns no object. Read the new record for transaction rollback.
        loaded = _find(types, LOCAL_TYPE)
        if loaded is None:
            raise CadError(f"После загрузки {LIN_FILE.name} не найден тип линии {LOCAL_TYPE}.")
        created.append(loaded)
        return loaded.Name
    except CadError:
        raise
    except Exception as error:
        raise CadError(f"Не удалось загрузить осевую линию из {LIN_FILE.name}.") from error


def _add(layers, created, name, color, weight, linetype):
    layer = layers.Add(name)
    created.append(layer)
    layer.Color = color
    layer.Lineweight = weight
    layer.Linetype = linetype
    _available(layer)
    return layer


def guide_layer(doc, created=None):
    """Only explicit guide commands can create a non-plot construction layer."""
    layer = _find(doc.Layers, GUIDES)
    if layer is None:
        if created is None:
            raise CadError("В этом чертеже ещё нет слоя осей. Включи «Отдельный слой осей» и начерти ось.")
        layer = _add(doc.Layers, created, GUIDES, 32, 13, "Continuous")
        layer.Plottable = False
    if layer.Plottable:
        raise CadError("Слой «Вентиляция - Оси» уже используется для печати. Проверь его назначение.")
    if layer.Freeze or layer.Lock:
        _available(layer)
    return layer


def ensure(doc, created, air="exhaust", *, axes=True):
    """Create the pair once. An unused system may be hidden or locked."""
    target = system(air)
    try:
        layers = doc.Layers
        existing = {name: _find(layers, name) for name in SYSTEMS.values()}
        if existing[target] is not None:
            _available(existing[target])
        for name, color in ((EXHAUST, 4), (SUPPLY, 30)):
            if existing[name] is None:
                existing[name] = _add(layers, created, name, color, 35, "Continuous")
        name = existing[target].Name
        if name.casefold() != target.casefold():
            raise CadError("Проверь имя слоя вентиляции.")
        axis_type = _axis_type(doc.Linetypes, created) if axes else "Continuous"
        return Target(name, name, name, axis_type)
    except CadError:
        raise
    except Exception as error:
        raise CadError("Не удалось подготовить слои вытяжки и притока. Проверь доступ к чертежу.") from error
