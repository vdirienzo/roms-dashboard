import unittest
from unittest import mock

from roms_dashboard.model import PlayedGame, Snapshot, SystemStats
from roms_dashboard.settings import LANGUAGES, THEME_NAMES, Settings
from roms_dashboard.ui import profile_view, views
from roms_dashboard.ui.canvas import Canvas
from roms_dashboard.ui.font import get_font
from roms_dashboard.ui.format import format_int, format_playtime
from roms_dashboard.ui.state import TAB_PROFILE, DashboardState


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


def panels(canvas: Canvas, state: DashboardState) -> list[tuple[int, int, int, int]]:
    """Every panel and card rectangle of one frame of state: x, y, w, h."""
    views._ANIM_CACHE = None
    rects = []
    original = views._panel

    def spy(cv, theme, x, y, w, h, accent=None, fill=None, border=None, cut=9):
        rects.append((x, y, w, h))
        return original(cv, theme, x, y, w, h, accent, fill, border, cut)

    with mock.patch.object(views, "_panel", side_effect=spy):
        views.render_dashboard(canvas, state)
    return rects


def text_right(canvas: Canvas, call: dict) -> int:
    """The column right after the last one a draw_text call paints."""
    return call["x"] + canvas.text_width(call["text"], call["font"])


def text_bottom(call: dict) -> int:
    """The lowest row a draw_text call paints, from the glyph metrics."""
    font = get_font(call["font"])
    return call["y"] + max(
        (font.glyph(ch).yoff + font.glyph(ch).height for ch in call["text"]),
        default=0,
    )


def profile_snapshot() -> Snapshot:
    """Two systems with more genres, decades and games than the panels show."""
    return Snapshot(
        root="/userdata/roms",
        storage_total=112 * 1024**3,
        storage_free=11 * 1024**3,
        systems=[
            SystemStats(
                name="snes",
                display_name="Super Nintendo",
                known=True,
                games=600,
                genres={
                    "Action": 300,
                    "Platform": 200,
                    "RPG": 150,
                    "Puzzle": 40,
                    "Racing": 30,
                    "Shooter": 20,
                    "Simulation": 10,
                },
                years={
                    "1955": 1,
                    "1963": 1,
                    "1972": 2,
                    "1985": 5,
                    "1991": 20,
                    "1994": 30,
                    "2003": 5,
                    "2011": 3,
                    "2021": 1,
                },
                with_genre=600,
                with_year=68,
                played=40,
                play_seconds=3 * 3600 + 5 * 60,
                favorites=120,
                most_played=[
                    PlayedGame(name="Super Mario World", playcount=9, gametime=12345),
                    PlayedGame(name="The Legend of Zelda", playcount=4, gametime=3600),
                ],
            ),
            SystemStats(
                name="gb",
                display_name="Game Boy",
                known=True,
                games=400,
                genres={"Action": 100, "RPG": 90, "Puzzle": 60},
                years={"1989": 12, "1990": 8, "1995": 6, "2011": 2},
                with_genre=250,
                with_year=28,
                played=10,
                play_seconds=600,
                favorites=40,
                most_played=[
                    PlayedGame(name="Tetris", playcount=7, gametime=500),
                    PlayedGame(name="Pokémon Red", playcount=5, gametime=7200),
                    PlayedGame(name="Link's Awakening", playcount=3, gametime=1800),
                    PlayedGame(name="Metroid II", playcount=2, gametime=900),
                ],
            ),
        ],
    )


def empty_state(**kwargs) -> DashboardState:
    state = DashboardState(Snapshot(), **kwargs)
    state.set_tab(TAB_PROFILE)
    return state


def full_state(**kwargs) -> DashboardState:
    state = DashboardState(profile_snapshot(), **kwargs)
    state.set_tab(TAB_PROFILE)
    return state


