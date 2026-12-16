"""Plain-text report of a snapshot (no SDL imports)."""

from __future__ import annotations

import os
import time

from . import aggregate
from .atomic import atomic_write_text
from .model import Snapshot
from .settings import default_settings_path
from .ui.format import format_int, format_pct, format_playtime, format_size
from .ui.i18n import tr

REPORT_NAME = "report.txt"

# The scanner stores at most this many names per duplicate group: a group that
# holds the maximum may have lost names, so it is marked with an ellipsis.
MAX_GROUP_NAMES = 8

# finding key -> (counter of the system behind it, names of that system)
NAME_FINDINGS = {
    "unlisted": ("unlisted", "unlisted_names"),
    "ghosts": ("ghost", "ghost_names"),
    "missing_image": ("missing_image", "missing_image_names"),
    "missing_desc": ("missing_desc", "missing_desc_names"),
    "duplicates": ("duplicate_files", "duplicate_groups"),
}


def default_report_path() -> str:
    """report.txt in the application folder, next to settings.json."""
    return os.path.join(os.path.dirname(default_settings_path()), REPORT_NAME)


def write_report(path: str | os.PathLike, snapshot: Snapshot, lang: str = "en") -> None:
    """Write the report to path atomically; only that file is touched."""
    atomic_write_text(path, build_report(snapshot, lang), ".report-", suffix=".txt")


def build_report(snapshot: Snapshot, lang: str = "en") -> str:
    """The whole report as text: "\n" line endings and one trailing newline."""
    sections = [
        _header(snapshot, lang),
        _summary(snapshot, lang),
        _storage(snapshot, lang),
        _systems(snapshot, lang),
        _health(snapshot, lang),
    ]
    most_played = _most_played(snapshot, lang)
    if most_played:
        sections.append(most_played)
    lines: list[str] = []
    for index, section in enumerate(sections):
        if index:
            lines.append("")
        lines.extend(section)
    return "\n".join(line.rstrip() for line in lines) + "\n"


def _header(snapshot: Snapshot, lang: str) -> list[str]:
    stamp = time.strftime("%Y-%m-%d %H:%M", time.localtime(snapshot.generated_at))
    return [
        tr(lang, "report.title"),
        tr(lang, "report.generated", stamp=stamp),
        snapshot.root,
    ]


def _summary(snapshot: Snapshot, lang: str) -> list[str]:
    t = aggregate.totals(snapshot)
    free_share = tr(
        lang,
        "card.free_space.sub",
        pct=format_pct(100 - t.storage_used_pct, lang),
        size=format_size(t.storage_total, lang),
    )
    return [
        tr(lang, "report.summary"),
        f"  {tr(lang, 'common.roms')}: {format_int(t.games, lang)}",
        f"  {tr(lang, 'card.systems')}: {format_int(t.systems, lang)}",
        f"  {tr(lang, 'card.rom_size')}: {format_size(t.size_bytes, lang)}",
        f"  {tr(lang, 'card.free_space')}: {format_size(t.storage_free, lang)}"
        f" ({free_share})",
        f"  {tr(lang, 'overview.with_image')}: {format_pct(t.coverage_image_pct, lang)}",
        f"  {tr(lang, 'overview.with_description')}: "
        f"{format_pct(t.coverage_desc_pct, lang)}",
        "  "
        + tr(
            lang,
            "overview.gamelist_detail",
            entries=format_int(t.gamelist_entries, lang),
            unlisted=format_int(t.unlisted, lang),
        ),
    ]


def _storage(snapshot: Snapshot, lang: str) -> list[str]:
    t = aggregate.totals(snapshot)
    free = format_size(t.storage_free, lang)
    free_line = tr(lang, "storage.free", size=free)
    if free not in free_line:
        # The catalog label carries no {size}: keep the figure visible.
        free_line = f"{free_line}: {free}"
    return [
        tr(lang, "storage.title"),
        tr(lang, "storage.used", used=format_size(t.storage_used, lang)),
        free_line,
    ]


