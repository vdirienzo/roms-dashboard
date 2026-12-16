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
    _, decimal = _separators(lang)
    magnitude = f"{abs(float(value)):.1f}"
    if float(magnitude) == 0.0:
        # A delta too small to show must not print as "-0.0%".
        return "0%"
    sign = "+" if value > 0 else "-"
    return f"{sign}{magnitude}%".replace(".", decimal)


def format_playtime(seconds: float | int, lang: str = "en") -> str:
    """A play time in seconds, minutes or hours and minutes; never negative."""
    total = max(0, int(seconds))
    if total < 60:
        return f"{total} s"
    if total < 3600:
        return f"{total // 60} min"
    return f"{format_int(total // 3600, lang)} h {total % 3600 // 60:02d} min"
