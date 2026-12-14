"""Import a local DWG as a single reference. Only AutoCAD accepts a file name."""
import math
import re

import autocad
import tgv_layers
import vent_commands
import ventilation
from autocad import CadError


def _number(value, low, high):
    if type(value) not in (float, int) or not low <= value <= high or not math.isfinite(value):
        raise CadError("Проверьте поворот и масштаб блока. Масштаб должен быть от 0,01 до 100.")
    return value


def start(raw):
    if not isinstance(raw, dict) or set(raw) - {"document", "air", "scale", "angle"}:
        raise CadError("Выберите локальный DWG в окне AutoCAD.")
    expected = raw.get("document")
    if not isinstance(expected, str) or not re.fullmatch(r"-?[0-9]{1,19}", expected):
        raise CadError("Обновите подключение к чертежу.")
    air = raw.get("air", "exhaust")
    tgv_layers.system(air)
    scale = _number(raw.get("scale", 1), .01, 100)
    angle = _number(raw.get("angle", 0), -360000, 360000) % 360
    # Keep the loader short even for older command lines. File names never
    # leave AutoCAD or enter the expression sent through ActiveX.
    with ventilation._document(expected) as doc:
        ventilation._check_document(doc, expected)
        ventilation._layer(doc)
        vent_commands._check_plane(doc)
        # LISPSYS first appeared in 2021. Mode 0 still uses the ANSI engine.
        legacy = float(doc.GetVariable("ACADVER")[:4]) < 24 or doc.GetVariable("LISPSYS") == 0
        folder = "legacy" if legacy else "app"
        arg = lambda n: format(n, ".8f").rstrip("0").rstrip(".")
        command = ('(if (load (strcat (cond ((getenv "ProgramW6432")) ((getenv "ProgramFiles"))) '
                   f'"/Autodesk/ApplicationPlugins/CadStudio.bundle/Contents/{folder}/vent_import.lsp")) '
                   f'(cstvi:run "{expected}" {int(air == "supply")} {arg(scale)} {arg(angle)}))\n')
        autocad.post_command(doc, command)
    return {"started": True, "action": "import"}
