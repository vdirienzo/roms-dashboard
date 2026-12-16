"""The Profile tab: genres, decades and the most played games (no SDL imports)."""

from __future__ import annotations

from .. import aggregate
from .canvas import Canvas
from .format import format_int, format_pct, format_playtime
from .state import DashboardState

# Cards: the same geometry as the overview cards (four cards, 8 px apart).
CARD_H = 86
CARD_GAP = 8
# Panels under the cards.
GENRES_X = 14
GENRES_Y = 178
GENRES_W = 300
PANEL_H = 136
DECADES_X = 322
DECADES_W = 304
PLAYED_X = 14
PLAYED_Y = 322
PLAYED_W = 612
PLAYED_H = 120
# Rows of the genre and decade panels: a name, a bar and a count.
NAME_X = 12
NAME_W = 96
BAR_X = 116
BAR_RIGHT_PAD = 44
COUNT_RIGHT_PAD = 12
BAR_H = 7
GENRES_TOP = 32
GENRES_ROW_H = 17
GENRES_ROWS = 6
DECADES_TOP = 30
DECADES_ROW_H = 15
DECADES_ROWS = 7
# Rows of the most played panel.
PLAYED_TOP = 32
PLAYED_ROW_H = 17
PLAYED_ROWS = 5
RANK_X = 12
GAME_X = 34
GAME_W = 330
SYSTEM_X = 374
SYSTEM_W = 140
# Text sits 3 px under the top of its row, like the rows of the other lists.
TEXT_DY = 3


def _count_rows(
    canvas: Canvas,
    t,
    state: DashboardState,
    now: float,
    x: int,
    y: int,
    w: int,
    entries: list[tuple[str, int]],
    top: int,
    row_h: int,
    max_rows: int,
    color,
    lang: str,
    start: int = 0,
) -> None:
    """max_rows entries from index start as a fitted name, a bar and a count.

    The largest entry of the whole list fills the bar, so the bars of the
    visible rows stay comparable whatever window is shown.
    """
    # views imports this module at import time, so its helpers are only
    # reachable from inside the function.
    from . import views

    largest = max(count for _, count in entries)
    bar_x = x + BAR_X
    bar_w = x + w - BAR_RIGHT_PAD - bar_x
    for index, (name, count) in enumerate(entries[start : start + max_rows]):
        ry = y + top + index * row_h
        canvas.draw_text(
            x + NAME_X,
            ry + TEXT_DY,
            views.fit_text(canvas, name, "small", NAME_W),
            t.row_text,
            "small",
        )
        views._anim_bar(
            canvas,
            t,
            state,
            now,
            bar_x,
            ry + 7,
            bar_w,
            BAR_H,
            count / largest if largest > 0 else 0.0,
            color,
            segment=9,
            delay=25 + index * 22,
        )
        views._right_text(
            canvas,
            x + w - COUNT_RIGHT_PAD,
            ry + TEXT_DY,
            format_int(count, lang),
            t.muted,
            "small",
        )


