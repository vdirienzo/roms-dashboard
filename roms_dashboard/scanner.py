"""Read-only ROM scanner for KNULLI/Batocera consoles.

Sources:
  - /userdata/roms/<system>/           real game entries and their sizes
  - gamelist.xml per system            EmulationStation metadata coverage
  - /usr/share/emulationstation/es_systems.cfg  display names and extensions
  - statvfs(/userdata)                 filesystem usage
"""

from __future__ import annotations

import os
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Callable

from .model import SCHEMA_VERSION, PlayedGame, Snapshot, SystemStats

DEFAULT_ROMS_ROOT = "/userdata/roms"
DEFAULT_ES_SYSTEMS = "/usr/share/emulationstation/es_systems.cfg"
DEFAULT_USERDATA = "/userdata"

# Entries that belong to EmulationStation/scraping, never games.
EXCLUDED_NAMES = {
    "gamelist.xml",
    "_info.txt",
    "images",
    "videos",
    "manuals",
    "downloaded_images",
    "media",
    "music",
    "screenshots",
}

# Caps for the lists kept in a snapshot, so a large library stays a small cache.
MAX_NAMES_PER_LIST = 200
MAX_DUPLICATE_GROUPS = 200
MAX_GROUP_NAMES = 8
MAX_MOST_PLAYED = 10


def _safe_text(value: str) -> str:
    """Make a str safe to store in the snapshot and to print.

    On Linux a file name can hold bytes that are not valid UTF-8; Python
    decodes them with surrogate escapes, so the str carries lone surrogates
    that neither a UTF-8 writer (cache, report) nor a terminal accepts.
    Every undecodable byte becomes "?"; valid text comes back unchanged.
    """
    return value.encode("utf-8", "replace").decode("utf-8")


@dataclass
class SystemDef:
    name: str
    fullname: str
    extensions: set[str]


def parse_es_systems(path: str | os.PathLike | None) -> dict[str, SystemDef]:
    result: dict[str, SystemDef] = {}
    if not path:
        return result
    try:
        tree = ET.parse(path)
    except (OSError, ET.ParseError):
        return result
    root = tree.getroot()
    for node in root.findall("system"):
        name = (node.findtext("name") or "").strip()
        if not name:
            continue
        fullname = (node.findtext("fullname") or "").strip() or name
        ext_text = (node.findtext("extension") or "").strip()
        exts = {
            token.strip().lower().lstrip(".")
            for token in ext_text.split()
            if token.strip()
        }
        result[name] = SystemDef(name=name, fullname=fullname, extensions=exts)
    return result


def _is_excluded(name: str) -> bool:
    lower = name.lower()
    if lower in EXCLUDED_NAMES:
        return True
    if lower.startswith("gamelist.xml."):
        return True
    if name.startswith("."):
        return True
    return False


def _suffix(name: str) -> str:
    idx = name.rfind(".")
    if idx <= 0 or idx == len(name) - 1:
        return ""
    return name[idx + 1 :].lower()


def _folder_info(folder: str, valid_exts: set[str]) -> tuple[str | None, int]:
    """Return (primary extension or None, total size) for a game directory."""
    own_ext = _suffix(os.path.basename(folder))
    if valid_exts and own_ext in valid_exts:
        primary: str | None = own_ext
        matched = True
    else:
        primary = None
        matched = not valid_exts  # unknown systems accept any directory as a game
    total = 0
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames.sort()
        filenames.sort()
        for filename in filenames:
            full = os.path.join(dirpath, filename)
            try:
                total += os.path.getsize(full)
            except OSError:
                continue
            if primary is None and valid_exts:
                ext = _suffix(filename)
                if ext in valid_exts:
                    primary = ext
                    matched = True
    if not matched or primary is None:
        if not valid_exts:
            primary = "carpeta"
        else:
            return None, total
    return primary, total


def _normalize_gamelist_path(raw: str, system_dir: str) -> str:
    value = (raw or "").strip()
    if not value:
        return ""
    value = urllib.parse.unquote(value)
    if os.path.isabs(value):
        try:
            value = os.path.relpath(value, system_dir)
        except ValueError:
            return ""
    while value.startswith("./"):
        value = value[2:]
    value = os.path.normpath(value)
    if value in (".", "") or value.startswith(".."):
        return ""
    return value.replace(os.sep, "/")


