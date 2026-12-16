import os
import tempfile
import unittest
from dataclasses import FrozenInstanceError

from roms_dashboard.settings import (
    DEFAULT_THEME,
    THEME_NAMES,
    Settings,
    load_settings,
    save_settings,
)
from roms_dashboard.ui.theme import THEMES, THEME_LABELS, get_theme, mix

BASE_FIELDS = (
    "bg",
    "bg_grid",
    "bg_scan",
    "panel",
    "panel_alt",
    "panel_deep",
    "border",
    "border_hi",
    "text",
    "muted",
    "faint",
    "cyan",
    "magenta",
    "violet",
    "lime",
    "amber",
    "green",
    "red",
    "row_text",
)
ACCENTS = ("cyan", "magenta", "violet", "lime", "amber", "green", "red")


def _channel(value: int) -> float:
    v = value / 255.0
    return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4


def _luminance(color) -> float:
    r, g, b = color
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast(a, b) -> float:
    """WCAG 2.x contrast ratio between two opaque sRGB colors."""
    la, lb = _luminance(a), _luminance(b)
    if la < lb:
        la, lb = lb, la
    return (la + 0.05) / (lb + 0.05)


class ThemeTests(unittest.TestCase):
    def test_mix(self):
        self.assertEqual(mix((0, 0, 0), (255, 255, 255), 0.0), (0, 0, 0))
        self.assertEqual(mix((0, 0, 0), (255, 255, 255), 1.0), (255, 255, 255))
        self.assertEqual(mix((0, 0, 0), (200, 100, 50), 0.5), (100, 50, 25))

    def test_every_theme_is_complete(self):
        self.assertEqual(tuple(THEMES), THEME_NAMES)
        self.assertEqual(set(THEME_LABELS), set(THEMES))
        for name, theme in THEMES.items():
            self.assertEqual(theme.name, name)
            for field in BASE_FIELDS:
                color = getattr(theme, field)
                self.assertEqual(len(color), 3, f"{name}.{field}")
                for channel in color:
                    self.assertIsInstance(channel, int)
                    self.assertTrue(0 <= channel <= 255, f"{name}.{field}")
            self.assertEqual(
                theme.card_accents,
                (theme.cyan, theme.magenta, theme.violet, theme.lime),
            )

    def test_themes_are_distinct(self):
        palettes = {
            tuple(getattr(theme, field) for field in BASE_FIELDS)
            for theme in THEMES.values()
        }
        self.assertEqual(len(palettes), len(THEMES))

    def test_cyberpunk_keeps_the_current_values(self):
        t = THEMES["cyberpunk"]
        self.assertEqual(t.bg, (5, 6, 15))
        self.assertEqual(t.bg_grid, (12, 20, 42))
        self.assertEqual(t.bg_scan, (3, 4, 10))
        self.assertEqual(t.panel, (10, 16, 36))
        self.assertEqual(t.panel_alt, (18, 28, 58))
        self.assertEqual(t.panel_deep, (6, 10, 24))
        self.assertEqual(t.border, (32, 51, 94))
        self.assertEqual(t.border_hi, (61, 93, 154))
        self.assertEqual(t.text, (232, 248, 255))
        self.assertEqual(t.muted, (132, 158, 200))
        self.assertEqual(t.faint, (74, 96, 142))
        self.assertEqual(t.cyan, (0, 245, 255))
        self.assertEqual(t.magenta, (255, 43, 214))
        self.assertEqual(t.violet, (150, 110, 255))
        self.assertEqual(t.lime, (198, 255, 61))
        self.assertEqual(t.amber, (255, 176, 32))
        self.assertEqual(t.green, (57, 255, 136))
        self.assertEqual(t.red, (255, 59, 107))
        self.assertEqual(t.row_text, (198, 216, 242))

    def test_knulli_label_and_palette(self):
        self.assertEqual(THEME_LABELS["knulli"], "Knulli")
        self.assertEqual(THEME_NAMES[-1], "knulli")
        self.assertEqual(list(THEMES)[-1], "knulli")
        t = THEMES["knulli"]
        self.assertEqual(t.name, "knulli")
        self.assertEqual(t.bg, (18, 18, 18))
        self.assertEqual(t.bg_grid, (22, 34, 36))
        self.assertEqual(t.bg_scan, (12, 18, 20))
        self.assertEqual(t.panel, (22, 34, 36))
        self.assertEqual(t.panel_alt, (54, 68, 28))
        self.assertEqual(t.panel_deep, (14, 22, 24))
        self.assertEqual(t.border, (40, 56, 60))
        self.assertEqual(t.border_hi, (78, 151, 209))
        self.assertEqual(t.text, (244, 247, 247))
        self.assertEqual(t.muted, (158, 176, 180))
        self.assertEqual(t.faint, (108, 126, 130))
        self.assertEqual(t.cyan, (78, 151, 209))
        self.assertEqual(t.magenta, (202, 202, 110))
        self.assertEqual(t.violet, (126, 170, 210))
        self.assertEqual(t.lime, (170, 184, 86))
        self.assertEqual(t.amber, (214, 180, 90))
        self.assertEqual(t.green, (140, 203, 122))
        self.assertEqual(t.red, (224, 108, 117))
        self.assertEqual(t.row_text, (220, 230, 232))

    def test_knulli_settings_round_trip(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            save_settings(path, Settings(theme="knulli"))
            self.assertEqual(load_settings(path).theme, "knulli")

    def test_derived_colors(self):
        t = THEMES["cyberpunk"]
        self.assertEqual(t.cyan_dim, mix(t.bg, t.cyan, 0.42))
        self.assertEqual(t.magenta_dim, mix(t.bg, t.magenta, 0.38))
        self.assertEqual(t.violet_dim, mix(t.bg, t.violet, 0.40))
        self.assertEqual(t.amber_dim, mix(t.bg, t.amber, 0.40))
        self.assertEqual(t.lime_dim, mix(t.bg, t.lime, 0.38))
        self.assertEqual(t.lime_line, mix(t.bg, t.lime, 0.70))

    def test_contrast_thresholds(self):
        for name, t in THEMES.items():
            self.assertGreaterEqual(contrast(t.text, t.bg), 7.0, f"{name}.text")
            self.assertGreaterEqual(contrast(t.muted, t.bg), 4.5, f"{name}.muted")
            self.assertGreaterEqual(contrast(t.faint, t.bg), 3.0, f"{name}.faint")
            for accent in ACCENTS:
                color = getattr(t, accent)
                self.assertGreaterEqual(
                    contrast(color, t.bg), 3.0, f"{name}.{accent} on bg"
                )
                self.assertGreaterEqual(
                    contrast(color, t.panel_deep), 3.0, f"{name}.{accent} on panel_deep"
                )

    def test_get_theme(self):
        self.assertIs(get_theme("matrix"), THEMES["matrix"])
        self.assertIs(get_theme("nope"), THEMES[DEFAULT_THEME])
        self.assertIs(get_theme(DEFAULT_THEME), THEMES["cyberpunk"])

    def test_theme_is_immutable(self):
        with self.assertRaises(FrozenInstanceError):
            THEMES["cyberpunk"].bg = (0, 0, 0)  # type: ignore[misc]


if __name__ == "__main__":
    unittest.main()
