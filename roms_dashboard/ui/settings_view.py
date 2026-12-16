"""The settings window: toggles, actions, dropdowns and header chips (no SDL)."""

from __future__ import annotations

import os

from .canvas import Canvas
from .i18n import LANGUAGE_NAMES
from .state import SETTINGS_ROWS, DashboardState
from .theme import THEME_LABELS

ROW_H = 36
ROW_TOP = 34

DROPDOWN_OPTION_H = 30
DROPDOWN_HEAD_H = 36


def _row_value(state: DashboardState, row: str) -> tuple[str, str, str]:
    """Return (kind, text, theme field) for a settings row.

    kind is "toggle", "choice" or "action"; the third item is the name of the
    theme field that colors the value.
    """
    if row in ("sync_on_start", "show_battery", "show_clock"):
        on = getattr(state.settings, row)
        return (
            "toggle",
            state.tr("settings.on" if on else "settings.off"),
            "green" if on else "muted",
        )
    if row == "force_sync":
        if not state.sync_enabled:
            return "action", state.tr("settings.unavailable"), "faint"
        if state.scanning:
            return "action", state.tr("status.scanning"), "amber"
        return "action", state.tr("settings.sync_now"), "cyan"
    if row == "language":
        return "choice", LANGUAGE_NAMES[state.settings.language], "text"
    if row == "export_report":
        return "action", state.tr("settings.export_now"), "cyan"
    if row == "idle_timeout":
        seconds = state.settings.idle_timeout
        if seconds == 0:
            return "choice", state.tr("settings.idle_never"), "text"
        return (
            "choice",
            state.tr("settings.idle_minutes", minutes=str(seconds // 60)),
            "text",
        )
    return "choice", THEME_LABELS[state.settings.theme], "text"


def _draw_dropdown(
    canvas: Canvas,
    state: DashboardState,
    x: int,
    y: int,
    w: int,
    h: int,
) -> None:
    from . import views

    row = state.settings_dropdown
    if row is None:
        return
    options = state.settings_dropdown_options(row)
    if not options:
        return
    t = state.theme
    pop_w = min(320, w - 80)
    pop_h = DROPDOWN_HEAD_H + len(options) * DROPDOWN_OPTION_H + 8
    pop_x = x + (w - pop_w) // 2
    pop_y = y + max(10, (h - pop_h) // 2)
    views._panel(
        canvas,
        t,
        pop_x,
        pop_y,
        pop_w,
        pop_h,
        accent=t.magenta,
        fill=t.panel_deep,
        border=t.border_hi,
        cut=7,
    )
    title = views.fit_text(
        canvas, state.tr(f"settings.{row}"), "bold", pop_w - 28
    )
    canvas.draw_text(pop_x + 14, pop_y + 10, title, t.text, "bold")
    views._divider(canvas, t, pop_x + 12, pop_y + 29, pop_w - 24, t.magenta)
    for index, (_, label) in enumerate(options):
        ry = pop_y + DROPDOWN_HEAD_H + index * DROPDOWN_OPTION_H
        option_h = DROPDOWN_OPTION_H - 4
        selected = index == state.settings_dropdown_index
        if selected:
            views._chamfer_fill(
                canvas, pop_x + 8, ry, pop_w - 16, option_h, 4, t.panel_alt
            )
            canvas.fill_rect(pop_x + 8, ry, 3, option_h, t.cyan)
            canvas.fill_rect(pop_x + 11, ry + 5, 2, option_h - 14, t.magenta)
            canvas.draw_triangle(pop_x + 23, ry + option_h // 2, 5, "right", t.cyan)
        text = views.fit_text(canvas, label, "normal", pop_w - 58)
        canvas.draw_text(
            pop_x + 34,
            ry + 7,
            text,
            t.text if selected else t.row_text,
            "bold" if selected else "normal",
        )


def render_settings(canvas: Canvas, state: DashboardState, now: float) -> None:
    # views imports this module at import time, so its helpers are only
    # reachable from inside the function.
    from . import views

    t = state.theme
    x = views.MARGIN
    y = views.TOP
    w = views.WIDTH - 2 * views.MARGIN
    h = views.BOTTOM - views.TOP
    views._panel(canvas, t, x, y, w, h, accent=t.cyan)
    canvas.draw_text(x + 12, y + 9, state.tr("settings.title"), t.text, "bold")
    views._divider(canvas, t, x + 12, y + 30, w - 24)

    for index, row in enumerate(SETTINGS_ROWS):
        ry = y + ROW_TOP + index * ROW_H
        inner_h = ROW_H - 4
        cy = ry + inner_h // 2
        selected = index == state.settings_row
        if selected:
            views._chamfer_fill(canvas, x + 6, ry, w - 12, inner_h, 4, t.panel_alt)
            canvas.fill_rect(x + 6, ry, 3, inner_h, t.cyan)
            canvas.fill_rect(x + 9, ry + 5, 2, inner_h - 14, t.magenta)
            canvas.draw_triangle(x + 17, cy, 5, "right", t.cyan)
        elif index > 0:
            canvas.hline(x + 18, ry - 2, w - 36, t.border)
        font = "bold" if selected else "normal"
        label = views.fit_text(canvas, state.tr(f"settings.{row}"), font, 300)
        canvas.draw_text(
            x + 26, cy - 7, label, t.text if selected else t.row_text, font
        )
        kind, text, field = _row_value(state, row)
        color = getattr(t, field)
        right = x + w - 16
        if kind == "choice":
            arrow = t.cyan if selected else t.faint
            tw = canvas.text_width(text, "normal")
            canvas.draw_triangle(right - 4, cy, 7, "right", arrow)
            canvas.draw_text(right - 14 - tw, cy - 7, text, color, "normal")
        else:
            chip_w = canvas.text_width(text, "small") + 10
            views._chip(canvas, t, right - chip_w, cy - 8, text, color, "small")

    status_y = y + ROW_TOP + len(SETTINGS_ROWS) * ROW_H + 12
    if state.settings_error:
        message = views.fit_text(
            canvas, state.tr("settings.save_error"), "normal", w - 24
        )
        canvas.draw_text(x + 12, status_y, message, t.red, "normal")
    elif state.report_status == "done":
        message = views.fit_text(
            canvas,
            state.tr(
                "settings.export_done", file=os.path.basename(state.report_path)
            ),
            "normal",
            w - 24,
        )
        canvas.draw_text(x + 12, status_y, message, t.green, "normal")
    elif state.report_status == "error":
        message = views.fit_text(
            canvas, state.tr("settings.export_error"), "normal", w - 24
        )
        canvas.draw_text(x + 12, status_y, message, t.red, "normal")
    _draw_dropdown(canvas, state, x, y, w, h)
