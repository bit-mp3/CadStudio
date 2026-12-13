"""Build a standalone AutoCAD partial menu from the project's CAD commands."""

import argparse
from datetime import datetime, timezone
import json
import re
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

from ribbon_map import HELP, ITEMS, RIBBON_GROUPS, SOURCES as TOOL_SOURCES


ROOT = Path(__file__).resolve().parent
SOURCES = ("eplisp-sheets.lsp", "eplisp-spds.lsp", "eplisp-edit-tools.lsp",
           "eplisp-assembly.lsp", "eplisp-text-transfer.lsp")
EXPORT = re.compile(r"(?im)^\(defun c:([A-Z][A-Z0-9_]*)")
PARTS = ("Header.cui", "MenuGroup.cui", "RibbonRoot.cui", "Menu_Package_Info.xml")
LISP_VERSION = "2026.12.12.2"
PICKERS = {"CADSTUDIOBOOK", "CSTPRODUCTINSERT", "CSTTABLES", "CSTSTANDARDS",
           "CSTNUMBERING", "CSTLAYERAUTO", "CSTLAYOUTMANAGER", "CSTNOTES"}
FORM_TOOLS = {
    "CSTMULTIROTATE", "CSTMULTISCALE", "CSTMULTIMIRROR", "CSTMULTIOFFSET", "CSTSETZ",
    "CADSTUDIOLENGTH", "CSTTOTALAREA",
}
NATIVE_ROUTES = {
    "CADSTUDIOOPEN": "CADSTUDIOPALETTE",
    "CSTSHEETNEW": "CADSTUDIOFRAMES", "CSTSHEETFRAME": "CADSTUDIOFRAMES",
    "CSTSHEETFORMAT": "CADSTUDIOFRAMES", "CSTSHEETSTAMP": "CADSTUDIOSTAMP",
    "CSTSHEETNUMBER": "CADSTUDIOBOOK",
}
REVISION = {"MajorVersion": "26", "MinorVersion": "0", "UserVersion": "0"}
BUILTINS = {"CSTCALC": "QUICKCALC", "CSTSELSIM": "SELECTSIMILAR", "CSTDWGBASE": "ADCENTER"}


def macro_command(command, local_lisp=None):
    if local_lisp is not None and command == "CADSTUDIOBOOK":
        # Keep the existing native register available before the optional local LISP is loaded.
        return ('^C^C(if (car (atoms-family 1 \'("CSTUI:LAUNCH"))) '
                '(cstui:launch "CADSTUDIOBOOK") (cadstudio-open "book"));')
    if command in BUILTINS:
        return "^C^C_." + BUILTINS[command] + ";"
    if command in NATIVE_ROUTES:
        return f"^C^C{NATIVE_ROUTES[command]};"
    loader = (f'(if (not (equal *cadstudio-version* "{LISP_VERSION}")) '
              '(load (strcat (getenv "ProgramFiles") "/Autodesk/ApplicationPlugins/'
              'CadStudio.bundle/Contents/CadStudio.lsp")));')
    if local_lisp is not None:
        # A session-only menu uses normal AutoCAD LOAD, including its trust prompt.
        # Leave commands already loaded by the installed version available.
        target = local_lisp.resolve().as_posix()
        if any(c in target for c in '^;"\\\r\n'):
            raise ValueError("Unsupported AutoCAD macro path")
        missing = f'(not (car (atoms-family 1 \'("C:{command}"))))'
        if command in PICKERS or command in {"CSTSHEETVIEW", "CSTSPDSSPEC"}:
            missing = f'(not (equal *cadstudio-version* "{LISP_VERSION}"))'
        loader = f'(if {missing} (load "{target}"));'
    action = f'(cadstudio-open "{command}");' if command in FORM_TOOLS else command + ";"
    if command in PICKERS:
        action = f'(cstui:launch "{command}");'
    return "^C^C" + loader + action


