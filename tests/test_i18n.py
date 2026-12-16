import math
import re
import unittest

from roms_dashboard.settings import DEFAULT_LANGUAGE, LANGUAGES
from roms_dashboard.ui.canvas import Canvas
from roms_dashboard.ui.font import get_font
from roms_dashboard.ui.format import (
    format_int,
    format_pct,
    format_playtime,
    format_seconds,
    format_signed_int,
    format_signed_pct,
    format_signed_size,
    format_size,
)
from roms_dashboard.ui.i18n import LANGUAGE_NAMES, STRINGS, tr
from roms_dashboard.ui.state import SCRAPE_FILTERS, SORT_KEYS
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
        self.assertEqual(len(english), 130)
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

    def test_settings_export_confirm_and_cancel(self):
        expected = {
            "en": ("The report will be saved to:", "Cancel"),
            "es": ("El informe se guardará en:", "Cancelar"),
            "fr": ("Le rapport sera enregistré dans :", "Annuler"),
            "it": ("Il rapporto verrà salvato in:", "Annulla"),
            "de": ("Der Bericht wird gespeichert unter:", "Abbrechen"),
        }
        for lang, (confirm, cancel) in expected.items():
            self.assertEqual(tr(lang, "settings.export_confirm"), confirm, lang)
            self.assertEqual(tr(lang, "settings.cancel"), cancel, lang)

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

    def test_signed_and_duration_formats_per_language(self):
        for lang, expected in (
            ("en", "12.4"),
            ("es", "12,4"),
            ("fr", "12,4"),
            ("it", "12,4"),
            ("de", "12,4"),
        ):
            self.assertEqual(format_seconds(12.4, lang), expected, lang)
        for lang, expected in (
            ("en", "+1,234"),
            ("es", "+1.234"),
            ("fr", "+1\u202f234"),
            ("it", "+1.234"),
            ("de", "+1.234"),
        ):
            self.assertEqual(format_signed_int(1234, lang), expected, lang)
        self.assertEqual(format_signed_int(-1234, "en"), "-1,234")
        self.assertEqual(format_signed_int(0, "fr"), "0")
        self.assertEqual(format_signed_size(12.3 * 1024**3, "es"), "+12,3 GB")
        self.assertEqual(format_signed_size(-12.3 * 1024**3, "fr"), "-12,3 GB")
        self.assertEqual(format_signed_size(0, "it"), "0 B")
        self.assertEqual(format_signed_pct(1.2, "es"), "+1,2%")
        self.assertEqual(format_signed_pct(-3.4, "en"), "-3.4%")
        self.assertEqual(format_signed_pct(1.2, "de"), "+1,2%")
        self.assertEqual(format_signed_pct(0, "de"), "0%")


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
                ("status.scanning_progress", {"done": "62", "total": "62"}),
                ("status.error", {}),
                ("status.synced", {"stamp": "23:59"}),
                ("status.synced_duration", {"stamp": "23:59", "seconds": "12.4"}),
                ("status.no_data", {}),
            ):
                text = tr(lang, key, **params)
                self.assertLessEqual(
                    self.canvas.text_width(text, "bold") + 22, 400, f"{lang}:{key}"
                )

    def test_tab_titles_fit_the_strip(self):
        # The seven tab titles share the 640 px strip; each one is budgeted
        # in bold with 16 px of padding.
        for lang in LANGUAGES:
            total = 0
            for key in STRINGS["en"]:
                if not key.startswith("tab."):
                    continue
                total += self.canvas.text_width(tr(lang, key), "bold") + 16
            self.assertLessEqual(total, 640, lang)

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
                    ("L1/R1", tr(lang, "hint.view")),
                    ("Up/Down", tr(lang, "hint.move")),
                    ("X", tr(lang, "hint.sort")),
                    ("Y", tr(lang, "hint.filter")),
                    ("Start/Select", tr(lang, "hint.exit")),
                ],
                [
                    ("L1/R1", tr(lang, "hint.view")),
                    ("Up/Down", tr(lang, "hint.move")),
                    ("Y", tr(lang, "hint.filter")),
                    ("Start/Select", tr(lang, "hint.exit")),
                ],
                [
                    ("L1/R1", tr(lang, "hint.view")),
                    ("Up/Down", tr(lang, "hint.move")),
                    ("Start/Select", tr(lang, "hint.exit")),
                ],
                [
                    ("L1/R1", tr(lang, "hint.view")),
                    ("Up/Down", tr(lang, "hint.move")),
                    ("A", tr(lang, "hint.change")),
                    ("B", tr(lang, "hint.back")),
                ],
                [
                    ("Up/Down", tr(lang, "hint.move")),
                    ("A", tr(lang, "hint.select")),
                    ("B", tr(lang, "hint.back")),
                ],
            ]
            for pairs in rows:
                self.assertLessEqual(row_width(pairs), 590, f"{lang}: {pairs}")

    def test_systems_header_chips_fit_next_to_the_title(self):
        """The sort and extension chips sit left of the count chip (views.py).

        The title starts at x = 26 and the count chip ends at x = 362; a chip
        is drawn only while its left edge is at least 8 px right of the title.
        With a three-digit system count the three chips always fit.
        """
        for lang in LANGUAGES:
            title_right = 26 + self.canvas.text_width(tr(lang, "systems.title"), "bold")
            ext_w = self.canvas.text_width(tr(lang, "ext.all"), "small") + 10
            count_w = (
                self.canvas.text_width(
                    tr(lang, "common.sys_count", count=format_int(123, lang)), "small"
                )
                + 10
            )
            for key in SORT_KEYS:
                sort_w = self.canvas.text_width(tr(lang, f"sort.{key}"), "small") + 10
                left = 362 - count_w - 6 - sort_w - 6 - ext_w
                self.assertGreaterEqual(left, title_right + 8, f"{lang}: sort.{key}")

    def test_scraping_filter_chip_fits_the_list_header(self):
        """The filter chip is right-aligned on the row of the list title (views.py).

        The list panel is 612 px wide with 12 px of padding on each side, so
        the title and the chip share 588 px.
        """
        for lang in LANGUAGES:
            title_w = self.canvas.text_width(
                tr(lang, "scraping.coverage_by_system"), "bold"
            )
            for name in SCRAPE_FILTERS:
                chip_w = self.canvas.text_width(tr(lang, f"filter.{name}"), "small") + 10
                self.assertLessEqual(
                    title_w + 12 + chip_w, 588, f"{lang}: filter.{name}"
                )

    def test_delta_line_fits_the_screen(self):
        for lang in LANGUAGES:
            text = tr(
                lang,
                "delta.since",
                roms="+1.234",
                size="+12,3 GB",
                image="+1,2%",
                desc="-3,4%",
            )
            self.assertLessEqual(
                self.canvas.text_width(text, "small"), 608, f"{lang}: {text!r}"
            )

    def test_health_labels_fit(self):
        for lang in LANGUAGES:
            for key in STRINGS["en"]:
                if not key.startswith("finding."):
                    continue
                text = tr(lang, key)
                self.assertLessEqual(
                    self.canvas.text_width(text, "normal"), 230, f"{lang}:{key}"
                )
                self.assertLessEqual(
                    self.canvas.text_width(text, "bold"), 220, f"{lang}:{key}"
                )
            self.assertLessEqual(
                self.canvas.text_width(tr(lang, "health.none"), "normal"),
                260,
                lang,
            )
            self.assertLessEqual(
                self.canvas.text_width(tr(lang, "health.top"), "bold"),
                220,
                lang,
            )
            count = tr(lang, "health.issue_count", count="1.234")
            self.assertLessEqual(
                self.canvas.text_width(count, "small"), 110, f"{lang}: {count!r}"
            )

    def test_settings_labels_and_chips_fit(self):
        for lang in LANGUAGES:
            for key in (
                "settings.sync_on_start",
                "settings.force_sync",
                "settings.language",
                "settings.theme",
                "settings.export_report",
                "settings.show_battery",
                "settings.show_clock",
            ):
                self.assertLessEqual(
                    self.canvas.text_width(tr(lang, key), "normal"), 240, f"{lang}:{key}"
                )
            for key in (
                "settings.on",
                "settings.off",
                "settings.sync_now",
                "settings.unavailable",
                "settings.export_now",
                "status.scanning",
            ):
                self.assertLessEqual(
                    self.canvas.text_width(tr(lang, key), "small") + 12,
                    160,
                    f"{lang}:{key}",
                )

    def test_idle_exit_label_and_values_fit(self):
        """The idle exit label and its values are drawn in the normal font."""
        for lang in LANGUAGES:
            self.assertLessEqual(
                self.canvas.text_width(tr(lang, "settings.idle_timeout"), "normal"),
                240,
                f"{lang}:settings.idle_timeout",
            )
            for text in (
                tr(lang, "settings.idle_never"),
                tr(lang, "settings.idle_minutes", minutes="30"),
            ):
                self.assertLessEqual(
                    self.canvas.text_width(text, "normal"), 160, f"{lang}: {text!r}"
                )

    def test_profile_cards_fit_their_card(self):
        """The Profile cards are 147 px wide with 12 px of padding (profile_view.py).

        The label is drawn as it is, so it has to fit the 123 px of the card;
        the sub is fitted to the same width, which must never cut it.
        """
        for lang in LANGUAGES:
            for key, params in (
                ("profile.genres", {}),
                ("profile.genres.sub", {"count": format_int(1234, lang)}),
                ("profile.years", {}),
                ("profile.years.sub", {"first": 1957, "last": 2024}),
                ("profile.played", {}),
                ("profile.played.sub", {"time": format_playtime(1234 * 3600, lang)}),
                ("profile.favorites", {}),
                ("profile.favorites.sub", {"pct": format_pct(100)}),
            ):
                text = tr(lang, key, **params)
                self.assertLessEqual(
                    self.canvas.text_width(text, "small"), 123, f"{lang}:{key}"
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
