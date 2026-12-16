import os
import unittest
from unittest import mock

from roms_dashboard.model import Snapshot, SystemStats
from roms_dashboard.settings import LANGUAGES, THEME_NAMES, Settings
from roms_dashboard.ui import settings_view, views
from roms_dashboard.ui.canvas import Canvas
from roms_dashboard.ui.font import get_font
from roms_dashboard.ui.settings_view import _row_value
from roms_dashboard.ui.state import SETTINGS_ROWS, SETTINGS_TAB, DashboardState


def make_state(**kwargs) -> DashboardState:
    snapshot = Snapshot(
        systems=[SystemStats(name="snes", display_name="SNES", games=1)]
    )
    return DashboardState(snapshot, **kwargs)


def drawn(canvas: Canvas, state: DashboardState) -> list[dict]:
    """Every draw_text call of one frame of state: x, y, text, color and font."""
    views._ANIM_CACHE = None
    calls = []
    original = canvas.draw_text

    def spy(x, y, text, color, font="normal"):
        calls.append({"x": x, "y": y, "text": text, "color": color, "font": font})
        return original(x, y, text, color, font)

    with mock.patch.object(canvas, "draw_text", side_effect=spy):
        views.render_dashboard(canvas, state)
    return calls


def drawn_settings(canvas: Canvas, state: DashboardState) -> list[dict]:
    """Every draw_text call of one frame of the settings window."""
    calls = []
    original = canvas.draw_text

    def spy(x, y, text, color, font="normal"):
        calls.append({"x": x, "y": y, "text": text, "color": color, "font": font})
        return original(x, y, text, color, font)

    with mock.patch.object(canvas, "draw_text", side_effect=spy):
        settings_view.render_settings(canvas, state, 0.0)
    return calls


def colors(canvas: Canvas) -> set:
    return {
        tuple(canvas.buffer[i : i + 3]) for i in range(0, len(canvas.buffer), 3 * 97)
    }


