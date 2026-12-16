import ast
import os
import tempfile
import unittest
from pathlib import Path

from roms_dashboard.model import Snapshot, SystemStats
from roms_dashboard.settings import LANGUAGES, THEME_NAMES, Settings
from roms_dashboard.ui.canvas import Canvas
from roms_dashboard.ui.state import DashboardState
from roms_dashboard.ui.theme import THEMES
from roms_dashboard.ui import settings_view, views

ALLOWED_LITERALS = {
    # Neutral text that is never translated.
    "ROM",
    "//",
    "DECK",
    "RG40XX-H",
    "TOP 5",
    "—",
    "…",
    # Keycaps.
    "L1/R1",
    "Up/Down",
    "Left/Right",
    "Start/Select",
    "A",
    "B",
    # Font names, triangle directions and format fragments.
    "small",
    "normal",
    "bold",
    "title",
    "huge",
    "left",
    "right",
    "up",
    "down",
    "/",
    "02d",
    "",
    # Not drawn text: the separators of the footer hints, a sort key, an
    # attribute name, the time format of the status chip and the keys of the
    # animation caches.
    " ",
    "   ",
    "games",
    "anim_started",
    "%H:%M",
    "key",
    "buffer",
    "bars",
    "donuts",
    # Row kinds and theme field names of settings_view.
    "toggle",
    "choice",
    "action",
    "green",
    "muted",
    "faint",
    "amber",
    "cyan",
    "text",
    # Row identifiers of settings_view: they come from SETTINGS_ROWS and are
    # compared, never drawn.
    "sync_on_start",
    "force_sync",
    "language",
}


def string_literals(source: str) -> list[tuple[int, str]]:
    """String constants that are neither docstrings, nor catalog keys (they
    contain a dot), nor in ALLOWED_LITERALS."""
    tree = ast.parse(source)
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)):
            doc = ast.get_docstring(node, clean=False)
            if doc is not None:
                docstrings.add(doc)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            text = node.value
            if text in docstrings or text in ALLOWED_LITERALS or "." in text:
                continue
            found.append((node.lineno, text))
    return found


def rich_snapshot():
    return Snapshot(
        root="/userdata/roms",
        storage_total=112 * 1024**3,
        storage_free=11 * 1024**3,
        warnings=[],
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
                missing_desc=20,
            ),
            SystemStats(
                name="mame",
                display_name="MAME",
                known=True,
                games=1071,
                size_bytes=9 * 1024**3,
                extensions={"7z": 1071},
                ext_sizes={"7z": 9 * 1024**3},
                gamelist_entries=1050,
                with_image=900,
                with_desc=800,
                unlisted=21,
                missing_image=171,
                missing_desc=271,
                ghost=10,
            ),
            SystemStats(
                name="unknown_extremely_long_system_name",
                display_name="Un sistema con un nombre larguísimo que no debe romper el panel",
                known=False,
                games=3,
                size_bytes=1024,
                extensions={"bin": 3},
                ext_sizes={"bin": 1024},
                unlisted=3,
                missing_image=3,
                missing_desc=3,
            ),
        ],
    )


