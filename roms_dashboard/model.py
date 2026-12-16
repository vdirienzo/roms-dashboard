"""Plain data model for a ROM dashboard snapshot."""

from __future__ import annotations

import json
import os
import tempfile
import time
from dataclasses import asdict, dataclass, field, fields

SCHEMA_VERSION = 1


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

    @property
    def image_pct(self) -> float:
        return 100.0 * self.with_image / self.games if self.games else 0.0

    @property
    def desc_pct(self) -> float:
        return 100.0 * self.with_desc / self.games if self.games else 0.0


@dataclass
class Snapshot:
    version: int = SCHEMA_VERSION
    generated_at: float = field(default_factory=time.time)
    root: str = "/userdata/roms"
    systems: list[SystemStats] = field(default_factory=list)
    storage_total: int = 0
    storage_free: int = 0
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Snapshot":
        systems = []
        for raw in data.get("systems", []):
            valid = {f.name for f in fields(SystemStats)}
            systems.append(SystemStats(**{k: v for k, v in raw.items() if k in valid}))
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
    path = os.fspath(path)
    parent = os.path.dirname(path) or "."
    os.makedirs(parent, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".cache-", suffix=".json", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(snapshot.to_json())
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def load_snapshot(path: str | os.PathLike) -> Snapshot | None:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return Snapshot.from_json(fh.read())
    except (OSError, ValueError, TypeError, KeyError):
        return None
