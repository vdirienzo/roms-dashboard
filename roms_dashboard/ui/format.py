"""Number, size and percentage formatting per language."""

from __future__ import annotations

UNITS = ("B", "KB", "MB", "GB", "TB")

# (thousands separator, decimal separator) per language.
SEPARATORS: dict[str, tuple[str, str]] = {
    "en": (",", "."),
    "es": (".", ","),
    "fr": ("\u202f", ","),
    "it": (".", ","),
    "de": (".", ","),
}


def _separators(lang: str) -> tuple[str, str]:
    return SEPARATORS.get(lang, SEPARATORS["en"])


def format_size(value: float | int, lang: str = "en") -> str:
    number = max(0.0, float(value))
    idx = 0
    while number >= 1024.0 and idx < len(UNITS) - 1:
        number /= 1024.0
        idx += 1
    if idx == 0:
        return f"{int(round(number))} B"
    _, decimal = _separators(lang)
    # The number is always below 1024 here, so it has no thousands separator.
    return f"{number:.1f}".replace(".", decimal) + f" {UNITS[idx]}"


def format_int(value: int, lang: str = "en") -> str:
    thousands, _ = _separators(lang)
    return f"{int(value):,}".replace(",", thousands)


def format_pct(value: float, lang: str = "en") -> str:
    """Percentages have no separators; lang keeps the signature uniform."""
    return f"{int(round(value))}%"
