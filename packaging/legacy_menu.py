"""Generate AutoCAD menus without changing the editable UTF-8 release files.

Pre-2021 Windows AutoLISP reads source and DCL in the system code page.
This edition targets Russian Windows-1251. CUIx parts are always UTF-8 XML.
"""
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile


_CONTENTS = "/Autodesk/ApplicationPlugins/CadStudio.bundle/Contents/"
_PROGRAM_FILES = '(cond ((getenv "ProgramW6432")) ((getenv "ProgramFiles")))'
_LEGACY_LOAD = f'(load (strcat {_PROGRAM_FILES} "{_CONTENTS}legacy/CadStudio.lsp"))'
_CUI_PARTS = {"MenuGroup.cui", "RibbonRoot.cui"}


def _rewrite_archive(source_file, target_file, major, minor, version=None):
    if source_file.resolve() == target_file.resolve():
        raise ValueError("Keep the original CUIx intact")
    target_file.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(source_file) as src:
        if not _CUI_PARTS.issubset(src.namelist()):
            raise ValueError("Expected CadStudio's menu and ribbon parts")
        with zipfile.ZipFile(target_file, "w") as dst:
            for entry in src.infolist():
                data = src.read(entry)
                if entry.filename in _CUI_PARTS:
                    root = ET.fromstring(data)
                    for revision in root.iter():
                        if revision.tag in ("Revision", "ModifiedRev"):
                            revision.set("MajorVersion", str(major))
                            revision.set("MinorVersion", str(minor))
                    if version and entry.filename == "MenuGroup.cui":
                        for macro in root.iter("Macro"):
                            _legacy_macro(macro, version)
                    data = ET.tostring(root, encoding="utf-8", xml_declaration=True)
                dst.writestr(entry, data)


def adapt_cuix(source_file: Path, target_file: Path, major: int, minor: int):
    """Target an earlier ribbon revision, preserving the Unicode macro paths."""
    _rewrite_archive(source_file, target_file, major, minor)


def _legacy_macro(macro, version):
    command = macro.find("Command")
    value = command.text
    if not value.startswith("^C^C"):
        raise ValueError("Unexpected CadStudio macro")
    # The manually loaded partial menu may remain visible in another document.
    # Load the legacy LISP there too, including for the four palette shortcuts.
    action = value[4:]
    if action.startswith("(if "):
        prefix, _, action = action.partition(";")
        if "*cadstudio-version*" not in prefix or not action:
            raise ValueError("Unexpected CadStudio loader")
    if action in ("_.ADCENTER;", "_.QUICKCALC;"):
        return
    if action == "_.SELECTSIMILAR;":
        action = "CSTSELSIM;"
    command.text = (f'^C^C(if (not (equal *cst-mbcs* "{version}")) '
                    f'{_LEGACY_LOAD});{action}')


_CATALOG_OPEN = '''(if (= (getvar "LISPSYS") 0)
    (open path mode)
    (open path mode "utf8"))'''
_SELECT = r'''(defun c:CSTSELSIM (/ sample data selection)
  (if (>= (atof (getvar "ACADVER")) 18.1)
    (command "_.SELECTSIMILAR")
    (if (setq sample (car (entsel "\nВыберите образец для поиска по типу и слою: ")))
      (progn
        (setq data (entget sample)
              selection (ssget "_X" (list (assoc 0 data)
                (cons 8 (cadlo:literal (cdr (assoc 8 data))))
                (cons 410 (cadlo:literal (cadlo:space))))))
        (if selection (sssetfirst nil selection)))))
  (princ))'''

# AutoCAD 2012 introduced command-s. Do not redefine the built-in symbol
# or replace it for newer hosts, especially in their *error* handlers.
_COMMANDS = (
    '"_.UNDO" "_End"', '"_.UNDO" "_Begin"', '"_.DRAWORDER" selection "" "_Front"',
    '"_.REGEN"', '"_.LAYOUT" "_Copy" (vla-get-Name selected) name',
    '"_.LAYOUT" "_Copy" selected value',
)

_BRIDGE = r'''
(if (< (atof (getvar "ACADVER")) 20.0)
  (progn
    (defun c:CADSTUDIOPALETTE () (cadstudio-open nil))
    (defun c:CADSTUDIOFRAMES () (cadstudio-open "frames"))
    (defun c:CADSTUDIOSTAMP () (cadstudio-open "stamp"))
    (defun c:CADSTUDIOBOOK () (cadstudio-open "book"))
    (defun c:CADSTUDIOISSUE () (cadstudio-open "release"))
    (if (findfile (strcat @BASE@ "legacy/Bridge.lsp"))
      (load (strcat @BASE@ "legacy/Bridge.lsp"))
      (prompt "\nНе найден файл Bridge.lsp. Переустановите CadStudio."))))
(setq *cst-mbcs* *cadstudio-version*)
(princ)
'''

