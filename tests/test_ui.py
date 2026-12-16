import os
import tempfile
import unittest

from roms_dashboard import aggregate
from roms_dashboard.model import Snapshot, SystemStats
from roms_dashboard.ui.canvas import Canvas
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
from roms_dashboard.ui.state import (
    DashboardState,
    SCRAPE_FILTERS,
    SETTINGS_TAB,
    SORT_KEYS,
    TABS,
)


def pixel(canvas, x, y):
    i = (y * canvas.width + x) * 3
    return tuple(canvas.buffer[i : i + 3])


class CanvasTests(unittest.TestCase):
    def test_clear_and_fill_rect_clipping(self):
        c = Canvas(8, 6, (1, 2, 3))
        self.assertEqual(pixel(c, 0, 0), (1, 2, 3))
        c.fill_rect(-2, -2, 4, 4, (200, 100, 50))
        self.assertEqual(pixel(c, 0, 0), (200, 100, 50))
        self.assertEqual(pixel(c, 1, 1), (200, 100, 50))
        self.assertEqual(pixel(c, 2, 2), (1, 2, 3))
        c.fill_rect(7, 5, 5, 5, (9, 9, 9))
        self.assertEqual(pixel(c, 7, 5), (9, 9, 9))
        c.fill_rect(100, 100, 5, 5, (255, 255, 255))  # fully outside, no error

    def test_outline_hline_vline(self):
        c = Canvas(10, 10, (0, 0, 0))
        c.rect(2, 2, 4, 3, (255, 0, 0))
        self.assertEqual(pixel(c, 2, 2), (255, 0, 0))
        self.assertEqual(pixel(c, 5, 2), (255, 0, 0))
        self.assertEqual(pixel(c, 2, 4), (255, 0, 0))
        self.assertEqual(pixel(c, 5, 4), (255, 0, 0))
        self.assertEqual(pixel(c, 3, 3), (0, 0, 0))
        c.hline(0, 9, 5, (0, 255, 0))
        self.assertEqual(pixel(c, 4, 9), (0, 255, 0))
        self.assertEqual(pixel(c, 5, 9), (0, 0, 0))
        c.vline(9, 0, 3, (0, 0, 255))
        self.assertEqual(pixel(c, 9, 2), (0, 0, 255))
        self.assertEqual(pixel(c, 9, 3), (0, 0, 0))

    def test_text_draws_pixels_and_measures_spanish(self):
        c = Canvas(200, 40, (0, 0, 0))
        w = c.text_width("Añadir", "normal")
        self.assertGreater(w, 20)
        self.assertGreater(c.text_width("Añadir", "bold"), 0)
        self.assertGreater(c.text_width("Añadir", "title"), w)
        drawn = c.draw_text(4, 4, "Añadir ROMs", (255, 255, 255), "normal")
        self.assertGreater(drawn, w)
        changed = sum(
            1 for y in range(40) for x in range(200) if pixel(c, x, y) != (0, 0, 0)
        )
        self.assertGreater(changed, 100)
        # Out-of-bounds text must clip without raising.
        c.draw_text(-500, -500, "fuera", (255, 0, 0), "huge")
        c.draw_text(190, 35, "cortado", (255, 0, 0), "title")

    def test_donut_and_fraction(self):
        c = Canvas(60, 60, (0, 0, 0))
        c.draw_donut(30, 30, 20, 10, 0.5, (255, 255, 255), (80, 80, 80), start=-90)
        self.assertEqual(pixel(c, 30, 30), (0, 0, 0))  # hole
        right = pixel(c, 30 + 15, 30)
        left = pixel(c, 30 - 15, 30)
        self.assertEqual(right, (255, 255, 255))
        self.assertEqual(left, (80, 80, 80))
        c.draw_donut(30, 30, 20, 10, 1.0, (0, 255, 0), None, start=-90)
        self.assertEqual(pixel(c, 30 - 15, 30), (0, 255, 0))

    def test_fill_polygon_and_line(self):
        c = Canvas(20, 20, (0, 0, 0))
        c.fill_polygon([(2, 2), (18, 2), (2, 18)], (255, 0, 0))
        self.assertEqual(pixel(c, 4, 4), (255, 0, 0))
        self.assertEqual(pixel(c, 9, 3), (255, 0, 0))
        self.assertEqual(pixel(c, 15, 15), (0, 0, 0))
        c.line(1, 10, 5, 10, (0, 255, 0))
        self.assertEqual(pixel(c, 3, 10), (0, 255, 0))
        c.line(10, 10, 14, 14, (0, 0, 255))
        self.assertEqual(pixel(c, 12, 12), (0, 0, 255))
        c.line(16, 0, 19, 3, (255, 255, 0))
        self.assertEqual(pixel(c, 17, 1), (255, 255, 0))

    def test_save_ppm(self):
        c = Canvas(4, 3, (10, 20, 30))
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "x.ppm")
            c.save_ppm(path)
            with open(path, "rb") as fh:
                data = fh.read()
            self.assertTrue(data.startswith(b"P6\n4 3\n255\n"))
            self.assertEqual(len(data.split(b"\n", 3)[3]), 4 * 3 * 3)