@dataclass
class GamelistEntry:
    """One <game> node of a gamelist.xml."""

    top: str = ""
    name: str = ""
    image: bool = False
    desc: bool = False
    genres: tuple[str, ...] = ()
    year: int = 0
    playcount: int = 0
    gametime: int = 0
    lastplayed: str = ""
    favorite: bool = False


_YEAR = re.compile(r"([0-9]{4})")
_LASTPLAYED = re.compile(r"([0-9]{8})")
_GENRE_SEPARATOR = re.compile(r"[/,]")


def _int_field(text: str) -> int:
    """A whole number made of digits only; anything else counts as 0."""
    value = (text or "").strip()
    if not value.isascii() or not value.isdigit():
        return 0
    return int(value)


def _year_field(text: str) -> int:
    """The year of a release date: "19940115T000000" and "1994" both give 1994."""
    match = _YEAR.match((text or "").strip())
    if not match:
        return 0
    year = int(match.group(1))
    return year if 1900 <= year <= 2100 else 0


def _lastplayed_field(text: str) -> str:
    """The date of a Batocera timestamp ("20240115T103000") as "YYYY-MM-DD"."""
    match = _LASTPLAYED.match((text or "").strip())
    if not match:
        return ""
    digits = match.group(1)
    return f"{digits[:4]}-{digits[4:6]}-{digits[6:]}"


def _genre_field(text: str) -> tuple[str, ...]:
    """The genres of one <genre> node: "Action / Adventure" -> ("Action", "Adventure")."""
    collapsed = " ".join((text or "").split())
    return tuple(
        part.strip() for part in _GENRE_SEPARATOR.split(collapsed) if part.strip()
    )


def _parse_gamelist(
    gamelist: str, system_dir: str
) -> tuple[int, list[GamelistEntry], str | None]:
    """One record per usable <game> node, in document order.

    Every <game> node is counted; a node whose <path> cannot be normalized has
    no top-level name and is skipped.
    """
    entries = 0
    records: list[GamelistEntry] = []
    if not os.path.isfile(gamelist):
        return entries, records, None
    try:
        tree = ET.parse(gamelist)
    except (OSError, ET.ParseError) as exc:
        return entries, records, str(exc)
    root = tree.getroot()
    for game in root.findall("game"):
        entries += 1
        rel = _normalize_gamelist_path(game.findtext("path") or "", system_dir)
        if not rel:
            continue
        top = rel.split("/", 1)[0]
        name = (game.findtext("name") or "").strip()
        records.append(
            GamelistEntry(
                top=top,
                name=name or os.path.splitext(top)[0],
                image=bool((game.findtext("image") or "").strip()),
                desc=bool((game.findtext("desc") or "").strip()),
                genres=_genre_field(game.findtext("genre") or ""),
                year=_year_field(game.findtext("releasedate") or ""),
                playcount=_int_field(game.findtext("playcount") or ""),
                gametime=_int_field(game.findtext("gametime") or ""),
                lastplayed=_lastplayed_field(game.findtext("lastplayed") or ""),
                favorite=(game.findtext("favorite") or "").strip().lower()
                in ("true", "1", "yes"),
            )
        )
    return entries, records, None


