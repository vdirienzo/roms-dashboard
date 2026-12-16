"""Deterministic sample snapshot for local previews and --demo mode."""

from __future__ import annotations

import random

from .model import PlayedGame, Snapshot, SystemStats
from .scanner import MAX_MOST_PLAYED, MAX_NAMES_PER_LIST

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

# A folder found under /userdata/roms that is not in es_systems.cfg.
UNCONFIGURED_SYSTEMS = [
    ("homebrew", "Homebrew", 12, 96, "7z", 58, 42),
]

GENRES = (
    "Action",
    "Adventure",
    "RPG",
    "Platform",
    "Shooter",
    "Racing",
    "Puzzle",
    "Sports",
    "Fighting",
    "Strategy",
    "Simulation",
    "Music",
)

GAME_TITLES = {
    "mame": ("Metal Slug 3", "Street Fighter III", "Dodonpachi", "KOF 2002"),
    "megadrive": ("Sonic the Hedgehog 2", "Streets of Rage 2", "Gunstar Heroes", "Phantasy Star IV"),
    "gb": ("Tetris", "Super Mario Land 2", "Link's Awakening", "Wario Land"),
    "snes": ("Super Mario World", "Chrono Trigger", "Super Metroid", "Zelda: A Link to the Past"),
    "nes": ("Super Mario Bros. 3", "Mega Man 2", "Castlevania III", "Metroid"),
    "psp": ("Monster Hunter Freedom Unite", "Persona 3 Portable", "God of War", "Patapon 2"),
    "naomi": ("Crazy Taxi", "Marvel vs. Capcom 2", "Virtua Tennis", "House of the Dead 2"),
    "saturn": ("Panzer Dragoon Saga", "NiGHTS into Dreams", "Guardian Heroes", "Radiant Silvergun"),
    "psx": ("Final Fantasy VII", "Metal Gear Solid", "Castlevania: SotN", "Resident Evil 2"),
    "dreamcast": ("Sonic Adventure 2", "Shenmue", "Jet Set Radio", "Skies of Arcadia"),
    "gba": ("Pokemon Emerald", "Metroid Fusion", "Advance Wars", "Golden Sun"),
    "gbc": ("Pokemon Crystal", "Zelda: Oracle of Ages", "Wario Land 3", "Metal Gear Solid"),
    "nds": ("Pokemon HeartGold", "Mario Kart DS", "Chrono Trigger DS", "Castlevania: OoE"),
    "n64": ("Super Mario 64", "Zelda: Ocarina of Time", "GoldenEye 007", "Mario Kart 64"),
    "pcengine": ("Bonk's Revenge", "Castlevania: Rondo of Blood", "Ys Book I & II", "Bomberman '94"),
    "mastersystem": ("Alex Kidd in Miracle World", "Phantasy Star", "Wonder Boy III", "Golden Axe Warrior"),
    "gamegear": ("Sonic the Hedgehog", "Shining Force", "Dragon Crystal", "Columns"),
    "atari2600": ("Pitfall!", "Adventure", "River Raid", "Yars' Revenge"),
    "atari7800": ("Ninja Golf", "Food Fight", "Commando", "Xevious"),
    "lynx": ("Chip's Challenge", "California Games", "Blue Lightning", "Ninja Gaiden"),
    "wswan": ("Gunpey", "Rockman EXE WS", "Makai Toushi SaGa", "Digimon Adventure"),
    "wswanc": ("Final Fantasy", "Judgement Silversword", "Dicing Knight", "Front Mission"),
    "zxspectrum": ("Manic Miner", "Jet Set Willy", "Chuckie Egg", "Sabre Wulf"),
    "amiga500": ("Lemmings", "Kick Off 2", "Speedball 2", "Turrican II"),
    "c64": ("Last Ninja 2", "Boulder Dash", "Impossible Mission", "IK+"),
    "sg1000": ("Flicky", "Penguin Land", "Girl's Garden", "Hustle Chumy"),
    "neogeo": ("Metal Slug", "King of Fighters '98", "Samurai Shodown II", "Real Bout"),
    "fds": ("Zelda: The Hyrule Fantasy", "Metroid", "Kid Icarus", "Castlevania"),
    "vectrex": ("Mine Storm", "Armor Attack", "Scramble", "Berzerk"),
    "intellivision": ("Astrosmash", "Night Stalker", "AD&D", "B-17 Bomber"),
    "pcfx": ("Battle Heat", "Shangri-La", "Pia Carrot", "Nec PC-FX Demo"),
    "3do": ("Road Rash", "Need for Speed", "Gex", "Star Control II"),
    "easyrpg": ("Yume Nikki", "Ib", "RPG Maker Demo", "Orange"),
    "homebrew": ("Homebrew Platformer", "Homebrew Shooter", "Homebrew Puzzle", "Homebrew Racing"),
}

