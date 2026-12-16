"""Aggregations, filters and sorting over a Snapshot. No UI imports here."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from .model import Snapshot, SystemStats

SCRAPE_FILTERS = ("all", "complete", "missing_image", "missing_desc", "unlisted")
SORT_KEYS = ("games", "size", "name", "coverage")


@dataclass
class Totals:
    games: int
    systems: int
    size_bytes: int
    gamelist_entries: int
    with_image: int
    with_desc: int
    unlisted: int
    missing_image: int
    missing_desc: int
    ghost: int
    storage_total: int
    storage_free: int
    storage_used: int
    coverage_image_pct: float
    coverage_desc_pct: float
    storage_used_pct: float


def _pct(part: float, total: float) -> float:
    return 100.0 * part / total if total > 0 else 0.0


def totals(snapshot: Snapshot) -> Totals:
    systems = snapshot.systems
    games = sum(s.games for s in systems)
    total = snapshot.storage_total
    free = snapshot.storage_free
    used = max(0, total - free)
    with_image = sum(s.with_image for s in systems)
    with_desc = sum(s.with_desc for s in systems)
    return Totals(
        games=games,
        systems=len(systems),
        size_bytes=sum(s.size_bytes for s in systems),
        gamelist_entries=sum(s.gamelist_entries for s in systems),
        with_image=with_image,
        with_desc=with_desc,
        unlisted=sum(s.unlisted for s in systems),
        missing_image=sum(s.missing_image for s in systems),
        missing_desc=sum(s.missing_desc for s in systems),
        ghost=sum(s.ghost for s in systems),
        storage_total=total,
        storage_free=free,
        storage_used=used,
        coverage_image_pct=_pct(with_image, games),
        coverage_desc_pct=_pct(with_desc, games),
        storage_used_pct=_pct(used, total),
    )


def _matches_filter(system: SystemStats, filter_name: str) -> bool:
    if filter_name == "all":
        return True
    if filter_name == "complete":
        return (
            system.missing_image == 0
            and system.missing_desc == 0
            and system.unlisted == 0
        )
    if filter_name == "missing_image":
        return system.missing_image > 0
    if filter_name == "missing_desc":
        return system.missing_desc > 0
    if filter_name == "unlisted":
        return system.unlisted > 0
    raise ValueError(f"unknown scrape filter: {filter_name}")


def filter_systems(
    systems: list[SystemStats], filter_name: str = "all"
) -> list[SystemStats]:
    return [s for s in systems if _matches_filter(s, filter_name)]


def system_games_for_ext(system: SystemStats, extension: str | None) -> int:
    if extension is None:
        return system.games
    return system.extensions.get(extension, 0)


def system_size_for_ext(system: SystemStats, extension: str | None) -> int:
    if extension is None:
        return system.size_bytes
    return system.ext_sizes.get(extension, 0)


def sort_systems(
    systems: list[SystemStats],
    sort_key: str = "games",
    ext: str | None = None,
    filter_name: str = "all",
) -> list[SystemStats]:
    if sort_key not in SORT_KEYS:
        raise ValueError(f"unknown sort key: {sort_key}")
    items = filter_systems(systems, filter_name)
    if sort_key == "games":
        return sorted(
            items,
            key=lambda s: (-system_games_for_ext(s, ext), s.name),
        )
    if sort_key == "size":
        return sorted(
            items,
            key=lambda s: (-system_size_for_ext(s, ext), s.name),
        )
    if sort_key == "name":
        return sorted(items, key=lambda s: (s.display_name.lower(), s.name))
    # "coverage": worst image coverage first, ties by name.
    return sorted(items, key=lambda s: (s.image_pct, s.name))


def all_extensions(systems: list[SystemStats]) -> list[str]:
    counts: dict[str, int] = defaultdict(int)
    sizes: dict[str, int] = defaultdict(int)
    for system in systems:
        for ext, count in system.extensions.items():
            counts[ext] += count
            sizes[ext] += system.ext_sizes.get(ext, 0)
    return sorted(counts, key=lambda e: (-counts[e], -sizes[e], e))


def extension_summary(systems: list[SystemStats]) -> list[tuple[str, int]]:
    counts: dict[str, int] = defaultdict(int)
    for system in systems:
        for ext, count in system.extensions.items():
            counts[ext] += count
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))


@dataclass
class ExtensionTotals:
    count: int
    size_bytes: int


def extension_summary_full(systems: list[SystemStats]) -> list[tuple[str, ExtensionTotals]]:
    counts: dict[str, int] = defaultdict(int)
    sizes: dict[str, int] = defaultdict(int)
    for system in systems:
        for ext, count in system.extensions.items():
            counts[ext] += count
            sizes[ext] += system.ext_sizes.get(ext, 0)
    ordered = sorted(counts, key=lambda e: (-counts[e], -sizes[e], e))
    return [(ext, ExtensionTotals(counts[ext], sizes[ext])) for ext in ordered]