def render_profile(canvas: Canvas, state: DashboardState, now: float) -> None:
    # views imports this module at import time, so its helpers are only
    # reachable from inside the function.
    from . import views

    t = state.theme
    lang = state.settings.language
    p = aggregate.profile(state.snapshot)

    # Cards: counts only, so a value never overflows its card.
    y = views.TOP
    card_w = (views.WIDTH - 2 * views.MARGIN - 3 * CARD_GAP) // 4
    cards = [
        (
            state.tr("profile.genres"),
            format_int(p.with_genre, lang),
            state.tr("profile.genres.sub", count=format_int(len(p.genres), lang)),
            t.cyan,
        ),
        (
            state.tr("profile.years"),
            format_int(p.with_year, lang),
            state.tr("profile.years.sub", first=p.year_min, last=p.year_max)
            if p.with_year
            else "—",
            t.magenta,
        ),
        (
            state.tr("profile.played"),
            format_int(p.played, lang),
            state.tr("profile.played.sub", time=format_playtime(p.play_seconds, lang)),
            t.violet,
        ),
        (
            state.tr("profile.favorites"),
            format_int(p.favorites, lang),
            state.tr(
                "profile.favorites.sub",
                pct=format_pct(100.0 * p.favorites / p.games if p.games else 0.0, lang),
            ),
            t.lime,
        ),
    ]
    for index, (label, value, sub, color) in enumerate(cards):
        views._card(
            canvas,
            t,
            views.MARGIN + index * (card_w + CARD_GAP),
            y,
            card_w,
            CARD_H,
            label,
            value,
            sub,
            color,
        )

    # Top genres.
    views._panel(canvas, t, GENRES_X, GENRES_Y, GENRES_W, PANEL_H, accent=t.cyan)
    canvas.draw_text(
        GENRES_X + 12, GENRES_Y + 9, state.tr("profile.top_genres"), t.text, "bold"
    )
    if p.genres:
        _count_rows(
            canvas,
            t,
            state,
            now,
            GENRES_X,
            GENRES_Y,
            GENRES_W,
            p.genres,
            GENRES_TOP,
            GENRES_ROW_H,
            GENRES_ROWS,
            t.cyan,
            lang,
        )
    else:
        views._empty_message(
            canvas,
            t,
            GENRES_X,
            GENRES_Y + 26,
            GENRES_W,
            PANEL_H - 26,
            state.tr("profile.no_data"),
        )

    # Decades.
    views._panel(canvas, t, DECADES_X, GENRES_Y, DECADES_W, PANEL_H, accent=t.magenta)
    canvas.draw_text(
        DECADES_X + 12, GENRES_Y + 9, state.tr("profile.decades"), t.text, "bold"
    )
    if p.decades:
        _count_rows(
            canvas,
            t,
            state,
            now,
            DECADES_X,
            GENRES_Y,
            DECADES_W,
            p.decades,
            DECADES_TOP,
            DECADES_ROW_H,
            DECADES_ROWS,
            t.magenta,
            lang,
            # Chronological list: the newest decades are the ones worth showing.
            start=max(0, len(p.decades) - DECADES_ROWS),
        )
    else:
        views._empty_message(
            canvas,
            t,
            DECADES_X,
            GENRES_Y + 26,
            DECADES_W,
            PANEL_H - 26,
            state.tr("profile.no_data"),
        )

    # Most played games.
    views._panel(canvas, t, PLAYED_X, PLAYED_Y, PLAYED_W, PLAYED_H, accent=t.violet)
    canvas.draw_text(
        PLAYED_X + 12, PLAYED_Y + 9, state.tr("profile.top_played"), t.text, "bold"
    )
    if p.most_played:
        for index, (system_name, game) in enumerate(p.most_played[:PLAYED_ROWS]):
            ry = PLAYED_Y + PLAYED_TOP + index * PLAYED_ROW_H
            canvas.draw_text(
                PLAYED_X + RANK_X, ry + TEXT_DY, f"{index + 1:02d}", t.faint, "small"
            )
            canvas.draw_text(
                PLAYED_X + GAME_X,
                ry + TEXT_DY,
                views.fit_text(canvas, game.name, "small", GAME_W),
                t.row_text,
                "small",
            )
            canvas.draw_text(
                PLAYED_X + SYSTEM_X,
                ry + TEXT_DY,
                views.fit_text(canvas, system_name, "small", SYSTEM_W),
                t.faint,
                "small",
            )
            views._right_text(
                canvas,
                PLAYED_X + PLAYED_W - COUNT_RIGHT_PAD,
                ry + TEXT_DY,
                format_playtime(game.gametime, lang),
                t.muted,
                "small",
            )
    else:
        views._empty_message(
            canvas,
            t,
            PLAYED_X,
            PLAYED_Y + 26,
            PLAYED_W,
            PLAYED_H - 26,
            state.tr("profile.no_data"),
        )