def _scan_system(
    system_dir: str,
    system_name: str,
    definition: SystemDef | None,
    warnings: list[str],
) -> SystemStats:
    stats = SystemStats(
        name=_safe_text(system_name),
        display_name=_safe_text(definition.fullname if definition else system_name),
        known=definition is not None,
    )
    valid_exts = set(definition.extensions) if definition else set()
    # Disk entry name -> (is a folder, size in bytes).
    disk_entries: dict[str, tuple[bool, int]] = {}

    try:
        entries = sorted(os.scandir(system_dir), key=lambda e: e.name)
    except OSError as exc:
        warnings.append(f"{system_name}: could not read directory ({exc})")
        entries = []

    for entry in entries:
        if _is_excluded(entry.name):
            continue
        try:
            is_dir = entry.is_dir()
        except OSError:
            continue
        if is_dir:
            ext, size = _folder_info(entry.path, valid_exts)
            if ext is None:
                continue
        else:
            ext = _suffix(entry.name)
            if valid_exts and ext not in valid_exts:
                continue
            if not ext:
                if valid_exts:
                    continue
                ext = "sin-ext"
            try:
                size = entry.stat().st_size
            except OSError:
                continue
        disk_entries[entry.name] = (is_dir, size)
        stats.games += 1
        stats.size_bytes += size
        safe_ext = _safe_text(ext)
        stats.extensions[safe_ext] = stats.extensions.get(safe_ext, 0) + 1
        stats.ext_sizes[safe_ext] = stats.ext_sizes.get(safe_ext, 0) + size

    gamelist = os.path.join(system_dir, "gamelist.xml")
    gl_entries, gl_records, gl_error = _parse_gamelist(gamelist, system_dir)
    if gl_error:
        warnings.append(f"{system_name}: unreadable gamelist.xml ({gl_error})")
    stats.gamelist_entries = gl_entries

    # A disk entry can be the target of several gamelist entries (a folder
    # holding several games). Per-ROM data uses the first entry in document
    # order; coverage is true when any entry of the disk name has the field.
    first: dict[str, GamelistEntry] = {}
    coverage: dict[str, list[bool]] = {}
    for record in gl_records:
        first.setdefault(record.top, record)
        flags = coverage.setdefault(record.top, [False, False])
        flags[0] = flags[0] or record.image
        flags[1] = flags[1] or record.desc

    unlisted: list[str] = []
    missing_image: list[str] = []
    missing_desc: list[str] = []
    played_games: list[PlayedGame] = []
    listed = 0
    for name in sorted(disk_entries):
        record = first.get(name)
        if record is None:
            # No gamelist entry means no image and no description either, so
            # the ROM is counted by missing_image/missing_desc and named here.
            unlisted.append(name)
            missing_image.append(name)
            missing_desc.append(name)
            continue
        listed += 1
        has_image, has_desc = coverage[name]
        if has_image:
            stats.with_image += 1
        else:
            missing_image.append(name)
        if has_desc:
            stats.with_desc += 1
        else:
            missing_desc.append(name)
        if record.genres:
            stats.with_genre += 1
            # One ROM counts once per genre, whatever the node repeats.
            for genre in dict.fromkeys(record.genres):
                stats.genres[genre] = stats.genres.get(genre, 0) + 1
        if record.year:
            stats.with_year += 1
            year = str(record.year)
            stats.years[year] = stats.years.get(year, 0) + 1
        if record.playcount > 0:
            stats.played += 1
        stats.play_seconds += record.gametime
        if record.favorite:
            stats.favorites += 1
        if record.gametime > 0 or record.playcount > 0:
            played_games.append(
                PlayedGame(
                    name=record.name,
                    playcount=record.playcount,
                    gametime=record.gametime,
                    lastplayed=record.lastplayed,
                )
            )

    stats.unlisted = stats.games - listed
    stats.missing_image = stats.games - stats.with_image
    stats.missing_desc = stats.games - stats.with_desc
    stats.ghost = sum(1 for top in coverage if top not in disk_entries)
    # Matching above uses the raw disk names; only what is stored is made safe.
    stats.unlisted_names = [
        _safe_text(name) for name in unlisted[:MAX_NAMES_PER_LIST]
    ]
    stats.missing_image_names = [
        _safe_text(name) for name in missing_image[:MAX_NAMES_PER_LIST]
    ]
    stats.missing_desc_names = [
        _safe_text(name) for name in missing_desc[:MAX_NAMES_PER_LIST]
    ]
    stats.ghost_names = sorted(top for top in coverage if top not in disk_entries)[
        :MAX_NAMES_PER_LIST
    ]
    played_games.sort(key=lambda game: (-game.gametime, -game.playcount, game.name))
    stats.most_played = played_games[:MAX_MOST_PLAYED]
    _add_duplicates(stats, disk_entries)
    return stats


_TAG_GROUP = re.compile(r"\(([^)]*)\)|\[([^\]]*)\]")
_DISC_GROUP = re.compile(r"^(?:disc|disk)\s*\d+$", re.IGNORECASE)


