import unittest

from roms_dashboard.model import Snapshot, SystemStats
from roms_dashboard.settings import LANGUAGES, THEME_NAMES, Settings
from roms_dashboard.ui import views
from roms_dashboard.ui.canvas import Canvas
from roms_dashboard.ui.settings_view import _row_value
from roms_dashboard.ui.state import SETTINGS_TAB, DashboardState


def make_state(**kwargs) -> DashboardState:
    snapshot = Snapshot(
        systems=[SystemStats(name="snes", display_name="SNES", games=1)]
    )
    return DashboardState(snapshot, **kwargs)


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
        state.handle_action("right")
        self.assertEqual(state.settings.theme, "matrix")
        views.render_dashboard(canvas, state)
        self.assertNotEqual(bytes(canvas.buffer), first)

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
