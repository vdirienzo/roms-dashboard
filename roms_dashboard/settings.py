"""User settings (language, theme, sync on start) and their persistence."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass

SETTINGS_VERSION = 1

LANGUAGES = ("en", "es", "fr", "it", "de")
DEFAULT_LANGUAGE = "en"

THEME_NAMES = ("cyberpunk", "matrix", "amber_crt", "synthwave", "game_boy")
DEFAULT_THEME = "cyberpunk"


@dataclass
class Settings:
    language: str = DEFAULT_LANGUAGE
    theme: str = DEFAULT_THEME
    sync_on_start: bool = True


def default_settings_path() -> str:
    """settings.json next to the application, or ROM_DASHBOARD_SETTINGS."""
    override = os.environ.get("ROM_DASHBOARD_SETTINGS")
    if override:
        return override
    app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(app_dir, "settings.json")


def load_settings(path: str | os.PathLike) -> Settings:
    """Read the settings; anything missing or invalid yields the defaults."""
    settings = Settings()
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError, RecursionError):
        return settings
    if not isinstance(data, dict):
        return settings
    language = data.get("language")
    if isinstance(language, str) and language in LANGUAGES:
        settings.language = language
    theme = data.get("theme")
    if isinstance(theme, str) and theme in THEME_NAMES:
        settings.theme = theme
    sync_on_start = data.get("sync_on_start")
    if isinstance(sync_on_start, bool):
        settings.sync_on_start = sync_on_start
    return settings


def save_settings(path: str | os.PathLike, settings: Settings) -> None:
    """Write the settings atomically; a failed write must not corrupt the old file."""
    path = os.fspath(path)
    parent = os.path.dirname(path) or "."
    os.makedirs(parent, exist_ok=True)
    payload = {
        "version": SETTINGS_VERSION,
        "language": settings.language,
        "theme": settings.theme,
        "sync_on_start": settings.sync_on_start,
    }
    fd, tmp = tempfile.mkstemp(prefix=".settings-", suffix=".json", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2, sort_keys=True)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
