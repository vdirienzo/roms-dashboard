"""The Health tab: the findings of the snapshot and the selected one (no SDL imports)."""

from __future__ import annotations

from .. import aggregate
from .canvas import Canvas
from .format import format_int, format_pct, format_size
from .state import DashboardState

# Catalog key of a finding -> the name of the theme field that colors it.
FINDING_COLORS = {
    "finding.warnings": "amber",
    "finding.low_space": "red",
    "finding.unlisted": "violet",
    "finding.ghosts": "magenta",
    "finding.missing_image": "cyan",
    "finding.missing_desc": "cyan",
    "finding.duplicates": "lime",
    "finding.unconfigured": "muted",
}

# Left panel: the same geometry as the system list.
LEFT_W = 360
PANEL_GAP = 8
ROW_H = 24
LIST_TOP = 46
LIST_PAD = 16
LABEL_W = 230
# Right panel: the title of the finding, its count, then the detail rows.
TITLE_Y = 10
COUNT_Y = 30
DETAIL_Y = 60
DETAIL_PAD = 10
WARNING_LINE_H = 12
ITEM_H = 20
MAX_ITEMS = 12
# A system with example names takes a row plus one line of names.
SAMPLE_H = 11
BLOCK_H = ITEM_H + SAMPLE_H
# The duplicates finding adds a line under its count; the heading and the
# blocks of the detail panel move down by the height of that line.
RECOVERABLE_Y = COUNT_Y + 18
RECOVERABLE_H = 12


def _count_text(finding: aggregate.Finding, lang: str) -> str:
    """The count of a finding: a percentage for a share, a number otherwise."""
    if finding.unit == "pct":
        return format_pct(finding.count, lang)
    return format_int(finding.count, lang)


def _item_row(
    canvas: Canvas, t, ix: int, iw: int, ry: int, name: str, count: int, lang: str
) -> None:
    """One system of a finding: its name on the left, its count on the right."""
    # views imports this module at import time, so its helpers are only
    # reachable from inside the function.
    from . import views

    count_text = format_int(count, lang)
    count_w = canvas.text_width(count_text, "small")
    canvas.draw_text(
        ix,
        ry + 3,
        views.fit_text(canvas, name, "small", iw - count_w - 8),
        t.row_text,
        "small",
    )
    views._right_text(canvas, ix + iw, ry + 3, count_text, t.muted, "small")


