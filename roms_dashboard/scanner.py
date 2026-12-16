"""Read-only ROM scanner for KNULLI/Batocera consoles.

Sources:
  - /userdata/roms/<system>/           real game entries and their sizes
  - gamelist.xml per system            EmulationStation metadata coverage
  - /usr/share/emulationstation/es_systems.cfg  display names and extensions
  - statvfs(/userdata)                 filesystem usage
"""

from __future__ import annotations

import os
import time
import urllib.parse
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Callable

from .model import SCHEMA_VERSION, Snapshot, SystemStats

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


def _parse_gamelist(gamelist: str, system_dir: str) -> tuple[int, dict[str, dict[str, bool]], str | None]:
    entries = 0
    info: dict[str, dict[str, bool]] = {}
    if not os.path.isfile(gamelist):
        return entries, info, None
    try:
        tree = ET.parse(gamelist)
    except (OSError, ET.ParseError) as exc:
        return entries, info, str(exc)
    root = tree.getroot()
    for game in root.findall("game"):
        entries += 1
        rel = _normalize_gamelist_path(game.findtext("path") or "", system_dir)
        if not rel:
            continue
        top = rel.split("/", 1)[0]
        item = info.setdefault(top, {"image": False, "desc": False})
        if (game.findtext("image") or "").strip():
            item["image"] = True
        if (game.findtext("desc") or "").strip():
            item["desc"] = True
    return entries, info, None


def _scan_system(
    system_dir: str,
    system_name: str,
    definition: SystemDef | None,
    warnings: list[str],
) -> SystemStats:
    stats = SystemStats(
        name=system_name,
        display_name=definition.fullname if definition else system_name,
        known=definition is not None,
    )
    valid_exts = set(definition.extensions) if definition else set()
    disk_names: set[str] = set()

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
        disk_names.add(entry.name)
        stats.games += 1
        stats.size_bytes += size
        stats.extensions[ext] = stats.extensions.get(ext, 0) + 1
        stats.ext_sizes[ext] = stats.ext_sizes.get(ext, 0) + size

    gamelist = os.path.join(system_dir, "gamelist.xml")
    gl_entries, gl_info, gl_error = _parse_gamelist(gamelist, system_dir)
    if gl_error:
        warnings.append(f"{system_name}: unreadable gamelist.xml ({gl_error})")
    stats.gamelist_entries = gl_entries

    listed = 0
    for name in disk_names:
        item = gl_info.get(name)
        if item is None:
            continue
        listed += 1
        if item["image"]:
            stats.with_image += 1
        if item["desc"]:
            stats.with_desc += 1
    stats.unlisted = stats.games - listed
    stats.missing_image = stats.games - stats.with_image
    stats.missing_desc = stats.games - stats.with_desc
    stats.ghost = sum(1 for name in gl_info if name not in disk_names)
    return stats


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
        root=roms_root,
        systems=systems,
        storage_total=storage_total,
        storage_free=storage_free,
        warnings=warnings,
        scan_seconds=round(time.monotonic() - started, 3),
    )
