"""Translation catalogs and lookup (no SDL imports)."""

from __future__ import annotations

import importlib.util

from ..settings import DEFAULT_LANGUAGE, LANGUAGES

# Each language in its own language; these names are never translated.
LANGUAGE_NAMES = {
    "en": "English",
    "es": "Español",
    "fr": "Français",
    "it": "Italiano",
    "de": "Deutsch",
}


def _load(lang: str) -> dict[str, str]:
    """Load roms_dashboard.ui.locales.<lang>.STRINGS; {} when it does not exist."""
    spec = importlib.util.find_spec(f"{__package__}.locales.{lang}")
    if spec is None or spec.loader is None:
        return {}
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return dict(getattr(module, "STRINGS", {}))


STRINGS: dict[str, dict[str, str]] = {lang: _load(lang) for lang in LANGUAGES}


def tr(lang: str, key: str, **params: object) -> str:
    """Translate key into lang.

    A missing key falls back to English and then to the key itself; an
    unknown language falls back to English.
    """
    catalog = STRINGS.get(lang) or STRINGS[DEFAULT_LANGUAGE]
    text = catalog.get(key)
    if text is None:
        text = STRINGS[DEFAULT_LANGUAGE].get(key, key)
    if not params:
        return text
    try:
        return text.format(**params)
    except (KeyError, IndexError, ValueError):
        return text
