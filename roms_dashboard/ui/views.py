"""Dashboard views drawn on the 640x480 software Canvas."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable

from .. import aggregate, power
from ..model import SystemStats
from . import state as state_mod
from .canvas import Canvas, Color
from .format import (
    format_int,
    format_pct,
    format_seconds,
    format_signed_int,
    format_signed_pct,
    format_signed_size,
    format_size,
)
from .health_view import render_health
from .profile_view import render_profile
from .state import DashboardState
from .settings_view import render_settings
from .theme import Theme, mix

WIDTH = 640
HEIGHT = 480
MARGIN = 14
TOP = 84
BOTTOM = 442

# Header chips: the padding of a chip, the gap between two chips and the room
# kept between the console chip and the chip to its right.
CHIP_PAD = 5
CHIP_GAP = 6
CHIP_CLEARANCE = 8
# Battery icon of the header chip: its width (a 14 px outline plus the 2 px
# nub on its right side) and the gap between the icon and the percentage.
BATTERY_ICON_W = 16
BATTERY_ICON_GAP = 4

# Coverage donut of the overview: the inner ring leaves a hole of radius
# DONUT_HOLE_RADIUS around the center, the percentage is drawn above the
# center and its caption below, both centered on it. The offsets come from the
# font metrics: the "title" glyphs end 17 px under their draw row and the
# "small" glyphs start 2 px under theirs, so at DONUT_CAPTION_OFFSET_Y the
# caption starts on the row right under the percentage and its lowest row
# stays as close to the center as the percentage allows.
DONUT_HOLE_RADIUS = 27
DONUT_PCT_OFFSET_Y = -12
DONUT_CAPTION_OFFSET_Y = 4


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


def wrap_text(canvas: Canvas, text: str, font: str, max_width: int) -> list[str]:
    """Greedy word wrap on spaces; no line is wider than max_width.

    A word that does not fit on a line of its own is cut with an ellipsis.
    Empty or blank text has no lines, and neither has a width that fits
    nothing.
    """
    if max_width <= 0:
        return []
    lines: list[str] = []
    current = ""
    for word in text.split():
        candidate = word if not current else f"{current} {word}"
        if canvas.text_width(candidate, font) <= max_width:
            current = candidate
            continue
        if current:
            lines.append(current)
            current = ""
        if canvas.text_width(word, font) <= max_width:
            current = word
        else:
            lines.append(fit_text(canvas, word, font, max_width))
    if current:
        lines.append(current)
    return lines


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
    t: Theme,
    x: int,
    y: int,
    w: int,
    h: int,
    accent: Color | None = None,
    fill: Color | None = None,
    border: Color | None = None,
    cut: int = 9,
) -> None:
    _chamfer_fill(canvas, x, y, w, h, cut, border if border is not None else t.border)
    _chamfer_fill(
        canvas,
        x + 1,
        y + 1,
        w - 2,
        h - 2,
        max(1, cut - 1),
        fill if fill is not None else t.panel,
    )
    if accent is not None:
        canvas.fill_rect(x + 4, y, min(48, max(12, w // 4)), 2, accent)


def _chip_width(
    canvas: Canvas, text: str, font: str = "small", pad: int = CHIP_PAD
) -> int:
    return canvas.text_width(text, font) + 2 * pad


def _chip_box(
    canvas: Canvas,
    t: Theme,
    x: int,
    y: int,
    width: int,
    color: Color | None = None,
    fill: Color | None = None,
) -> None:
    color = t.cyan if color is None else color
    fill = t.panel_deep if fill is None else fill
    height = 17
    _chamfer_fill(canvas, x, y, width, height, 3, mix(t.bg, color, 0.55))
    _chamfer_fill(canvas, x + 1, y + 1, width - 2, height - 2, 2, fill)


def _chip(
    canvas: Canvas,
    t: Theme,
    x: int,
    y: int,
    text: str,
    color: Color | None = None,
    font: str = "small",
    fill: Color | None = None,
    pad: int = CHIP_PAD,
) -> int:
    color = t.cyan if color is None else color
    width = _chip_width(canvas, text, font, pad)
    _chip_box(canvas, t, x, y, width, color, fill)
    canvas.draw_text(x + pad, y + 1, text, color, font)
    return width


def _battery_color(t: Theme, battery: power.Battery) -> Color:
    if battery.charging:
        return t.lime
    if battery.capacity <= 15:
        return t.red
    if battery.capacity <= 30:
        return t.amber
    return t.text


def _battery_icon(
    canvas: Canvas, x: int, y: int, capacity: int, color: Color
) -> None:
    """A battery icon: a 14x8 outline, a 2x4 nub on its right and a fill.

    The fill is as wide as the capacity, and at least one pixel when the
    capacity is above 0.
    """
    canvas.rect(x, y, 14, 8, color)
    canvas.fill_rect(x + 14, y + 2, 2, 4, color)
    width = int(round(12 * max(0, min(100, capacity)) / 100))
    if capacity > 0:
        width = max(1, width)
    canvas.fill_rect(x + 1, y + 1, width, 6, color)


def _battery_chip_width(canvas: Canvas, battery: power.Battery) -> int:
    return (
        _chip_width(canvas, f"{battery.capacity}%")
        + BATTERY_ICON_W
        + BATTERY_ICON_GAP
    )


def _battery_chip(
    canvas: Canvas, t: Theme, x: int, y: int, battery: power.Battery
) -> int:
    """The battery chip of the header: the icon and the percentage.

    It has the shape of _chip, with the icon on the left of the text.
    """
    color = _battery_color(t, battery)
    text = f"{battery.capacity}%"
    width = _battery_chip_width(canvas, battery)
    _chip_box(canvas, t, x, y, width, color)
    # The "small" glyphs start 3 px under their draw row and are 8 px high,
    # so the icon shares their rows when it starts 4 px under the chip row.
    _battery_icon(canvas, x + CHIP_PAD, y + 4, battery.capacity, color)
    canvas.draw_text(
        x + CHIP_PAD + BATTERY_ICON_W + BATTERY_ICON_GAP, y + 1, text, color, "small"
    )
    return width


def _divider(
    canvas: Canvas, t: Theme, x: int, y: int, w: int, color: Color | None = None
) -> None:
    color = t.border if color is None else color
    canvas.hline(x, y, w, color)
    if w > 24:
        canvas.fill_rect(x, y, min(18, w), 1, mix(color, t.cyan, 0.55))


def _neon_bar_base(
    canvas: Canvas, t: Theme, x: int, y: int, w: int, h: int, color: Color
) -> None:
    canvas.rect(x - 1, y - 1, w + 2, h + 2, mix(t.bg, color, 0.24))
    canvas.fill_rect(x, y, w, h, t.panel_deep)
    canvas.rect(x, y, w, h, mix(t.border, color, 0.25))


def _neon_bar_fill(
    canvas: Canvas,
    t: Theme,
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
            canvas.fill_rect(x + 1, y + 1, fill_w, 1, mix(color, t.text, 0.55))
            canvas.fill_rect(x + 1, y + h - 2, fill_w, 1, mix(color, t.bg, 0.35))
        if fill_w >= 2:
            canvas.fill_rect(x + fill_w - 1, y + 1, 2, inner_h, mix(color, t.text, 0.35))
        if segment and w >= segment * 2:
            for tx in range(x + segment, x + w - 1, segment):
                if tx < x + 1 + fill_w - 1:
                    canvas.vline(tx, y + 1, inner_h, t.panel_deep)


def _neon_bar(
    canvas: Canvas,
    t: Theme,
    x: int,
    y: int,
    w: int,
    h: int,
    fraction: float,
    color: Color,
    segment: int = 10,
) -> None:
    _neon_bar_base(canvas, t, x, y, w, h, color)
    _neon_bar_fill(canvas, t, x, y, w, h, fraction, color, segment)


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
    t: Theme,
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
        _neon_bar_base(canvas, t, x, y, w, h, color)
        _CTX["bars"].append(_AnimGeometry(x, y, w, h, target, color, segment, delay))
    else:
        _neon_bar(
            canvas, t, x, y, w, h, target * _anim(state, now, delay), color, segment
        )


def _anim_donut(
    canvas: Canvas,
    t: Theme,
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
        canvas.draw_donut(cx, cy, r_out, r_in, 1.0, t.panel_deep, None)
        _CTX["donuts"].append(
            _DonutGeometry(cx, cy, r_out, r_in, target, color, delay)
        )
    else:
        canvas.draw_donut(
            cx, cy, r_out, r_in, target * _anim(state, now, delay), color, t.panel_deep
        )


def _scrollbar(
    canvas: Canvas,
    t: Theme,
    x: int,
    y: int,
    h: int,
    visible: int,
    total: int,
    offset: int,
    color: Color | None = None,
) -> None:
    color = t.cyan if color is None else color
    canvas.fill_rect(x, y, 3, h, t.panel_deep)
    if total <= 0 or visible >= total:
        return
    thumb_h = max(16, int(h * visible / total))
    max_offset = max(1, total - visible)
    top = y + int((h - thumb_h) * min(offset, max_offset) / max_offset)
    canvas.fill_rect(x, top, 3, thumb_h, color)
    canvas.fill_rect(x, top, 1, min(6, thumb_h), mix(color, t.text, 0.6))


_BG_CACHE: dict[tuple[str, int, int], bytes] = {}


def _paint_background(canvas: Canvas, t: Theme) -> None:
    canvas.clear(t.bg)
    canvas.fill_polygon(
        [(WIDTH, 0), (WIDTH, 130), (WIDTH - 180, 0)], mix(t.bg, t.magenta, 0.07)
    )
    canvas.fill_polygon(
        [(0, HEIGHT), (0, HEIGHT - 150), (200, HEIGHT)], mix(t.bg, t.cyan, 0.055)
    )
    for x in range(0, WIDTH, 40):
        canvas.vline(x, 0, HEIGHT, t.bg_grid)
    for y in range(0, HEIGHT, 40):
        canvas.hline(0, y, WIDTH, t.bg_grid)
    for y in range(2, HEIGHT, 4):
        canvas.hline(0, y, WIDTH, t.bg_scan)


def _draw_background(canvas: Canvas, t: Theme) -> None:
    key = (t.name, canvas.width, canvas.height)
    cached = _BG_CACHE.get(key)
    if cached is None or len(cached) != len(canvas.buffer):
        _paint_background(canvas, t)
        _BG_CACHE[key] = bytes(canvas.buffer)
    else:
        canvas.buffer[:] = cached


def _draw_keycap(
    canvas: Canvas, t: Theme, x: int, y: int, key: str, color: Color | None = None
) -> int:
    color = t.cyan if color is None else color
    width = canvas.text_width(key, "small") + 8
    height = 18
    _chamfer_fill(canvas, x, y, width, height, 3, mix(t.bg, color, 0.65))
    _chamfer_fill(canvas, x + 1, y + 1, width - 2, height - 2, 2, t.panel_alt)
    canvas.draw_text(x + 4, y + 2, key, color, "small")
    return width


def _hint_pairs(state: DashboardState) -> list[tuple[str, str]]:
    if state.tab == state_mod.SETTINGS_TAB:
        if state.report_confirm:
            return [
                ("Left/Right", state.tr("hint.move")),
                ("A", state.tr("hint.select")),
                ("B", state.tr("hint.back")),
            ]
        if state.settings_dropdown is not None:
            return [
                ("Up/Down", state.tr("hint.move")),
                ("A", state.tr("hint.select")),
                ("B", state.tr("hint.back")),
            ]
        return [
            ("L1/R1", state.tr("hint.view")),
            ("Up/Down", state.tr("hint.move")),
            ("A", state.tr("hint.change")),
            ("B", state.tr("hint.back")),
        ]
    hints = [("L1/R1", state.tr("hint.view"))]
    if state.tab in state_mod.LIST_TABS:
        hints.append(("Up/Down", state.tr("hint.move")))
    if state.tab == state_mod.TAB_SYSTEMS:
        hints.append(("X", state.tr("hint.sort")))
        hints.append(("Y", state.tr("hint.filter")))
    elif state.tab == state_mod.TAB_SCRAPING:
        hints.append(("Y", state.tr("hint.filter")))
    hints.append(("Start/Select", state.tr("hint.exit")))
    return hints


def view_hints(state: DashboardState) -> str:
    return "   ".join(f"{key} {label}" for key, label in _hint_pairs(state))


def _draw_header(canvas: Canvas, state: DashboardState, now: float) -> None:
    t = state.theme
    lang = state.settings.language
    # Neon slash mark
    canvas.line(13, 27, 21, 12, t.cyan, 2)
    canvas.line(19, 27, 27, 12, t.magenta, 2)
    canvas.line(25, 27, 33, 12, t.cyan, 2)
    x = 42
    y = 7
    for text, color in (("ROM", t.text), ("//", t.cyan), ("DECK", t.text)):
        x += canvas.draw_text(x, y, text, color, "title")
    console_x = x + 8
    console_w = _chip(
        canvas, t, console_x, 12, "RG40XX-H", t.muted, "small", t.panel_deep, 4
    )
    # A chip is drawn only when it starts at least CHIP_CLEARANCE px right of
    # the console chip, so nothing can overlap the title whatever the status
    # text is.
    limit = console_x + console_w + CHIP_CLEARANCE

    if state.scanning:
        phase = int(now * 4) % 2
        accent = t.cyan if phase == 0 else mix(t.cyan, t.text, 0.55)
        if state.scan_total > 0:
            status = state.tr(
                "status.scanning_progress",
                done=format_int(state.scan_done, lang),
                total=format_int(state.scan_total, lang),
            )
        else:
            status = state.tr("status.scanning")
    elif state.status_error and state.status_text:
        accent = t.red
        status = state.tr("status.error")
    elif state.snapshot.systems:
        stamp = time.strftime("%H:%M", time.localtime(state.snapshot.generated_at))
        accent = t.lime
        seconds = state.snapshot.scan_seconds
        if seconds > 0:
            status = state.tr(
                "status.synced_duration",
                stamp=stamp,
                seconds=format_seconds(seconds, lang),
            )
        else:
            status = state.tr("status.synced", stamp=stamp)
    else:
        accent = t.muted
        status = state.tr("status.no_data")
    sw = canvas.text_width(status, "bold") + 22
    sx = WIDTH - 14 - sw
    sy = 10
    _chamfer_fill(canvas, sx, sy, sw, 22, 5, mix(t.bg, accent, 0.55))
    _chamfer_fill(canvas, sx + 1, sy + 1, sw - 2, 20, 4, t.panel_deep)
    canvas.fill_rect(sx + 8, sy + 8, 5, 5, accent)
    canvas.draw_text(sx + 16, sy + 4, status, accent, "bold")
    # The clock chip and the battery chip, from right to left, only when
    # their settings enable them.
    right = sx - CHIP_GAP
    if state.settings.show_clock and state.clock:
        clock_x = right - _chip_width(canvas, state.clock)
        if clock_x >= limit:
            _chip(canvas, t, clock_x, 12, state.clock, t.muted)
            right = clock_x - CHIP_GAP
    if state.settings.show_battery and state.battery is not None:
        battery_x = right - _battery_chip_width(canvas, state.battery)
        if battery_x >= limit:
            _battery_chip(canvas, t, battery_x, 12, state.battery)
    canvas.hline(0, 41, WIDTH, t.border)
    canvas.fill_rect(0, 41, 104, 1, t.cyan)


def tab_widths(canvas: Canvas, state: DashboardState) -> list[int]:
    """Width of every tab: each title gets its own width plus a share of the rest.

    The seven titles do not fit at equal width, so a tab is as wide as its
    title in bold plus 16 px (at least 56 px); what the strip has left is
    shared equally, the remainder going one pixel at a time to the first
    tabs, so the widths add up to WIDTH.
    """
    count = len(state_mod.TABS)
    base = [
        max(56, canvas.text_width(state.tab_title(idx), "bold") + 16)
        for idx in range(count)
    ]
    spare = WIDTH - sum(base)
    if spare < 0:
        return [WIDTH // count] * count
    extra, rest = divmod(spare, count)
    return [w + extra + (1 if idx < rest else 0) for idx, w in enumerate(base)]


def _draw_tabs(canvas: Canvas, state: DashboardState) -> None:
    t = state.theme
    y = 43
    h = 29
    widths = tab_widths(canvas, state)
    x = 0
    for idx, tab_w in enumerate(widths):
        active = idx == state.tab
        if active:
            _chamfer_fill(canvas, x + 7, y + 3, tab_w - 14, h - 5, 6, mix(t.bg, t.cyan, 0.55))
            _chamfer_fill(canvas, x + 8, y + 4, tab_w - 16, h - 7, 5, t.panel_alt)
            canvas.fill_rect(x + 20, y + h - 4, tab_w - 40, 2, t.cyan)
        color = t.cyan if active else t.muted
        font = "bold" if active else "normal"
        title = fit_text(canvas, state.tab_title(idx), font, tab_w - 16)
        tw = canvas.text_width(title, font)
        canvas.draw_text(x + (tab_w - tw) // 2, y + 7, title, color, font)
        x += tab_w
    canvas.hline(0, 73, WIDTH, t.border)


def _draw_footer(canvas: Canvas, state: DashboardState) -> None:
    t = state.theme
    y = 446
    canvas.fill_rect(0, y, WIDTH, HEIGHT - y, t.bg)
    canvas.hline(0, y, WIDTH, t.border)
    canvas.fill_rect(0, y, 64, 1, t.magenta)
    cx = 14
    for key, label in _hint_pairs(state):
        kw = _draw_keycap(canvas, t, cx, y + 8, key)
        cx += kw + 5
        canvas.draw_text(cx, y + 10, label, t.muted, "small")
        cx += canvas.text_width(label, "small") + 11
    _right_text(
        canvas,
        WIDTH - 12,
        y + 10,
        f"{state.tab + 1}/{len(state_mod.TABS)}",
        t.faint,
        "small",
    )


def _empty_message(
    canvas: Canvas, t: Theme, x: int, y: int, w: int, h: int, text: str
) -> None:
    _center_text(canvas, x + w // 2, y + h // 2 - 7, text, t.muted, "normal")


def _card(
    canvas: Canvas,
    t: Theme,
    x: int,
    y: int,
    w: int,
    h: int,
    label: str,
    value: str,
    sub: str,
    color: Color,
) -> None:
    _panel(canvas, t, x, y, w, h, accent=color)
    canvas.draw_text(x + 12, y + 9, label, t.muted, "small")
    canvas.fill_rect(x + w - 18, y + 10, 6, 6, color)
    value_font = "huge" if canvas.text_width(value, "huge") <= w - 24 else "title"
    canvas.draw_text(x + 12, y + 27, value, color, value_font)
    sub_fit = fit_text(canvas, sub, "small", w - 24)
    canvas.draw_text(x + 12, y + h - 19, sub_fit, t.muted, "small")


def _render_summary(canvas: Canvas, state: DashboardState, now: float) -> None:
    t = state.theme
    lang = state.settings.language
    snap = state.snapshot
    totals = aggregate.totals(snap)
    y = TOP
    gap = 8
    card_w = (WIDTH - 2 * MARGIN - 3 * gap) // 4
    cards = [
        (
            state.tr("common.roms"),
            format_int(totals.games, lang),
            state.tr("card.roms.sub", systems=format_int(totals.systems, lang)),
            t.cyan,
        ),
        (
            state.tr("card.systems"),
            format_int(totals.systems, lang),
            state.tr("card.systems.sub"),
            t.magenta,
        ),
        (
            state.tr("card.rom_size"),
            format_size(totals.size_bytes, lang),
            state.tr("card.rom_size.sub"),
            t.violet,
        ),
        (
            state.tr("card.free_space"),
            format_size(totals.storage_free, lang),
            state.tr(
                "card.free_space.sub",
                pct=format_pct(100 - totals.storage_used_pct, lang),
                size=format_size(totals.storage_total, lang),
            ),
            t.lime if totals.storage_used_pct < 90 else t.amber,
        ),
    ]
    for idx, (label, value, sub, color) in enumerate(cards):
        _card(
            canvas,
            t,
            MARGIN + idx * (card_w + gap),
            y,
            card_w,
            86,
            label,
            value,
            sub,
            color,
        )

    # The cards end at y = 170: the change summary of the last scan sits
    # between them and the second row of panels.
    if state.last_delta is not None:
        d = state.last_delta
        line = state.tr(
            "delta.since",
            roms=format_signed_int(d.games, lang),
            size=format_signed_size(d.size_bytes, lang),
            image=format_signed_pct(d.coverage_image_pct, lang),
            desc=format_signed_pct(d.coverage_desc_pct, lang),
        )
        _center_text(
            canvas, WIDTH // 2, 174, fit_text(canvas, line, "small", 608), t.muted, "small"
        )

    row2_y = 188
    row2_h = 130
    left_w = 300
    _panel(canvas, t, MARGIN, row2_y, left_w, row2_h, accent=t.cyan)
    canvas.draw_text(
        MARGIN + 12, row2_y + 9, state.tr("overview.scrape_coverage"), t.text, "bold"
    )

    cx = MARGIN + 68
    cy = row2_y + 78
    canvas.draw_donut(cx, cy, 46, 43, 1.0, t.cyan_dim, None)
    _anim_donut(
        canvas,
        t,
        state,
        now,
        cx,
        cy,
        42,
        29,
        totals.coverage_image_pct / 100.0,
        t.cyan,
        0,
    )
    canvas.draw_donut(
        cx,
        cy,
        DONUT_HOLE_RADIUS + 1,
        DONUT_HOLE_RADIUS,
        1.0,
        mix(t.panel, t.magenta, 0.45),
        None,
    )
    center = format_pct(totals.coverage_image_pct, lang)
    cw = canvas.text_width(center, "title")
    canvas.draw_text(cx - cw // 2, cy + DONUT_PCT_OFFSET_Y, center, t.text, "title")
    _center_text(
        canvas,
        cx,
        cy + DONUT_CAPTION_OFFSET_Y,
        state.tr("overview.image"),
        t.muted,
        "small",
    )

    rx = MARGIN + 130
    rw = left_w - 130 - 12
    canvas.draw_text(
        rx, row2_y + 38, state.tr("overview.with_image"), t.muted, "small"
    )
    _right_text(
        canvas,
        rx + rw,
        row2_y + 36,
        format_pct(totals.coverage_image_pct, lang),
        t.cyan,
        "bold",
    )
    _anim_bar(
        canvas,
        t,
        state,
        now,
        rx,
        row2_y + 55,
        rw,
        8,
        totals.coverage_image_pct / 100.0,
        t.cyan,
        delay=80,
    )
    canvas.draw_text(
        rx,
        row2_y + 68,
        state.tr(
            "common.count_of",
            count=format_int(totals.with_image, lang),
            total=format_int(totals.games, lang),
        ),
        t.muted,
        "small",
    )
    _divider(canvas, t, rx, row2_y + 88, rw)
    canvas.draw_text(
        rx, row2_y + 96, state.tr("overview.with_description"), t.muted, "small"
    )
    _right_text(
        canvas,
        rx + rw,
        row2_y + 94,
        format_pct(totals.coverage_desc_pct, lang),
        t.magenta,
        "bold",
    )
    _anim_bar(
        canvas,
        t,
        state,
        now,
        rx,
        row2_y + 113,
        rw,
        8,
        totals.coverage_desc_pct / 100.0,
        t.magenta,
        delay=130,
    )
    canvas.draw_text(
        rx,
        row2_y + 122,
        state.tr(
            "common.count_of",
            count=format_int(totals.with_desc, lang),
            total=format_int(totals.games, lang),
        ),
        t.muted,
        "small",
    )

    right_x = MARGIN + left_w + 12
    right_w = WIDTH - MARGIN - right_x
    _panel(canvas, t, right_x, row2_y, right_w, row2_h, accent=t.violet)
    canvas.draw_text(
        right_x + 12, row2_y + 9, state.tr("overview.space_on"), t.text, "bold"
    )
    storage_color = t.amber if totals.storage_used_pct >= 90 else t.violet
    canvas.draw_text(
        right_x + 12,
        row2_y + 34,
        format_size(totals.storage_used, lang),
        t.text,
        "title",
    )
    canvas.draw_text(
        right_x + 12,
        row2_y + 62,
        state.tr("common.of_size", size=format_size(totals.storage_total, lang)),
        t.muted,
        "small",
    )
    _right_text(
        canvas,
        right_x + right_w - 12,
        row2_y + 34,
        format_pct(totals.storage_used_pct, lang),
        storage_color,
        "title",
    )
    _right_text(
        canvas,
        right_x + right_w - 12,
        row2_y + 62,
        state.tr("overview.free", size=format_size(totals.storage_free, lang)),
        t.lime if totals.storage_used_pct < 90 else t.amber,
        "small",
    )
    _anim_bar(
        canvas,
        t,
        state,
        now,
        right_x + 12,
        row2_y + 84,
        right_w - 24,
        12,
        totals.storage_used_pct / 100.0,
        storage_color,
        delay=100,
    )
    detail = state.tr(
        "overview.gamelist_detail",
        entries=format_int(totals.gamelist_entries, lang),
        unlisted=format_int(totals.unlisted, lang),
    )
    canvas.draw_text(
        right_x + 12,
        row2_y + 104,
        fit_text(canvas, detail, "small", right_w - 24),
        t.muted,
        "small",
    )

    row3_y = 326
    row3_h = 110
    _panel(canvas, t, MARGIN, row3_y, WIDTH - 2 * MARGIN, row3_h, accent=t.magenta)
    canvas.draw_text(
        MARGIN + 12, row3_y + 9, state.tr("overview.top_systems"), t.text, "bold"
    )
    _right_text(canvas, WIDTH - MARGIN - 12, row3_y + 11, "TOP 5", t.magenta, "small")
    top = aggregate.sort_systems(snap.systems, "games")[:5]
    if not top:
        _empty_message(
            canvas,
            t,
            MARGIN,
            row3_y + 24,
            WIDTH - 2 * MARGIN,
            row3_h - 24,
            state.tr("overview.no_roms"),
        )
        return
    max_games = max(s.games for s in top) or 1
    start_y = row3_y + 32
    for idx, system in enumerate(top):
        ry = start_y + idx * 14
        color = t.card_accents[idx % len(t.card_accents)]
        canvas.draw_text(MARGIN + 12, ry - 3, f"{idx + 1:02d}", t.faint, "small")
        name = fit_text(canvas, system.display_name, "small", 128)
        canvas.draw_text(MARGIN + 36, ry - 3, name, t.text, "small")
        bar_x = MARGIN + 172
        bar_w = 344
        _anim_bar(
            canvas,
            t,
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
            canvas,
            WIDTH - MARGIN - 12,
            ry - 3,
            format_int(system.games, lang),
            t.muted,
            "small",
        )


def _render_systems(canvas: Canvas, state: DashboardState, now: float) -> None:
    t = state.theme
    lang = state.settings.language
    systems = state.current_systems()
    top = TOP
    height = BOTTOM - TOP
    left_x = MARGIN
    left_w = 360
    right_x = left_x + left_w + 8
    right_w = WIDTH - MARGIN - right_x
    _panel(canvas, t, left_x, top, left_w, height, accent=t.cyan)
    _panel(canvas, t, right_x, top, right_w, height, accent=t.magenta)

    title = state.tr("systems.title")
    canvas.draw_text(left_x + 12, top + 9, title, t.text, "bold")
    title_right = left_x + 12 + canvas.text_width(title, "bold")
    count_text = state.tr("common.sys_count", count=format_int(len(systems), lang))
    chip_x = left_x + left_w - 12 - (canvas.text_width(count_text, "small") + 10)
    _chip(canvas, t, chip_x, top + 9, count_text, t.cyan)
    # Right to left from the count chip: the sort, then the extension filter.
    # A chip is drawn only while it stays clear of the title.
    ext_text = (
        state.tr("ext.all") if state.ext_filter is None else f".{state.ext_filter}"
    )
    for text, color in ((state.tr(f"sort.{state.sort_key}"), t.cyan), (ext_text, t.violet)):
        chip_w = canvas.text_width(text, "small") + 10
        if chip_x - 6 - chip_w < title_right + 8:
            break
        chip_x -= 6 + chip_w
        _chip(canvas, t, chip_x, top + 9, text, color)

    canvas.draw_text(
        left_x + 26, top + 30, state.tr("systems.column.system"), t.faint, "small"
    )
    _right_text(
        canvas,
        left_x + left_w - 20,
        top + 30,
        state.tr("common.roms"),
        t.faint,
        "small",
    )

    if not systems:
        _empty_message(
            canvas,
            t,
            left_x,
            top + 26,
            left_w,
            height - 26,
            state.tr("common.no_systems"),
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
                _chamfer_fill(canvas, left_x + 6, ry, left_w - 20, row_h - 2, 4, t.panel_alt)
                canvas.fill_rect(left_x + 6, ry, 3, row_h - 2, t.cyan)
                canvas.fill_rect(left_x + 9, ry + 5, 2, row_h - 12, t.magenta)
                canvas.draw_triangle(
                    left_x + 17, ry + row_h // 2, 5, "right", t.cyan
                )
            elif row_idx > 0:
                canvas.hline(left_x + 18, ry - 1, left_w - 34, t.border)
            name_color = t.text if is_sel else t.row_text
            font = "bold" if is_sel else "normal"
            name = fit_text(canvas, system.display_name, font, 112)
            canvas.draw_text(left_x + 26, ry + 4, name, name_color, font)
            count = aggregate.system_games_for_ext(system, state.ext_filter)
            _anim_bar(
                canvas, t,
                state,
                now,
                left_x + 148,
                ry + 8,
                124,
                8,
                count / max_count,
                t.cyan if is_sel else t.violet,
                segment=8,
                delay=20 + row_idx * 22,
            )
            _right_text(
                canvas,
                left_x + left_w - 20,
                ry + 4,
                format_int(count, lang),
                t.cyan if is_sel else t.muted,
                "small",
            )
        track_y = list_top
        track_h = max_rows * row_h - 4
        _scrollbar(
            canvas, t,
            left_x + left_w - 11,
            track_y,
            track_h,
            max_rows,
            len(systems),
            scroll,
            t.cyan,
        )

    # Right detail panel: always reflects the selected system.
    system = state.selected_system()
    if system is None:
        _empty_message(
            canvas,
            t,
            right_x,
            top + 36,
            right_w,
            height - 36,
            state.tr("common.no_selection"),
        )
        return
    ix = right_x + 12
    iw = right_w - 24
    title = fit_text(canvas, system.display_name, "bold", iw)
    canvas.draw_text(ix, top + 10, title, t.text, "bold")
    subtitle = state.tr(
        "systems.name" if system.known else "systems.name_unconfigured",
        name=system.name,
    )
    canvas.draw_text(
        ix, top + 30, fit_text(canvas, subtitle, "small", iw), t.muted, "small"
    )

    games_text = format_int(system.games, lang)
    font = "huge" if canvas.text_width(games_text, "huge") <= iw - 40 else "title"
    if font == "huge":
        canvas.draw_text(ix + 1, top + 51, games_text, t.magenta_dim, "huge")
    canvas.draw_text(ix, top + 50, games_text, t.cyan, font)
    canvas.draw_text(
        ix,
        top + 92,
        state.tr("systems.roms_size", size=format_size(system.size_bytes, lang)),
        t.muted,
        "small",
    )
    _divider(canvas, t, ix, top + 110, iw)

    canvas.draw_text(ix, top + 118, state.tr("systems.scraping"), t.text, "bold")
    image_label = state.tr(
        "systems.image_ratio",
        count=format_int(system.with_image, lang),
        total=format_int(system.games, lang),
    )
    canvas.draw_text(
        ix,
        top + 138,
        fit_text(canvas, image_label, "small", iw - 38),
        t.muted,
        "small",
    )
    _right_text(
        canvas,
        ix + iw,
        top + 136,
        format_pct(system.image_pct, lang),
        t.cyan,
        "bold",
    )
    _anim_bar(canvas, t, state, now, ix, top + 156, iw, 7, system.image_pct / 100.0, t.cyan, 9, delay=60)
    desc_label = state.tr(
        "systems.description_ratio",
        count=format_int(system.with_desc, lang),
        total=format_int(system.games, lang),
    )
    canvas.draw_text(
        ix,
        top + 170,
        fit_text(canvas, desc_label, "small", iw - 38),
        t.muted,
        "small",
    )
    _right_text(
        canvas,
        ix + iw,
        top + 168,
        format_pct(system.desc_pct, lang),
        t.magenta,
        "bold",
    )
    _anim_bar(canvas, t, state, now, ix, top + 188, iw, 7, system.desc_pct / 100.0, t.magenta, 9, delay=100)

    box_w = (iw - 6) // 2
    for idx, (label, value, color) in enumerate(
        [
            (state.tr("systems.unlisted"), format_int(system.unlisted, lang), t.amber),
            (state.tr("systems.ghosts"), format_int(system.ghost, lang), t.violet),
        ]
    ):
        bx = ix + idx * (box_w + 6)
        by = top + 204
        _chamfer_fill(canvas, bx, by, box_w, 30, 4, t.border)
        _chamfer_fill(canvas, bx + 1, by + 1, box_w - 2, 28, 3, t.panel_deep)
        canvas.draw_text(bx + 6, by + 2, label, t.faint, "small")
        canvas.draw_text(bx + 6, by + 14, value, color, "bold")

    _divider(canvas, t, ix, top + 244, iw)
    canvas.draw_text(ix, top + 252, state.tr("common.extensions"), t.text, "bold")
    exts = sorted(
        system.extensions.items(),
        key=lambda kv: (-kv[1], -system.ext_sizes.get(kv[0], 0), kv[0]),
    )[:4]
    if not exts:
        canvas.draw_text(ix, top + 276, "—", t.muted, "small")
    total_size = system.size_bytes or 1
    for idx, (ext, count) in enumerate(exts):
        ry = top + 272 + idx * 21
        color = t.card_accents[idx % len(t.card_accents)]
        canvas.draw_text(ix, ry, f".{ext}", t.text, "small")
        size = system.ext_sizes.get(ext, 0)
        _right_text(
            canvas,
            ix + iw,
            ry,
            state.tr(
                "common.count_size",
                count=format_int(count, lang),
                size=format_size(size, lang),
            ),
            t.muted,
            "small",
        )
        _anim_bar(
            canvas, t,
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
    t = state.theme
    lang = state.settings.language
    snap = state.snapshot
    totals = aggregate.totals(snap)
    top_panel_y = 86
    panel_w = WIDTH - 2 * MARGIN
    _panel(canvas, t, MARGIN, top_panel_y, panel_w, 98, accent=t.amber)
    ix = MARGIN + 12
    iw = panel_w - 24
    canvas.draw_text(ix, top_panel_y + 9, state.tr("storage.title"), t.text, "bold")
    storage_color = t.amber if totals.storage_used_pct >= 90 else t.cyan
    used_text = format_pct(totals.storage_used_pct, lang)
    used_label = state.tr("storage.used", used=used_text)
    _chip(
        canvas,
        t,
        ix + iw - (canvas.text_width(used_label, "small") + 10),
        top_panel_y + 9,
        used_label,
        storage_color,
        "small",
    )
    canvas.draw_text(
        ix, top_panel_y + 30, format_size(totals.storage_used, lang), t.text, "title"
    )
    canvas.draw_text(
        ix + canvas.text_width(format_size(totals.storage_used, lang), "title") + 8,
        top_panel_y + 40,
        state.tr("common.of_size", size=format_size(totals.storage_total, lang)),
        t.muted,
        "small",
    )
    _right_text(
        canvas,
        ix + iw,
        top_panel_y + 30,
        format_size(totals.storage_free, lang),
        t.lime if totals.storage_used_pct < 90 else t.amber,
        "title",
    )
    _right_text(
        canvas, ix + iw, top_panel_y + 54, state.tr("storage.free"), t.muted, "small"
    )
    _anim_bar(
        canvas, t,
        state,
        now,
        ix,
        top_panel_y + 72,
        iw,
        11,
        totals.storage_used_pct / 100.0,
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
    _panel(canvas, t, left_x, list_y, left_w, list_h, accent=t.violet)
    _panel(canvas, t, right_x, list_y, right_w, list_h, accent=t.cyan)
    canvas.draw_text(
        left_x + 12, list_y + 9, state.tr("storage.size_by_system"), t.text, "bold"
    )
    count_text = state.tr("common.sys_count", count=format_int(len(systems), lang))
    _chip(
        canvas, t,
        left_x + left_w - 12 - (canvas.text_width(count_text, "small") + 10),
        list_y + 9,
        count_text,
        t.violet,
    )

    if not systems:
        _empty_message(
            canvas,
            t,
            left_x,
            list_y + 40,
            left_w,
            list_h - 40,
            state.tr("storage.none"),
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
                _chamfer_fill(canvas, left_x + 6, ry, left_w - 20, row_h - 2, 4, t.panel_alt)
                canvas.fill_rect(left_x + 6, ry, 3, row_h - 2, t.violet)
                canvas.fill_rect(left_x + 9, ry + 4, 2, row_h - 10, t.cyan)
            elif row_idx > 0:
                canvas.hline(left_x + 18, ry - 1, left_w - 34, t.border)
            name = fit_text(canvas, system.display_name, "small", 112)
            canvas.draw_text(
                left_x + 16,
                ry + 3,
                name,
                t.text if is_sel else t.row_text,
                "bold" if is_sel else "small",
            )
            _anim_bar(
                canvas, t,
                state,
                now,
                left_x + 144,
                ry + 7,
                134,
                7,
                system.size_bytes / max_size,
                t.cyan if is_sel else t.violet,
                segment=8,
                delay=20 + row_idx * 22,
            )
            _right_text(
                canvas,
                left_x + left_w - 20,
                ry + 3,
                format_size(system.size_bytes, lang),
                t.text if is_sel else t.muted,
                "small",
            )
        _scrollbar(
            canvas, t,
            left_x + left_w - 11,
            list_top,
            max_rows * row_h - 4,
            max_rows,
            len(systems),
            scroll,
            t.violet,
        )

    system = state.selected_system()
    if system is None:
        _empty_message(
            canvas,
            t,
            right_x,
            list_y + 30,
            right_w,
            list_h - 30,
            state.tr("common.no_selection"),
        )
        return
    ix = right_x + 12
    iw = right_w - 24
    canvas.draw_text(
        ix, list_y + 9, fit_text(canvas, system.display_name, "bold", iw), t.text, "bold"
    )
    canvas.draw_text(
        ix,
        list_y + 31,
        fit_text(
            canvas,
            state.tr(
                "storage.roms_size",
                games=format_int(system.games, lang),
                size=format_size(system.size_bytes, lang),
            ),
            "small",
            iw,
        ),
        t.cyan,
        "small",
    )
    _divider(canvas, t, ix, list_y + 50, iw)
    canvas.draw_text(ix, list_y + 59, state.tr("common.extensions"), t.text, "bold")
    exts = sorted(
        system.extensions.items(),
        key=lambda kv: (-system.ext_sizes.get(kv[0], 0), -kv[1], kv[0]),
    )[:4]
    if not exts:
        canvas.draw_text(ix, list_y + 84, "—", t.muted, "small")
    total_size = system.size_bytes or 1
    for idx, (ext, count) in enumerate(exts):
        ry = list_y + 82 + idx * 38
        color = t.card_accents[idx % len(t.card_accents)]
        canvas.draw_text(ix, ry, f".{ext}", t.text, "small")
        _right_text(
            canvas,
            ix + iw,
            ry,
            state.tr(
                "common.count_size",
                count=format_int(count, lang),
                size=format_size(system.ext_sizes.get(ext, 0), lang),
            ),
            t.muted,
            "small",
        )
        _anim_bar(
            canvas, t,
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
    t = state.theme
    lang = state.settings.language
    snap = state.snapshot
    totals = aggregate.totals(snap)
    top = 86
    panel_w = WIDTH - 2 * MARGIN
    _panel(canvas, t, MARGIN, top, panel_w, 86, accent=t.magenta)
    ix = MARGIN + 12
    iw = panel_w - 24
    canvas.draw_text(ix, top + 9, state.tr("scraping.title"), t.text, "bold")
    total_text = state.tr("scraping.total", games=format_int(totals.games, lang))
    _chip(
        canvas, t,
        ix + iw - (canvas.text_width(total_text, "small") + 10),
        top + 9,
        total_text,
        t.magenta,
    )

    col_gap = 24
    col_w = (iw - col_gap) // 2
    for idx, (label, pct, count, color) in enumerate(
        [
            (
                state.tr("scraping.image"),
                totals.coverage_image_pct,
                totals.with_image,
                t.cyan,
            ),
            (
                state.tr("scraping.description"),
                totals.coverage_desc_pct,
                totals.with_desc,
                t.magenta,
            ),
        ]
    ):
        cx = ix + idx * (col_w + col_gap)
        canvas.draw_text(cx, top + 30, label, t.muted, "small")
        canvas.draw_text(cx, top + 44, format_pct(pct, lang), color, "title")
        _right_text(
            canvas,
            cx + col_w,
            top + 52,
            state.tr(
                "common.count_of",
                count=format_int(count, lang),
                total=format_int(totals.games, lang),
            ),
            t.muted,
            "small",
        )
        _anim_bar(canvas, t, state, now, cx, top + 69, col_w, 8, pct / 100.0, color, segment=12, delay=0 if idx == 0 else 60)

    list_y = 180
    list_h = 262
    _panel(canvas, t, MARGIN, list_y, panel_w, list_h, accent=t.cyan)
    ix = MARGIN + 12
    iw = panel_w - 24
    canvas.draw_text(
        ix, list_y + 9, state.tr("scraping.coverage_by_system"), t.text, "bold"
    )
    filter_text = state.tr(f"filter.{state.scrape_filter}")
    _chip(
        canvas, t,
        ix + iw - (canvas.text_width(filter_text, "small") + 10),
        list_y + 9,
        filter_text,
        t.magenta,
    )
    systems = state.current_systems()

    if not systems:
        _empty_message(
            canvas,
            t,
            MARGIN,
            list_y + 36,
            panel_w,
            list_h - 36,
            state.tr("common.no_systems"),
        )
        return

    header_y = list_y + 34
    canvas.draw_text(
        ix + 2, header_y, state.tr("scraping.column.system"), t.faint, "small"
    )
    canvas.draw_text(
        MARGIN + 146, header_y, state.tr("scraping.image"), t.faint, "small"
    )
    canvas.draw_text(
        MARGIN + 344, header_y, state.tr("scraping.description"), t.faint, "small"
    )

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
            _chamfer_fill(canvas, MARGIN + 6, ry, panel_w - 20, row_h - 2, 4, t.panel_alt)
            canvas.fill_rect(MARGIN + 6, ry, 3, row_h - 2, t.cyan)
            canvas.fill_rect(MARGIN + 9, ry + 4, 2, row_h - 10, t.magenta)
        elif row_idx > 0:
            canvas.hline(MARGIN + 18, ry - 1, panel_w - 34, t.border)
        name = fit_text(canvas, system.display_name, "small", 116)
        canvas.draw_text(
            ix + 2,
            ry + 3,
            name,
            t.text if is_sel else t.row_text,
            "bold" if is_sel else "small",
        )
        img_x = MARGIN + 146
        img_w = 144
        _anim_bar(
            canvas, t,
            state,
            now,
            img_x,
            ry + 7,
            img_w,
            7,
            system.image_pct / 100.0,
            t.cyan,
            segment=9,
            delay=25 + row_idx * 22,
        )
        _right_text(
            canvas,
            img_x + img_w + 40,
            ry + 3,
            format_pct(system.image_pct, lang),
            t.cyan if is_sel else t.muted,
            "small",
        )
        desc_x = MARGIN + 344
        desc_w = 144
        _anim_bar(
            canvas, t,
            state,
            now,
            desc_x,
            ry + 7,
            desc_w,
            7,
            system.desc_pct / 100.0,
            t.magenta,
            segment=9,
            delay=35 + row_idx * 22,
        )
        _right_text(
            canvas,
            desc_x + desc_w + 40,
            ry + 3,
            format_pct(system.desc_pct, lang),
            t.magenta if is_sel else t.muted,
            "small",
        )
    _scrollbar(
        canvas, t,
        MARGIN + panel_w - 9,
        list_top,
        max_rows * row_h - 4,
        max_rows,
        len(systems),
        scroll,
        t.cyan,
    )


RENDERERS: dict[str, Callable[[Canvas, DashboardState, float], None]] = {
    "overview": _render_summary,
    "systems": _render_systems,
    "storage": _render_storage,
    "scraping": _render_scrape,
    "health": render_health,
    "profile": render_profile,
    "settings": render_settings,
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
        state.snapshot.scan_seconds,
        state.scanning,
        state.scan_done,
        state.scan_total,
        state.last_delta,
        pulse,
        state.status_error,
        state.status_text,
        state.theme.name,
        state.settings.language,
        state.settings.sync_on_start,
        state.settings.show_battery,
        state.settings.show_clock,
        state.settings_row,
        state.settings_dropdown,
        state.settings_dropdown_index,
        state.report_confirm,
        state.report_confirm_choice,
        state.report_target_path,
        state.settings_error,
        state.report_status,
        state.report_path,
        state.sync_enabled,
        state.battery,
        state.clock,
        state.settings.idle_timeout,
    )


def _render_all(canvas: Canvas, state: DashboardState, now: float) -> None:
    t = state.theme
    _draw_background(canvas, t)
    _draw_header(canvas, state, now)
    _draw_tabs(canvas, state)
    RENDERERS[state_mod.TABS[state.tab]](canvas, state, now)
    _draw_footer(canvas, state)


def render_dashboard(
    canvas: Canvas, state: DashboardState, now: float | None = None
) -> None:
    global _CTX, _ANIM_CACHE
    current = time.monotonic() if now is None else now
    t = state.theme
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
            canvas, t,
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