class ProfileViewTests(unittest.TestCase):
    def test_renders_an_empty_profile(self):
        state = empty_state()
        canvas = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(canvas, state)
        self.assertGreater(len(colors(canvas)), 5)
        texts = [call["text"] for call in drawn(canvas, state)]
        # Three panels without data, and a card without a year range.
        self.assertEqual(texts.count("No metadata yet"), 3)
        self.assertIn("—", texts)
        self.assertIn("0% of ROMs", texts)
        for label in ("With genre", "With year", "Played", "Favorites"):
            self.assertIn(label, texts)

    def test_renders_a_full_profile(self):
        state = full_state()
        canvas = Canvas(640, 480, state.theme.bg)
        texts = [call["text"] for call in drawn(canvas, state)]
        # Cards: counts only, so a value never overflows its card.
        for value in ("850", "96", "50", "160"):
            self.assertIn(value, texts)
        self.assertIn("7 genres", texts)
        self.assertIn("1955–2021", texts)
        self.assertIn(format_playtime(3 * 3600 + 15 * 60, "en"), texts)
        self.assertIn("16% of ROMs", texts)
        # Top genres: the first six of the seven.
        for name, count in (
            ("Action", 400),
            ("RPG", 240),
            ("Platform", 200),
            ("Puzzle", 100),
            ("Racing", 30),
            ("Shooter", 20),
        ):
            self.assertIn(name, texts)
            self.assertIn(format_int(count, "en"), texts)
        self.assertNotIn("Simulation", texts)
        # Most played: the first five of the six.
        self.assertIn("Super Mario World", texts)
        self.assertIn("Pokémon Red", texts)
        self.assertNotIn("Tetris", texts)

    def test_rows_stay_inside_their_panels(self):
        """Layout invariants a geometry bug breaks; no fixed coordinates."""
        state = full_state()
        canvas = Canvas(640, 480, state.theme.bg)
        calls = drawn(canvas, state)
        rects = panels(canvas, state)
        texts = [call["text"] for call in calls]

        def only(text: str) -> dict:
            """The only call that draws text."""
            found = [call for call in calls if call["text"] == text]
            self.assertEqual(len(found), 1, f"{text!r} is drawn {len(found)} times")
            return found[0]

        def at(text: str, y: int) -> dict:
            """The only call that draws text on the row of y."""
            found = [call for call in calls if call["text"] == text and call["y"] == y]
            self.assertEqual(len(found), 1, f"{text!r} at y={y}")
            return found[0]

        def rect_of(call: dict) -> tuple[int, int, int, int]:
            """The drawn rectangle the call starts in."""
            for rect in rects:
                if (
                    rect[0] <= call["x"] < rect[0] + rect[2]
                    and rect[1] <= call["y"] < rect[1] + rect[3]
                ):
                    return rect
            self.fail(f"{call['text']!r} starts outside every panel")

        def starts_in(call: dict, rect: tuple[int, int, int, int]) -> bool:
            x, y, w, h = rect
            return x <= call["x"] < x + w and y <= call["y"] < y + h

        def assert_fits(call: dict, rect: tuple[int, int, int, int]) -> None:
            """The text starts inside the rectangle and ends before its edge."""
            self.assertGreaterEqual(call["x"], rect[0], call["text"])
            self.assertLess(text_right(canvas, call), rect[0] + rect[2], call["text"])

        def assert_rows(title: str, names: tuple[str, ...]) -> None:
            """The rows of a panel: one under the other, under the title, inside."""
            title_call = only(title)
            panel = rect_of(title_call)
            rows = [only(name) for name in names]
            for earlier, later in zip(rows, rows[1:]):
                self.assertLess(
                    earlier["y"], later["y"], f"{earlier['text']} / {later['text']}"
                )
            self.assertGreater(rows[0]["y"], text_bottom(title_call))
            self.assertLess(text_bottom(rows[-1]), panel[1] + panel[3])
            for call in rows:
                assert_fits(call, panel)
            for call in calls:
                if starts_in(call, panel):
                    assert_fits(call, panel)

        # Cards: the four labels on one row, left to right, each in its card.
        label_calls = [
            only(state.tr(key))
            for key in (
                "profile.genres",
                "profile.years",
                "profile.played",
                "profile.favorites",
            )
        ]
        self.assertEqual(len({call["y"] for call in label_calls}), 1)
        cards = [rect_of(call) for call in label_calls]
        for earlier, later in zip(label_calls, label_calls[1:]):
            self.assertLess(earlier["x"], later["x"])
        for index, (call, card) in enumerate(zip(label_calls, cards)):
            assert_fits(call, card)
            if index + 1 < len(cards):
                self.assertLess(text_right(canvas, call), cards[index + 1][0])
                self.assertLess(card[0], cards[index + 1][0])

        # Top genres: the six visible names, one row under the other.
        assert_rows(
            state.tr("profile.top_genres"),
            ("Action", "RPG", "Platform", "Puzzle", "Racing", "Shooter"),
        )

        # By decade: the newest seven of the eight decades of the fixture.
        assert_rows(
            state.tr("profile.decades"),
            ("1960s", "1970s", "1980s", "1990s", "2000s", "2010s", "2020s"),
        )
        self.assertNotIn("1950s", texts)

        # Most played: rank, game, system and play time on the same row.
        played_panel = rect_of(only(state.tr("profile.top_played")))
        played = (
            ("01", "Super Mario World", "Super Nintendo", format_playtime(12345, "en")),
            ("02", "Pokémon Red", "Game Boy", format_playtime(7200, "en")),
            ("03", "The Legend of Zelda", "Super Nintendo", format_playtime(3600, "en")),
            ("04", "Link's Awakening", "Game Boy", format_playtime(1800, "en")),
            ("05", "Metroid II", "Game Boy", format_playtime(900, "en")),
        )
        ys = []
        edges = []
        for rank, game, system, playtime in played:
            row = [only(rank)]
            y = row[0]["y"]
            row += [at(game, y), at(system, y), at(playtime, y)]
            ys.append(y)
            for earlier, later in zip(row, row[1:]):
                self.assertLessEqual(text_right(canvas, earlier), later["x"])
            for call in row:
                assert_fits(call, played_panel)
            edges.append(text_right(canvas, row[3]))
        for earlier, later in zip(ys, ys[1:]):
            self.assertLess(earlier, later)
        # The play time is right-aligned: one right edge for every row.
        self.assertLessEqual(max(edges) - min(edges), 2)
        for call in calls:
            if starts_in(call, played_panel):
                assert_fits(call, played_panel)
        self.assertNotIn("06", texts)

    def test_bars_are_scaled_to_the_largest_entry(self):
        state = full_state()
        canvas = Canvas(640, 480, state.theme.bg)
        bars = []
        original = views._anim_bar

        def spy(cv, theme, st, now, x, y, w, h, target, color, segment=10, delay=0.0):
            bars.append((x, y, w, target))
            return original(cv, theme, st, now, x, y, w, h, target, color, segment, delay)

        views._ANIM_CACHE = None
        with mock.patch.object(views, "_anim_bar", side_effect=spy):
            views.render_dashboard(canvas, state)

        genres = bars[: profile_view.GENRES_ROWS]
        self.assertEqual(
            [round(bar[3], 4) for bar in genres],
            [1.0, 0.6, 0.5, 0.25, 0.075, 0.05],
        )
        for x, _, w, _ in genres:
            self.assertEqual(
                (x, w),
                (
                    profile_view.GENRES_X + profile_view.BAR_X,
                    profile_view.GENRES_W - profile_view.BAR_RIGHT_PAD - profile_view.BAR_X,
                ),
            )
        # The newest seven decades, still scaled to the largest one (64).
        decades = bars[profile_view.GENRES_ROWS :]
        self.assertEqual(len(decades), profile_view.DECADES_ROWS)
        self.assertEqual(
            [round(bar[3], 4) for bar in decades],
            [round(count / 64, 4) for count in (1, 2, 17, 64, 5, 5, 1)],
        )
        for x, _, w, _ in decades:
            self.assertEqual(
                (x, w),
                (
                    profile_view.DECADES_X + profile_view.BAR_X,
                    profile_view.DECADES_W - profile_view.BAR_RIGHT_PAD - profile_view.BAR_X,
                ),
            )

    def test_decade_bars_keep_the_scale_of_the_whole_list(self):
        """The largest decade is outside the window: the visible bars stay small."""
        snapshot = Snapshot(
            root="/userdata/roms",
            systems=[
                SystemStats(
                    name="arcade",
                    display_name="Arcade",
                    known=True,
                    games=570,
                    years={
                        "1905": 500,
                        "1965": 10,
                        "1975": 10,
                        "1985": 10,
                        "1995": 10,
                        "2005": 10,
                        "2015": 10,
                        "2025": 10,
                    },
                    with_year=570,
                )
            ],
        )
        state = DashboardState(snapshot)
        state.set_tab(TAB_PROFILE)
        canvas = Canvas(640, 480, state.theme.bg)
        bars = []
        original = views._anim_bar

        def spy(cv, theme, st, now, x, y, w, h, target, color, segment=10, delay=0.0):
            bars.append((target, delay))
            return original(cv, theme, st, now, x, y, w, h, target, color, segment, delay)

        views._ANIM_CACHE = None
        with mock.patch.object(views, "_anim_bar", side_effect=spy):
            views.render_dashboard(canvas, state)

        # Only the decade panel has bars: this system has no genre and no game.
        self.assertEqual(len(bars), 7)
        self.assertEqual([round(target, 4) for target, _ in bars], [0.02] * 7)
        # The window restarts the animation: the first visible row delays 25 ms.
        self.assertEqual([delay for _, delay in bars], [25 + 22 * i for i in range(7)])

    def test_every_language_and_theme_renders(self):
        for snapshot in (Snapshot(), profile_snapshot()):
            for theme in THEME_NAMES:
                for language in LANGUAGES:
                    state = DashboardState(
                        snapshot, settings=Settings(theme=theme, language=language)
                    )
                    state.set_tab(TAB_PROFILE)
                    canvas = Canvas(640, 480, state.theme.bg)
                    views.render_dashboard(canvas, state)
                    self.assertGreater(
                        len(colors(canvas)), 5, f"{theme}/{language}"
                    )

    def test_every_drawn_key_exists_in_the_catalog(self):
        missing = []
        for state in (empty_state(), full_state()):
            original = state.tr

            def spy(key, **params):
                text = original(key, **params)
                if text == key:
                    missing.append(key)
                return text

            state.tr = spy
            views.render_dashboard(Canvas(640, 480, state.theme.bg), state)
        self.assertEqual(missing, [])

    def test_a_snapshot_change_re_renders(self):
        state = full_state()
        canvas = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(canvas, state)
        first = bytes(canvas.buffer)
        state.update_snapshot(Snapshot())
        views.render_dashboard(canvas, state)
        self.assertNotEqual(bytes(canvas.buffer), first)


if __name__ == "__main__":
    unittest.main()