class FormatTests(unittest.TestCase):
    def test_format_size(self):
        self.assertEqual(format_size(0), "0 B")
        self.assertEqual(format_size(1023), "1023 B")
        self.assertEqual(format_size(1024), "1.0 KB")
        self.assertEqual(format_size(1536), "1.5 KB")
        self.assertEqual(format_size(1024**3), "1.0 GB")
        self.assertEqual(format_size(int(50.8 * 1024**3)), "50.8 GB")
        self.assertEqual(format_size(100 * 1024), "100.0 KB")
        self.assertEqual(format_size(5 * 1024**4), "5.0 TB")

    def test_format_size_per_language(self):
        self.assertEqual(format_size(1536, "es"), "1,5 KB")
        self.assertEqual(format_size(1536, "de"), "1,5 KB")
        self.assertEqual(format_size(1536, "it"), "1,5 KB")
        self.assertEqual(format_size(1536, "fr"), "1,5 KB")
        self.assertEqual(format_size(1536, "pt"), "1.5 KB")  # unknown -> English

    def test_format_int_and_pct(self):
        self.assertEqual(format_int(7331), "7,331")
        self.assertEqual(format_int(0), "0")
        self.assertEqual(format_int(999), "999")
        self.assertEqual(format_int(15295, "es"), "15.295")
        self.assertEqual(format_int(15295, "it"), "15.295")
        self.assertEqual(format_int(15295, "de"), "15.295")
        self.assertEqual(format_int(15295, "fr"), "15\u202f295")
        self.assertEqual(format_int(15295, "pt"), "15,295")
        self.assertEqual(format_pct(0), "0%")
        self.assertEqual(format_pct(42.6), "43%")
        self.assertEqual(format_pct(100), "100%")
        self.assertEqual(format_pct(100, "fr"), "100%")

    def test_format_seconds(self):
        self.assertEqual(format_seconds(12.4), "12.4")
        self.assertEqual(format_seconds(12.4, "es"), "12,4")
        self.assertEqual(format_seconds(12.4, "fr"), "12,4")
        self.assertEqual(format_seconds(12.4, "it"), "12,4")
        self.assertEqual(format_seconds(12.4, "de"), "12,4")
        self.assertEqual(format_seconds(0), "0.0")
        self.assertEqual(format_seconds(3, "pt"), "3.0")  # unknown -> English
        # Never a thousands separator.
        self.assertEqual(format_seconds(1234.56), "1234.6")
        self.assertEqual(format_seconds(1234.56, "de"), "1234,6")

    def test_format_signed_int(self):
        self.assertEqual(format_signed_int(1234), "+1,234")
        self.assertEqual(format_signed_int(-5), "-5")
        self.assertEqual(format_signed_int(0), "0")
        self.assertEqual(format_signed_int(0, "es"), "0")
        self.assertEqual(format_signed_int(1234, "es"), "+1.234")
        self.assertEqual(format_signed_int(1234, "it"), "+1.234")
        self.assertEqual(format_signed_int(1234, "de"), "+1.234")
        self.assertEqual(format_signed_int(-1234, "fr"), "-1\u202f234")

    def test_format_signed_size(self):
        self.assertEqual(format_signed_size(12.3 * 1024**3, "es"), "+12,3 GB")
        self.assertEqual(format_signed_size(12.3 * 1024**3), "+12.3 GB")
        self.assertEqual(format_signed_size(-1536), "-1.5 KB")
        self.assertEqual(format_signed_size(-1536, "de"), "-1,5 KB")
        self.assertEqual(format_signed_size(0), "0 B")
        self.assertEqual(format_signed_size(0, "fr"), "0 B")

    def test_format_signed_pct(self):
        self.assertEqual(format_signed_pct(1.2, "es"), "+1,2%")
        self.assertEqual(format_signed_pct(-3.4, "en"), "-3.4%")
        self.assertEqual(format_signed_pct(1.2), "+1.2%")
        self.assertEqual(format_signed_pct(-3.4, "fr"), "-3,4%")
        self.assertEqual(format_signed_pct(100), "+100.0%")
        self.assertEqual(format_signed_pct(0), "0%")
        self.assertEqual(format_signed_pct(0, "de"), "0%")

    def test_format_signed_pct_that_rounds_to_zero(self):
        # A delta too small to show has no sign at all, never "-0.0%".
        self.assertEqual(format_signed_pct(-0.04), "0%")
        self.assertEqual(format_signed_pct(-0.04, "es"), "0%")
        self.assertEqual(format_signed_pct(0.04, "fr"), "0%")
        self.assertEqual(format_signed_pct(-0.001, "de"), "0%")
        self.assertEqual(format_signed_pct(-0.4), "-0.4%")
        self.assertEqual(format_signed_pct(0.4, "es"), "+0,4%")

    def test_format_playtime(self):
        self.assertEqual(format_playtime(0), "0 s")
        self.assertEqual(format_playtime(59), "59 s")
        self.assertEqual(format_playtime(60), "1 min")
        self.assertEqual(format_playtime(3599), "59 min")
        self.assertEqual(format_playtime(3600), "1 h 00 min")
        self.assertEqual(format_playtime(3 * 3600 + 5 * 60), "3 h 05 min")
        self.assertEqual(format_playtime(1234 * 3600), "1,234 h 00 min")
        # Never negative, and a float is cut down to whole seconds.
        self.assertEqual(format_playtime(-90), "0 s")
        self.assertEqual(format_playtime(59.9), "59 s")

    def test_format_playtime_per_language(self):
        self.assertEqual(format_playtime(1234 * 3600, "es"), "1.234 h 00 min")
        self.assertEqual(format_playtime(1234 * 3600, "it"), "1.234 h 00 min")
        self.assertEqual(format_playtime(1234 * 3600, "de"), "1.234 h 00 min")
        self.assertEqual(format_playtime(1234 * 3600, "fr"), "1\u202f234 h 00 min")
        self.assertEqual(format_playtime(1234 * 3600, "pt"), "1,234 h 00 min")
        # Seconds and minutes are below sixty: no separator.
        self.assertEqual(format_playtime(59, "es"), "59 s")
        self.assertEqual(format_playtime(59 * 60, "es"), "59 min")