class ViewsTests(unittest.TestCase):
    def test_fit_text(self):
        c = Canvas(640, 480)
        self.assertEqual(views.fit_text(c, "Corto", "normal", 300), "Corto")
        fitted = views.fit_text(
            c, "Un sistema con un nombre larguísimo que no debe romper el panel", "bold", 120
        )
        self.assertTrue(fitted.endswith("…"))
        self.assertLessEqual(c.text_width(fitted, "bold"), 120)
        self.assertEqual(views.fit_text(c, "", "normal", 100), "")

    def test_render_every_tab_and_save_previews(self):
        snap = rich_snapshot()
        with tempfile.TemporaryDirectory() as td:
            for tab in range(5):
                state = DashboardState(snap)
                state.set_tab(tab)
                canvas = Canvas(640, 480, state.theme.bg)
                views.render_dashboard(canvas, state)
                colors = {
                    tuple(canvas.buffer[i : i + 3])
                    for i in range(0, len(canvas.buffer), 3 * 97)
                }
                self.assertGreater(len(colors), 5)
                canvas.save_ppm(os.path.join(td, f"tab{tab}.ppm"))
                self.assertTrue(os.path.getsize(os.path.join(td, f"tab{tab}.ppm")) > 1000)

    def test_render_with_filters_and_navigation(self):
        state = DashboardState(rich_snapshot())
        state.set_tab(1)
        state.cycle_extension()
        state.cycle_sort()
        state.move(1)
        canvas = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(canvas, state)

        state.set_tab(2)
        state.move(2)
        views.render_dashboard(canvas, state)

        state.set_tab(3)
        for _ in range(4):
            state.cycle_scrape_filter()
            views.render_dashboard(canvas, state)
            state.move(2)

    def test_render_empty_and_scanning_states(self):
        state = DashboardState(Snapshot())
        for tab in range(5):
            state.set_tab(tab)
            canvas = Canvas(640, 480, state.theme.bg)
            views.render_dashboard(canvas, state)
        state.scanning = True
        state.set_tab(1)
        views.render_dashboard(Canvas(640, 480, state.theme.bg), state)
        state.scanning = False
        state.status_error = True
        state.status_text = "No se pudo leer /userdata/roms"
        views.render_dashboard(Canvas(640, 480, state.theme.bg), state)

    def test_bars_animate_and_settle(self):
        state = DashboardState(rich_snapshot())
        state.set_tab(0)
        start = 100.0
        state.start_animation(now=start)
        early = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(early, state, now=start + 0.01)
        late = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(late, state, now=start + 0.35)
        final = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(final, state, now=start + 2.0)
        self.assertNotEqual(early.buffer, late.buffer)
        self.assertNotEqual(late.buffer, final.buffer)
        state.set_tab(1)
        state.cycle_extension()
        state.cycle_sort()
        state.start_animation(now=start)
        s0 = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(s0, state, now=start + 0.01)
        s1 = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(s1, state, now=start + 0.3)
        self.assertNotEqual(s0.buffer, s1.buffer)

    def test_hints_show_only_navigation_and_exit(self):
        state = DashboardState(rich_snapshot())
        hints = []
        for tab in range(5):
            state.set_tab(tab)
            hints.append(views.view_hints(state))
        for hint in hints[:4]:
            self.assertIn("Exit", hint)
            self.assertIn("View", hint)
            # the removed options must not be advertised any more
            for removed in ("Sort", "Extension", "Filter", "Clear"):
                self.assertNotIn(removed, hint)
        self.assertIn("Move", hints[1])
        self.assertNotIn("Move", hints[0])
        # The settings tab shows four hints and no Exit.
        self.assertEqual(hints[4], "Up/Down Move   Left/Right Change   A Select   B Back")

    def test_hints_are_translated(self):
        state = DashboardState(rich_snapshot(), settings=Settings(language="es"))
        state.set_tab(0)
        self.assertEqual(views.view_hints(state), "L1/R1 Vista   Start/Select Salir")

    def test_every_language_renders_every_tab(self):
        snap = rich_snapshot()
        for language in LANGUAGES:
            state = DashboardState(snap, settings=Settings(language=language))
            for tab in range(4):
                state.set_tab(tab)
                canvas = Canvas(640, 480, state.theme.bg)
                views.render_dashboard(canvas, state)
                colors = {
                    tuple(canvas.buffer[i : i + 3])
                    for i in range(0, len(canvas.buffer), 3 * 97)
                }
                self.assertGreater(len(colors), 5, f"{language} tab {tab}")

    def test_language_change_changes_the_frame(self):
        state = DashboardState(rich_snapshot())
        canvas = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(canvas, state)
        english = bytes(canvas.buffer)
        state.settings.language = "de"
        views.render_dashboard(canvas, state)
        self.assertNotEqual(bytes(canvas.buffer), english)

    def test_every_drawn_key_exists_in_the_catalog(self):
        missing = []
        state = DashboardState(rich_snapshot())
        original = state.tr

        def spy(key, **params):
            text = original(key, **params)
            if text == key:
                missing.append(key)
            return text

        state.tr = spy
        for tab in range(5):
            state.set_tab(tab)
            views.render_dashboard(Canvas(640, 480, state.theme.bg), state)
        self.assertEqual(missing, [])

    def test_views_have_no_untranslated_literals(self):
        for module in (views, settings_view):
            source = Path(module.__file__).read_text(encoding="utf-8")
            self.assertEqual(string_literals(source), [], module.__name__)

    def test_views_have_no_rgb_literals(self):
        """Colors come from the theme: the views must not write an RGB tuple.

        A tuple that is the operand of a comparison (tab in (1, 2, 3)) is not
        a color, so those are skipped.
        """
        for module in (views, settings_view):
            tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
            compared = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Compare):
                    operands = [node.left, *node.comparators]
                    compared.update(id(child) for child in operands)
            found = []
            for node in ast.walk(tree):
                if not isinstance(node, ast.Tuple) or len(node.elts) != 3:
                    continue
                if id(node) in compared:
                    continue
                if all(
                    isinstance(el, ast.Constant)
                    and isinstance(el.value, int)
                    and not isinstance(el.value, bool)
                    and 0 <= el.value <= 255
                    for el in node.elts
                ):
                    found.append((node.lineno, tuple(el.value for el in node.elts)))
            self.assertEqual(found, [], module.__name__)

    def test_every_theme_renders_every_tab(self):
        snap = rich_snapshot()
        for theme_name in THEME_NAMES:
            state = DashboardState(snap, settings=Settings(theme=theme_name))
            for tab in range(4):
                state.set_tab(tab)
                canvas = Canvas(640, 480, state.theme.bg)
                views.render_dashboard(canvas, state)
                colors = {
                    tuple(canvas.buffer[i : i + 3])
                    for i in range(0, len(canvas.buffer), 3 * 97)
                }
                self.assertGreater(len(colors), 5, f"{theme_name} tab {tab}")
                # Pixel (0, 0) is the first grid line of the background.
                self.assertEqual(
                    tuple(canvas.buffer[0:3]), state.theme.bg_grid, theme_name
                )

    def test_theme_change_changes_the_frame(self):
        state = DashboardState(rich_snapshot())
        canvas = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(canvas, state)
        cyberpunk = bytes(canvas.buffer)
        state.settings.theme = "matrix"
        views.render_dashboard(canvas, state)
        self.assertNotEqual(bytes(canvas.buffer), cyberpunk)

    def test_background_cache_is_keyed_by_theme(self):
        canvas = Canvas(640, 480)
        views._draw_background(canvas, THEMES["cyberpunk"])
        cyberpunk = bytes(canvas.buffer)
        views._draw_background(canvas, THEMES["matrix"])
        matrix = bytes(canvas.buffer)
        self.assertNotEqual(cyberpunk, matrix)
        self.assertEqual(tuple(canvas.buffer[0:3]), THEMES["matrix"].bg_grid)
        views._draw_background(canvas, THEMES["cyberpunk"])
        self.assertEqual(bytes(canvas.buffer), cyberpunk)


if __name__ == "__main__":
    unittest.main()