_START = r''';;; APPLOAD this file explicitly on older Windows AutoCAD.
;;; No edits to startup scripts, support paths or security settings.
(vl-load-com)
(defun cadlegacy:menu (file / groups found)
  (setq groups (vla-get-MenuGroups (vlax-get-acad-object))
        found (vl-catch-all-apply 'vla-Item (list groups "CADSTUDIO")))
  (if (vl-catch-all-error-p found)
    (vla-Load groups file)))

(defun cadlegacy:start (/ version base year dll menu)
  (setq version (atof (getvar "ACADVER")) base @BASE@)
  (cond
    ((or (< version 17.0) (>= version 24.0))
     (prompt "\nЭтот файл предназначен для AutoCAD с 2007 по 2020 год."))
    ((not (findfile (strcat base "legacy/CadStudio.lsp")))
     (prompt "\nНе найден CadStudio.lsp. Проверьте установку CadStudio."))
    (T
     (load (strcat base "legacy/CadStudio.lsp"))
     (if (>= version 18.0)
       (progn
         (setq menu (strcat base "legacy/CadStudio.cuix"))
         (if (and (findfile menu)
                  (vl-catch-all-error-p (vl-catch-all-apply 'cadlegacy:menu (list menu))))
           (prompt "\nНе удалось загрузить ленту. Выберите CadStudio.cuix в окне CUILOAD."))))
     (if (and (>= version 20.0) (not (car (atoms-family 1 '("CADSTUDIOSHOWTOOL")))))
       (progn
         (setq year (cdr (assoc (substr (getvar "ACADVER") 1 4)
                    '(("20.0" . "2015") ("20.1" . "2016") ("21.0" . "2017")
                      ("22.0" . "2018") ("23.0" . "2019") ("23.1" . "2020")))))
         (if (and year (findfile (setq dll (strcat base year "/CadStudio.Palette.dll"))))
           (vl-catch-all-apply 'vl-cmdf (list "_.NETLOAD" dll)))))
     (if (car (atoms-family 1 '("CADSTUDIOSHOWTOOL")))
       (cadstudio-open nil)
       (prompt "\nПанель не загрузилась. Проверьте версию и установку CadStudio."))))
  (princ))
(cadlegacy:start)
'''


def _encode(source):
    base = f'(strcat {_PROGRAM_FILES} "{_CONTENTS}")'
    return source.replace("@BASE@", base).replace("\n", "\r\n").encode("cp1251")


def _lisp(source):
    if source.count(_CATALOG_OPEN) != 1 or source.count("products-v1.tsv") != 1:
        raise ValueError("Review legacy catalog encoding")
    source = source.replace(_CATALOG_OPEN, "(open path mode)")
    # This edition only reads ANSI catalogs. Keep the table headings in
    # their original encoding and omit the Unicode-only editor reader.
    start = source.index("(defun cadlang:unicode ()")
    end = source.index("(defun cadlang:headers ", start)
    source = source[:start] + "(defun cadlang:lookup (keys all) nil)\n\n" + source[end:]
    # Never append ANSI rows to the same file used by the Unicode edition.
    source = source.replace("products-v1.tsv", "products-v1-1251.tsv")
    current_select = '(defun c:CSTSELSIM () (command "_.SELECTSIMILAR") (princ))'
    if source.count(current_select) != 1:
        raise ValueError("Review selection by sample")
    source = source.replace(current_select, _SELECT)
    count = source.count("(command-s ")
    for args in _COMMANDS:
        command = f"(command-s {args})"
        count -= source.count(command)
        source = source.replace(command, f'(if (< (atof (getvar "ACADVER")) 18.2) (vl-cmdf {args}) {command})')
    if count:
        raise ValueError("New command-s usage needs a pre-2012 fallback")
    # These four literals also appear in command-line prompts. Keep them
    # readable in ANSI, where superscript two and slashed O are unavailable.
    source = source.replace("²", "2").replace("Ø", "диам. ")
    return _encode(source + _BRIDGE)


def build(source_dir: Path, target_dir: Path):
    """Create the three manual/legacy files in CadStudio.bundle/Contents/legacy."""
    if source_dir.resolve() == target_dir.resolve():
        raise ValueError("Keep the original files intact")
    source = (source_dir / "CadStudio.lsp").read_text(encoding="utf-8-sig")
    version = re.search(r'\(setq\s+\*cadstudio-version\*\s+"([0-9.]+)"\)', source)
    if not version:
        raise ValueError("Missing version in CadStudio.lsp")
    lisp = _lisp(source)
    target_dir.mkdir(parents=True, exist_ok=True)
    (target_dir / "CadStudio.lsp").write_bytes(lisp)
    (target_dir / "Start.lsp").write_bytes(_encode(_START))
    # AutoCAD 2010 introduced CUIx. Earlier hosts use the palette or commands.
    _rewrite_archive(source_dir / "CadStudio.cuix", target_dir / "CadStudio.cuix",
                     18, 0, version.group(1))