def _keep_disc_group(match: re.Match) -> str:
    """Keep a "(Disc 2)" or "[Disk 1]" group; drop every other tag."""
    content = match.group(1) if match.group(1) is not None else match.group(2)
    return match.group(0) if _DISC_GROUP.match(content) else ""


def _duplicate_key(name: str, is_dir: bool) -> str:
    """The title a disk entry is known by; "" when nothing usable is left.

    Files lose their extension, folders keep their whole name. Tag groups are
    removed, then case, spaces and punctuation are ignored.
    """
    base = name if is_dir else os.path.splitext(name)[0]
    untagged = _TAG_GROUP.sub(_keep_disc_group, base)
    return "".join(ch for ch in untagged.casefold() if ch.isalnum())


def _add_duplicates(
    stats: SystemStats, disk_entries: dict[str, tuple[bool, int]]
) -> None:
    """Fill the duplicate counters and the stored groups of a system."""
    groups: dict[str, list[tuple[str, int]]] = {}
    for name, (is_dir, size) in disk_entries.items():
        key = _duplicate_key(name, is_dir)
        if key:
            groups.setdefault(key, []).append((name, size))
    ranked: list[tuple[int, str, list[tuple[str, int]]]] = []
    for key, members in groups.items():
        if len(members) < 2:
            continue
        redundant_bytes = sum(size for _, size in members) - max(
            size for _, size in members
        )
        stats.duplicate_files += len(members) - 1
        stats.duplicate_bytes += redundant_bytes
        ranked.append((redundant_bytes, key, members))
    ranked.sort(key=lambda item: (-item[0], item[1]))
    stats.duplicate_groups = [
        [
            _safe_text(name)
            for name, _ in sorted(members, key=lambda member: (-member[1], member[0]))[
                :MAX_GROUP_NAMES
            ]
        ]
        for _, _, members in ranked[:MAX_DUPLICATE_GROUPS]
    ]


def _storage(userdata: str) -> tuple[int, int]:
    try:
        st = os.statvfs(userdata)
    except OSError:
        return 0, 0
    block = st.f_frsize or st.f_bsize
    return st.f_blocks * block, st.f_bavail * block


def _report_progress(
    progress: Callable[[int, int], None] | None, done: int, total: int
) -> None:
    """Tell the caller how far the scan is; a faulty callback never aborts it."""
    if progress is None:
        return
    try:
        progress(done, total)
    except Exception:  # noqa: BLE001 - the scan result matters more than the callback
        pass


def scan(
    roms_root: str | os.PathLike = DEFAULT_ROMS_ROOT,
    es_systems_path: str | os.PathLike | None = DEFAULT_ES_SYSTEMS,
    userdata: str | os.PathLike = DEFAULT_USERDATA,
    progress: Callable[[int, int], None] | None = None,
) -> Snapshot:
    started = time.monotonic()
    roms_root = os.fspath(roms_root)
    userdata = os.fspath(userdata)
    warnings: list[str] = []
    definitions = parse_es_systems(es_systems_path)
    if es_systems_path and not definitions:
        warnings.append(f"could not read {os.fspath(es_systems_path)}")

    systems: list[SystemStats] = []
    try:
        dirs = sorted(
            (e for e in os.scandir(roms_root) if e.is_dir()),
            key=lambda e: e.name,
        )
    except OSError as exc:
        warnings.append(f"could not read {roms_root} ({exc})")
        dirs = []

    visible = [entry for entry in dirs if not entry.name.startswith(".")]
    total = len(visible)
    _report_progress(progress, 0, total)

    for done, entry in enumerate(visible, start=1):
        stats = _scan_system(
            entry.path, entry.name, definitions.get(entry.name), warnings
        )
        if stats.games > 0:
            systems.append(stats)
        _report_progress(progress, done, total)

    storage_total, storage_free = _storage(userdata)
    return Snapshot(
        version=SCHEMA_VERSION,
        generated_at=time.time(),
        root=_safe_text(roms_root),
        systems=systems,
        storage_total=storage_total,
        storage_free=storage_free,
        warnings=[_safe_text(text) for text in warnings],
        scan_seconds=round(time.monotonic() - started, 3),
    )
