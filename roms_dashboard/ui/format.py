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


def format_seconds(value: float, lang: str = "en") -> str:
    """One decimal with the decimal separator of the language, no thousands separator."""
    _, decimal = _separators(lang)
    return f"{float(value):.1f}".replace(".", decimal)


def format_signed_int(value: int, lang: str = "en") -> str:
    """A change in a whole number: an explicit sign, and no sign for zero."""
    if value == 0:
        return format_int(0, lang)
    return ("+" if value > 0 else "-") + format_int(abs(value), lang)


def format_signed_size(value: float | int, lang: str = "en") -> str:
    """A change in a size: an explicit sign, and no sign for zero."""
    if value == 0:
        return format_size(0, lang)
    return ("+" if value > 0 else "-") + format_size(abs(value), lang)


def format_signed_pct(value: float, lang: str = "en") -> str:
    """A change in percentage points: one decimal, an explicit sign, no sign for zero."""
    if value == 0:
        return "0%"
    _, decimal = _separators(lang)
    sign = "+" if value > 0 else "-"
    return f"{sign}{abs(float(value)):.1f}%".replace(".", decimal)
