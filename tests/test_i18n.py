import math
import re
import unittest

from roms_dashboard.settings import DEFAULT_LANGUAGE, LANGUAGES
from roms_dashboard.ui.canvas import Canvas
from roms_dashboard.ui.font import get_font
from roms_dashboard.ui.format import format_int, format_pct, format_size
from roms_dashboard.ui.i18n import LANGUAGE_NAMES, STRINGS, tr
from roms_dashboard.ui.views import (
    DONUT_CAPTION_OFFSET_Y,
    DONUT_HOLE_RADIUS,
    DONUT_PCT_OFFSET_Y,
)

FONT_SIZES = ("small", "normal", "bold", "title", "huge")
PLACEHOLDER = re.compile(r"\{(\w+)\}")


def placeholders(text: str) -> set[str]:
    return set(PLACEHOLDER.findall(text))


class CatalogTests(unittest.TestCase):
    def test_languages_and_names(self):
        self.assertEqual(LANGUAGES, ("en", "es", "fr", "it", "de"))
        self.assertEqual(DEFAULT_LANGUAGE, "en")
        self.assertEqual(set(LANGUAGE_NAMES), set(LANGUAGES))
        self.assertEqual(LANGUAGE_NAMES["en"], "English")
        self.assertEqual(LANGUAGE_NAMES["es"], "Español")
        self.assertEqual(LANGUAGE_NAMES["fr"], "Français")
        self.assertEqual(LANGUAGE_NAMES["it"], "Italiano")
        self.assertEqual(LANGUAGE_NAMES["de"], "Deutsch")

    def test_english_catalog_is_complete(self):
        english = STRINGS["en"]
        self.assertEqual(len(english), 71)
        for key, text in english.items():
            self.assertTrue(text.strip(), key)

    def test_catalogs_share_keys_and_placeholders(self):
        english = STRINGS["en"]
        for lang in LANGUAGES:
            catalog = STRINGS[lang]
            if not catalog:
                continue  # a locale is added by its own task (T7-T10)
            self.assertEqual(set(catalog), set(english), lang)
            for key, text in catalog.items():
                self.assertEqual(
                    placeholders(text), placeholders(english[key]), f"{lang}:{key}"
                )

    def test_every_character_has_a_glyph_in_every_size(self):
        for lang, catalog in STRINGS.items():
            for key, text in catalog.items():
                for size in FONT_SIZES:
                    glyphs = get_font(size).glyphs
                    for ch in text:
                        self.assertIn(ch, glyphs, f"{lang}:{key}:{ch!r} in {size}")

    def test_language_names_have_glyphs(self):
        for name in LANGUAGE_NAMES.values():
            for size in FONT_SIZES:
                glyphs = get_font(size).glyphs
                for ch in name:
                    self.assertIn(ch, glyphs, f"{name!r} in {size}")


class TrTests(unittest.TestCase):
    def test_lookup_and_placeholders(self):
        self.assertEqual(tr("en", "status.scanning"), "SCANNING")
        self.assertEqual(tr("en", "status.synced", stamp="23:59"), "SYNCED 23:59")
        self.assertEqual(tr("en", "common.count_of", count="1", total="2"), "1 of 2")

    def test_unknown_language_falls_back_to_english(self):
        self.assertEqual(tr("pt", "status.scanning"), "SCANNING")

    def test_unknown_key_falls_back_to_the_key(self):
        self.assertEqual(tr("en", "nope.key"), "nope.key")

    def test_missing_placeholder_keeps_the_raw_text(self):
        self.assertEqual(tr("en", "status.synced"), "SYNCED {stamp}")

    def test_extra_placeholders_are_ignored(self):
        self.assertEqual(tr("en", "status.scanning", stamp="x"), "SCANNING")


class NumberFormatTests(unittest.TestCase):
    def test_separators_per_language(self):
        self.assertEqual(format_int(15295, "en"), "15,295")
        self.assertEqual(format_int(15295, "es"), "15.295")
        self.assertEqual(format_int(15295, "fr"), "15\u202f295")
        self.assertEqual(format_int(15295, "it"), "15.295")
        self.assertEqual(format_int(15295, "de"), "15.295")
        self.assertEqual(format_size(91.8 * 1024**3, "en"), "91.8 GB")
        self.assertEqual(format_size(91.8 * 1024**3, "es"), "91,8 GB")
        self.assertEqual(format_size(91.8 * 1024**3, "fr"), "91,8 GB")
        self.assertEqual(format_pct(92.4, "de"), "92%")