def _systems(snapshot: Snapshot, lang: str) -> list[str]:
    """The systems table; every column is padded by character count."""
    header = (
        tr(lang, "systems.column.system"),
        tr(lang, "common.roms"),
        tr(lang, "sort.size"),
        tr(lang, "scraping.image"),
        tr(lang, "scraping.description"),
    )
    rows = [
        (
            system.display_name,
            format_int(system.games, lang),
            format_size(system.size_bytes, lang),
            format_pct(system.image_pct, lang),
            format_pct(system.desc_pct, lang),
        )
        for system in aggregate.sort_systems(snapshot.systems, "games")
    ]
    widths = [max(len(cell) for cell in column) for column in zip(header, *rows)]
    lines = [tr(lang, "systems.title")]
    for row in [header] + rows:
        cells = [row[0].ljust(widths[0])]
        cells += [cell.rjust(width) for cell, width in zip(row[1:], widths[1:])]
        lines.append("  ".join(cells))
    return lines


def _health(snapshot: Snapshot, lang: str) -> list[str]:
    lines = [tr(lang, "health.title")]
    findings = aggregate.findings(snapshot)
    if not findings:
        lines.append(tr(lang, "health.none"))
        return lines
    for finding in findings:
        count = (
            format_pct(finding.count, lang)
            if finding.unit == "pct"
            else format_int(finding.count, lang)
        )
        line = f"{tr(lang, f'finding.{finding.key}')}: {count}"
        if finding.key == "duplicates":
            line += " (" + tr(
                lang, "health.recoverable", size=format_size(finding.bytes, lang)
            ) + ")"
        lines.append(line)
        if finding.key == "warnings":
            lines.extend(f"    {text}" for text in finding.lines)
        elif finding.key == "unconfigured":
            lines.extend(
                f"  {system.display_name}: {format_int(system.games, lang)}"
                for system in aggregate.unconfigured_systems(snapshot.systems)
            )
        elif finding.key in NAME_FINDINGS:
            lines.extend(_finding_names(snapshot, finding, lang))
    return lines


def _finding_names(snapshot: Snapshot, finding: aggregate.Finding, lang: str) -> list[str]:
    """One row per system behind the finding, then the names of that system."""
    counter, names_attribute = NAME_FINDINGS[finding.key]
    lines: list[str] = []
    for system in aggregate.contributing_systems(snapshot.systems, counter):
        count = getattr(system, counter)
        lines.append(f"  {system.display_name}: {format_int(count, lang)}")
        names = getattr(system, names_attribute)
        if finding.key == "duplicates":
            lines.extend("    " + _render_group(group) for group in names)
            rest = system.duplicate_files - sum(len(group) - 1 for group in names)
        else:
            lines.extend(f"    {name}" for name in names)
            rest = count - len(names)
        if rest > 0:
            lines.append("    " + tr(lang, "report.more", count=format_int(rest, lang)))
    return lines


def _render_group(group: list[str]) -> str:
    """A stored duplicate group on one line; a full group may hold more names."""
    text = " + ".join(group)
    return text + "\u2026" if len(group) >= MAX_GROUP_NAMES else text


def _most_played(snapshot: Snapshot, lang: str) -> list[str]:
    most_played = aggregate.profile(snapshot).most_played
    if not most_played:
        return []
    lines = [tr(lang, "profile.top_played")]
    for rank, (system_name, game) in enumerate(most_played, start=1):
        line = (
            f"{rank}. {game.name} ({system_name}) \u2014 "
            f"{format_playtime(game.gametime, lang)}, "
            f"{tr(lang, 'report.plays', count=format_int(game.playcount, lang))}"
        )
        if game.lastplayed:
            line += ", " + tr(lang, "report.last_played", date=game.lastplayed)
        lines.append(line)
    return lines
