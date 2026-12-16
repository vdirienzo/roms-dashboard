"""Deterministic sample snapshot for local previews and --demo mode."""

from __future__ import annotations

import random

from .model import Snapshot, SystemStats

# (name, display name, games, size in MiB, main ext, image %, desc %)
SYSTEMS = [
    ("mame", "MAME", 1071, 9200, "7z", 84, 75),
    ("megadrive", "Mega Drive", 793, 1400, "7z", 96, 91),
    ("gb", "Game Boy", 590, 512, "7z", 100, 100),
    ("snes", "Super Nintendo", 486, 1630, "7z", 97, 88),
    ("nes", "Nintendo Entertainment System", 402, 320, "7z", 94, 90),
    ("psp", "PlayStation Portable", 317, 18400, "cso", 88, 61),
    ("naomi", "Naomi", 19, 4600, "zip", 42, 37),
    ("saturn", "Saturn", 24, 5200, "chd", 71, 58),
    ("psx", "PlayStation", 151, 34200, "chd", 93, 82),
    ("dreamcast", "Dreamcast", 28, 19500, "gdi", 89, 79),
    ("gba", "Game Boy Advance", 318, 910, "7z", 99, 97),
    ("gbc", "Game Boy Color", 274, 430, "7z", 98, 96),
    ("nds", "Nintendo DS", 86, 6200, "nds", 91, 80),
    ("n64", "Nintendo 64", 64, 2100, "z64", 95, 89),
    ("pcengine", "PC Engine", 142, 220, "7z", 88, 72),
    ("mastersystem", "Master System", 248, 180, "7z", 90, 84),
    ("gamegear", "Game Gear", 176, 140, "7z", 86, 78),
    ("atari2600", "Atari 2600", 348, 22, "7z", 74, 66),
    ("atari7800", "Atari 7800", 62, 34, "7z", 81, 71),
    ("lynx", "Atari Lynx", 71, 98, "7z", 77, 69),
    ("wswan", "WonderSwan", 104, 76, "7z", 68, 54),
    ("wswanc", "WonderSwan Color", 83, 121, "7z", 65, 52),
    ("zxspectrum", "ZX Spectrum", 313, 68, "tzx", 59, 47),
    ("amiga500", "Amiga 500", 42, 380, "adf", 55, 48),
    ("c64", "Commodore 64", 97, 45, "d64", 62, 51),
    ("sg1000", "SG-1000", 55, 18, "7z", 84, 76),
    ("neogeo", "Neo Geo", 89, 1850, "zip", 92, 85),
    ("fds", "Famicom Disk System", 73, 31, "7z", 90, 82),
    ("vectrex", "Vectrex", 28, 12, "7z", 72, 60),
    ("intellivision", "Intellivision", 61, 19, "7z", 66, 57),
    ("pcfx", "PC-FX", 6, 1700, "chd", 50, 33),
    ("3do", "3DO", 12, 2400, "chd", 58, 50),
    ("easyrpg", "EasyRPG", 4, 190, "easyrpg", 25, 25),
]


def build_demo_snapshot() -> Snapshot:
    rng = random.Random(40)
    systems: list[SystemStats] = []
    for name, display, games, size_mib, main_ext, image_pct, desc_pct in SYSTEMS:
        size = size_mib * 1024 * 1024
        second = None
        if name in ("psx", "saturn", "dreamcast"):
            second = "cue"
        elif name in ("snes", "megadrive", "pcengine"):
            second = "zip"
        if second:
            first_count = int(games * 0.9)
            exts = {main_ext: first_count, second: games - first_count}
            ext_sizes = {main_ext: int(size * 0.95), second: size - int(size * 0.95)}
        else:
            exts = {main_ext: games}
            ext_sizes = {main_ext: size}
        with_image = min(games, round(games * image_pct / 100))
        with_desc = min(games, round(games * desc_pct / 100))
        unlisted = min(games - with_image, rng.choice([0, 0, 0, 1, 2])) if image_pct < 100 else 0
        gamelist_entries = games - unlisted + (rng.choice([0, 0, 1, 3]) if name in ("mame", "snes", "nes") else 0)
        systems.append(
            SystemStats(
                name=name,
                display_name=display,
                known=True,
                games=games,
                size_bytes=size,
                extensions=exts,
                ext_sizes=ext_sizes,
                gamelist_entries=gamelist_entries,
                with_image=with_image,
                with_desc=with_desc,
                unlisted=unlisted,
                missing_image=games - with_image,
                missing_desc=games - with_desc,
                ghost=max(0, gamelist_entries - (games - unlisted)),
            )
        )
    return Snapshot(
        root="/userdata/roms",
        storage_total=112 * 1024**3,
        storage_free=int(13.7 * 1024**3),
        systems=systems,
        # The preview and --demo show the duration chip and the warnings row.
        warnings=["Demo data: no console was scanned"],
        scan_seconds=12.4,
    )
