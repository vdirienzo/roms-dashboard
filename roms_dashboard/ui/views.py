"""Cyberpunk-neon dashboard views drawn on the 640x480 software Canvas."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable

from .. import aggregate
from ..model import SystemStats
from . import state as state_mod
from .canvas import Canvas, Color
from .format import format_int, format_pct, format_size
from .state import DashboardState

WIDTH = 640
HEIGHT = 480
MARGIN = 14
TOP = 84
BOTTOM = 442

# Core palette: abyss base, electric cyan/magenta signals, acid/lime and amber accents.
BG: Color = (5, 6, 15)
BG_GRID: Color = (12, 20, 42)
BG_SCAN: Color = (3, 4, 10)
PANEL: Color = (10, 16, 36)
PANEL_ALT: Color = (18, 28, 58)
PANEL_DEEP: Color = (6, 10, 24)
BORDER: Color = (32, 51, 94)
BORDER_HI: Color = (61, 93, 154)
TEXT: Color = (232, 248, 255)
MUTED: Color = (132, 158, 200)
FAINT: Color = (74, 96, 142)

CYAN: Color = (0, 245, 255)
MAGENTA: Color = (255, 43, 214)
VIOLET: Color = (150, 110, 255)
LIME: Color = (198, 255, 61)
AMBER: Color = (255, 176, 32)
GREEN: Color = (57, 255, 136)
RED: Color = (255, 59, 107)

# Backwards-compatible semantic aliases.
ACCENT = CYAN
ACCENT2 = MAGENTA
BLUE = VIOLET
GOOD = GREEN
WARN = AMBER
BAD = RED


def mix(a: Color, b: Color, t: float) -> Color:
    return tuple(int(a[i] * (1.0 - t) + b[i] * t) for i in range(3))  # type: ignore[return-value]


CYAN_DIM = mix(BG, CYAN, 0.42)
MAGENTA_DIM = mix(BG, MAGENTA, 0.38)
VIOLET_DIM = mix(BG, VIOLET, 0.40)
AMBER_DIM = mix(BG, AMBER, 0.40)
LIME_DIM = mix(BG, LIME, 0.38)
LIME_LINE = mix(BG, LIME, 0.70)

CARD_ACCENTS = (CYAN, MAGENTA, VIOLET, LIME)


def fit_text(canvas: Canvas, text: str, font: str, max_width: int) -> str:
    if max_width <= 0:
        return ""
    if canvas.text_width(text, font) <= max_width:
        return text
    ellipsis = "…"
    if canvas.text_width(ellipsis, font) > max_width:
        return ""
    low, high = 0, len(text)
    while low < high:
        mid = (low + high + 1) // 2
        if canvas.text_width(text[:mid] + ellipsis, font) <= max_width:
            low = mid
        else:
            high = mid - 1
    return text[:low] + ellipsis


def _anim(state: DashboardState, now: float, delay_ms: float = 0.0) -> float:
    started = getattr(state, "anim_started", None)
    if started is None:
        return 1.0
    elapsed = (now - started) * 1000.0 - delay_ms
    t = max(0.0, min(1.0, elapsed / state_mod.ANIM_DURATION_MS))
    return 1.0 - (1.0 - t) ** 3


def _right_text(
    canvas: Canvas, x_right: int, y: int, text: str, color: Color, font: str = "small"
) -> int:
    width = canvas.text_width(text, font)
    canvas.draw_text(x_right - width, y, text, color, font)
    return width


def _center_text(
    canvas: Canvas, cx: int, y: int, text: str, color: Color, font: str = "small"
) -> int:
    width = canvas.text_width(text, font)
    canvas.draw_text(cx - width // 2, y, text, color, font)
    return width


def _chamfer_fill(
    canvas: Canvas, x: int, y: int, w: int, h: int, cut: int, color: Color
) -> None:
    if w <= 0 or h <= 0:
        return
    cut = max(0, min(cut, w // 2, h // 2))
    if cut == 0:
        canvas.fill_rect(x, y, w, h, color)
        return
    for i in range(cut):
        canvas.fill_rect(x, y + i, w - cut + i, 1, color)
    middle_h = h - 2 * cut
    if middle_h > 0:
        canvas.fill_rect(x, y + cut, w, middle_h, color)
    for i in range(cut):
        canvas.fill_rect(x + i, y + h - cut + i, w - i, 1, color)


def _panel(
    canvas: Canvas,
    x: int,
    y: int,
    w: int,
    h: int,
    accent: Color | None = None,
    fill: Color = PANEL,
    border: Color = BORDER,
    cut: int = 9,
) -> None:
    _chamfer_fill(canvas, x, y, w, h, cut, border)
    _chamfer_fill(canvas, x + 1, y + 1, w - 2, h - 2, max(1, cut - 1), fill)
    if accent is not None:
        canvas.fill_rect(x + 4, y, min(48, max(12, w // 4)), 2, accent)


def _chip(
    canvas: Canvas,
    x: int,
    y: int,
    text: str,
    color: Color = CYAN,
    font: str = "small",
    fill: Color = PANEL_DEEP,
    pad: int = 5,
) -> int:
    width = canvas.text_width(text, font) + 2 * pad
    height = 17
    _chamfer_fill(canvas, x, y, width, height, 3, mix(BG, color, 0.55))
    _chamfer_fill(canvas, x + 1, y + 1, width - 2, height - 2, 2, fill)
    canvas.draw_text(x + pad, y + 1, text, color, font)
    return width


def _divider(canvas: Canvas, x: int, y: int, w: int, color: Color = BORDER) -> None:
    canvas.hline(x, y, w, color)
    if w > 24:
        canvas.fill_rect(x, y, min(18, w), 1, mix(color, CYAN, 0.55))


def _neon_bar_base(
    canvas: Canvas, x: int, y: int, w: int, h: int, color: Color
) -> None:
    canvas.rect(x - 1, y - 1, w + 2, h + 2, mix(BG, color, 0.24))
    canvas.fill_rect(x, y, w, h, PANEL_DEEP)
    canvas.rect(x, y, w, h, mix(BORDER, color, 0.25))


def _neon_bar_fill(
    canvas: Canvas,
    x: int,
    y: int,
    w: int,
    h: int,
    fraction: float,
    color: Color,
    segment: int = 10,
) -> None:
    fraction = max(0.0, min(1.0, fraction))
    inner_h = max(1, h - 2)
    fill_w = int(round((w - 2) * fraction))
    if fraction > 0 and fill_w < 1:
        fill_w = 1
    if fill_w > 0:
        canvas.fill_rect(x + 1, y + 1, fill_w, inner_h, color)
        if inner_h >= 2:
            canvas.fill_rect(x + 1, y + 1, fill_w, 1, mix(color, TEXT, 0.55))
            canvas.fill_rect(x + 1, y + h - 2, fill_w, 1, mix(color, BG, 0.35))
        if fill_w >= 2:
            canvas.fill_rect(x + fill_w - 1, y + 1, 2, inner_h, mix(color, TEXT, 0.35))
        if segment and w >= segment * 2:
            for tx in range(x + segment, x + w - 1, segment):
                if tx < x + 1 + fill_w - 1:
                    canvas.vline(tx, y + 1, inner_h, PANEL_DEEP)


def _neon_bar(
    canvas: Canvas,
    x: int,
    y: int,
    w: int,
    h: int,
    fraction: float,
    color: Color,
    segment: int = 10,
) -> None:
    _neon_bar_base(canvas, x, y, w, h, color)
    _neon_bar_fill(canvas, x, y, w, h, fraction, color, segment)


@dataclass
class _AnimGeometry:
    x: float
    y: float
    w: float
    h: float
    target: float
    color: Color
    segment: int
    delay: float


@dataclass
class _DonutGeometry:
    cx: float
    cy: float
    r_out: float
    r_in: float
    target: float
    color: Color
    delay: float


_CTX: dict | None = None
_ANIM_CACHE: dict | None = None


def _anim_bar(
    canvas: Canvas,
    state: DashboardState,
    now: float,
    x: int,
    y: int,
    w: int,
    h: int,
    target: float,
    color: Color,
    segment: int = 10,
    delay: float = 0.0,
) -> None:
    if _CTX is not None:
        _neon_bar_base(canvas, x, y, w, h, color)
        _CTX["bars"].append(_AnimGeometry(x, y, w, h, target, color, segment, delay))
    else:
        _neon_bar(canvas, x, y, w, h, target * _anim(state, now, delay), color, segment)


def _anim_donut(
    canvas: Canvas,
    state: DashboardState,
    now: float,
    cx: float,
    cy: float,
    r_out: float,
    r_in: float,
    target: float,
    color: Color,
    delay: float = 0.0,
) -> None:
    if _CTX is not None:
        canvas.draw_donut(cx, cy, r_out, r_in, 1.0, PANEL_DEEP, None)
        _CTX["donuts"].append(
            _DonutGeometry(cx, cy, r_out, r_in, target, color, delay)
        )
    else:
        canvas.draw_donut(
            cx, cy, r_out, r_in, target * _anim(state, now, delay), color, PANEL_DEEP
        )


def _scrollbar(
    canvas: Canvas,
    x: int,
    y: int,
    h: int,
    visible: int,
    total: int,
    offset: int,
    color: Color = CYAN,
) -> None:
    canvas.fill_rect(x, y, 3, h, PANEL_DEEP)
    if total <= 0 or visible >= total:
        return
    thumb_h = max(16, int(h * visible / total))
    max_offset = max(1, total - visible)
    top = y + int((h - thumb_h) * min(offset, max_offset) / max_offset)
    canvas.fill_rect(x, top, 3, thumb_h, color)
    canvas.fill_rect(x, top, 1, min(6, thumb_h), mix(color, TEXT, 0.6))


_BG_CACHE: dict[tuple[int, int], bytes] = {}


def _paint_background(canvas: Canvas) -> None:
    canvas.clear(BG)
    canvas.fill_polygon(
        [(WIDTH, 0), (WIDTH, 130), (WIDTH - 180, 0)], mix(BG, MAGENTA, 0.07)
    )
    canvas.fill_polygon(
        [(0, HEIGHT), (0, HEIGHT - 150), (200, HEIGHT)], mix(BG, CYAN, 0.055)
    )
    for x in range(0, WIDTH, 40):
        canvas.vline(x, 0, HEIGHT, BG_GRID)
    for y in range(0, HEIGHT, 40):
        canvas.hline(0, y, WIDTH, BG_GRID)
    for y in range(2, HEIGHT, 4):
        canvas.hline(0, y, WIDTH, BG_SCAN)


def _draw_background(canvas: Canvas) -> None:
    key = (canvas.width, canvas.height)
    cached = _BG_CACHE.get(key)
    if cached is None or len(cached) != len(canvas.buffer):
        _paint_background(canvas)
        _BG_CACHE[key] = bytes(canvas.buffer)
    else:
        canvas.buffer[:] = cached


def _draw_keycap(
    canvas: Canvas, x: int, y: int, key: str, color: Color = CYAN
) -> int:
    width = canvas.text_width(key, "small") + 8
    height = 18
    _chamfer_fill(canvas, x, y, width, height, 3, mix(BG, color, 0.65))
    _chamfer_fill(canvas, x + 1, y + 1, width - 2, height - 2, 2, PANEL_ALT)
    canvas.draw_text(x + 4, y + 2, key, color, "small")
    return width


def _hint_pairs(state: DashboardState) -> list[tuple[str, str]]:
    hints = [("L1/R1", "View")]
    if state.tab in (1, 2, 3):
        hints.append(("Up/Down", "Move"))
    hints.append(("Start/Select", "Exit"))
    return hints


def view_hints(state: DashboardState) -> str:
    return "   ".join(f"{key} {label}" for key, label in _hint_pairs(state))


def _draw_header(canvas: Canvas, state: DashboardState, now: float) -> None:
    # Neon slash mark
    canvas.line(13, 27, 21, 12, CYAN, 2)
    canvas.line(19, 27, 27, 12, MAGENTA, 2)
    canvas.line(25, 27, 33, 12, CYAN, 2)
    x = 42
    y = 7
    for text, color in (("ROM", TEXT), ("//", CYAN), ("DECK", TEXT)):
        x += canvas.draw_text(x, y, text, color, "title")
    _chip(canvas, x + 8, 12, "RG40XX-H", MUTED, "small", PANEL_DEEP, 4)

    if state.scanning:
        phase = int(now * 4) % 2
        accent = CYAN if phase == 0 else mix(CYAN, TEXT, 0.55)
        status = "SCANNING"
    elif state.status_error and state.status_text:
        accent = RED
        status = "SCAN ERROR"
    elif state.snapshot.systems:
        stamp = time.strftime("%H:%M", time.localtime(state.snapshot.generated_at))
        accent = LIME
        status = f"SYNCED {stamp}"
    else:
        accent = MUTED
        status = "NO DATA"
    sw = canvas.text_width(status, "bold") + 22
    sx = WIDTH - 14 - sw
    sy = 10
    _chamfer_fill(canvas, sx, sy, sw, 22, 5, mix(BG, accent, 0.55))
    _chamfer_fill(canvas, sx + 1, sy + 1, sw - 2, 20, 4, PANEL_DEEP)
    canvas.fill_rect(sx + 8, sy + 8, 5, 5, accent)
    canvas.draw_text(sx + 16, sy + 4, status, accent, "bold")
    canvas.hline(0, 41, WIDTH, BORDER)
    canvas.fill_rect(0, 41, 104, 1, CYAN)


def _draw_tabs(canvas: Canvas, state: DashboardState) -> None:
    y = 43
    h = 29
    tab_w = WIDTH // len(state_mod.TABS)
    for idx in range(len(state_mod.TABS)):
        x = idx * tab_w
        active = idx == state.tab
        if active:
            _chamfer_fill(canvas, x + 7, y + 3, tab_w - 14, h - 5, 6, mix(BG, CYAN, 0.55))
            _chamfer_fill(canvas, x + 8, y + 4, tab_w - 16, h - 7, 5, PANEL_ALT)
            canvas.fill_rect(x + 20, y + h - 4, tab_w - 40, 2, CYAN)
        title = state.tab_title(idx)
        color = CYAN if active else MUTED
        font = "bold" if active else "normal"
        tw = canvas.text_width(title, font)
        canvas.draw_text(x + (tab_w - tw) // 2, y + 7, title, color, font)
    canvas.hline(0, 73, WIDTH, BORDER)


def _draw_footer(canvas: Canvas, state: DashboardState) -> None:
    y = 446
    canvas.fill_rect(0, y, WIDTH, HEIGHT - y, BG)
    canvas.hline(0, y, WIDTH, BORDER)
    canvas.fill_rect(0, y, 64, 1, MAGENTA)
    cx = 14
    for key, label in _hint_pairs(state):
        kw = _draw_keycap(canvas, cx, y + 8, key, CYAN)
        cx += kw + 5
        canvas.draw_text(cx, y + 10, label, MUTED, "small")
        cx += canvas.text_width(label, "small") + 11
    _right_text(
        canvas,
        WIDTH - 12,
        y + 10,
        f"{state.tab + 1}/{len(state_mod.TABS)}",
        FAINT,
        "small",
    )


def _empty_message(canvas: Canvas, x: int, y: int, w: int, h: int, text: str) -> None:
    _center_text(canvas, x + w // 2, y + h // 2 - 7, text, MUTED, "normal")


def _card(
    canvas: Canvas,
    x: int,
    y: int,
    w: int,
    h: int,
    label: str,
    value: str,
    sub: str,
    color: Color,
) -> None:
    _panel(canvas, x, y, w, h, accent=color)
    canvas.draw_text(x + 12, y + 9, label, MUTED, "small")
    canvas.fill_rect(x + w - 18, y + 10, 6, 6, color)
    value_font = "huge" if canvas.text_width(value, "huge") <= w - 24 else "title"
    canvas.draw_text(x + 12, y + 27, value, color, value_font)
    sub_fit = fit_text(canvas, sub, "small", w - 24)
    canvas.draw_text(x + 12, y + h - 19, sub_fit, MUTED, "small")


def _render_summary(canvas: Canvas, state: DashboardState, now: float) -> None:
    snap = state.snapshot
    t = aggregate.totals(snap)
    y = TOP
    gap = 8
    card_w = (WIDTH - 2 * MARGIN - 3 * gap) // 4
    cards = [
        ("ROMs", format_int(t.games), f"across {format_int(t.systems)} systems", CYAN),
        ("Systems", format_int(t.systems), "with ROMs", MAGENTA),
        ("ROM size", format_size(t.size_bytes), "game files", VIOLET),
        (
            "Free space",
            format_size(t.storage_free),
            f"{format_pct(100 - t.storage_used_pct)} of {format_size(t.storage_total)}",
            LIME if t.storage_used_pct < 90 else AMBER,
        ),
    ]
    for idx, (label, value, sub, color) in enumerate(cards):
        _card(canvas, MARGIN + idx * (card_w + gap), y, card_w, 96, label, value, sub, color)

    row2_y = 188
    row2_h = 130
    left_w = 300
    _panel(canvas, MARGIN, row2_y, left_w, row2_h, accent=CYAN)
    canvas.draw_text(MARGIN + 12, row2_y + 9, "Scrape coverage", TEXT, "bold")

    cx = MARGIN + 68
    cy = row2_y + 78
    canvas.draw_donut(cx, cy, 46, 43, 1.0, CYAN_DIM, None)
    _anim_donut(
        canvas, state, now, cx, cy, 42, 29, t.coverage_image_pct / 100.0, CYAN, 0
    )
    canvas.draw_donut(cx, cy, 28, 27, 1.0, mix(PANEL, MAGENTA, 0.45), None)
    center = format_pct(t.coverage_image_pct)
    cw = canvas.text_width(center, "title")
    canvas.draw_text(cx - cw // 2, cy - 12, center, TEXT, "title")
    _center_text(canvas, cx, cy + 10, "image", MUTED, "small")

    rx = MARGIN + 130
    rw = left_w - 130 - 12
    canvas.draw_text(rx, row2_y + 38, "With image", MUTED, "small")
    _right_text(canvas, rx + rw, row2_y + 36, format_pct(t.coverage_image_pct), CYAN, "bold")
    _anim_bar(canvas, state, now, rx, row2_y + 55, rw, 8, t.coverage_image_pct / 100.0, CYAN, delay=80)
    canvas.draw_text(
        rx,
        row2_y + 68,
        f"{format_int(t.with_image)} of {format_int(t.games)}",
        MUTED,
        "small",
    )
    _divider(canvas, rx, row2_y + 88, rw)
    canvas.draw_text(rx, row2_y + 96, "With description", MUTED, "small")
    _right_text(
        canvas, rx + rw, row2_y + 94, format_pct(t.coverage_desc_pct), MAGENTA, "bold"
    )
    _anim_bar(canvas, state, now, rx, row2_y + 113, rw, 8, t.coverage_desc_pct / 100.0, MAGENTA, delay=130)
    canvas.draw_text(
        rx,
        row2_y + 122,
        f"{format_int(t.with_desc)} of {format_int(t.games)}",
        MUTED,
        "small",
    )

    right_x = MARGIN + left_w + 12
    right_w = WIDTH - MARGIN - right_x
    _panel(canvas, right_x, row2_y, right_w, row2_h, accent=VIOLET)
    canvas.draw_text(right_x + 12, row2_y + 9, "Space on /userdata", TEXT, "bold")
    storage_color = AMBER if t.storage_used_pct >= 90 else VIOLET
    canvas.draw_text(right_x + 12, row2_y + 34, format_size(t.storage_used), TEXT, "title")
    canvas.draw_text(
        right_x + 12, row2_y + 62, f"of {format_size(t.storage_total)}", MUTED, "small"
    )
    _right_text(
        canvas,
        right_x + right_w - 12,
        row2_y + 34,
        format_pct(t.storage_used_pct),
        storage_color,
        "title",
    )
    _right_text(
        canvas,
        right_x + right_w - 12,
        row2_y + 62,
        f"Free: {format_size(t.storage_free)}",
        LIME if t.storage_used_pct < 90 else AMBER,
        "small",
    )
    _anim_bar(
        canvas,
        state,
        now,
        right_x + 12,
        row2_y + 84,
        right_w - 24,
        12,
        t.storage_used_pct / 100.0,
        storage_color,
        delay=100,
    )
    canvas.draw_text(
        right_x + 12,
        row2_y + 104,
        f"Gamelist: {format_int(t.gamelist_entries)} · Unlisted: {format_int(t.unlisted)}",
        MUTED,
        "small",
    )

    row3_y = 326
    row3_h = 110
    _panel(canvas, MARGIN, row3_y, WIDTH - 2 * MARGIN, row3_h, accent=MAGENTA)
    canvas.draw_text(MARGIN + 12, row3_y + 9, "Systems with most ROMs", TEXT, "bold")
    _right_text(canvas, WIDTH - MARGIN - 12, row3_y + 11, "TOP 5", MAGENTA, "small")
    top = aggregate.sort_systems(snap.systems, "games")[:5]
    if not top:
        _empty_message(
            canvas, MARGIN, row3_y + 24, WIDTH - 2 * MARGIN, row3_h - 24, "No ROMs found"
        )
        return
    max_games = max(s.games for s in top) or 1
    start_y = row3_y + 32
    for idx, system in enumerate(top):
        ry = start_y + idx * 14
        color = CARD_ACCENTS[idx % len(CARD_ACCENTS)]
        canvas.draw_text(MARGIN + 12, ry - 3, f"{idx + 1:02d}", FAINT, "small")
        name = fit_text(canvas, system.display_name, "small", 128)
        canvas.draw_text(MARGIN + 36, ry - 3, name, TEXT, "small")
        bar_x = MARGIN + 172
        bar_w = 344
        _anim_bar(
            canvas,
            state,
            now,
            bar_x,
            ry,
            bar_w,
            8,
            system.games / max_games,
            color,
            delay=70 + idx * 32,
        )
        _right_text(
            canvas, WIDTH - MARGIN - 12, ry - 3, format_int(system.games), MUTED, "small"
        )


def _render_systems(canvas: Canvas, state: DashboardState, now: float) -> None:
    systems = state.current_systems()
    top = TOP
    height = BOTTOM - TOP
    left_x = MARGIN
    left_w = 360
    right_x = left_x + left_w + 8
    right_w = WIDTH - MARGIN - right_x
    _panel(canvas, left_x, top, left_w, height, accent=CYAN)
    _panel(canvas, right_x, top, right_w, height, accent=MAGENTA)

    canvas.draw_text(left_x + 12, top + 9, "Systems", TEXT, "bold")
    count_text = f"{format_int(len(systems))} SYS"
    cw = _chip(
        canvas,
        left_x + left_w - 12 - (canvas.text_width(count_text, "small") + 10),
        top + 9,
        count_text,
        CYAN,
    )
    del cw

    canvas.draw_text(left_x + 26, top + 30, "SYSTEM", FAINT, "small")
    _right_text(canvas, left_x + left_w - 20, top + 30, "ROMs", FAINT, "small")

    if not systems:
        _empty_message(
            canvas, left_x, top + 26, left_w, height - 26, "No systems found"
        )
    else:
        row_h = 24
        list_top = top + 46
        max_rows = (height - 46 - 16) // row_h
        selected = min(state.selected, len(systems) - 1)
        scroll = 0
        if selected >= max_rows:
            scroll = selected - max_rows + 1
        visible = systems[scroll : scroll + max_rows]
        counts = [aggregate.system_games_for_ext(s, state.ext_filter) for s in systems]
        max_count = max(counts) if counts else 1
        max_count = max_count or 1
        for row_idx, system in enumerate(visible):
            idx = scroll + row_idx
            ry = list_top + row_idx * row_h
            is_sel = idx == selected
            if is_sel:
                _chamfer_fill(canvas, left_x + 6, ry, left_w - 20, row_h - 2, 4, PANEL_ALT)
                canvas.fill_rect(left_x + 6, ry, 3, row_h - 2, CYAN)
                canvas.fill_rect(left_x + 9, ry + 5, 2, row_h - 12, MAGENTA)
                canvas.draw_triangle(
                    left_x + 17, ry + row_h // 2, 5, "right", CYAN
                )
            elif row_idx > 0:
                canvas.hline(left_x + 18, ry - 1, left_w - 34, BORDER)
            name_color = TEXT if is_sel else (198, 216, 242)
            font = "bold" if is_sel else "normal"
            name = fit_text(canvas, system.display_name, font, 112)
            canvas.draw_text(left_x + 26, ry + 4, name, name_color, font)
            count = aggregate.system_games_for_ext(system, state.ext_filter)
            _anim_bar(
                canvas,
                state,
                now,
                left_x + 148,
                ry + 8,
                124,
                8,
                count / max_count,
                CYAN if is_sel else VIOLET,
                segment=8,
                delay=20 + row_idx * 22,
            )
            _right_text(
                canvas,
                left_x + left_w - 20,
                ry + 4,
                format_int(count),
                CYAN if is_sel else MUTED,
                "small",
            )
        track_y = list_top
        track_h = max_rows * row_h - 4
        _scrollbar(
            canvas,
            left_x + left_w - 11,
            track_y,
            track_h,
            max_rows,
            len(systems),
            scroll,
            CYAN,
        )

    # Right detail panel: always reflects the selected system.
    system = state.selected_system()
    if system is None:
        _empty_message(canvas, right_x, top + 36, right_w, height - 36, "No selection")
        return
    ix = right_x + 12
    iw = right_w - 24
    title = fit_text(canvas, system.display_name, "bold", iw)
    canvas.draw_text(ix, top + 10, title, TEXT, "bold")
    subtitle = system.name + ("" if system.known else " · not configured")
    canvas.draw_text(ix, top + 30, fit_text(canvas, subtitle, "small", iw), MUTED, "small")

    games_text = format_int(system.games)
    font = "huge" if canvas.text_width(games_text, "huge") <= iw - 40 else "title"
    if font == "huge":
        canvas.draw_text(ix + 1, top + 51, games_text, MAGENTA_DIM, "huge")
    canvas.draw_text(ix, top + 50, games_text, CYAN, font)
    canvas.draw_text(ix, top + 92, f"ROMs · {format_size(system.size_bytes)}", MUTED, "small")
    _divider(canvas, ix, top + 110, iw)

    canvas.draw_text(ix, top + 118, "Scraping", TEXT, "bold")
    image_label = f"Image  {format_int(system.with_image)}/{format_int(system.games)}"
    canvas.draw_text(ix, top + 138, fit_text(canvas, image_label, "small", iw - 38), MUTED, "small")
    _right_text(canvas, ix + iw, top + 136, format_pct(system.image_pct), CYAN, "bold")
    _anim_bar(canvas, state, now, ix, top + 156, iw, 7, system.image_pct / 100.0, CYAN, 9, delay=60)
    desc_label = f"Description  {format_int(system.with_desc)}/{format_int(system.games)}"
    canvas.draw_text(ix, top + 170, fit_text(canvas, desc_label, "small", iw - 38), MUTED, "small")
    _right_text(canvas, ix + iw, top + 168, format_pct(system.desc_pct), MAGENTA, "bold")
    _anim_bar(canvas, state, now, ix, top + 188, iw, 7, system.desc_pct / 100.0, MAGENTA, 9, delay=100)

    box_w = (iw - 6) // 2
    for idx, (label, value, color) in enumerate(
        [
            ("UNLISTED", format_int(system.unlisted), AMBER),
            ("GHOSTS", format_int(system.ghost), VIOLET),
        ]
    ):
        bx = ix + idx * (box_w + 6)
        by = top + 204
        _chamfer_fill(canvas, bx, by, box_w, 30, 4, BORDER)
        _chamfer_fill(canvas, bx + 1, by + 1, box_w - 2, 28, 3, PANEL_DEEP)
        canvas.draw_text(bx + 6, by + 2, label, FAINT, "small")
        canvas.draw_text(bx + 6, by + 14, value, color, "bold")

    _divider(canvas, ix, top + 244, iw)
    canvas.draw_text(ix, top + 252, "Extensions", TEXT, "bold")
    exts = sorted(
        system.extensions.items(),
        key=lambda kv: (-kv[1], -system.ext_sizes.get(kv[0], 0), kv[0]),
    )[:4]
    if not exts:
        canvas.draw_text(ix, top + 276, "—", MUTED, "small")
    total_size = system.size_bytes or 1
    for idx, (ext, count) in enumerate(exts):
        ry = top + 272 + idx * 21
        color = CARD_ACCENTS[idx % len(CARD_ACCENTS)]
        canvas.draw_text(ix, ry, f".{ext}", TEXT, "small")
        size = system.ext_sizes.get(ext, 0)
        _right_text(
            canvas,
            ix + iw,
            ry,
            f"{format_int(count)} · {format_size(size)}",
            MUTED,
            "small",
        )
        _anim_bar(
            canvas,
            state,
            now,
            ix,
            ry + 14,
            iw,
            4,
            size / total_size,
            color,
            segment=12,
            delay=120 + idx * 32,
        )


def _render_storage(canvas: Canvas, state: DashboardState, now: float) -> None:
    snap = state.snapshot
    t = aggregate.totals(snap)
    top_panel_y = 86
    panel_w = WIDTH - 2 * MARGIN
    _panel(canvas, MARGIN, top_panel_y, panel_w, 98, accent=AMBER)
    ix = MARGIN + 12
    iw = panel_w - 24
    canvas.draw_text(ix, top_panel_y + 9, "Storage on /userdata", TEXT, "bold")
    storage_color = AMBER if t.storage_used_pct >= 90 else CYAN
    used_text = format_pct(t.storage_used_pct)
    _chip(
        canvas,
        ix + iw - (canvas.text_width(f"Used {used_text}", "small") + 10),
        top_panel_y + 9,
        f"Used {used_text}",
        storage_color,
        "small",
    )
    canvas.draw_text(ix, top_panel_y + 30, format_size(t.storage_used), TEXT, "title")
    canvas.draw_text(
        ix + canvas.text_width(format_size(t.storage_used), "title") + 8,
        top_panel_y + 40,
        f"of {format_size(t.storage_total)}",
        MUTED,
        "small",
    )
    _right_text(
        canvas,
        ix + iw,
        top_panel_y + 30,
        format_size(t.storage_free),
        LIME if t.storage_used_pct < 90 else AMBER,
        "title",
    )
    _right_text(canvas, ix + iw, top_panel_y + 54, "Free", MUTED, "small")
    _anim_bar(
        canvas,
        state,
        now,
        ix,
        top_panel_y + 72,
        iw,
        11,
        t.storage_used_pct / 100.0,
        storage_color,
        segment=14,
        delay=0,
    )

    systems = state.current_systems()
    list_y = 192
    list_h = 250
    left_x = MARGIN
    left_w = 370
    right_x = left_x + left_w + 8
    right_w = WIDTH - MARGIN - right_x
    _panel(canvas, left_x, list_y, left_w, list_h, accent=VIOLET)
    _panel(canvas, right_x, list_y, right_w, list_h, accent=CYAN)
    canvas.draw_text(left_x + 12, list_y + 9, "Size by system", TEXT, "bold")
    count_text = f"{format_int(len(systems))} SYS"
    _chip(
        canvas,
        left_x + left_w - 12 - (canvas.text_width(count_text, "small") + 10),
        list_y + 9,
        count_text,
        VIOLET,
    )

    if not systems:
        _empty_message(
            canvas, left_x, list_y + 40, left_w, list_h - 40, "No storage data"
        )
    else:
        row_h = 21
        list_top = list_y + 38
        max_rows = (list_h - 38 - 12) // row_h
        selected = min(state.selected, len(systems) - 1)
        scroll = max(0, selected - max_rows + 1)
        visible = systems[scroll : scroll + max_rows]
        max_size = max((s.size_bytes for s in systems), default=1) or 1
        for row_idx, system in enumerate(visible):
            idx = scroll + row_idx
            ry = list_top + row_idx * row_h
            is_sel = idx == selected
            if is_sel:
                _chamfer_fill(canvas, left_x + 6, ry, left_w - 20, row_h - 2, 4, PANEL_ALT)
                canvas.fill_rect(left_x + 6, ry, 3, row_h - 2, VIOLET)
                canvas.fill_rect(left_x + 9, ry + 4, 2, row_h - 10, CYAN)
            elif row_idx > 0:
                canvas.hline(left_x + 18, ry - 1, left_w - 34, BORDER)
            name = fit_text(canvas, system.display_name, "small", 112)
            canvas.draw_text(
                left_x + 16,
                ry + 3,
                name,
                TEXT if is_sel else (198, 216, 242),
                "bold" if is_sel else "small",
            )
            _anim_bar(
                canvas,
                state,
                now,
                left_x + 144,
                ry + 7,
                134,
                7,
                system.size_bytes / max_size,
                CYAN if is_sel else VIOLET,
                segment=8,
                delay=20 + row_idx * 22,
            )
            _right_text(
                canvas,
                left_x + left_w - 20,
                ry + 3,
                format_size(system.size_bytes),
                TEXT if is_sel else MUTED,
                "small",
            )
        _scrollbar(
            canvas,
            left_x + left_w - 11,
            list_top,
            max_rows * row_h - 4,
            max_rows,
            len(systems),
            scroll,
            VIOLET,
        )

    system = state.selected_system()
    if system is None:
        _empty_message(canvas, right_x, list_y + 30, right_w, list_h - 30, "No selection")
        return
    ix = right_x + 12
    iw = right_w - 24
    canvas.draw_text(
        ix, list_y + 9, fit_text(canvas, system.display_name, "bold", iw), TEXT, "bold"
    )
    canvas.draw_text(
        ix,
        list_y + 31,
        fit_text(
            canvas,
            f"{format_int(system.games)} ROMs · {format_size(system.size_bytes)}",
            "small",
            iw,
        ),
        CYAN,
        "small",
    )
    _divider(canvas, ix, list_y + 50, iw)
    canvas.draw_text(ix, list_y + 59, "Extensions", TEXT, "bold")
    exts = sorted(
        system.extensions.items(),
        key=lambda kv: (-system.ext_sizes.get(kv[0], 0), -kv[1], kv[0]),
    )[:4]
    if not exts:
        canvas.draw_text(ix, list_y + 84, "—", MUTED, "small")
    total_size = system.size_bytes or 1
    for idx, (ext, count) in enumerate(exts):
        ry = list_y + 82 + idx * 38
        color = CARD_ACCENTS[idx % len(CARD_ACCENTS)]
        canvas.draw_text(ix, ry, f".{ext}", TEXT, "small")
        _right_text(
            canvas,
            ix + iw,
            ry,
            f"{format_int(count)} · {format_size(system.ext_sizes.get(ext, 0))}",
            MUTED,
            "small",
        )
        _anim_bar(
            canvas,
            state,
            now,
            ix,
            ry + 18,
            iw,
            5,
            system.ext_sizes.get(ext, 0) / total_size,
            color,
            segment=11,
            delay=70 + idx * 32,
        )


def _render_scrape(canvas: Canvas, state: DashboardState, now: float) -> None:
    snap = state.snapshot
    t = aggregate.totals(snap)
    top = 86
    panel_w = WIDTH - 2 * MARGIN
    _panel(canvas, MARGIN, top, panel_w, 86, accent=MAGENTA)
    ix = MARGIN + 12
    iw = panel_w - 24
    canvas.draw_text(ix, top + 9, "Scrape coverage", TEXT, "bold")
    total_text = f"{format_int(t.games)} ROMs"
    _chip(
        canvas,
        ix + iw - (canvas.text_width(total_text, "small") + 10),
        top + 9,
        total_text,
        MAGENTA,
    )

    col_gap = 24
    col_w = (iw - col_gap) // 2
    for idx, (label, pct, count, color) in enumerate(
        [
            ("Image", t.coverage_image_pct, t.with_image, CYAN),
            ("Description", t.coverage_desc_pct, t.with_desc, MAGENTA),
        ]
    ):
        cx = ix + idx * (col_w + col_gap)
        canvas.draw_text(cx, top + 30, label, MUTED, "small")
        canvas.draw_text(cx, top + 44, format_pct(pct), color, "title")
        _right_text(
            canvas,
            cx + col_w,
            top + 52,
            f"{format_int(count)} of {format_int(t.games)}",
            MUTED,
            "small",
        )
        _anim_bar(canvas, state, now, cx, top + 69, col_w, 8, pct / 100.0, color, segment=12, delay=0 if idx == 0 else 60)

    list_y = 180
    list_h = 262
    _panel(canvas, MARGIN, list_y, panel_w, list_h, accent=CYAN)
    ix = MARGIN + 12
    iw = panel_w - 24
    canvas.draw_text(ix, list_y + 9, "Coverage by system", TEXT, "bold")
    systems = state.current_systems()

    if not systems:
        _empty_message(
            canvas,
            MARGIN,
            list_y + 36,
            panel_w,
            list_h - 36,
            "No systems found",
        )
        return

    header_y = list_y + 34
    canvas.draw_text(ix + 2, header_y, "System", FAINT, "small")
    canvas.draw_text(MARGIN + 146, header_y, "Image", FAINT, "small")
    canvas.draw_text(MARGIN + 344, header_y, "Description", FAINT, "small")

    row_h = 21
    list_top = list_y + 52
    max_rows = (list_h - 52 - 12) // row_h
    selected = min(state.selected, len(systems) - 1)
    scroll = max(0, selected - max_rows + 1)
    visible = systems[scroll : scroll + max_rows]
    for row_idx, system in enumerate(visible):
        idx = scroll + row_idx
        ry = list_top + row_idx * row_h
        is_sel = idx == selected
        if is_sel:
            _chamfer_fill(canvas, MARGIN + 6, ry, panel_w - 20, row_h - 2, 4, PANEL_ALT)
            canvas.fill_rect(MARGIN + 6, ry, 3, row_h - 2, CYAN)
            canvas.fill_rect(MARGIN + 9, ry + 4, 2, row_h - 10, MAGENTA)
        elif row_idx > 0:
            canvas.hline(MARGIN + 18, ry - 1, panel_w - 34, BORDER)
        name = fit_text(canvas, system.display_name, "small", 116)
        canvas.draw_text(
            ix + 2,
            ry + 3,
            name,
            TEXT if is_sel else (198, 216, 242),
            "bold" if is_sel else "small",
        )
        img_x = MARGIN + 146
        img_w = 144
        _anim_bar(
            canvas,
            state,
            now,
            img_x,
            ry + 7,
            img_w,
            7,
            system.image_pct / 100.0,
            CYAN,
            segment=9,
            delay=25 + row_idx * 22,
        )
        _right_text(
            canvas,
            img_x + img_w + 40,
            ry + 3,
            format_pct(system.image_pct),
            CYAN if is_sel else MUTED,
            "small",
        )
        desc_x = MARGIN + 344
        desc_w = 144
        _anim_bar(
            canvas,
            state,
            now,
            desc_x,
            ry + 7,
            desc_w,
            7,
            system.desc_pct / 100.0,
            MAGENTA,
            segment=9,
            delay=35 + row_idx * 22,
        )
        _right_text(
            canvas,
            desc_x + desc_w + 40,
            ry + 3,
            format_pct(system.desc_pct),
            MAGENTA if is_sel else MUTED,
            "small",
        )
    _scrollbar(
        canvas,
        MARGIN + panel_w - 9,
        list_top,
        max_rows * row_h - 4,
        max_rows,
        len(systems),
        scroll,
        CYAN,
    )


RENDERERS: dict[int, Callable[[Canvas, DashboardState, float], None]] = {
    0: _render_summary,
    1: _render_systems,
    2: _render_storage,
    3: _render_scrape,
}


def _frame_key(canvas: Canvas, state: DashboardState, now: float) -> tuple:
    pulse = int(now * 4) % 2 if state.scanning else 0
    return (
        id(canvas),
        canvas.width,
        canvas.height,
        state.tab,
        state.selected,
        state.sort_key,
        state.ext_filter,
        state.scrape_filter,
        id(state.snapshot),
        state.scanning,
        pulse,
        state.status_error,
        state.status_text,
    )


def _render_all(canvas: Canvas, state: DashboardState, now: float) -> None:
    _draw_background(canvas)
    _draw_header(canvas, state, now)
    _draw_tabs(canvas, state)
    RENDERERS[state.tab](canvas, state, now)
    _draw_footer(canvas, state)


def render_dashboard(
    canvas: Canvas, state: DashboardState, now: float | None = None
) -> None:
    global _CTX, _ANIM_CACHE
    current = time.monotonic() if now is None else now
    key = _frame_key(canvas, state, current)
    cache = _ANIM_CACHE
    if cache is not None and cache["key"] == key:
        canvas.buffer[:] = cache["buffer"]
        bars = cache["bars"]
        donuts = cache["donuts"]
    else:
        _CTX = {"bars": [], "donuts": []}
        try:
            _render_all(canvas, state, current)
            bars = _CTX["bars"]
            donuts = _CTX["donuts"]
        finally:
            _CTX = None
        _ANIM_CACHE = {
            "key": key,
            "buffer": bytes(canvas.buffer),
            "bars": bars,
            "donuts": donuts,
        }
    for bar in bars:
        _neon_bar_fill(
            canvas,
            int(bar.x),
            int(bar.y),
            int(bar.w),
            int(bar.h),
            bar.target * _anim(state, current, bar.delay),
            bar.color,
            bar.segment,
        )
    for donut in donuts:
        canvas.draw_donut(
            donut.cx,
            donut.cy,
            donut.r_out,
            donut.r_in,
            donut.target * _anim(state, current, donut.delay),
            donut.color,
            None,
        )
