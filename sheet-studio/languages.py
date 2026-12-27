"""Local UI preferences and translation catalogs, separate from DWG data."""

from functools import lru_cache
import json
from pathlib import Path

ROOT = Path(__file__).parent
# The column order is shared by the catalogs. Russian is the source language.
COLUMNS = ("en", "de", "es", "fr", "pt", "zh", "hi", "ar", "bn", "ur")
CODES = ("ru", *COLUMNS)
CATALOGS = ("lang-systems.json", "lang-air.json", "lang-sheets.json", "lang-commands.json", "lang-ui.json")


def current(store):
    try:
        raw = store.read("language", {})
        code = raw.get("language") if isinstance(raw, dict) else None
        return code if code in CODES else ""
    except (OSError, ValueError):
        return ""


@lru_cache(maxsize=1)
def _load():
    result = {}
    for filename in CATALOGS:
        with (ROOT / filename).open(encoding="utf-8-sig") as source:
            rows = json.load(source)
            if filename == "lang-air.json":
                # These captions mean different things in stamp and air tools.
                result.update({"air/" + key: rows[key] for key in ("Подпись", "По ширине")})
            result.update(rows)
    return result


@lru_cache(maxsize=len(COLUMNS))
def messages(code):
    index = COLUMNS.index(code)
    from drawing import TERMS
    return {**TERMS[code], **{key: (row[index] if index < len(row) and row[index] else row[0])
            for key, row in _load().items()}}


def translator(store):
    """Translate a known UI label. Never pass arbitrary drawing or imported data here."""
    code = current(store)
    labels = messages(code) if code in COLUMNS else {}
    return lambda key: labels.get(key, key)


def preference(store, change=None, known=None):
    if change is not None:
        code = change.get("language")
        if code not in CODES or len(change) != 1:
            raise ValueError("Выберите язык из списка.")
    else:
        code = current(store)
        if known == code:
            return {"language": code, "unchanged": True}
    data = {"language": code, "messages": {} if code in ("", "ru") else messages(code)}
    if change is not None:
        store.write("language", {"language": code})
    return data