def button_definitions(menu, local_lisp=None):
    macros = menu.find("MacroGroup")
    for macro in list(macros):
        macros.remove(macro)
    buttons = {}
    for command, (text, icon) in ITEMS.items():
        uid = "CADSTUDIO_" + command
        label = text.replace("\r", " ")
        macro = ET.SubElement(ET.SubElement(macros, "MenuMacro", {"UID": uid + "_MACRO"}),
                              "Macro", {"type": "Any"})
        for revision in ("Revision", "ModifiedRev"):
            ET.SubElement(macro, revision, REVISION)
        ET.SubElement(macro, "Name", {"UID": uid + "_NAME", "xlate": "true"}).text = label
        ET.SubElement(macro, "Command").text = macro_command(command, local_lisp)
        ET.SubElement(macro, "SmallImage", {"Name": "RCDATA_16_" + icon})
        ET.SubElement(macro, "LargeImage", {"Name": "RCDATA_32_" + icon})
        ET.SubElement(macro, "CLICommand", {"UID": uid + "_CLI", "xlate": "true"}).text = command
        button = ET.Element("RibbonCommandButton", {
            "UID": uid + "_BUTTON", "Id": "AcRibbonCommandButton", "Text": text,
            "ButtonStyle": "SmallWithoutText", "MenuMacroID": uid + "_MACRO",
        })
        ET.SubElement(button, "TooltipTitle", {"UID": uid + "_TIP", "xlate": "true"}).text = HELP.get(command, label)
        ET.SubElement(button, "ModifiedRev", REVISION)
        buttons[command] = button
    return buttons


def add_launcher(parent, item, remaining, large=False):
    style = "LargeWithText" if large else "SmallWithoutText"
    if isinstance(item, str):
        button = remaining.pop(item)
        button.set("ButtonStyle", style)
        parent.append(button)
        return
    primary = item[0]
    label, icon = ITEMS[primary]
    split = ET.SubElement(parent, "RibbonSplitButton", {
        "UID": "CADSTUDIO_" + primary + "_SPLIT", "Id": "AcRibbonSplitButton",
        "Text": label, "SmallImage": "RCDATA_16_" + icon, "LargeImage": "RCDATA_32_" + icon,
        "ButtonStyle": style, "Behavior": "SplitNoFollow", "ListStyle": "IconText", "Grouping": "false",
    })
    ET.SubElement(split, "ModifiedRev", REVISION)
    for command in item:
        button = remaining.pop(command)
        button.set("Text", button.get("Text").replace("\r", " "))
        split.append(button)


def arrange_ribbon(ribbon, buttons):
    remaining = dict(buttons)
    panels = ribbon.find("RibbonPanelSourceCollection")
    for old_panel in list(panels):
        panels.remove(old_panel)
    tabs = list(ribbon.iter("RibbonTabSource"))
    assert len(tabs) == 1
    tab = tabs[0]
    tab.attrib.update(Text="Чертежи", Name="Чертежи", KeyTip="ZS")
    tab.find("Name").text = "Чертежи"
    tab.find("Alias").text = "CADSTUDIO_TAB"
    for reference in tab.findall("RibbonPanelSourceReference"):
        tab.remove(reference)
    for key, label, large, icons in RIBBON_GROUPS:
        uid = "CADSTUDIO_PANEL_" + key
        panel = ET.SubElement(panels, "RibbonPanelSource", {
            "UID": uid, "Text": label, "HiddenInEditor": "false",
        })
        ET.SubElement(panel, "ModifiedRev", REVISION)
        ET.SubElement(panel, "Name", {"UID": uid + "_NAME", "xlate": "true"}).text = label
        ET.SubElement(panel, "Alias").text = uid
        row = ET.SubElement(panel, "RibbonRow", {"UID": uid + "_ROW"})
        ET.SubElement(row, "ModifiedRev", REVISION)
        for item in large:
            add_launcher(row, item, remaining, large=True)
        grid = ET.SubElement(row, "RibbonRowPanel", {"UID": uid + "_ICONS", "TopJustify": "False"})
        ET.SubElement(grid, "ModifiedRev", REVISION)
        for i, items in enumerate(icons):
            small = ET.SubElement(grid, "RibbonRow", {"UID": f"{uid}_SMALL_{i}"})
            ET.SubElement(small, "ModifiedRev", REVISION)
            for item in items:
                add_launcher(small, item, remaining)
        ref = ET.SubElement(tab, "RibbonPanelSourceReference", {
            "UID": uid + "_REF", "PanelId": uid, "ResizeStyle": "Default",
        })
        ET.SubElement(ref, "ModifiedRev", REVISION)
    assert not remaining, f"Commands missing from ribbon groups: {', '.join(remaining)}"
    return panels