DUPLICATE_GROUPS = {
    "snes": [
        ["Super Mario World (USA).7z", "Super Mario World (Europe).7z"],
        ["Chrono Trigger (USA).zip", "Chrono Trigger (Japan).zip"],
    ],
    "megadrive": [
        ["Sonic the Hedgehog 2 (USA).7z", "Sonic the Hedgehog 2 (World).7z"],
        ["Gunstar Heroes (USA).zip", "Gunstar Heroes (Europe).zip"],
    ],
    "psx": [
        ["Final Fantasy VII (Disc 1).chd", "Final Fantasy VII (Disc 1) (Rev 1).chd"],
        ["Metal Gear Solid (USA).chd", "Metal Gear Solid (Europe).chd"],
    ],
    "gb": [
        ["Tetris (World).7z", "Tetris (Japan).7z"],
    ],
}

# (name, play count, gametime seconds, last played) per system.
DEMO_PLAYED = {
    "snes": [
        ("Chrono Trigger", 42, 96 * 3600, "2026-12-01"),
        ("Super Metroid", 18, 31 * 3600, "2026-11-18"),
    ],
    "psx": [
        ("Final Fantasy VII", 31, 118 * 3600, "2026-12-10"),
        ("Metal Gear Solid", 12, 24 * 3600, "2026-10-22"),
    ],
    "megadrive": [
        ("Sonic the Hedgehog 2", 27, 19 * 3600, "2026-11-03"),
        ("Streets of Rage 2", 19, 14 * 3600, "2026-09-15"),
    ],
    "gb": [
        ("Tetris", 64, 28 * 3600, "2026-12-12"),
        ("Link's Awakening", 9, 16 * 3600, "2026-08-30"),
    ],
    "gba": [
        ("Pokemon Emerald", 23, 54 * 3600, "2026-12-05"),
        ("Metroid Fusion", 8, 11 * 3600, "2026-10-01"),
    ],
    "nes": [
        ("Super Mario Bros. 3", 22, 12 * 3600, "2026-09-18"),
    ],
    "psp": [
        ("Monster Hunter Freedom Unite", 15, 72 * 3600, "2026-11-25"),
        ("Crisis Core", 6, 29 * 3600, "2026-07-12"),
    ],
    "dreamcast": [
        ("Shenmue", 4, 33 * 3600, "2026-06-20"),
    ],
    "saturn": [
        ("Panzer Dragoon Saga", 3, 28 * 3600, "2026-05-14"),
    ],
    "n64": [
        ("Zelda: Ocarina of Time", 11, 41 * 3600, "2026-10-09"),
    ],
    "nds": [
        ("Pokemon HeartGold", 14, 47 * 3600, "2026-11-11"),
    ],
    "mame": [
        ("Metal Slug 3", 35, 26 * 3600, "2026-12-08"),
        ("Street Fighter III", 21, 18 * 3600, "2026-08-21"),
    ],
    "neogeo": [
        ("King of Fighters '98", 16, 21 * 3600, "2026-07-04"),
    ],
    "homebrew": [
        ("Homebrew Platformer", 5, 4 * 3600, "2026-04-02"),
    ],
}


def _distribute(total: int, weights: list[int]) -> list[int]:
    """Split total into positive counts following weights, summing exactly."""
    weights = weights[:total]
    if not weights or total <= 0:
        return []
    total_w = sum(weights)
    counts = [max(1, round(total * w / total_w)) for w in weights]
    diff = total - sum(counts)
    index = 0
    while diff != 0 and counts:
        if diff > 0:
            counts[index % len(counts)] += 1
            diff -= 1
        else:
            target = next((i for i, c in enumerate(counts) if c > 1), None)
            if target is None:
                break
            counts[target] -= 1
            diff += 1
        index += 1
    return counts


def _rom_names(name: str, display: str, count: int) -> list[str]:
    """Unique file names, capped like the scanner lists (200 entries)."""
    total = min(max(0, count), MAX_NAMES_PER_LIST)
    if total <= 0:
        return []
    pool = GAME_TITLES.get(name)
    if not pool:
        pool = tuple(f"{display} Demo {i + 1}" for i in range(4))
    names: list[str] = []
    for index in range(total):
        base = pool[index % len(pool)]
        names.append(base if index < len(pool) else f"{base} {index + 1}")
    return names


