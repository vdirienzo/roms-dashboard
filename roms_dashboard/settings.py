"""User settings (language, theme, sync on start, idle exit, header chips) and persistence."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass

from .atomic import atomic_write_text

SETTINGS_VERSION = 3

LANGUAGES = ("en", "es", "fr", "it", "de")
DEFAULT_LANGUAGE = "en"

THEME_NAMES = ("cyberpunk", "matrix", "amber_crt", "synthwave", "game_boy", "knulli")
DEFAULT_THEME = "cyberpunk"

# Seconds without input before the app exits; 0 never exits.
IDLE_TIMEOUTS = (0, 60, 300, 600, 1800)


@dataclass
class Settings:
    language: str = DEFAULT_LANGUAGE
    theme: str = DEFAULT_THEME
    sync_on_start: bool = True
    idle_timeout: int = 300
    show_battery: bool = False
    show_clock: bool = False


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
    idle_timeout = data.get("idle_timeout")
    if (
        isinstance(idle_timeout, int)
        and not isinstance(idle_timeout, bool)
        and idle_timeout in IDLE_TIMEOUTS
    ):
        settings.idle_timeout = idle_timeout
    show_battery = data.get("show_battery")
    if isinstance(show_battery, bool):
        settings.show_battery = show_battery
    show_clock = data.get("show_clock")
    if isinstance(show_clock, bool):
        settings.show_clock = show_clock
    return settings


def save_settings(path: str | os.PathLike, settings: Settings) -> None:
    """Write the settings atomically; a failed write must not corrupt the old file."""
    payload = {
        "version": SETTINGS_VERSION,
        "language": settings.language,
        "theme": settings.theme,
        "sync_on_start": settings.sync_on_start,
        "idle_timeout": settings.idle_timeout,
        "show_battery": settings.show_battery,
        "show_clock": settings.show_clock,
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    atomic_write_text(path, text, ".settings-")
