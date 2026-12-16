"""Spanish number/size formatting helpers for the UI."""

from __future__ import annotations

UNITS = ("B", "KB", "MB", "GB", "TB")


def format_size(value: float | int) -> str:
    number = max(0.0, float(value))
    idx = 0
    while number >= 1024.0 and idx < len(UNITS) - 1:
        number /= 1024.0
        idx += 1
    if idx == 0:
        return f"{int(round(number))} B"
    return f"{number:.1f}".replace(".", ",") + f" {UNITS[idx]}"


def format_int(value: int) -> str:
    return f"{int(value):,}".replace(",", ".")


def format_pct(value: float) -> str:
    return f"{int(round(value))}%"
