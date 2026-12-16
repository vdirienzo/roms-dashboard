"""Battery reading for the header (no SDL imports)."""

from __future__ import annotations

import os
from dataclasses import dataclass

DEFAULT_POWER_SUPPLY = "/sys/class/power_supply"


@dataclass(frozen=True)
class Battery:
    capacity: int      # percent, 0..100
    charging: bool


def _read_text(path: str) -> str | None:
    """The content of path, or None when it cannot be read or decoded."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return fh.read()
    except (OSError, ValueError):
        return None


def read_battery(root: str | os.PathLike = DEFAULT_POWER_SUPPLY) -> Battery | None:
    """The first battery of root in sorted order, or None when there is none.

    The first entry whose name contains "bat" wins: when its capacity cannot
    be read as a number there is nothing to show, whatever the other entries
    hold. A status that is missing or unreadable means not charging.
    """
    try:
        names = sorted(os.listdir(root))
    except (OSError, ValueError):
        # ValueError: the root holds an embedded NUL byte, which no path can.
        return None
    for name in names:
        if "bat" not in name.lower():
            continue
        entry = os.path.join(root, name)
        raw = _read_text(os.path.join(entry, "capacity"))
        if raw is None:
            return None
        try:
            capacity = int(raw.strip())
        except ValueError:
            return None
        status = _read_text(os.path.join(entry, "status")) or ""
        charging = status.strip().lower() in ("charging", "full")
        return Battery(max(0, min(100, capacity)), charging)
    return None
