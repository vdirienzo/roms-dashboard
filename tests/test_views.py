import ast
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from roms_dashboard import aggregate, power
from roms_dashboard.model import Snapshot, SystemStats
from roms_dashboard.settings import LANGUAGES, THEME_NAMES, Settings
from roms_dashboard.ui.canvas import Canvas
from roms_dashboard.ui.state import DashboardState
from roms_dashboard.ui.theme import THEMES
from roms_dashboard.ui import health_view, profile_view, settings_view, views
from roms_dashboard.ui import state as state_mod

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
    "X",
    "Y",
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
    "%",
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
    # Theme field names of the finding colors of health_view.
    "red",
    "violet",
    "magenta",
    "lime",
    # The separator of the example names of a finding (health_view).
    ", ",
    # Tab identifiers: the keys of views.RENDERERS, which are looked up by
    # name (state.TABS) and never drawn.
    "overview",
    "systems",
    "storage",
    "scraping",
    "health",
    "profile",
    "settings",
    # Finding keys and units (aggregate.Finding): compared, never drawn.
    "warnings",
    "low_space",
    "duplicates",
    "count",
    "pct",
    # Row identifiers of settings_view: they come from SETTINGS_ROWS and are
    # compared, never drawn.
    "sync_on_start",
    "force_sync",
    "language",
    "theme",
    "show_battery",
    "show_clock",
    "export_report",
    "idle_timeout",
    # The values of state.report_status (settings_view): compared, never drawn.
    "done",
    "error",
}


def drawn(canvas: Canvas, state: DashboardState) -> list[dict]:
    """Every draw_text call of one frame of state: x, y, text and font."""
    views._ANIM_CACHE = None
    calls = []
    original = canvas.draw_text

    def spy(x, y, text, color, font="normal"):
        calls.append({"x": x, "y": y, "text": text, "font": font, "color": color})
        return original(x, y, text, color, font)

    with mock.patch.object(canvas, "draw_text", side_effect=spy):
        views.render_dashboard(canvas, state)
    return calls


def drawn_chips(canvas: Canvas, state: DashboardState) -> list[str]:
    """The text of every chip of one frame of state, in drawing order."""
    views._ANIM_CACHE = None
    texts = []
    original = views._chip

    def spy(cv, theme, x, y, text, *args, **kwargs):
        texts.append(text)
        return original(cv, theme, x, y, text, *args, **kwargs)

    with mock.patch.object(views, "_chip", side_effect=spy):
        views.render_dashboard(canvas, state)
    return texts


