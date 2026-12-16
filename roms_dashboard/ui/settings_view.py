"""The settings window: sync control, language and theme (no SDL imports)."""

from __future__ import annotations

import os

from .canvas import Canvas
from .i18n import LANGUAGE_NAMES
from .state import SETTINGS_ROWS, DashboardState
from .theme import THEME_LABELS

ROW_H = 48
ROW_TOP = 40


def _row_value(state: DashboardState, row: str) -> tuple[str, str, str]:
    """Return (kind, text, theme field) for a settings row.

    kind is "toggle", "choice" or "action"; the third item is the name of the
    theme field that colors the value.
    """
    if row == "sync_on_start":
        on = state.settings.sync_on_start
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
            canvas.draw_triangle(right - 14 - tw - 10, cy, 7, "left", arrow)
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
