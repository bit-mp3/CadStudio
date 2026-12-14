"""Drawing settings. UI preferences never modify a saved DWG by themselves."""
from pathlib import Path
import json

TERMS = json.loads(Path(__file__).with_name("drawing-terms.json").read_text(encoding="utf-8-sig"))
FAMILIES = ("ru", "iso", "cn", "br", "us")
ANSI_PAPER = {"ANSI " + key: (round(a * 25.4, 1), round(b * 25.4, 1))
              for key, a, b in (("A", 8.5, 11), ("B", 11, 17), ("C", 17, 22),
                                ("D", 22, 34), ("E", 34, 44))}
# These regional choices share the ISO drawing grid. A country name is not
# a claim that the template implements that country's full set of rules.
REGIONS = {"ru": "ru", "iso": "iso", "cn": "cn", "br": "br", "us": "us",
           **dict.fromkeys("de gb fr es pt in eg bd pk ae sa".split(), "iso")}


def term(stamp, key):
    code = (stamp or {}).get("drawing_locale", "ru")
    return TERMS.get(code, TERMS["ru"]).get(key, key)


def drawing_settings(raw):
    locale = raw.get("drawing_locale", "ru")
    family = raw.get("drawing_profile", "ru")
    region = raw.get("drawing_region", "auto")
    lang = raw.get("drawing_language", "auto")
    if (family not in FAMILIES or not isinstance(locale, str) or locale not in TERMS or
            not isinstance(region, str) or region not in ("auto", *REGIONS) or
            not isinstance(lang, str) or lang not in ("auto", *TERMS)):
        raise ValueError("Выбери язык и стандарт чертежа.")
    return dict(drawing_locale=locale, drawing_profile=family, drawing_region=region, drawing_language=lang)


def frame_spec(stamp, width, height):
    stamp = stamp or {}
    family = stamp.get("drawing_profile", "ru")
    short = min(width, height)
    if stamp.get("standard", "gost") == "gost":
        bottom = stamp.get("bottom_margin", 5)
        if abs(width - 297) <= .05 and abs(height - 210) <= .05:
            return 5, bottom, 5, 20, 50
        return 20, bottom, 5, 5, 50
    if family == "cn":
        other = 10 if short >= 419.95 else 5
        return 25, stamp.get("bottom_margin", other), other, other, 70
    if family == "us":
        return 12.7, stamp.get("bottom_margin", 10), 12.7, 12.7, 70
    if family in ("iso", "br"):
        return 20, stamp.get("bottom_margin", 10), 10, 10, 100 if family == "br" and short >= 593.95 else 70
    return 20, stamp.get("bottom_margin", 5), 5, 5, 35
