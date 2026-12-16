"""Atomic text writes shared by the cache and the settings file."""

from __future__ import annotations

import os
import tempfile


def atomic_write_text(
    path: str | os.PathLike, text: str, prefix: str, suffix: str = ".json"
) -> None:
    """Write text to path atomically; a failed write must not corrupt the old file.

    The text goes to a temporary file in the target's directory, which is flushed
    and fsynced before it replaces the target. A failure at any point leaves the
    previous file untouched and removes the temporary file. The temporary file
    carries the suffix of the target, so it is recognisable next to it.
    """
    path = os.fspath(path)
    parent = os.path.dirname(path) or "."
    os.makedirs(parent, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=prefix, suffix=suffix, dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