class SettingsViewTests(unittest.TestCase):
    def test_renders_in_every_theme_and_language(self):
        for theme in THEME_NAMES:
            for language in LANGUAGES:
                state = make_state(settings=Settings(theme=theme, language=language))
                state.set_tab(SETTINGS_TAB)
                canvas = Canvas(640, 480, state.theme.bg)
                views.render_dashboard(canvas, state)
                self.assertGreater(len(colors(canvas)), 5, f"{theme}/{language}")

    def test_row_values(self):
        state = make_state()
        self.assertEqual(
            _row_value(state, "sync_on_start"), ("toggle", "ON", "green")
        )
        state.settings.sync_on_start = False
        self.assertEqual(_row_value(state, "sync_on_start"), ("toggle", "OFF", "muted"))
        self.assertEqual(_row_value(state, "force_sync"), ("action", "SYNC NOW", "cyan"))
        state.scanning = True
        self.assertEqual(
            _row_value(state, "force_sync"), ("action", "SCANNING", "amber")
        )
        state.scanning = False
        state.sync_enabled = False
        self.assertEqual(_row_value(state, "force_sync"), ("action", "N/A", "faint"))
        self.assertEqual(_row_value(state, "language"), ("choice", "English", "text"))
        self.assertEqual(_row_value(state, "theme"), ("choice", "Cyberpunk", "text"))
        self.assertEqual(_row_value(state, "export_report"), ("action", "EXPORT", "cyan"))
        self.assertEqual(
            _row_value(state, "idle_timeout"), ("choice", "5 min", "text")
        )
        state.settings.idle_timeout = 0
        self.assertEqual(
            _row_value(state, "idle_timeout"), ("choice", "Never", "text")
        )
        self.assertEqual(_row_value(state, "show_battery"), ("toggle", "OFF", "muted"))
        state.settings.show_battery = True
        self.assertEqual(_row_value(state, "show_battery"), ("toggle", "ON", "green"))
        self.assertEqual(_row_value(state, "show_clock"), ("toggle", "OFF", "muted"))
        state.settings.show_clock = True
        self.assertEqual(_row_value(state, "show_clock"), ("toggle", "ON", "green"))

    def test_every_row_is_drawn(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        canvas = Canvas(640, 480, state.theme.bg)
        texts = [call["text"] for call in drawn(canvas, state)]
        self.assertEqual(len(SETTINGS_ROWS), 8)
        self.assertEqual(settings_view.ROW_H, 36)
        self.assertEqual(settings_view.ROW_TOP, 34)
        for row in SETTINGS_ROWS:
            self.assertIn(state.tr(f"settings.{row}"), texts)

    def test_eight_rows_and_the_status_line_stay_inside_the_panel(self):
        """The panel spans views.TOP..views.BOTTOM; nothing may cross its border.

        Rows are 36 px from ROW_TOP and the status line is drawn 12 px under
        the last one. The glyph metrics of the font give the lowest row each
        text reaches, so a taller string fails here instead of being drawn
        over the border of the panel.
        """
        font = get_font("normal")

        def lowest_row(call: dict) -> int:
            extents = [
                font.glyph(ch).yoff + font.glyph(ch).height for ch in call["text"]
            ]
            return call["y"] + max(extents, default=0)

        self.assertEqual(len(SETTINGS_ROWS), 8)
        self.assertEqual((settings_view.ROW_H, settings_view.ROW_TOP), (36, 34))
        last_row_top = (
            views.TOP
            + settings_view.ROW_TOP
            + (len(SETTINGS_ROWS) - 1) * settings_view.ROW_H
        )
        last_row_bottom = last_row_top + settings_view.ROW_H - 4
        # The border of the panel is its last row.
        self.assertLessEqual(last_row_bottom, views.BOTTOM - 1)

        for language in LANGUAGES:
            for status in ("save_error", "export_done", "export_error"):
                state = make_state(settings=Settings(language=language))
                state.set_tab(SETTINGS_TAB)
                state.settings_row = len(SETTINGS_ROWS) - 1
                if status == "save_error":
                    state.settings_error = "Read-only file system"
                elif status == "export_done":
                    state.report_status = "done"
                    state.report_path = "report.txt"
                else:
                    state.report_status = "error"
                canvas = Canvas(640, 480, state.theme.bg)
                calls = drawn_settings(canvas, state)
                below = [call for call in calls if call["y"] >= last_row_bottom]
                self.assertEqual(len(below), 1, f"{language}:{status}")
                self.assertEqual(
                    below[0]["y"],
                    last_row_top + settings_view.ROW_H + 12,
                    f"{language}:{status}",
                )
                self.assertLessEqual(
                    lowest_row(below[0]),
                    views.BOTTOM - 1,
                    f"{language}:{status}",
                )
                for call in calls:
                    if last_row_top <= call["y"] < last_row_bottom:
                        self.assertLessEqual(
                            lowest_row(call), last_row_bottom, f"{language}:{status}"
                        )

    def test_export_status_lines(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        canvas = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(canvas, state)
        clean = bytes(canvas.buffer)

        state.report_status = "done"
        state.report_path = os.path.join("userdata", "system", "report.txt")
        calls = drawn(canvas, state)
        line = [call for call in calls if call["text"] == "Report saved: report.txt"]
        self.assertEqual(len(line), 1)
        self.assertEqual(line[0]["color"], state.theme.green)
        self.assertNotEqual(bytes(canvas.buffer), clean)

        state.report_status = "error"
        state.report_error = "read-only"
        calls = drawn(canvas, state)
        line = [call for call in calls if call["text"] == "Could not write the report"]
        self.assertEqual(len(line), 1)
        self.assertEqual(line[0]["color"], state.theme.red)
        self.assertNotEqual(bytes(canvas.buffer), clean)

        # The save error keeps priority over the status of the report.
        state.settings_error = "Read-only file system"
        texts = [call["text"] for call in drawn(canvas, state)]
        self.assertIn("Could not save settings", texts)
        self.assertNotIn("Could not write the report", texts)

        # A new status changes the frame even with the cached static layer.
        state.settings_error = ""
        views.render_dashboard(canvas, state)
        error_frame = bytes(canvas.buffer)
        state.report_status = "done"
        views.render_dashboard(canvas, state)
        self.assertNotEqual(bytes(canvas.buffer), error_frame)

    def test_moving_the_row_changes_the_frame(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        canvas = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(canvas, state)
        first = bytes(canvas.buffer)
        state.handle_action("down")
        views.render_dashboard(canvas, state)
        self.assertNotEqual(bytes(canvas.buffer), first)

    def test_changing_a_value_changes_the_frame(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        canvas = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(canvas, state)
        first = bytes(canvas.buffer)
        for _ in range(3):
            state.handle_action("down")  # theme row
        views.render_dashboard(canvas, state)
        theme_row = bytes(canvas.buffer)
        state.handle_action("accept")
        state.handle_action("down")
        state.handle_action("accept")
        self.assertEqual(state.settings.theme, "matrix")
        views.render_dashboard(canvas, state)
        self.assertNotEqual(bytes(canvas.buffer), theme_row)
        self.assertNotEqual(bytes(canvas.buffer), first)

    def test_dropdown_renders_the_options_and_moves_the_highlight(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        state.settings_row = SETTINGS_ROWS.index("language")
        state.handle_action("accept")
        self.assertEqual(state.settings_dropdown, "language")
        canvas = Canvas(640, 480, state.theme.bg)
        texts = [call["text"] for call in drawn(canvas, state)]
        for label in ("English", "Español", "Français", "Italiano", "Deutsch"):
            self.assertIn(label, texts)
        before = bytes(canvas.buffer)
        state.handle_action("down")
        self.assertEqual(state.settings_dropdown_index, 1)
        views.render_dashboard(canvas, state)
        self.assertNotEqual(bytes(canvas.buffer), before)
        state.handle_action("back")
        views.render_dashboard(canvas, state)
        texts = [call["text"] for call in drawn(canvas, state)]
        self.assertNotIn("Deutsch", texts)

    def test_dropdown_fits_inside_the_panel_in_every_theme_and_language(self):
        font = get_font("normal")

        def lowest_row(call: dict) -> int:
            extents = [
                font.glyph(ch).yoff + font.glyph(ch).height for ch in call["text"]
            ]
            return call["y"] + max(extents, default=0)

        for theme in THEME_NAMES:
            for language in LANGUAGES:
                state = make_state(settings=Settings(theme=theme, language=language))
                state.set_tab(SETTINGS_TAB)
                for row in ("language", "theme", "idle_timeout"):
                    state.settings_row = SETTINGS_ROWS.index(row)
                    state.handle_action("accept")
                    options = state.settings_dropdown_options()
                    pop_w = min(320, (views.WIDTH - 2 * views.MARGIN) - 80)
                    pop_h = (
                        settings_view.DROPDOWN_HEAD_H
                        + len(options) * settings_view.DROPDOWN_OPTION_H
                        + 8
                    )
                    pop_x = views.MARGIN + ((views.WIDTH - 2 * views.MARGIN) - pop_w) // 2
                    pop_y = views.TOP + max(10, ((views.BOTTOM - views.TOP) - pop_h) // 2)
                    self.assertGreaterEqual(pop_y, views.TOP, f"{theme}/{language}/{row}")
                    self.assertLessEqual(pop_y + pop_h, views.BOTTOM, f"{theme}/{language}/{row}")
                    canvas = Canvas(640, 480, state.theme.bg)
                    calls = drawn_settings(canvas, state)
                    # The dropdown is drawn after the rows, so its title and
                    # option labels are the last calls of the frame; earlier
                    # row text under the opaque popup is not part of it.
                    option_calls = calls[-(len(options) + 1):]
                    self.assertEqual(
                        len(option_calls),
                        len(options) + 1,  # title plus one line per option
                        f"{theme}/{language}/{row}",
                    )
                    self.assertTrue(option_calls[0]["text"], f"{theme}/{language}/{row}")
                    self.assertEqual(
                        [call["text"] for call in option_calls[1:]],
                        [label for _, label in options],
                        f"{theme}/{language}/{row}",
                    )
                    for call in option_calls:
                        self.assertLessEqual(
                            call["x"] + canvas.text_width(call["text"], call["font"]),
                            pop_x + pop_w - 8,
                            f"{theme}/{language}/{row}: {call['text']}",
                        )
                        self.assertLessEqual(
                            lowest_row(call),
                            pop_y + pop_h - 2,
                            f"{theme}/{language}/{row}: {call['text']}",
                        )
                    state.handle_action("back")
                    self.assertIsNone(state.settings_dropdown)

    def test_export_confirm_modal_shows_the_question_the_path_and_both_buttons(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        state.settings_row = SETTINGS_ROWS.index("export_report")
        state.handle_action("accept")
        state.report_target_path = "/userdata/system/tools/roms-dashboard/report.txt"
        canvas = Canvas(640, 480, state.theme.bg)
        calls = drawn(canvas, state)
        texts = [call["text"] for call in calls]
        self.assertIn(state.tr("settings.export_report"), texts)
        self.assertIn(state.tr("settings.export_confirm"), texts)
        self.assertIn(state.tr("settings.cancel"), texts)
        self.assertIn(state.tr("settings.export_now"), texts)
        self.assertIn(state.report_target_path, texts)
        self.assertIn(
            views.view_hints(state), "Left/Right Move   A Select   B Back"
        )
        self.assertNotEqual(
            bytes(canvas.buffer),
            bytes(Canvas(640, 480, state.theme.bg).buffer),
        )

    def test_export_confirm_long_path_is_wrapped_without_losing_characters(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        state.settings_row = SETTINGS_ROWS.index("export_report")
        state.handle_action("accept")
        path = (
            "/userdata/system/tools/roms-dashboard/a_very_long_folder_name/"
            "another_long_folder_name/report.txt"
        )
        state.report_target_path = path
        canvas = Canvas(640, 480, state.theme.bg)
        calls = drawn(canvas, state)
        path_calls = [
            call for call in calls if call["text"] and path.find(call["text"]) >= 0
        ]
        self.assertGreater(len(path_calls), 1)
        self.assertEqual("".join(call["text"] for call in path_calls), path)
        for call in path_calls:
            self.assertLessEqual(
                canvas.text_width(call["text"], call["font"]), 378
            )

    def test_export_confirm_fits_inside_the_panel_in_every_theme_and_language(self):
        font = get_font("small")

        def lowest_row(call: dict) -> int:
            extents = [
                font.glyph(ch).yoff + font.glyph(ch).height for ch in call["text"]
            ]
            return call["y"] + max(extents, default=0)

        for theme in THEME_NAMES:
            for language in LANGUAGES:
                state = make_state(settings=Settings(theme=theme, language=language))
                state.set_tab(SETTINGS_TAB)
                state.settings_row = SETTINGS_ROWS.index("export_report")
                state.handle_action("accept")
                state.report_target_path = (
                    "/userdata/system/tools/roms-dashboard/report.txt"
                )
                canvas = Canvas(640, 480, state.theme.bg)
                calls = drawn_settings(canvas, state)
                for call in calls:
                    if call["y"] > views.TOP and call["y"] < views.BOTTOM:
                        self.assertLessEqual(
                            lowest_row(call),
                            views.BOTTOM - 1,
                            f"{theme}/{language}: {call['text']}",
                        )
                texts = [call["text"] for call in calls]
                self.assertIn(state.tr("settings.cancel"), texts)
                self.assertIn(state.tr("settings.export_now"), texts)

    def test_save_error_is_drawn(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        canvas = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(canvas, state)
        clean = bytes(canvas.buffer)
        state.settings_error = "Read-only file system"
        views.render_dashboard(canvas, state)
        self.assertNotEqual(bytes(canvas.buffer), clean)
        state.settings_error = ""
        views.render_dashboard(canvas, state)
        self.assertEqual(bytes(canvas.buffer), clean)

    def test_settings_tab_draws_its_title(self):
        from unittest import mock

        state = make_state()
        state.set_tab(SETTINGS_TAB)
        canvas = Canvas(640, 480, state.theme.bg)
        widths = views.tab_widths(canvas, state)
        left = sum(widths[:-1])
        views._ANIM_CACHE = None
        with mock.patch.object(
            canvas, "draw_text", wraps=canvas.draw_text
        ) as draw_text:
            views.render_dashboard(canvas, state)
        names = ("x", "y", "text", "color", "font")
        calls = []
        for args, kwargs in draw_text.call_args_list:
            call = dict(zip(names, args))
            call.update(kwargs)
            calls.append(call)
        self.assertTrue(
            any(
                call["text"] == "Settings"
                and call["x"] >= left
                and call["x"] + canvas.text_width("Settings", call["font"])
                <= left + widths[-1]
                and call["y"] == 43 + 7
                for call in calls
            ),
            "the settings tab does not draw its title inside its own tab",
        )
        self.assertFalse(hasattr(views, "_draw_gear"))


if __name__ == "__main__":
    unittest.main()