def render_health(canvas: Canvas, state: DashboardState, now: float) -> None:
    # views imports this module at import time, so its helpers are only
    # reachable from inside the function.
    from . import views

    t = state.theme
    lang = state.settings.language
    findings = state.current_findings()
    x = views.MARGIN
    y = views.TOP
    h = views.BOTTOM - views.TOP
    views._panel(canvas, t, x, y, LEFT_W, h, accent=t.cyan)

    canvas.draw_text(x + 12, y + 9, state.tr("health.title"), t.text, "bold")
    # A finding measured in percent is not a number of issues.
    issues = sum(f.count for f in findings if f.unit == "count")
    chip_text = state.tr("health.issue_count", count=format_int(issues, lang))
    views._chip(
        canvas,
        t,
        x + LEFT_W - 12 - (canvas.text_width(chip_text, "small") + 10),
        y + 9,
        chip_text,
        t.cyan,
    )

    if not findings:
        views._empty_message(
            canvas, t, x, y + 26, LEFT_W, h - 26, state.tr("health.none")
        )
    else:
        # There are at most seven findings, so the list never scrolls.
        list_top = y + LIST_TOP
        max_rows = (h - LIST_TOP - LIST_PAD) // ROW_H
        selected = min(state.selected, len(findings) - 1)
        for row_idx, finding in enumerate(findings[:max_rows]):
            ry = list_top + row_idx * ROW_H
            is_sel = row_idx == selected
            if is_sel:
                views._chamfer_fill(
                    canvas, x + 6, ry, LEFT_W - 20, ROW_H - 2, 4, t.panel_alt
                )
                canvas.fill_rect(x + 6, ry, 3, ROW_H - 2, t.cyan)
                canvas.fill_rect(x + 9, ry + 5, 2, ROW_H - 12, t.magenta)
                canvas.draw_triangle(x + 17, ry + ROW_H // 2, 5, "right", t.cyan)
            elif row_idx > 0:
                canvas.hline(x + 18, ry - 1, LEFT_W - 34, t.border)
            color = getattr(t, FINDING_COLORS.get(f"finding.{finding.key}", "muted"))
            canvas.fill_rect(x + 26, ry + 8, 6, 6, color)
            label = views.fit_text(
                canvas, state.tr(f"finding.{finding.key}"), "normal", LABEL_W
            )
            canvas.draw_text(
                x + 40, ry + 4, label, t.text if is_sel else t.row_text, "normal"
            )
            views._right_text(
                canvas,
                x + LEFT_W - 20,
                ry + 4,
                _count_text(finding, lang),
                t.cyan if is_sel else t.muted,
                "bold",
            )

    right_x = x + LEFT_W + PANEL_GAP
    right_w = views.WIDTH - views.MARGIN - right_x
    views._panel(canvas, t, right_x, y, right_w, h, accent=t.magenta)
    finding = state.selected_finding()
    if finding is None:
        views._empty_message(
            canvas,
            t,
            right_x,
            y + 36,
            right_w,
            h - 36,
            state.tr("common.no_selection"),
        )
        return
    ix = right_x + 12
    iw = right_w - 24
    color = getattr(t, FINDING_COLORS.get(f"finding.{finding.key}", "muted"))
    canvas.draw_text(
        ix,
        y + TITLE_Y,
        views.fit_text(canvas, state.tr(f"finding.{finding.key}"), "bold", iw),
        t.text,
        "bold",
    )
    canvas.draw_text(ix, y + COUNT_Y, _count_text(finding, lang), color, "title")

    detail_y = y + DETAIL_Y
    if finding.key == "warnings":
        lines: list[str] = []
        for line in finding.lines:
            lines.extend(views.wrap_text(canvas, line, "small", iw))
        max_lines = (h - DETAIL_Y - DETAIL_PAD) // WARNING_LINE_H
        visible = lines[:max_lines]
        if visible and len(lines) > max_lines:
            visible[-1] = "…"
        for idx, line in enumerate(visible):
            canvas.draw_text(
                ix, detail_y + idx * WARNING_LINE_H, line, t.row_text, "small"
            )
    elif finding.key == "low_space":
        canvas.draw_text(ix, detail_y, state.tr("overview.space_on"), t.text, "bold")
        canvas.draw_text(
            ix,
            detail_y + ITEM_H,
            state.tr(
                "overview.free", size=format_size(state.snapshot.storage_free, lang)
            ),
            t.muted,
            "small",
        )
    else:
        if finding.key == "duplicates":
            canvas.draw_text(
                ix,
                y + RECOVERABLE_Y,
                state.tr("health.recoverable", size=format_size(finding.bytes, lang)),
                t.muted,
                "small",
            )
            detail_y += RECOVERABLE_H
        canvas.draw_text(ix, detail_y, state.tr("health.top"), t.text, "bold")
        bottom = y + h
        if finding.samples:
            # A block per system: its row, then the names behind its count.
            for (name, count), (_, _, names) in zip(finding.items, finding.samples):
                ry = detail_y + ITEM_H
                if ry + BLOCK_H > bottom:
                    break
                _item_row(canvas, t, ix, iw, ry, name, count, lang)
                if names:
                    canvas.draw_text(
                        ix,
                        ry + ITEM_H,
                        views.fit_text(canvas, ", ".join(names), "small", iw),
                        t.faint,
                        "small",
                    )
                detail_y += BLOCK_H
        else:
            for name, count in finding.items[:MAX_ITEMS]:
                _item_row(canvas, t, ix, iw, detail_y + ITEM_H, name, count, lang)
                detail_y += ITEM_H