class LayoutBudgetTests(unittest.TestCase):
    """Every string must fit its fixed width in every language."""

    def setUp(self):
        self.canvas = Canvas(640, 480)

    def test_status_chip_fits_the_header(self):
        # The title and the console chip end at x = 213; the status chip is
        # drawn at the right edge, so it can be at most 400 px wide.
        for lang in LANGUAGES:
            for key, params in (
                ("status.scanning", {}),
                ("status.error", {}),
                ("status.synced", {"stamp": "23:59"}),
                ("status.no_data", {}),
            ):
                text = tr(lang, key, **params)
                self.assertLessEqual(
                    self.canvas.text_width(text, "bold") + 22, 400, f"{lang}:{key}"
                )

    def test_tab_titles_fit_a_fifth_of_the_strip(self):
        for lang in LANGUAGES:
            for key in STRINGS["en"]:
                if not key.startswith("tab."):
                    continue
                text = tr(lang, key)
                self.assertLessEqual(
                    self.canvas.text_width(text, "bold"), 112, f"{lang}:{key}"
                )

    def test_footer_hints_fit(self):
        def row_width(pairs):
            x = 14
            for key, label in pairs:
                x += self.canvas.text_width(key, "small") + 8 + 5
                x += self.canvas.text_width(label, "small") + 11
            return x

        for lang in LANGUAGES:
            rows = [
                [
                    ("L1/R1", tr(lang, "hint.view")),
                    ("Start/Select", tr(lang, "hint.exit")),
                ],
                [
                    ("L1/R1", tr(lang, "hint.view")),
                    ("Up/Down", tr(lang, "hint.move")),
                    ("Start/Select", tr(lang, "hint.exit")),
                ],
                [
                    ("Up/Down", tr(lang, "hint.move")),
                    ("Left/Right", tr(lang, "hint.change")),
                    ("A", tr(lang, "hint.select")),
                    ("B", tr(lang, "hint.back")),
                ],
            ]
            for pairs in rows:
                self.assertLessEqual(row_width(pairs), 590, f"{lang}: {pairs}")

    def test_settings_labels_and_chips_fit(self):
        for lang in LANGUAGES:
            for key in (
                "settings.sync_on_start",
                "settings.force_sync",
                "settings.language",
                "settings.theme",
            ):
                self.assertLessEqual(
                    self.canvas.text_width(tr(lang, key), "normal"), 240, f"{lang}:{key}"
                )
            for key in (
                "settings.on",
                "settings.off",
                "settings.sync_now",
                "settings.unavailable",
                "status.scanning",
            ):
                self.assertLessEqual(
                    self.canvas.text_width(tr(lang, key), "small") + 12,
                    160,
                    f"{lang}:{key}",
                )

    def test_empty_messages_fit(self):
        for lang in LANGUAGES:
            for key in (
                "overview.no_roms",
                "common.no_systems",
                "common.no_selection",
                "storage.none",
            ):
                self.assertLessEqual(
                    self.canvas.text_width(tr(lang, key), "normal"), 260, f"{lang}:{key}"
                )

    def test_donut_caption_stays_inside_the_hole(self):
        """The coverage caption must fit the hole of the donut (views.py).

        The caption is centered on the center of the donut, DONUT_CAPTION_OFFSET_Y
        rows below it, inside a hole of radius DONUT_HOLE_RADIUS. Every glyph
        pixel keeps one free pixel on each side inside the hole and the caption
        shares no row with the percentage drawn above it, so a longer
        translation fails here instead of crossing the ring on screen.

        The text width alone is not a usable budget: the chord of the hole at
        the lowest row of the caption is 2 * sqrt(27**2 - 16.5**2) = 42.7 px
        and "imagen" is 42 px wide, so the advance width fits, but the
        requested margin of one pixel per side (44 px) does not, although the
        glyphs stay 1.9 px away from the ring. The check below draws the
        glyphs at the real geometry of views.py.
        """
        cx = cy = 60
        white = (255, 255, 255)

        def has_ink(canvas: Canvas, x: int, y: int) -> bool:
            index = (y * canvas.width + x) * 3
            return any(canvas.buffer[index : index + 3])

        def ink_rows(canvas: Canvas) -> list[int]:
            return [
                y
                for y in range(canvas.height)
                if any(has_ink(canvas, x, y) for x in range(canvas.width))
            ]

        # "100%" is the widest and tallest percentage the donut can show.
        percentage = Canvas(120, 120)
        width = percentage.text_width("100%", "title")
        percentage.draw_text(
            cx - width // 2, cy + DONUT_PCT_OFFSET_Y, "100%", white, "title"
        )
        percentage_last_row = max(ink_rows(percentage))

        for lang in LANGUAGES:
            text = tr(lang, "overview.image")
            canvas = Canvas(120, 120)
            width = canvas.text_width(text, "small")
            canvas.draw_text(
                cx - width // 2, cy + DONUT_CAPTION_OFFSET_Y, text, white, "small"
            )
            self.assertGreater(
                min(ink_rows(canvas)), percentage_last_row, f"{lang}: {text!r}"
            )
            for y in range(canvas.height):
                for x in range(canvas.width):
                    if not has_ink(canvas, x, y):
                        continue
                    for dx in (-1, 1):
                        self.assertLess(
                            math.hypot(x + dx + 0.5 - cx, y + 0.5 - cy),
                            DONUT_HOLE_RADIUS,
                            f"{lang}: {text!r} at ({x}, {y})",
                        )

    def test_gamelist_detail_line_fits_the_panel(self):
        """The gamelist line is drawn with fit_text(..., right_w - 24) (views.py).

        The right panel of the overview leaves right_w - 24 = 276 px. The worst
        case is five digits of entries and four of unlisted ROMs, formatted the
        way the app formats them in each language; a wider line would be cut
        with an ellipsis on screen.
        """
        for lang in LANGUAGES:
            text = tr(
                lang,
                "overview.gamelist_detail",
                entries=format_int(15295, lang),
                unlisted=format_int(1234, lang),
            )
            self.assertLessEqual(
                self.canvas.text_width(text, "small"), 276, f"{lang}: {text!r}"
            )


if __name__ == "__main__":
    unittest.main()