def build_demo_snapshot() -> Snapshot:
    rng = random.Random(40)
    systems: list[SystemStats] = []
    entries = [(entry, True) for entry in SYSTEMS]
    entries += [(entry, False) for entry in UNCONFIGURED_SYSTEMS]
    for index, ((name, display, games, size_mib, main_ext, image_pct, desc_pct), known) in enumerate(entries):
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
        missing_image = games - with_image
        missing_desc = games - with_desc
        unlisted = (
            min(
                missing_image,
                missing_desc,
                rng.choice([0, 0, 0, 1, 2]),
            )
            if image_pct < 100
            else 0
        )
        gamelist_entries = games - unlisted + (rng.choice([0, 0, 1, 3]) if name in ("mame", "snes", "nes") else 0)

        ghost = max(0, gamelist_entries - (games - unlisted))
        if name in ("mame", "snes", "nes", "psx") and ghost == 0:
            ghost = 1 + (index % 3)
            gamelist_entries = games - unlisted + ghost
        duplicate_groups = [list(group) for group in DUPLICATE_GROUPS.get(name, [])]
        duplicate_files = sum(len(group) - 1 for group in duplicate_groups)
        average_file = max(1_048_576, size // max(1, games)) if games else 0
        duplicate_bytes = duplicate_files * average_file

        with_genre = min(games, max(1, round(games * (0.58 + (index % 4) * 0.07)))) if games else 0
        pool = list(GENRES)
        rng.shuffle(pool)
        genre_count = min(len(pool), max(1, min(4, with_genre))) if with_genre else 0
        genre_names = pool[:genre_count]
        genre_weights = [5, 3, 2, 1][:genre_count]
        genres = dict(zip(genre_names, _distribute(with_genre, genre_weights)))

        with_year = min(games, max(1, round(games * (0.62 + (index % 5) * 0.06)))) if games else 0
        base_year = 1977 + (index * 5) % 34
        year_candidates = sorted({min(2024, base_year + offset) for offset in (0, 2, 4, 7, 11)})
        year_count = min(len(year_candidates), max(1, min(5, with_year))) if with_year else 0
        years_chosen = year_candidates[:year_count]
        year_weights = [4, 3, 2, 2, 1][:year_count]
        years = {
            str(year): count
            for year, count in zip(years_chosen, _distribute(with_year, year_weights))
        }

        explicit_played = sorted(
            (
                PlayedGame(
                    name=title,
                    playcount=playcount,
                    gametime=gametime,
                    lastplayed=lastplayed,
                )
                for title, playcount, gametime, lastplayed in DEMO_PLAYED.get(name, [])
            ),
            key=lambda game: (-game.gametime, -game.playcount, game.name),
        )
        played = len(explicit_played)
        play_seconds = sum(game.gametime for game in explicit_played)
        favorites = min(played, max(1, played // 2)) if played else 0
        most_played = explicit_played[:MAX_MOST_PLAYED]

        all_names = _rom_names(name, display, games)
        unlisted_names = all_names[: min(unlisted, len(all_names))]
        missing_image_names = all_names[: min(missing_image, len(all_names))]
        missing_desc_names = all_names[: min(missing_desc, len(all_names))]
        ghost_names = _rom_names(name, display, ghost)

        systems.append(
            SystemStats(
                name=name,
                display_name=display,
                known=known,
                games=games,
                size_bytes=size,
                extensions=exts,
                ext_sizes=ext_sizes,
                gamelist_entries=gamelist_entries,
                with_image=with_image,
                with_desc=with_desc,
                unlisted=unlisted,
                missing_image=missing_image,
                missing_desc=missing_desc,
                ghost=ghost,
                unlisted_names=unlisted_names,
                missing_image_names=missing_image_names,
                missing_desc_names=missing_desc_names,
                ghost_names=ghost_names,
                duplicate_groups=duplicate_groups,
                duplicate_files=duplicate_files,
                duplicate_bytes=duplicate_bytes,
                genres=genres,
                years=years,
                with_genre=with_genre,
                with_year=with_year,
                played=played,
                play_seconds=play_seconds,
                favorites=favorites,
                most_played=most_played,
            )
        )
    return Snapshot(
        root="/userdata/roms",
        storage_total=112 * 1024**3,
        storage_free=int(2.2 * 1024**3),
        systems=systems,
        # The preview and --demo show the duration chip and the warnings row.
        warnings=["Demo data: no console was scanned"],
        scan_seconds=12.4,
    )