def sample_snapshot():
    return Snapshot(
        root="/userdata/roms",
        storage_total=112 * 1024**3,
        storage_free=4 * 1024**3,
        systems=[
            SystemStats(
                name="snes",
                display_name="Super Nintendo",
                known=True,
                games=600,
                size_bytes=2 * 1024**3,
                extensions={"7z": 500, "sfc": 100},
                ext_sizes={"7z": 1700 * 1024**2, "sfc": 348 * 1024**2},
                gamelist_entries=590,
                with_image=580,
                with_desc=420,
                unlisted=10,
                missing_image=20,
                missing_desc=180,
                ghost=4,
            ),
            SystemStats(
                name="gb",
                display_name="Game Boy",
                known=True,
                games=590,
                size_bytes=512 * 1024**2,
                extensions={"7z": 590},
                ext_sizes={"7z": 512 * 1024**2},
                gamelist_entries=590,
                with_image=590,
                with_desc=590,
                unlisted=0,
                missing_image=0,
                missing_desc=0,
            ),
            SystemStats(
                name="psx",
                display_name="PlayStation",
                known=True,
                games=120,
                size_bytes=40 * 1024**3,
                extensions={"chd": 100, "cue": 20},
                ext_sizes={"chd": 30 * 1024**3, "cue": 10 * 1024**3},
                gamelist_entries=120,
                with_image=120,
                with_desc=100,
                unlisted=0,
                missing_image=0,
                missing_desc=20,
                ghost=0,
            ),
        ],
    )


