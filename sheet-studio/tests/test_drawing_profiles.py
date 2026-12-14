"""Drawing settings, paper coordinates and title block grids without CAD."""
import unittest

from drawing import REGIONS, TERMS, drawing_settings, frame_spec
from languages import CODES
from stamp import new_stamp, paper_size, validate
from stamp_forms import FORM_FIELDS, form_geometry


class DrawingProfiles(unittest.TestCase):
    def test_existing_drafts_retain_spds_geometry(self):
        stamp = new_stamp()
        old = {k: v for k, v in stamp.items() if not k.startswith("drawing_")}
        restored = validate(old, stamp["id"])
        self.assertEqual(restored, stamp)
        self.assertEqual((stamp["form"], stamp["drawing_locale"], stamp["drawing_profile"]), (3, "ru", "ru"))
        self.assertEqual(frame_spec(restored, 297, 210), (5, 5, 5, 20, 50))
        self.assertEqual(frame_spec(restored, 210, 297), (20, 5, 5, 5, 50))

    def test_drawing_language_is_independent_of_region(self):
        for region, profile in REGIONS.items():
            with self.subTest(region=region):
                settings = dict(drawing_language="fr", drawing_locale="fr",
                                drawing_region=region, drawing_profile=profile)
                self.assertEqual(drawing_settings(settings), settings)
        for key in ("drawing_language", "drawing_profile", "drawing_locale", "drawing_region"):
            for value in (None, [], "unknown"):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    validate({**new_stamp(), key: value}, "test")

    def test_ansi_dimensions_and_paper_restrictions(self):
        stamp = dict(new_stamp(), form=7, standard="ansi", drawing_profile="us",
                     format="ANSI A", bottom_margin=10)
        self.assertEqual(paper_size(validate(stamp, "test")), (215.9, 279.4))
        self.assertEqual(paper_size(stamp, "landscape"), (279.4, 215.9))
        self.assertEqual(paper_size(dict(stamp, format="ANSI E")), (1117.6, 863.6))
        for changes in (dict(standard="iso"), dict(standard="gost"), dict(multiple=2),
                        dict(format="A4"), dict(form=9), dict(form=True)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate({**stamp, **changes}, "test")

    def test_regional_border_geometry_in_both_orientations(self):
        cases = [
            ("iso", 210, 297, (20, 10, 10, 10, 70)),
            ("cn", 297, 420, (25, 5, 5, 5, 70)),
            ("cn", 420, 594, (25, 10, 10, 10, 70)),
            ("br", 420, 594, (20, 10, 10, 10, 70)),
            ("br", 594, 841, (20, 10, 10, 10, 100)),
            ("us", 215.9, 279.4, (12.7, 10, 12.7, 12.7, 70)),
        ]
        for profile, w, h, expected in cases:
            data = dict(standard="ansi" if profile == "us" else "iso", drawing_profile=profile)
            with self.subTest(profile=profile, size=(w, h)):
                self.assertEqual(frame_spec(data, w, h), expected)
                self.assertEqual(frame_spec(data, h, w), expected)

    def test_every_grid_is_tiled_once_and_keeps_all_editable_fields(self):
        for form, size in enumerate(((185, 55), (185, 55), (185, 40), (185, 15),
                                     (180, 66), (180, 56)), start=3):
            with self.subTest(form=form):
                grid = form_geometry(dict(new_stamp(), form=form))
                widths, heights = grid["widths"], grid["heights"]
                self.assertEqual((sum(widths), sum(heights)), size)
                expected = [(r, c) for r in range(len(heights)) for c in range(len(widths))]
                actual = []
                for cell in grid["cells"]:
                    self.assertLessEqual(cell["r"], cell["r2"])
                    self.assertLessEqual(cell["c"], cell["c2"])
                    actual.extend((r, c) for r in range(cell["r"], cell["r2"] + 1)
                                  for c in range(cell["c"], cell["c2"] + 1))
                self.assertCountEqual(actual, expected)
                if form in FORM_FIELDS:
                    self.assertCountEqual([c["key"] for c in grid["cells"] if c["key"]], FORM_FIELDS[form])

    def test_static_labels_localized_but_user_text_preserved(self):
        for lang in CODES:
            for form in range(3, 9):
                with self.subTest(lang=lang, form=form):
                    stamp = dict(new_stamp(), form=form, drawing_locale=lang)
                    stamp["fields"]["code"] = "Лист"
                    # Stub the user-editable positions. The editor translates default roles.
                    for row in stamp["people"]:
                        row["role"] = ""
                    cells = form_geometry(stamp)["cells"]
                    self.assertEqual(next(c["text"] for c in cells if c["key"] == "code"), "Лист")
                    fixed = [c["text"] for c in cells if not c["key"] and c["text"]]
                    self.assertIn(TERMS[lang]["Дата"], fixed)
                    if lang != "ru":
                        self.assertNotRegex(" ".join(fixed), "[А-Яа-яЁё]")
