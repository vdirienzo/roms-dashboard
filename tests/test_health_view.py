import unittest
from unittest import mock

from roms_dashboard import aggregate
from roms_dashboard.model import Snapshot, SystemStats
from roms_dashboard.settings import LANGUAGES, THEME_NAMES, Settings
from roms_dashboard.ui import health_view, views
from roms_dashboard.ui.canvas import Canvas
from roms_dashboard.ui.font import get_font
from roms_dashboard.ui.format import format_int, format_pct, format_size
from roms_dashboard.ui.state import PAGE_STEPS, TAB_HEALTH, DashboardState
from roms_dashboard.ui.theme import THEMES

LONG_WARNING = (
    "psx: unreadable gamelist.xml (not well-formed (invalid token): line 1, column 0) "
    "and a very long warning that has to wrap over several lines of the detail panel"
)
LONG_NAME = "Unknown System With An Extremely Long Display Name That Does Not Fit"


def full_snapshot() -> Snapshot:
    """A snapshot with the seven kinds of finding, in the order of the tab."""
    systems = [
        SystemStats(
            name="snes",
            display_name="Super Nintendo",
            known=True,
            games=600,
            size_bytes=2 * 1024**3,
            extensions={"sfc": 600},
            ext_sizes={"sfc": 2 * 1024**3},
            gamelist_entries=590,
            with_image=580,
            with_desc=420,
            unlisted=10,
            missing_image=20,
            missing_desc=180,
            ghost=4,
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
    ]
    for index in range(12):
        games = 30 - index
        systems.append(
            SystemStats(
                name=f"unknown{index:02d}",
                display_name=LONG_NAME if index == 0 else f"Unknown System {index:02d}",
                known=False,
                games=games,
                size_bytes=games * 1024**2,
                extensions={"bin": games},
                ext_sizes={"bin": games * 1024**2},
                gamelist_entries=games,
                unlisted=1,
                missing_image=1,
                missing_desc=1,
            )
        )
    return Snapshot(
        root="/userdata/roms",
        storage_total=112 * 1024**3,
        storage_free=3 * 1024**3,
        systems=systems,
        warnings=["snes: could not read directory (Permission denied)", LONG_WARNING],
        scan_seconds=12.4,
    )


def sample_snapshot() -> Snapshot:
    """A snapshot whose findings carry example names and duplicate groups."""
    return Snapshot(
        root="/userdata/roms",
        storage_total=112 * 1024**3,
        storage_free=50 * 1024**3,
        systems=[
            SystemStats(
                name="snes",
                display_name="Super Nintendo",
                known=True,
                games=600,
                unlisted=3,
                unlisted_names=["Alpha Quest.sfc", "Beta Rally.sfc", "Gamma Runner.sfc"],
                duplicate_files=2,
                duplicate_bytes=3 * 1024**2,
                duplicate_groups=[["Zeta.sfc", "Zeta (1).sfc"]],
            ),
            SystemStats(
                name="gb",
                display_name="Game Boy",
                known=True,
                games=590,
                unlisted=1,
                unlisted_names=[
                    "A game with a name that is far too long to fit the detail panel.gb"
                ],
            ),
        ],
    )


def colors(canvas: Canvas) -> set:
    return {
        tuple(canvas.buffer[i : i + 3]) for i in range(0, len(canvas.buffer), 3 * 97)
    }


def drawn(canvas: Canvas, state: DashboardState) -> list[dict]:
    """Every draw_text call of one frame of state: x, y, text and font."""
    views._ANIM_CACHE = None
    calls = []
    original = canvas.draw_text

    def spy(x, y, text, color, font="normal"):
        calls.append({"x": x, "y": y, "text": text, "font": font})
        return original(x, y, text, color, font)

    with mock.patch.object(canvas, "draw_text", side_effect=spy):
        views.render_dashboard(canvas, state)
    return calls


def health_calls(canvas: Canvas, state: DashboardState) -> list[dict]:
    """Every draw_text call of the Health tab, wherever it lands.

    Unlike detail_calls, a row drawn under the panel is not left out, and
    the header, the tabs and the footer of the dashboard are not drawn.
    """
    calls = []
    original = canvas.draw_text

    def spy(x, y, text, color, font="normal"):
        calls.append({"x": x, "y": y, "text": text, "font": font})
        return original(x, y, text, color, font)

    with mock.patch.object(canvas, "draw_text", side_effect=spy):
        health_view.render_health(canvas, state, 0.0)
    return calls


def text_bottom(call: dict) -> int:
    """The row under the lowest pixel of a draw_text call, from its font."""
    font = get_font(call["font"])
    return call["y"] + max(
        (font.glyph(ch).yoff + font.glyph(ch).height for ch in call["text"]),
        default=0,
    )


def detail_calls(calls: list[dict], font: str = "small") -> list[dict]:
    """The draw_text calls of the detail panel, under the title and the count."""
    right_x = views.MARGIN + health_view.LEFT_W + health_view.PANEL_GAP
    return [
        call
        for call in calls
        if call["font"] == font
        and call["x"] >= right_x
        and views.TOP + health_view.DETAIL_Y <= call["y"] < views.BOTTOM
    ]


def detail_lines(calls: list[dict], font: str = "small") -> list[str]:
    """The texts drawn in the detail panel, under the title and the count."""
    return [call["text"] for call in detail_calls(calls, font)]


class HealthViewTests(unittest.TestCase):
    def test_renders_without_findings(self):
        state = DashboardState(Snapshot())
        state.set_tab(TAB_HEALTH)
        canvas = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(canvas, state)
        self.assertGreater(len(colors(canvas)), 5)
        texts = [call["text"] for call in drawn(canvas, state)]
        self.assertIn("0 ISSUES", texts)
        self.assertIn("No issues found", texts)
        self.assertIn("No selection", texts)

    def test_renders_every_kind_of_finding(self):
        state = DashboardState(full_snapshot())
        state.set_tab(TAB_HEALTH)
        findings = state.current_findings()
        self.assertEqual(
            [finding.key for finding in findings],
            [
                "warnings",
                "low_space",
                "unlisted",
                "ghosts",
                "missing_image",
                "missing_desc",
                "unconfigured",
            ],
        )
        # The list shows as many rows as a page step moves.
        height = views.BOTTOM - views.TOP
        max_rows = (
            height - health_view.LIST_TOP - health_view.LIST_PAD
        ) // health_view.ROW_H
        self.assertEqual(max_rows, PAGE_STEPS[TAB_HEALTH])
        self.assertLessEqual(len(findings), max_rows)

        canvas = Canvas(640, 480, state.theme.bg)
        for index, finding in enumerate(findings):
            state.selected = index
            self.assertIs(state.selected_finding(), finding)
            calls = drawn(canvas, state)
            label = state.tr(f"finding.{finding.key}")
            # The label of the row and the title of the detail panel.
            self.assertEqual(
                [call["font"] for call in calls if call["text"] == label],
                ["normal", "bold"],
                finding.key,
            )
            count = (
                format_pct(finding.count, "en")
                if finding.unit == "pct"
                else format_int(finding.count, "en")
            )
            self.assertIn(count, [call["text"] for call in calls], finding.key)
            self.assertGreater(len(colors(canvas)), 5, finding.key)

    def test_warnings_are_wrapped_in_the_detail_panel(self):
        state = DashboardState(full_snapshot())
        state.set_tab(TAB_HEALTH)
        canvas = Canvas(640, 480, state.theme.bg)
        lines = detail_lines(drawn(canvas, state))
        expected = []
        for warning in state.snapshot.warnings:
            expected.extend(views.wrap_text(canvas, warning, "small", 220))
        self.assertGreater(len(expected), 2)
        self.assertEqual(lines, expected)
        for line in lines:
            self.assertLessEqual(canvas.text_width(line, "small"), 220)

    def test_warnings_that_do_not_fit_end_with_an_ellipsis(self):
        snapshot = full_snapshot()
        snapshot.warnings = [LONG_WARNING] * 12
        state = DashboardState(snapshot)
        state.set_tab(TAB_HEALTH)
        canvas = Canvas(640, 480, state.theme.bg)
        expected = []
        for warning in snapshot.warnings:
            expected.extend(views.wrap_text(canvas, warning, "small", 220))
        height = views.BOTTOM - views.TOP
        max_lines = (
            height - health_view.DETAIL_Y - health_view.DETAIL_PAD
        ) // health_view.WARNING_LINE_H
        self.assertEqual(max_lines, 24)
        self.assertGreater(len(expected), max_lines)
        lines = detail_lines(drawn(canvas, state))
        self.assertEqual(lines, expected[: max_lines - 1] + ["…"])

    def test_low_space_shows_the_free_space(self):
        state = DashboardState(full_snapshot())
        state.set_tab(TAB_HEALTH)
        state.selected = 1
        self.assertEqual(state.selected_finding().key, "low_space")
        calls = drawn(Canvas(640, 480, state.theme.bg), state)
        texts = [call["text"] for call in calls]
        self.assertIn("97%", texts)
        self.assertIn("Space on /userdata", detail_lines(calls, "bold"))
        self.assertIn("Free: 3.0 GB", texts)
        self.assertNotIn("Most affected", texts)

    def test_items_are_listed_with_their_count(self):
        state = DashboardState(full_snapshot())
        state.set_tab(TAB_HEALTH)
        state.selected = 5
        finding = state.selected_finding()
        self.assertEqual(finding.key, "missing_desc")
        canvas = Canvas(640, 480, state.theme.bg)
        calls = drawn(canvas, state)
        self.assertEqual(detail_lines(calls, "bold"), ["Most affected"])
        expected = []
        for name, count in finding.items:
            count_text = format_int(count, "en")
            name_w = 220 - canvas.text_width(count_text, "small") - 8
            expected += [views.fit_text(canvas, name, "small", name_w), count_text]
        self.assertEqual(sorted(detail_lines(calls)), sorted(expected))

    def test_unconfigured_lists_twelve_systems(self):
        state = DashboardState(full_snapshot())
        state.set_tab(TAB_HEALTH)
        state.selected = 6
        finding = state.selected_finding()
        self.assertEqual(finding.key, "unconfigured")
        self.assertEqual(len(finding.items), 12)
        canvas = Canvas(640, 480, state.theme.bg)
        calls = drawn(canvas, state)
        rows = detail_calls(calls)
        self.assertEqual(len(rows), 24)  # a name and a count per system
        self.assertEqual(
            len({call["y"] for call in rows}), health_view.MAX_ITEMS
        )
        self.assertLess(max(call["y"] for call in rows) + 14, views.BOTTOM)
        # The first name does not fit next to its count.
        first = [call["text"] for call in rows if call["y"] == rows[0]["y"]]
        self.assertTrue(any(text.endswith("…") for text in first), first)

    def test_examples_are_drawn_under_each_system(self):
        state = DashboardState(sample_snapshot())
        state.set_tab(TAB_HEALTH)
        state.selected = 0
        finding = state.selected_finding()
        self.assertEqual(finding.key, "unlisted")
        canvas = Canvas(640, 480, state.theme.bg)
        calls = drawn(canvas, state)
        rows = detail_calls(calls)
        right_x = views.MARGIN + health_view.LEFT_W + health_view.PANEL_GAP
        iw = views.WIDTH - views.MARGIN - right_x - 24
        expected = []
        for name, count, names in finding.samples:
            count_text = format_int(count, "en")
            name_w = iw - canvas.text_width(count_text, "small") - 8
            expected += [
                views.fit_text(canvas, name, "small", name_w),
                count_text,
                views.fit_text(canvas, ", ".join(names), "small", iw),
            ]
        # The texts of the panel, in order: name, count, then the examples.
        self.assertEqual([call["text"] for call in rows], expected)
        # A list of names that does not fit the panel is cut with an ellipsis.
        self.assertTrue(rows[-1]["text"].endswith("…"), rows[-1])
        for call in rows:
            self.assertLessEqual(canvas.text_width(call["text"], "small"), iw)

        # The heading is the first row of the panel: the blocks are under it.
        heading = [call for call in calls if call["text"] == "Most affected"]
        self.assertEqual(len(heading), 1)
        blocks = [rows[index : index + 3] for index in range(0, len(rows), 3)]
        self.assertEqual(len(blocks), len(finding.samples))
        for index, (name_call, count_call, examples_call) in enumerate(blocks):
            # The count is on the row of the name, right of its text.
            self.assertEqual(count_call["y"], name_call["y"], index)
            self.assertGreater(
                count_call["x"],
                name_call["x"] + canvas.text_width(name_call["text"], "small"),
                index,
            )
            # The examples are on a line under that row.
            self.assertGreater(examples_call["y"], name_call["y"], index)
            if index:
                # A block starts under the examples of the block before it.
                self.assertGreater(name_call["y"], blocks[index - 1][2]["y"], index)
        # Every row is inside the panel: under its first row, above its bottom.
        for call in rows:
            self.assertGreater(call["y"], heading[0]["y"], call["text"])
            self.assertLess(text_bottom(call), views.BOTTOM, call["text"])

    def test_blocks_stop_at_the_bottom_of_the_panel(self):
        state = DashboardState(Snapshot())
        state.set_tab(TAB_HEALTH)
        items = [(f"System {index:02d}", 1) for index in range(20)]
        # More systems than the aggregate ever reports: the panel must stop.
        state._findings = [
            aggregate.Finding(
                key="unlisted",
                count=20,
                items=items,
                samples=[(name, count, ["One.sfc"]) for name, count in items],
            )
        ]
        canvas = Canvas(640, 480, state.theme.bg)
        right_x = views.MARGIN + health_view.LEFT_W + health_view.PANEL_GAP
        rows = [
            call
            for call in health_calls(canvas, state)
            if call["font"] == "small" and call["x"] >= right_x
        ]
        names = [name for name, _ in items]
        # One block per system that fits, each on a name row of its own.
        name_ys = [call["y"] for call in rows if call["text"] in names]
        blocks = len(set(name_ys))
        self.assertGreater(blocks, 0)
        self.assertEqual(len(name_ys), blocks)
        self.assertEqual(
            [call["text"] for call in rows if call["text"] in names], names[:blocks]
        )
        self.assertEqual(len(rows), 3 * blocks)  # name, count and examples
        self.assertLess(blocks, len(items))
        # Every row is drawn lower than the row before it.
        row_ys = []
        for call in rows:
            if not row_ys or call["y"] != row_ys[-1]:
                row_ys.append(call["y"])
        for before, after in zip(row_ys, row_ys[1:]):
            self.assertGreater(after, before)
        # Nothing is drawn under the panel, the last row included.
        for call in rows:
            self.assertLess(text_bottom(call), views.BOTTOM, call["text"])

    def test_duplicates_show_the_recoverable_size_and_the_groups(self):
        state = DashboardState(sample_snapshot())
        state.set_tab(TAB_HEALTH)
        keys = [finding.key for finding in state.current_findings()]
        self.assertEqual(keys, ["unlisted", "duplicates"])
        state.selected = keys.index("duplicates")
        finding = state.selected_finding()
        self.assertEqual(finding.bytes, 3 * 1024**2)
        canvas = Canvas(640, 480, state.theme.bg)
        calls = drawn(canvas, state)
        texts = [call["text"] for call in calls]

        line = [
            call
            for call in calls
            if call["text"] == f"Recoverable: {format_size(finding.bytes, 'en')}"
        ]
        self.assertEqual(len(line), 1)
        self.assertEqual(line[0]["font"], "small")
        heading = [
            call
            for call in calls
            if call["text"] == "Most affected" and call["font"] == "bold"
        ]
        self.assertEqual(len(heading), 1)
        # Between the count and the heading, which moves down by one line.
        self.assertGreater(line[0]["y"], views.TOP + health_view.COUNT_Y)
        self.assertLess(line[0]["y"], heading[0]["y"])
        self.assertEqual(
            heading[0]["y"], views.TOP + health_view.DETAIL_Y + health_view.RECOVERABLE_H
        )

        # The duplicate groups are drawn as the aggregate rendered them.
        for _, _, groups in finding.samples:
            self.assertIn(", ".join(groups), texts)
        self.assertIn("Zeta.sfc + Zeta (1).sfc", texts)

        # The row of the list carries the lime color of the finding.
        self.assertEqual(health_view.FINDING_COLORS["finding.duplicates"], "lime")
        row_y = (
            views.TOP
            + health_view.LIST_TOP
            + keys.index("duplicates") * health_view.ROW_H
        )
        index = ((row_y + 10) * canvas.width + views.MARGIN + 28) * 3
        self.assertEqual(
            tuple(canvas.buffer[index : index + 3]), state.theme.lime
        )

    def test_an_unknown_finding_key_falls_back_to_the_muted_color(self):
        state = DashboardState(full_snapshot())
        state.set_tab(TAB_HEALTH)
        state.selected = 2  # unlisted
        canvas = Canvas(640, 480, state.theme.bg)
        with mock.patch.dict(health_view.FINDING_COLORS, {}, clear=True):
            calls = drawn(canvas, state)
        self.assertIn("Unlisted ROMs", [call["text"] for call in calls])
        row_y = views.TOP + health_view.LIST_TOP + 2 * health_view.ROW_H
        index = ((row_y + 10) * canvas.width + views.MARGIN + 28) * 3
        self.assertEqual(
            tuple(canvas.buffer[index : index + 3]), state.theme.muted
        )

    def test_moving_the_selection_changes_the_frame(self):
        state = DashboardState(full_snapshot())
        state.set_tab(TAB_HEALTH)
        canvas = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(canvas, state)
        previous = bytes(canvas.buffer)
        for _ in range(len(state.current_findings()) - 1):
            state.handle_action("down")
            views.render_dashboard(canvas, state)
            current = bytes(canvas.buffer)
            self.assertNotEqual(current, previous)
            previous = current

    def test_every_language_and_theme_renders(self):
        snapshot = full_snapshot()
        for theme in THEME_NAMES:
            for language in LANGUAGES:
                state = DashboardState(
                    snapshot, settings=Settings(theme=theme, language=language)
                )
                state.set_tab(TAB_HEALTH)
                canvas = Canvas(640, 480, state.theme.bg)
                for index in range(len(state.current_findings())):
                    state.selected = index
                    views.render_dashboard(canvas, state)
                    self.assertGreater(
                        len(colors(canvas)), 5, f"{theme}/{language} {index}"
                    )

    def test_every_drawn_key_exists_in_the_catalog(self):
        missing = []

        def spy_factory(state):
            original = state.tr

            def spy(key, **params):
                text = original(key, **params)
                if text == key:
                    missing.append(key)
                return text

            return spy

        state = DashboardState(full_snapshot())
        state.tr = spy_factory(state)
        state.set_tab(TAB_HEALTH)
        for index in range(len(state.current_findings())):
            state.selected = index
            views.render_dashboard(Canvas(640, 480, state.theme.bg), state)

        empty = DashboardState(Snapshot())
        empty.tr = spy_factory(empty)
        empty.set_tab(TAB_HEALTH)
        views.render_dashboard(Canvas(640, 480, empty.theme.bg), empty)
        self.assertEqual(missing, [])

    def test_finding_colors_cover_every_finding_key(self):
        keys = set()
        for snapshot in (
            Snapshot(warnings=["one"]),
            Snapshot(storage_total=100, storage_free=5),
            Snapshot(systems=[SystemStats(name="a", display_name="A", unlisted=1)]),
            Snapshot(systems=[SystemStats(name="a", display_name="A", ghost=1)]),
            Snapshot(systems=[SystemStats(name="a", display_name="A", missing_image=1)]),
            Snapshot(systems=[SystemStats(name="a", display_name="A", missing_desc=1)]),
            # A system without ROMs is not reported as unconfigured.
            Snapshot(
                systems=[SystemStats(name="a", display_name="A", known=False, games=1)]
            ),
            Snapshot(
                systems=[SystemStats(name="a", display_name="A", duplicate_files=1)]
            ),
        ):
            keys.update(finding.key for finding in aggregate.findings(snapshot))
        self.assertEqual(
            {f"finding.{key}" for key in keys}, set(health_view.FINDING_COLORS)
        )
        for theme in THEMES.values():
            for field in health_view.FINDING_COLORS.values():
                self.assertIsInstance(getattr(theme, field), tuple, f"{theme.name}: {field}")

    def test_issue_count_sums_only_count_findings(self):
        snapshot = full_snapshot()
        snapshot.systems[0].unlisted = 1234
        for language in LANGUAGES:
            state = DashboardState(snapshot, settings=Settings(language=language))
            state.set_tab(TAB_HEALTH)
            findings = state.current_findings()
            expected = sum(f.count for f in findings if f.unit == "count")
            self.assertEqual(expected, 2 + 1234 + 21 + 12 + 14 + 203 + 463 + 12)
            percent = sum(f.count for f in findings if f.unit == "pct")
            self.assertEqual(percent, 97)

            calls = []
            original = state.tr

            def spy(key, **params):
                calls.append((key, params))
                return original(key, **params)

            state.tr = spy
            views.render_dashboard(Canvas(640, 480, state.theme.bg), state)
            counts = [
                params["count"] for key, params in calls if key == "health.issue_count"
            ]
            self.assertEqual(counts, [format_int(expected, language)])
            self.assertNotEqual(counts[0], format_int(expected + percent, language))


if __name__ == "__main__":
    unittest.main()