class StateTests(unittest.TestCase):
    def setUp(self):
        self.state = DashboardState(sample_snapshot())

    def test_tab_navigation_wraps(self):
        self.assertEqual(
            TABS,
            (
                "overview",
                "systems",
                "storage",
                "scraping",
                "health",
                "profile",
                "settings",
            ),
        )
        self.assertEqual(self.state.tab, 0)
        self.state.handle_action("right")
        self.assertEqual(self.state.tab, 1)
        self.state.handle_action("left")
        self.state.handle_action("left")
        self.assertEqual(self.state.tab, SETTINGS_TAB)

    def test_view_actions_switch_tabs(self):
        self.state.handle_action("next_view")
        self.assertEqual(self.state.tab, 1)
        self.state.handle_action("prev_view")
        self.state.handle_action("prev_view")
        self.assertEqual(self.state.tab, SETTINGS_TAB)
        self.state.handle_action("next_view")
        self.assertEqual(self.state.tab, 0)

    def test_accept_and_back_are_ignored_outside_settings(self):
        for tab in range(SETTINGS_TAB):
            self.state.set_tab(tab)
            self.state.handle_action("accept")
            self.state.handle_action("back")
            self.assertEqual(self.state.tab, tab)
            self.assertFalse(self.state.pending_sync)
            self.assertIsNone(self.state.settings_to_save())

    def test_systems_sort_cycle_and_selection_clamp(self):
        state = self.state
        state.set_tab(1)
        self.assertEqual([s.name for s in state.current_systems()], ["snes", "gb", "psx"])
        state.move(2)
        self.assertEqual(state.selected, 2)
        state.move(10)
        self.assertEqual(state.selected, 2)
        state.move(-10)
        self.assertEqual(state.selected, 0)
        state.cycle_sort()
        self.assertEqual(state.sort_key, "size")
        self.assertEqual([s.name for s in state.current_systems()], ["psx", "snes", "gb"])
        self.assertEqual(state.selected, 0)
        state.cycle_sort()
        self.assertEqual(state.sort_key, "name")
        self.assertEqual([s.display_name for s in state.current_systems()][0].lower(), "game boy")
        state.cycle_sort()
        self.assertEqual(state.sort_key, "coverage")
        state.cycle_sort()
        self.assertEqual(state.sort_key, "games")

    def test_extension_filter_cycles_and_hides_empty_systems(self):
        state = self.state
        state.set_tab(1)
        state.cycle_extension()
        self.assertEqual(state.ext_filter, "7z")  # 500+100 + 590
        self.assertEqual([s.name for s in state.current_systems()], ["gb", "snes"])
        state.cycle_extension()
        self.assertEqual(state.ext_filter, "chd")
        self.assertEqual([s.name for s in state.current_systems()], ["psx"])
        state.cycle_extension()
        self.assertEqual(state.ext_filter, "sfc")
        state.cycle_extension()
        self.assertEqual(state.ext_filter, "cue")
        state.cycle_extension()
        self.assertIsNone(state.ext_filter)
        state.cycle_extension()
        state.clear_extension()
        self.assertIsNone(state.ext_filter)
        self.assertEqual(len(state.current_systems()), 3)

    def test_scrape_filter_cycles_and_applies(self):
        state = self.state
        state.set_tab(3)
        self.assertEqual([s.name for s in state.current_systems()], ["snes", "gb", "psx"])
        state.cycle_scrape_filter()
        self.assertEqual(state.scrape_filter, "complete")
        self.assertEqual([s.name for s in state.current_systems()], ["gb"])
        state.cycle_scrape_filter()
        self.assertEqual(state.scrape_filter, "missing_image")
        self.assertEqual([s.name for s in state.current_systems()], ["snes"])
        state.cycle_scrape_filter()
        self.assertEqual(state.scrape_filter, "missing_desc")
        state.cycle_scrape_filter()
        self.assertEqual(state.scrape_filter, "unlisted")
        self.assertEqual([s.name for s in state.current_systems()], ["snes"])
        state.cycle_scrape_filter()
        self.assertEqual(state.scrape_filter, "all")
        self.assertEqual(len(SCRAPE_FILTERS), 5)

    def test_storage_systems_sorted_by_size(self):
        state = self.state
        state.set_tab(2)
        self.assertEqual([s.name for s in state.current_systems()], ["psx", "snes", "gb"])
        state.move(1)
        self.assertEqual(state.selected_system().name, "snes")

    def test_animation_clock(self):
        from roms_dashboard.ui import state as state_mod
        state = self.state
        self.assertFalse(state.is_animating(100.0))
        state.start_animation(now=100.0)
        self.assertTrue(state.is_animating(100.0))
        self.assertTrue(state.is_animating(100.0 + state_mod.ANIM_TOTAL_MS / 2000.0))
        self.assertFalse(state.is_animating(100.0 + state_mod.ANIM_TOTAL_MS / 1000.0 + 0.01))

    def test_selection_is_per_tab_and_empty_snapshot_safe(self):
        state = self.state
        state.set_tab(1)
        state.move(1)
        state.set_tab(3)
        self.assertEqual(state.selected, 0)
        state.set_tab(1)
        self.assertEqual(state.selected, 1)
        empty = DashboardState(Snapshot())
        for tab in range(len(TABS)):
            empty.set_tab(tab)
            empty.move(1)
            self.assertIsNone(empty.selected_system())
        self.assertEqual(len(SORT_KEYS), 4)
        self.assertTrue(all(isinstance(v, str) for v in SORT_KEYS))


if __name__ == "__main__":
    unittest.main()