def header_chips(canvas: Canvas, state: DashboardState) -> list[tuple[int, int, int, int]]:
    """The outer rectangle (x, y, w, h) of every chip of the header.

    Every chip is two chamfered fills, the inner one a pixel inside the outer
    one, so the fills that are not the inner one of another are the chips.
    """
    views._ANIM_CACHE = None
    boxes = []
    original = views._chamfer_fill

    def spy(cv, x, y, w, h, cut, color):
        if y < 41:
            boxes.append((x, y, w, h))
        return original(cv, x, y, w, h, cut, color)

    with mock.patch.object(views, "_chamfer_fill", side_effect=spy):
        views.render_dashboard(canvas, state)
    inner = {(x + 1, y + 1, w - 2, h - 2) for x, y, w, h in boxes}
    return [box for box in boxes if box not in inner]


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
            for tab in range(len(state_mod.TABS)):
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
        for tab in range(len(state_mod.TABS)):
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

    def test_hints_match_the_actions_of_each_tab(self):
        state = DashboardState(rich_snapshot())
        hints = {}
        for tab in range(len(state_mod.TABS)):
            state.set_tab(tab)
            hints[state_mod.TABS[tab]] = views.view_hints(state)
        self.assertEqual(hints["overview"], "L1/R1 View   Start/Select Exit")
        self.assertEqual(
            hints["systems"],
            "L1/R1 View   Up/Down Move   X Sort   Y Filter   Start/Select Exit",
        )
        self.assertEqual(
            hints["storage"], "L1/R1 View   Up/Down Move   Start/Select Exit"
        )
        self.assertEqual(
            hints["scraping"], "L1/R1 View   Up/Down Move   Y Filter   Start/Select Exit"
        )
        self.assertEqual(hints["health"], "L1/R1 View   Up/Down Move   Start/Select Exit")
        self.assertEqual(hints["profile"], "L1/R1 View   Start/Select Exit")
        # The settings tab is the last one; it shows four hints and no Exit.
        self.assertEqual(state_mod.TABS[-1], "settings")
        self.assertEqual(
            hints["settings"], "L1/R1 View   Up/Down Move   A Change   B Back"
        )
        state.settings_row = state_mod.SETTINGS_ROWS.index("language")
        state.handle_action("accept")
        self.assertEqual(
            views.view_hints(state), "Up/Down Move   A Select   B Back"
        )
        state.handle_action("back")
        state.settings_row = state_mod.SETTINGS_ROWS.index("export_report")
        state.handle_action("accept")
        self.assertEqual(
            views.view_hints(state), "Left/Right Move   A Select   B Back"
        )
        for hint in hints.values():
            self.assertNotIn("L2/R2", hint)

    def test_hints_are_translated(self):
        state = DashboardState(rich_snapshot(), settings=Settings(language="es"))
        state.set_tab(0)
        self.assertEqual(views.view_hints(state), "L1/R1 Vista   Start/Select Salir")

    def test_every_language_renders_every_tab(self):
        snap = rich_snapshot()
        for language in LANGUAGES:
            state = DashboardState(snap, settings=Settings(language=language))
            for tab in range(len(state_mod.TABS)):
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
        for tab in range(len(state_mod.TABS)):
            state.set_tab(tab)
            views.render_dashboard(Canvas(640, 480, state.theme.bg), state)
        self.assertEqual(missing, [])

    def test_views_have_no_untranslated_literals(self):
        for module in (views, settings_view, health_view, profile_view):
            source = Path(module.__file__).read_text(encoding="utf-8")
            self.assertEqual(string_literals(source), [], module.__name__)

    def test_views_have_no_rgb_literals(self):
        """Colors come from the theme: the views must not write an RGB tuple.

        A tuple that is the operand of a comparison (tab in (1, 2, 3)) is not
        a color, so those are skipped.
        """
        for module in (views, settings_view, health_view, profile_view):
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
            for tab in range(len(state_mod.TABS)):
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

    def test_tab_widths_fill_the_strip(self):
        canvas = Canvas(640, 480)
        for language in LANGUAGES:
            state = DashboardState(rich_snapshot(), settings=Settings(language=language))
            widths = views.tab_widths(canvas, state)
            self.assertEqual(len(widths), len(state_mod.TABS), language)
            self.assertEqual(sum(widths), views.WIDTH, language)
            for idx, width in enumerate(widths):
                self.assertGreaterEqual(width, 56, language)
                title = state.tab_title(idx)
                self.assertLessEqual(
                    canvas.text_width(title, "bold"), width - 16, f"{language}: {title}"
                )

    def test_tab_widths_fall_back_to_equal_widths(self):
        state = DashboardState(rich_snapshot())
        canvas = Canvas(640, 480)
        with mock.patch.object(canvas, "text_width", return_value=300):
            widths = views.tab_widths(canvas, state)
        equal = views.WIDTH // len(state_mod.TABS)
        self.assertEqual(widths, [equal] * len(state_mod.TABS))

    def test_every_tab_title_is_drawn_inside_its_tab(self):
        canvas = Canvas(640, 480, (0, 0, 0))
        for language in LANGUAGES:
            state = DashboardState(rich_snapshot(), settings=Settings(language=language))
            calls = drawn(canvas, state)
            x = 0
            for idx, width in enumerate(views.tab_widths(canvas, state)):
                title = state.tab_title(idx)
                inside = [
                    call
                    for call in calls
                    if call["text"] == title
                    and call["y"] == 43 + 7
                    and x <= call["x"]
                    and call["x"] + canvas.text_width(title, call["font"]) <= x + width
                ]
                self.assertEqual(len(inside), 1, f"{language}: {title}")
                x += width

    def test_delta_line(self):
        state = DashboardState(rich_snapshot())
        state.set_tab(state_mod.TAB_OVERVIEW)
        canvas = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(canvas, state)
        plain = bytes(canvas.buffer)
        self.assertFalse(
            any(call["text"].startswith("Since last sync") for call in drawn(canvas, state))
        )

        state.last_delta = aggregate.Delta(
            games=12,
            systems=1,
            size_bytes=3 * 1024**3,
            coverage_image_pct=1.2,
            coverage_desc_pct=-3.4,
            storage_free=0,
        )
        lines = [
            call
            for call in drawn(canvas, state)
            if call["text"].startswith("Since last sync")
        ]
        self.assertEqual(len(lines), 1)
        line = lines[0]
        self.assertEqual(
            line["text"],
            "Since last sync: +12 ROMs · +3.0 GB · images +1.2% · descriptions -3.4%",
        )
        self.assertEqual(line["y"], 174)
        self.assertEqual(line["font"], "small")
        width = canvas.text_width(line["text"], "small")
        self.assertEqual(line["x"] + width // 2, views.WIDTH // 2)
        views.render_dashboard(canvas, state)
        with_delta = bytes(canvas.buffer)
        self.assertNotEqual(with_delta, plain)

        state.last_delta = aggregate.Delta(
            games=13,
            systems=1,
            size_bytes=3 * 1024**3,
            coverage_image_pct=1.2,
            coverage_desc_pct=-3.4,
            storage_free=0,
        )
        views.render_dashboard(canvas, state)
        self.assertNotEqual(bytes(canvas.buffer), with_delta)

    def test_scanning_progress_chip(self):
        state = DashboardState(rich_snapshot())
        state.set_tab(state_mod.TAB_OVERVIEW)
        state.scanning = True
        canvas = Canvas(640, 480, state.theme.bg)
        self.assertIn("SCANNING", [call["text"] for call in drawn(canvas, state)])
        state.scan_done = 12
        state.scan_total = 1234
        self.assertIn("SCANNING 12/1,234", [call["text"] for call in drawn(canvas, state)])
        # The same instant keeps the pulse of the chip, so only the text moves.
        views.render_dashboard(canvas, state, now=100.0)
        first = bytes(canvas.buffer)
        state.scan_done = 13
        views.render_dashboard(canvas, state, now=100.0)
        second = bytes(canvas.buffer)
        self.assertNotEqual(second, first)
        state.scan_total = 1235
        views.render_dashboard(canvas, state, now=100.0)
        self.assertNotEqual(bytes(canvas.buffer), second)

    def test_duration_chip(self):
        snapshot = rich_snapshot()
        snapshot.generated_at = 1_700_000_000.0
        stamp = time.strftime("%H:%M", time.localtime(snapshot.generated_at))
        canvas = Canvas(640, 480)
        state = DashboardState(snapshot)
        self.assertIn(f"SYNCED {stamp}", [call["text"] for call in drawn(canvas, state)])
        views.render_dashboard(canvas, state)
        plain = bytes(canvas.buffer)
        snapshot.scan_seconds = 12.4
        self.assertIn(
            f"SYNCED {stamp} · 12.4 s", [call["text"] for call in drawn(canvas, state)]
        )
        views.render_dashboard(canvas, state)
        self.assertNotEqual(bytes(canvas.buffer), plain)

        spanish = DashboardState(snapshot, settings=Settings(language="es"))
        self.assertIn(
            f"SINCRONIZADO {stamp} · 12,4 s",
            [call["text"] for call in drawn(canvas, spanish)],
        )

    def assert_chips_are_separated(self, boxes, label=""):
        """No chip of the header covers another one.

        The header draws the console chip, the status chip and then the clock
        and the battery chips from right to left: the two last ones keep
        CHIP_CLEARANCE px from the console chip and CHIP_GAP px from the
        status chip and from each other.
        """
        console, status, *chips = boxes
        for chip in chips:
            self.assertGreaterEqual(
                chip[0],
                console[0] + console[2] + views.CHIP_CLEARANCE,
                f"{label}: {boxes}",
            )
            self.assertLessEqual(
                chip[0] + chip[2], status[0] - views.CHIP_GAP, f"{label}: {boxes}"
            )
        # The chips are drawn from right to left.
        for first, second in zip(chips, chips[1:]):
            self.assertGreaterEqual(
                first[0], second[0] + second[2] + views.CHIP_GAP, f"{label}: {boxes}"
            )

    def test_header_shows_the_battery_and_the_clock_chips(self):
        state = DashboardState(rich_snapshot())
        state.set_tab(state_mod.TAB_OVERVIEW)
        canvas = Canvas(640, 480, state.theme.bg)
        # By default the header has the console chip and the status chip only,
        # even if the app already sampled a battery and a clock.
        state.battery = power.Battery(87, False)
        state.clock = "14:33"
        calls = drawn(canvas, state)
        self.assertEqual(len(header_chips(canvas, state)), 2)
        self.assertNotIn("87%", [call["text"] for call in calls])
        self.assertNotIn("14:33", [call["text"] for call in calls])

        state.settings.show_battery = True
        state.settings.show_clock = True
        calls = drawn(canvas, state)
        self.assertEqual(len(header_chips(canvas, state)), 4)
        for text in ("87%", "14:33"):
            chips = [call for call in calls if call["text"] == text]
            self.assertEqual(len(chips), 1, text)
            self.assertEqual(chips[0]["y"], 13, text)
            self.assertEqual(chips[0]["font"], "small", text)
        # The battery chip is on the left of the clock chip.
        self.assertLess(
            [call for call in calls if call["text"] == "87%"][0]["x"],
            [call for call in calls if call["text"] == "14:33"][0]["x"],
        )

    def test_header_chips_never_overlap(self):
        """Whatever the status text is, no chip covers another one.

        Every status text of every language is checked, the widest one
        included, and then a status text too wide for the two chips.
        """
        for language in LANGUAGES:
            for variant in ("progress", "scanning", "error", "duration", "no_data"):
                state = DashboardState(
                    rich_snapshot(),
                    settings=Settings(
                        language=language, show_battery=True, show_clock=True
                    ),
                )
                state.set_tab(state_mod.TAB_OVERVIEW)
                state.battery = power.Battery(100, False)
                state.clock = "14:33"
                state.scanning = variant in ("progress", "scanning")
                state.scan_done = 1234567 if variant == "progress" else 0
                state.scan_total = 9876543 if variant == "progress" else 0
                state.status_error = variant == "error"
                state.status_text = (
                    "No se pudo leer /userdata/roms" if variant == "error" else ""
                )
                if variant == "duration":
                    state.snapshot.scan_seconds = 12.4
                if variant == "no_data":
                    state.snapshot = Snapshot()
                canvas = Canvas(640, 480, state.theme.bg)
                boxes = header_chips(canvas, state)
                self.assertGreaterEqual(len(boxes), 2, f"{language}: {variant}")
                self.assert_chips_are_separated(boxes, f"{language}: {variant}")

        # A status text wide enough to leave the chips no room: they are
        # dropped instead of covering the console chip. The width of the text
        # is swept around the room of the clock chip and of the battery chip,
        # and far beyond it.
        state = DashboardState(
            rich_snapshot(), settings=Settings(show_battery=True, show_clock=True)
        )
        state.set_tab(state_mod.TAB_OVERVIEW)
        state.battery = power.Battery(100, False)
        state.clock = "14:33"
        canvas = Canvas(640, 480, state.theme.bg)
        status = [
            call
            for call in drawn(canvas, state)
            if call["font"] == "bold" and call["y"] == 14
        ][0]["text"]
        measure = canvas.text_width
        boxes = header_chips(canvas, state)
        console_right = boxes[0][0] + boxes[0][2]
        clock_w = views._chip_width(canvas, state.clock)
        # The width at which the clock chip would start 4 px right of the
        # console chip; every pixel more moves the chips one pixel left.
        room = boxes[1][0] - (console_right + 4 + views.CHIP_GAP + clock_w)
        for extra in (*range(-12, 13), 60, *range(64, 76), 250):
            width = measure(status, "bold") + room + extra

            def wide(text, font="normal", width=width):
                return width if text == status else measure(text, font)

            with mock.patch.object(canvas, "text_width", side_effect=wide):
                boxes = header_chips(canvas, state)
            self.assert_chips_are_separated(boxes, f"status +{extra}")

    def test_battery_and_clock_changes_reach_the_frame(self):
        state = DashboardState(
            rich_snapshot(), settings=Settings(show_battery=True, show_clock=True)
        )
        state.set_tab(state_mod.TAB_OVERVIEW)
        state.battery = power.Battery(87, False)
        state.clock = "14:33"
        canvas = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(canvas, state, now=100.0)
        first = bytes(canvas.buffer)
        for battery, clock in (
            (power.Battery(86, False), "14:33"),
            (power.Battery(87, True), "14:33"),
            (None, "14:33"),
            (power.Battery(87, False), "14:34"),
            (power.Battery(87, False), ""),
        ):
            state.battery = battery
            state.clock = clock
            views.render_dashboard(canvas, state, now=100.0)
            self.assertNotEqual(bytes(canvas.buffer), first, f"{battery}: {clock}")
        state.battery = power.Battery(87, False)
        state.clock = "14:33"
        views.render_dashboard(canvas, state, now=100.0)
        self.assertEqual(bytes(canvas.buffer), first)

    def test_battery_chip_color(self):
        state = DashboardState(rich_snapshot(), settings=Settings(show_battery=True))
        state.set_tab(state_mod.TAB_OVERVIEW)
        t = state.theme
        canvas = Canvas(640, 480, t.bg)
        for battery, color in (
            (power.Battery(87, True), t.lime),
            (power.Battery(5, True), t.lime),
            (power.Battery(15, False), t.red),
            (power.Battery(0, False), t.red),
            (power.Battery(16, False), t.amber),
            (power.Battery(30, False), t.amber),
            (power.Battery(31, False), t.text),
            (power.Battery(100, False), t.text),
        ):
            state.battery = battery
            texts = [
                call
                for call in drawn(canvas, state)
                if call["text"] == f"{battery.capacity}%"
            ]
            self.assertEqual(len(texts), 1, battery)
            self.assertEqual(texts[0]["color"], color, battery)

    def test_battery_icon(self):
        """A 14x8 outline, a 2x4 nub and a fill as wide as the capacity."""
        t = THEMES["cyberpunk"]

        def lit(canvas):
            return {
                (x, y)
                for y in range(canvas.height)
                for x in range(canvas.width)
                if tuple(canvas.buffer[(y * canvas.width + x) * 3 :][:3]) == t.text
            }

        outline = {(4, y) for y in range(4, 12)} | {(17, y) for y in range(4, 12)}
        outline |= {(x, 4) for x in range(4, 18)} | {(x, 11) for x in range(4, 18)}
        nub = {(x, y) for x in (18, 19) for y in range(6, 10)}
        for capacity, fill_w in ((0, 0), (1, 1), (4, 1), (50, 6), (100, 12)):
            canvas = Canvas(32, 16, t.bg)
            views._battery_icon(canvas, 4, 4, capacity, t.text)
            fill = {(x, y) for x in range(5, 5 + fill_w) for y in range(5, 11)}
            self.assertEqual(lit(canvas), outline | nub | fill, capacity)

    def test_idle_timeout_change_changes_the_frame(self):
        state = DashboardState(rich_snapshot())
        state.set_tab(state_mod.SETTINGS_TAB)
        canvas = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(canvas, state, now=100.0)
        first = bytes(canvas.buffer)
        state.settings.idle_timeout = 0
        views.render_dashboard(canvas, state, now=100.0)
        self.assertNotEqual(bytes(canvas.buffer), first)

    def test_systems_header_chips_follow_the_sort_and_the_extension(self):
        state = DashboardState(rich_snapshot())
        state.set_tab(state_mod.TAB_SYSTEMS)
        canvas = Canvas(640, 480, state.theme.bg)
        self.assertEqual(drawn_chips(canvas, state)[-2:], ["ROMs", "All types"])
        for expected in ("Size", "Name", "Coverage", "ROMs"):
            state.cycle_sort()
            self.assertEqual(drawn_chips(canvas, state)[-2], expected)
        options = state.extension_options
        for expected in options[1:] + options[:1]:
            state.cycle_extension()
            label = "All types" if expected is None else f".{expected}"
            self.assertEqual(drawn_chips(canvas, state)[-1], label)

    def test_systems_header_chip_that_would_touch_the_title_is_not_drawn(self):
        state = DashboardState(rich_snapshot(), settings=Settings(language="es"))
        state.set_tab(state_mod.TAB_SYSTEMS)
        canvas = Canvas(640, 480, state.theme.bg)
        measure = canvas.text_width

        def wide(text, font="normal"):
            return 400 if text == "Todos los tipos" else measure(text, font)

        with mock.patch.object(canvas, "text_width", side_effect=wide):
            chips = drawn_chips(canvas, state)
        self.assertNotIn("Todos los tipos", chips)
        self.assertIn("ROMs", chips)

    def test_scraping_header_chip_follows_the_filter(self):
        state = DashboardState(rich_snapshot())
        state.set_tab(state_mod.TAB_SCRAPING)
        canvas = Canvas(640, 480, state.theme.bg)
        for expected in ("Complete", "No image", "No description", "Unlisted", "All"):
            state.cycle_scrape_filter()
            self.assertEqual(drawn_chips(canvas, state)[-1], expected)

    def test_wrap_text(self):
        c = Canvas(640, 480)
        self.assertEqual(views.wrap_text(c, "", "small", 100), [])
        self.assertEqual(views.wrap_text(c, "   ", "small", 100), [])
        self.assertEqual(views.wrap_text(c, "one", "small", 0), [])
        self.assertEqual(
            views.wrap_text(c, "alpha beta gamma delta", "small", 200),
            ["alpha beta gamma delta"],
        )
        # Greedy: every line takes as many words as fit.
        lines = views.wrap_text(c, "alpha beta gamma delta", "small", 80)
        self.assertEqual(lines, ["alpha beta", "gamma delta"])
        for line in lines:
            self.assertLessEqual(c.text_width(line, "small"), 80)
        # A word wider than the line is cut with an ellipsis.
        cut = views.wrap_text(c, "x" * 100, "small", 60)
        self.assertEqual(len(cut), 1)
        self.assertTrue(cut[0].endswith("…"))
        self.assertLessEqual(c.text_width(cut[0], "small"), 60)
        mixed = views.wrap_text(c, "ok " + "y" * 100, "small", 60)
        self.assertEqual(len(mixed), 2)
        self.assertEqual(mixed[0], "ok")
        self.assertLessEqual(c.text_width(mixed[1], "small"), 60)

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
