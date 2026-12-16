"""Plain data model for a ROM dashboard snapshot."""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass, field, fields

from .atomic import atomic_write_text

SCHEMA_VERSION = 2


@dataclass
class PlayedGame:
    name: str
    playcount: int = 0
    gametime: int = 0      # seconds
    lastplayed: str = ""   # "YYYY-MM-DD" or "" when unknown


@dataclass
class SystemStats:
    name: str
    display_name: str
    known: bool = False
    games: int = 0
    size_bytes: int = 0
    extensions: dict[str, int] = field(default_factory=dict)
    ext_sizes: dict[str, int] = field(default_factory=dict)
    gamelist_entries: int = 0
    with_image: int = 0
    with_desc: int = 0
    unlisted: int = 0
    missing_image: int = 0
    missing_desc: int = 0
    ghost: int = 0
    # Names behind the counters above; the scanner caps each list.
    unlisted_names: list[str] = field(default_factory=list)
    missing_image_names: list[str] = field(default_factory=list)
    missing_desc_names: list[str] = field(default_factory=list)
    ghost_names: list[str] = field(default_factory=list)
    # Duplicates on disk: the stored groups are capped, the counters are not.
    duplicate_groups: list[list[str]] = field(default_factory=list)
    duplicate_files: int = 0        # redundant files over all groups (not only the stored ones)
    duplicate_bytes: int = 0        # bytes those redundant files occupy
    # Profile of the ROMs that have a gamelist entry.
    genres: dict[str, int] = field(default_factory=dict)     # genre -> number of ROMs of this system with it
    years: dict[str, int] = field(default_factory=dict)      # "1994" -> number of ROMs released that year
    with_genre: int = 0             # ROMs with at least one genre
    with_year: int = 0              # ROMs with a usable release year
    played: int = 0                 # ROMs with playcount > 0
    play_seconds: int = 0           # sum of gametime
    favorites: int = 0
    most_played: list[PlayedGame] = field(default_factory=list)

    @property
    def image_pct(self) -> float:
        return 100.0 * self.with_image / self.games if self.games else 0.0

    @property
    def desc_pct(self) -> float:
        return 100.0 * self.with_desc / self.games if self.games else 0.0


def _played_game(raw: dict) -> PlayedGame:
    """Rebuild one PlayedGame from its dict form; unknown keys are ignored."""
    if not isinstance(raw, dict):
        raise TypeError("a most_played entry must be an object")
    valid = {f.name for f in fields(PlayedGame)}
    return PlayedGame(**{k: v for k, v in raw.items() if k in valid})


@dataclass
class Snapshot:
    version: int = SCHEMA_VERSION
    generated_at: float = field(default_factory=time.time)
    root: str = "/userdata/roms"
    systems: list[SystemStats] = field(default_factory=list)
    storage_total: int = 0
    storage_free: int = 0
    warnings: list[str] = field(default_factory=list)
    # Wall time of the scan that produced this snapshot; 0.0 when unknown
    # (caches written before this field existed still load).
    scan_seconds: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Snapshot":
        systems = []
        valid = {f.name for f in fields(SystemStats)}
        for raw in data.get("systems", []):
            values = {k: v for k, v in raw.items() if k in valid}
            values["most_played"] = [
                _played_game(item) for item in values.get("most_played") or []
            ]
            systems.append(SystemStats(**values))
        valid_top = {f.name for f in fields(cls)}
        top = {k: v for k, v in data.items() if k in valid_top}
        top["systems"] = systems
        return cls(**top)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True)

    @classmethod
    def from_json(cls, text: str) -> "Snapshot":
        return cls.from_dict(json.loads(text))


def save_snapshot(path: str | os.PathLike, snapshot: Snapshot) -> None:
    """Write the cache atomically; a failed write must not corrupt the old one."""
    atomic_write_text(path, snapshot.to_json(), ".cache-")


def load_snapshot(path: str | os.PathLike) -> Snapshot | None:
    """Read the cache written by save_snapshot, or None when it cannot be used.

    The document must be a JSON object whose "version" is exactly
    SCHEMA_VERSION; a cache written by another schema version, or without a
    version, is rejected so the caller rescans instead of showing incomplete
    data. A missing file, invalid JSON and malformed documents return None too.
    """
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.loads(fh.read())
        if not isinstance(data, dict) or data.get("version") != SCHEMA_VERSION:
            return None
        return Snapshot.from_dict(data)
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None