def build(template, output, *, local=False):
    sources = [(ROOT.parent / name).read_text(encoding="utf-8-sig") for name in SOURCES]
    sources.append((ROOT / "cad-launcher.lsp").read_text(encoding="utf-8-sig"))
    commands = {name.upper(): "CST" + name.upper()[2:] for source in sources for name in EXPORT.findall(source)}
    commands["EPSHEETSTUDIO"] = "CADSTUDIOOPEN"
    rename = re.compile(r"\b(" + "|".join(commands) + r")\b", re.I)
    lisp = rename.sub(lambda match: commands[match[0].upper()], "\n".join(sources))
    for prefix in ("eps", "esp", "ept", "eta", "epx"):
        lisp = re.sub(rf"\b{prefix}:", f"cadstudio-{prefix}:", lisp, flags=re.I)
    lisp += "\n" + "\n".join((ROOT / filename).read_text(encoding="utf-8-sig")
                             for filename in TOOL_SOURCES)
    lisp += f'\n(setq *cadstudio-version* "{LISP_VERSION}")\n(princ)\n'
    exports = EXPORT.findall(lisp)
    total = set(exports)
    assert len(exports) == len(total)
    assert total | {"CADSTUDIOBOOK"} == set(ITEMS), set(ITEMS) ^ (total | {"CADSTUDIOBOOK"})

    with zipfile.ZipFile(template) as archive:
        contents = {name: archive.read(name) for name in archive.namelist()}
    header, menu, ribbon, parts = (ET.fromstring(contents[name]) for name in PARTS)
    menu.set("Name", "CADSTUDIO")
    menu.set("DisplayName", "Чертежи")
    buttons = button_definitions(menu, output / "CadStudio.lsp" if local else None)
    identifiers = {button.get("MenuMacroID"): command for command, button in buttons.items()}
    sources = arrange_ribbon(ribbon, buttons)
    for tree in (header, menu, ribbon):
        for node in tree.iter():
            for key, value in list(node.attrib.items()):
                if "EPLISPRU" in value:
                    node.set(key, value.replace("EPLISPRU", "CADSTUDIO"))
            if node.text and node.text.strip().casefold() == "eplisp":
                node.text = "Чертежи"
    stamp = datetime.now(timezone.utc).isoformat()
    for node in parts:
        if node.get("PartData_Modified"):
            node.set("PartData_Modified", stamp)
    for name, tree in zip(PARTS, (header, menu, ribbon, parts)):
        ET.indent(tree, space="  ")
        contents[name] = ET.tostring(tree, encoding="utf-8", xml_declaration=True)
    button_refs = [node.get("MenuMacroID") for node in ribbon.iter("RibbonCommandButton")]
    exposed = total | {"CADSTUDIOBOOK"}
    assert len(identifiers) == len(exposed) == len(button_refs)
    assert set(identifiers.values()) == exposed
    assert set(button_refs) == set(identifiers)
    output.mkdir(parents=True, exist_ok=True)
    catalog = []
    for panel in sources:
        for node in panel.iter("RibbonCommandButton"):
            key = node.get("MenuMacroID")
            catalog.append({"group": panel.get("Text"), "label": node.get("Text").replace("\r", " "),
                            "command": identifiers[key]})
    (output / "commands.json").write_text(json.dumps(catalog, ensure_ascii=False, indent=2),
                                         encoding="utf-8")
    (output / "CadStudio.lsp").write_text(lisp, encoding="utf-8-sig", newline="\r\n")
    with zipfile.ZipFile(output / "CadStudio.cuix", "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in contents.items():
            archive.writestr(name, content)
    return len(exposed)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("template", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--local", action="store_true", help="use this folder's LISP with normal AutoCAD security")
    args = cli.parse_args()
    print(f"Native AutoCAD commands packaged: {build(args.template, args.output, local=args.local)}")
