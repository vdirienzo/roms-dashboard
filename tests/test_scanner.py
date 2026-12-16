from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from roms_dashboard import aggregate, scanner
from roms_dashboard.model import PlayedGame, Snapshot

ES_SYSTEMS = """<?xml version="1.0"?>
<systemList>
  <system>
    <name>snes</name>
    <fullname>Super Nintendo</fullname>
    <path>/userdata/roms/snes</path>
    <extension>.smc .sfc .7z</extension>
  </system>
  <system>
    <name>gb</name>
    <fullname>Game Boy</fullname>
    <path>/userdata/roms/gb</path>
    <extension>.gb .gbc .zip</extension>
  </system>
  <system>
    <name>dreamcast</name>
    <fullname>Dreamcast</fullname>
    <path>/userdata/roms/dreamcast</path>
    <extension>.gdi .cue .chd .m3u</extension>
  </system>
</systemList>
"""


def write(path: Path, size: int = 0, text: str | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if text is not None:
        path.write_text(text, encoding="utf-8")
    else:
        path.write_bytes(b"x" * size)


def write_raw(folder: Path, raw_name: bytes, size: int = 0) -> None:
    """A file whose name holds raw bytes, the way the file system stores it."""
    with open(os.path.join(os.fsencode(folder), raw_name), "wb") as fh:
        fh.write(b"x" * size)


def game(path: str, **fields: str) -> str:
    """One <game> node of a gamelist.xml; every field is a child element."""
    inner = "".join(f"<{tag}>{value}</{tag}>" for tag, value in fields.items())
    return f"<game><path>{path}</path>{inner}</game>"


def gamelist(*games: str) -> str:
    return "<gameList>\n" + "\n".join(games) + "\n</gameList>"


class FakeClock:
    """Stands in for the time module so the scan duration is deterministic."""

    def __init__(self, monotonic_values):
        self._monotonic = list(monotonic_values)
        self.calls = 0

    def monotonic(self):
        index = min(self.calls, len(self._monotonic) - 1)
        self.calls += 1
        return self._monotonic[index]

    def time(self):
        return 1_700_000_000.0


class ScannerFixture(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.userdata = self.root / "userdata"
        self.roms = self.userdata / "roms"
        self.roms.mkdir(parents=True)
        self.es_cfg = self.root / "es_systems.cfg"
        write(self.es_cfg, text=ES_SYSTEMS)

        # snes: two real ROMs, one non-ROM file and ES metadata/backups.
        write(self.roms / "snes" / "Mario.7z", 100)
        write(self.roms / "snes" / "Zelda.sfc", 50)
        write(self.roms / "snes" / "notas.txt", 10)
        write(self.roms / "snes" / "gamelist.xml", text="<gameList/>")
        write(self.roms / "snes" / "gamelist.xml.bak-prune-1", text="<gameList/>")
        write(self.roms / "snes" / "_info.txt", text="info")
        write(self.roms / "snes" / "images" / "Mario.png", 500)
        write(self.roms / "snes" / "videos" / "Mario.mp4", 900)
        write(self.roms / "snes" / "manuals" / "Mario.pdf", 700)
        write(self.roms / "snes" / "media" / "marquee.png", 300)
        write(self.roms / "snes" / "downloaded_images" / "x.png", 300)

        # dreamcast: directory-based game counts once and its whole size adds up.
        write(self.roms / "dreamcast" / "FolderGame" / "disc.gdi", 30)
        write(self.roms / "dreamcast" / "FolderGame" / "track01.bin", 70)
        write(self.roms / "dreamcast" / "FolderGame" / "readme.txt", 5)

        # gb: one ROM plus an invalid gamelist.xml.
        write(self.roms / "gb" / "Tetris.zip", 40)
        write(self.roms / "gb" / "gamelist.xml", text="<gameList><game>broken")

        # A system folder that is not in es_systems.cfg.
        write(self.roms / "homebrew" / "Demo.rom", 20)

        # Empty system folder must not show up.
        (self.roms / "empty").mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def scan(self):
        return scanner.scan(
            roms_root=self.roms,
            es_systems_path=self.es_cfg,
            userdata=self.userdata,
        )


class ScanFilesystemTests(ScannerFixture):
    def test_counts_only_recognized_entries_and_excludes_metadata(self):
        snap = self.scan()
        by_name = {s.name: s for s in snap.systems}
        self.assertEqual(sorted(by_name), ["dreamcast", "gb", "homebrew", "snes"])
        self.assertNotIn("empty", by_name)

        snes = by_name["snes"]
        self.assertEqual(snes.display_name, "Super Nintendo")
        self.assertTrue(snes.known)
        self.assertEqual(snes.games, 2)
        self.assertEqual(snes.size_bytes, 150)
        self.assertEqual(snes.extensions, {"7z": 1, "sfc": 1})
        self.assertEqual(snes.ext_sizes, {"7z": 100, "sfc": 50})

        dc = by_name["dreamcast"]
        self.assertEqual(dc.games, 1)
        self.assertEqual(dc.size_bytes, 105)
        self.assertEqual(dc.extensions, {"gdi": 1})
        self.assertEqual(dc.ext_sizes, {"gdi": 105})

        homebrew = by_name["homebrew"]
        self.assertFalse(homebrew.known)
        self.assertEqual(homebrew.display_name, "homebrew")
        self.assertEqual(homebrew.games, 1)
        self.assertEqual(homebrew.extensions, {"rom": 1})

        self.assertGreater(snap.storage_total, 0)
        self.assertGreater(snap.storage_free, 0)

    def test_gamelist_stats_are_measured_against_roms_on_disk(self):
        write(
            self.roms / "snes" / "gamelist.xml",
            text="""<?xml version="1.0"?>
<gameList>
  <game>
    <path>./Mario.7z</path>
    <name>Mario</name>
    <image>./images/Mario.png</image>
    <desc>Plumber</desc>
  </game>
  <game>
    <path>./Zelda.sfc</path>
    <name>Zelda</name>
    <image>./images/Zelda.png</image>
    <desc></desc>
  </game>
  <game>
    <path>./Ghost.7z</path>
    <image>./images/Ghost.png</image>
    <desc>Not on disk</desc>
  </game>
</gameList>
""",
        )
        snap = self.scan()
        snes = {s.name: s for s in snap.systems}["snes"]
        self.assertEqual(snes.gamelist_entries, 3)
        self.assertEqual(snes.with_image, 2)
        self.assertEqual(snes.with_desc, 1)
        self.assertEqual(snes.unlisted, 0)
        self.assertEqual(snes.missing_image, 0)
        self.assertEqual(snes.missing_desc, 1)
        self.assertEqual(snes.ghost, 1)

    def test_gamelist_matches_folder_games_by_top_level_component(self):
        write(
            self.roms / "dreamcast" / "gamelist.xml",
            text="""<gameList>
  <game>
    <path>./FolderGame/disc.gdi</path>
    <image>./images/FolderGame.png</image>
    <desc>Folder game</desc>
  </game>
</gameList>
""",
        )
        dc = {s.name: s for s in self.scan().systems}["dreamcast"]
        self.assertEqual(dc.with_image, 1)
        self.assertEqual(dc.with_desc, 1)
        self.assertEqual(dc.unlisted, 0)

    def test_unlisted_roms_and_malformed_gamelist_produce_warning(self):
        write(
            self.roms / "snes" / "gamelist.xml",
            text="""<gameList>
  <game><path>./Mario.7z</path><image>./a.png</image><desc>x</desc></game>
</gameList>
""",
        )
        snap = self.scan()
        by_name = {s.name: s for s in snap.systems}
        snes = by_name["snes"]
        self.assertEqual(snes.unlisted, 1)  # Zelda.sfc is not in the gamelist
        self.assertEqual(snes.missing_image, 1)
        self.assertEqual(snes.missing_desc, 1)

        gb = by_name["gb"]
        self.assertEqual(gb.games, 1)
        self.assertEqual(gb.gamelist_entries, 0)
        self.assertEqual(gb.unlisted, 1)
        self.assertTrue(any("gb" in w for w in snap.warnings))

    def test_gamelist_absolute_paths_are_understood(self):
        write(
            self.roms / "snes" / "gamelist.xml",
            text=f"""<gameList>
  <game>
    <path>{self.roms / 'snes' / 'Mario.7z'}</path>
    <image>./a.png</image><desc>x</desc>
  </game>
  <game>
    <path>{self.roms / 'snes' / 'Zelda.sfc'}</path>
    <image></image><desc></desc>
  </game>
</gameList>
""",
        )
        snes = {s.name: s for s in self.scan().systems}["snes"]
        self.assertEqual(snes.unlisted, 0)
        self.assertEqual(snes.with_image, 1)
        self.assertEqual(snes.missing_image, 1)


class ScanProgressTests(ScannerFixture):
    def visible_dirs(self):
        return sorted(
            p.name
            for p in self.roms.iterdir()
            if p.is_dir() and not p.name.startswith(".")
        )

    def scan_with(self, progress):
        return scanner.scan(
            roms_root=self.roms,
            es_systems_path=self.es_cfg,
            userdata=self.userdata,
            progress=progress,
        )

    def test_progress_counts_every_scanned_directory(self):
        calls = []
        snap = self.scan_with(lambda done, total: calls.append((done, total)))
        visible = self.visible_dirs()
        # The empty folder is scanned too, even though it is left out.
        self.assertEqual(visible, ["dreamcast", "empty", "gb", "homebrew", "snes"])
        total = len(visible)
        self.assertEqual(calls[0], (0, total))
        self.assertEqual(calls[-1], (total, total))
        self.assertEqual(calls, [(done, total) for done in range(total + 1)])
        self.assertEqual(len(snap.systems), 4)

    def test_progress_callback_that_raises_does_not_break_the_scan(self):
        calls = []

        def failing(done, total):
            calls.append((done, total))
            raise RuntimeError("callback failed")

        snap = self.scan_with(failing)
        self.assertEqual(len(calls), len(self.visible_dirs()) + 1)
        self.assertEqual(
            sorted(s.name for s in snap.systems),
            ["dreamcast", "gb", "homebrew", "snes"],
        )
        self.assertTrue(any("gb" in w for w in snap.warnings))

    def test_scan_result_is_the_same_with_and_without_progress(self):
        plain = self.scan()
        tracked = self.scan_with(lambda done, total: None)
        self.assertEqual(tracked.version, plain.version)
        self.assertEqual(tracked.root, plain.root)
        self.assertEqual(tracked.systems, plain.systems)
        self.assertEqual(tracked.warnings, plain.warnings)
        self.assertEqual(tracked.storage_total, plain.storage_total)
        self.assertEqual(tracked.storage_free, plain.storage_free)


class ScanDurationTests(ScannerFixture):
    def test_scan_seconds_is_the_rounded_wall_time(self):
        clock = FakeClock([100.0, 102.3456])
        with mock.patch("roms_dashboard.scanner.time", clock):
            snap = self.scan()
        self.assertGreater(snap.scan_seconds, 0)
        self.assertEqual(snap.scan_seconds, 2.346)
        # The duration follows the injected clock, not the real one.
        slower = FakeClock([100.0, 110.0])
        with mock.patch("roms_dashboard.scanner.time", slower):
            other = self.scan()
        self.assertEqual(other.scan_seconds, 10.0)

    def test_scan_seconds_stays_within_the_measured_wall_time(self):
        started = time.monotonic()
        snap = self.scan()
        elapsed = time.monotonic() - started
        self.assertIsInstance(snap.scan_seconds, float)
        # A tiny tree can round down to 0.0, so only the bounds are checked.
        self.assertGreaterEqual(snap.scan_seconds, 0.0)
        self.assertLessEqual(snap.scan_seconds, elapsed)


class SnapshotSerializationTests(ScannerFixture):
    def test_roundtrip_json(self):
        snap = self.scan()
        restored = Snapshot.from_json(snap.to_json())
        self.assertEqual(restored.to_dict(), snap.to_dict())
        # JSON must be serializable plain data.
        json.loads(snap.to_json())

    def test_cache_without_scan_seconds_still_loads(self):
        data = self.scan().to_dict()
        del data["scan_seconds"]
        restored = Snapshot.from_dict(data)
        self.assertEqual(restored.scan_seconds, 0.0)
        self.assertEqual(
            sorted(s.name for s in restored.systems),
            ["dreamcast", "gb", "homebrew", "snes"],
        )


class AggregateTests(ScannerFixture):
    def build_snapshot(self):
        write(
            self.roms / "snes" / "gamelist.xml",
            text="""<gameList>
  <game><path>./Mario.7z</path><image>./a.png</image><desc>x</desc></game>
  <game><path>./Zelda.sfc</path><image></image><desc></desc></game>
</gameList>
""",
        )
        write(
            self.roms / "dreamcast" / "gamelist.xml",
            text="""<gameList>
  <game><path>./FolderGame/disc.gdi</path><image>./a.png</image><desc>x</desc></game>
</gameList>
""",
        )
        return self.scan()

    def test_totals(self):
        snap = self.build_snapshot()
        t = aggregate.totals(snap)
        self.assertEqual(t.games, 5)  # 2 snes + 1 dc + 1 gb + 1 homebrew
        self.assertEqual(t.systems, 4)
        self.assertEqual(t.size_bytes, 150 + 105 + 40 + 20)
        self.assertEqual(t.gamelist_entries, 3)
        self.assertEqual(t.with_image, 2)
        self.assertEqual(t.with_desc, 2)
        self.assertEqual(t.unlisted, 2)  # gb + homebrew have no gamelist
        self.assertEqual(t.missing_image, 3)
        self.assertEqual(t.ghost, 0)
        self.assertEqual(t.storage_used, t.storage_total - t.storage_free)
        self.assertAlmostEqual(
            t.coverage_image_pct, 40.0, places=1
        )
        self.assertAlmostEqual(t.storage_used_pct, 100.0 * t.storage_used / t.storage_total)

    def test_scrape_filters(self):
        snap = self.build_snapshot()
        names = lambda f: sorted(s.name for s in aggregate.filter_systems(snap.systems, f))
        self.assertEqual(names("all"), ["dreamcast", "gb", "homebrew", "snes"])
        self.assertEqual(names("complete"), ["dreamcast"])
        self.assertEqual(names("missing_image"), ["gb", "homebrew", "snes"])
        self.assertEqual(names("missing_desc"), ["gb", "homebrew", "snes"])
        self.assertEqual(names("unlisted"), ["gb", "homebrew"])

    def test_sort_and_extension_filter(self):
        snap = self.build_snapshot()
        by_games = aggregate.sort_systems(snap.systems, "games")
        self.assertEqual([s.name for s in by_games], ["snes", "dreamcast", "gb", "homebrew"])
        by_name = aggregate.sort_systems(snap.systems, "name")
        self.assertEqual([s.name for s in by_name], ["dreamcast", "gb", "homebrew", "snes"])
        by_size = aggregate.sort_systems(snap.systems, "size", ext="7z")
        self.assertEqual([s.name for s in by_size], ["snes", "dreamcast", "gb", "homebrew"])
        self.assertEqual(aggregate.system_games_for_ext(snap.systems[0], "7z"), 0)
        snes = next(s for s in snap.systems if s.name == "snes")
        self.assertEqual(aggregate.system_games_for_ext(snes, "7z"), 1)
        self.assertEqual(aggregate.system_size_for_ext(snes, "7z"), 100)

        ext_totals = aggregate.extension_summary(snap.systems)
        self.assertEqual(ext_totals[0][0], "7z")
        self.assertEqual(ext_totals[0][1], 1)
        self.assertEqual(
            dict(ext_totals),
            {"7z": 1, "sfc": 1, "gdi": 1, "zip": 1, "rom": 1},
        )

    def test_scrape_filter_with_ext_and_sort_coverage(self):
        snap = self.build_snapshot()
        filtered = aggregate.sort_systems(
            snap.systems, "coverage", filter_name="missing_image"
        )
        self.assertEqual([s.name for s in filtered], ["gb", "homebrew", "snes"])


class ScanNamesTests(ScannerFixture):
    def test_names_behind_the_coverage_counters(self):
        write(self.roms / "snes" / "Metroid.sfc", 30)
        write(
            self.roms / "snes" / "gamelist.xml",
            text=gamelist(
                game("./Mario.7z", image="./a.png", desc="Plumber"),
                game("./Zelda.sfc"),
                game("./Ghost.7z", image="./b.png", desc="Not on disk"),
                game("./Other Ghost.7z"),
            ),
        )
        snes = {s.name: s for s in self.scan().systems}["snes"]
        self.assertEqual(snes.unlisted, 1)
        self.assertEqual(snes.unlisted_names, ["Metroid.sfc"])
        # The unlisted ROM has no image or description either, so it is named
        # in both lists: every ROM behind the counter is listed.
        self.assertEqual(snes.missing_image, 2)
        self.assertEqual(snes.missing_image_names, ["Metroid.sfc", "Zelda.sfc"])
        self.assertEqual(snes.missing_desc, 2)
        self.assertEqual(snes.missing_desc_names, ["Metroid.sfc", "Zelda.sfc"])
        self.assertEqual(snes.ghost, 2)
        self.assertEqual(snes.ghost_names, ["Ghost.7z", "Other Ghost.7z"])

    def test_unlisted_roms_are_named_in_both_missing_lists(self):
        write(self.roms / "snes" / "Metroid.sfc", 30)
        write(
            self.roms / "snes" / "gamelist.xml",
            text=gamelist(
                game("./Mario.7z", image="./a.png", desc="Plumber"),
                game("./Zelda.sfc"),
            ),
        )
        # No ROM of gb reaches the gamelist, so every one of them is counted by
        # missing_image/missing_desc and must be named.
        unlisted = [f"Game {index:03d}.gb" for index in range(205)]
        for name in unlisted:
            write(self.roms / "gb" / name, 1)
        write(self.roms / "gb" / "gamelist.xml", text="<gameList/>")

        by_name = {s.name: s for s in self.scan().systems}
        snes = by_name["snes"]
        # Zelda.sfc is listed without the fields; Metroid.sfc is not listed.
        self.assertEqual(snes.with_image, 1)
        self.assertEqual(snes.with_desc, 1)
        self.assertEqual(snes.missing_image, 2)
        self.assertEqual(snes.missing_image_names, ["Metroid.sfc", "Zelda.sfc"])
        self.assertEqual(snes.missing_desc, 2)
        self.assertEqual(snes.missing_desc_names, ["Metroid.sfc", "Zelda.sfc"])

        gb = by_name["gb"]
        self.assertEqual(gb.missing_image, 206)  # Tetris.zip and the 205 new ROMs
        self.assertEqual(gb.missing_desc, 206)
        # Sorted by name, and the cap still applies.
        self.assertEqual(gb.missing_image_names, unlisted[:200])
        self.assertEqual(gb.missing_desc_names, unlisted[:200])

    def test_name_lists_are_capped_at_two_hundred(self):
        extras = [f"Extra {index:03d}.sfc" for index in range(205)]
        for name in extras:
            write(self.roms / "snes" / name, 1)
        write(
            self.roms / "snes" / "gamelist.xml",
            text=gamelist(
                game("./Mario.7z", image="./a.png", desc="x"),
                game("./Zelda.sfc", image="./b.png", desc="y"),
                *(game(f"./{name}") for name in extras),
            ),
        )
        gb_roms = [f"Game {index:03d}.gb" for index in range(205)]
        for name in gb_roms:
            write(self.roms / "gb" / name, 1)
        write(self.roms / "gb" / "gamelist.xml", text="<gameList/>")
        ghosts = [f"Ghost {index:03d}.gdi" for index in range(205)]
        write(
            self.roms / "dreamcast" / "gamelist.xml",
            text=gamelist(*(game(f"./{name}") for name in ghosts)),
        )

        by_name = {s.name: s for s in self.scan().systems}
        snes = by_name["snes"]
        self.assertEqual(snes.missing_image, 205)
        self.assertEqual(snes.missing_image_names, extras[:200])
        self.assertEqual(snes.missing_desc_names, extras[:200])
        self.assertEqual(snes.unlisted_names, [])

        gb = by_name["gb"]
        self.assertEqual(gb.unlisted, 206)  # Tetris.zip and the 205 new ROMs
        self.assertEqual(gb.unlisted_names, gb_roms[:200])

        dc = by_name["dreamcast"]
        self.assertEqual(dc.ghost, 205)
        self.assertEqual(dc.ghost_names, ghosts[:200])


class ScanUndecodableNamesTests(unittest.TestCase):
    """Names with bytes that are not valid UTF-8 must not break the snapshot.

    Python decodes such a file name with surrogate escapes, so the str holds
    lone surrogates that no UTF-8 writer (cache, report) and no terminal
    accepts. The scanner keeps the raw names for matching and stores "?" in
    place of every undecodable byte.
    """

    def setUp(self):
        if sys.getfilesystemencoding().lower() != "utf-8":
            self.skipTest("file names are not decoded as UTF-8 here")
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.userdata = self.root / "userdata"
        self.roms = self.userdata / "roms"
        (self.roms / "snes").mkdir(parents=True)
        self.es_cfg = self.root / "es_systems.cfg"
        write(self.es_cfg, text=ES_SYSTEMS)

        # snes: one ROM with an invalid byte, one with valid UTF-8, one ASCII.
        write(self.roms / "snes" / "Zelda.sfc", 50)
        write_raw(self.roms / "snes", b"Caf\xe9.sfc", 100)
        write_raw(self.roms / "snes", b"Caf\xc3\xa9.sfc", 20)

        # A system folder and an extension with an invalid byte; the system
        # is unknown, so any extension counts.
        self.raw_system = os.path.join(os.fsencode(self.roms), b"gb\xe9")
        os.mkdir(self.raw_system)
        with open(os.path.join(self.raw_system, b"Mario.sf\xe9"), "wb") as fh:
            fh.write(b"x" * 40)

    def tearDown(self):
        self._tmp.cleanup()

    def scan(self):
        return scanner.scan(
            roms_root=self.roms,
            es_systems_path=self.es_cfg,
            userdata=self.userdata,
        )

    def test_the_snapshot_json_is_encodable_as_utf8(self):
        text = self.scan().to_json()
        text.encode("utf-8")  # must not raise
        self.assertFalse(any("\ud800" <= ch <= "\udfff" for ch in text))

    def test_names_extensions_and_systems_are_safe_and_counts_unchanged(self):
        by_name = {s.name: s for s in self.scan().systems}
        self.assertEqual(sorted(by_name), ["gb?", "snes"])

        snes = by_name["snes"]
        # Sorted by the raw disk name, where the escaped byte sorts after "é";
        # the valid names are untouched.
        expected = ["Café.sfc", "Caf?.sfc", "Zelda.sfc"]
        self.assertEqual(snes.unlisted_names, expected)
        self.assertEqual(snes.missing_image_names, expected)
        self.assertEqual(snes.missing_desc_names, expected)
        self.assertEqual(snes.extensions, {"sfc": 3})
        self.assertEqual(snes.ext_sizes, {"sfc": 170})
        # The duplicate key still comes from the raw name: the two "Caf" ROMs
        # are not duplicates of each other.
        self.assertEqual(snes.duplicate_groups, [])
        self.assertEqual(snes.games, 3)
        self.assertEqual(snes.size_bytes, 170)
        self.assertEqual(snes.unlisted, 3)
        self.assertEqual(snes.missing_image, 3)
        self.assertEqual(snes.missing_desc, 3)

        gb = by_name["gb?"]
        self.assertEqual(gb.name, "gb?")
        self.assertEqual(gb.display_name, "gb?")
        self.assertFalse(gb.known)
        self.assertEqual(gb.games, 1)
        self.assertEqual(gb.size_bytes, 40)
        self.assertEqual(gb.extensions, {"sf?": 1})
        self.assertEqual(gb.ext_sizes, {"sf?": 40})
        self.assertEqual(gb.unlisted_names, ["Mario.sf?"])

    def test_a_warning_that_embeds_a_raw_file_name_is_safe(self):
        real_scandir = os.scandir

        def scandir(path):
            if os.fsencode(path) == self.raw_system:
                raise PermissionError(13, "Permission denied", path)
            return real_scandir(path)

        with mock.patch("roms_dashboard.scanner.os.scandir", scandir):
            snap = self.scan()
        self.assertEqual(len(snap.warnings), 1)
        self.assertIn("gb?: could not read directory", snap.warnings[0])
        snap.warnings[0].encode("utf-8")  # must not raise

    def test_a_root_with_an_undecodable_name_is_stored_safe(self):
        raw_root = os.path.join(os.fsencode(self.root), b"roms\xe9")
        os.mkdir(raw_root)
        os.mkdir(os.path.join(raw_root, b"snes"))
        with open(os.path.join(raw_root, b"snes", b"Zelda.sfc"), "wb") as fh:
            fh.write(b"x" * 50)

        snap = scanner.scan(
            roms_root=os.fsdecode(raw_root),
            es_systems_path=self.es_cfg,
            userdata=self.userdata,
        )
        text = snap.to_json()
        text.encode("utf-8")  # must not raise
        self.assertFalse(any("\ud800" <= ch <= "\udfff" for ch in snap.root))
        self.assertTrue(snap.root.endswith("roms?"))
        # The scan still read the directory behind the raw name.
        self.assertEqual([s.name for s in snap.systems], ["snes"])
        self.assertEqual(snap.systems[0].games, 1)


class ScanDuplicateTests(ScannerFixture):
    def systems(self):
        return {s.name: s for s in self.scan().systems}

    def test_region_tags_case_and_punctuation_are_ignored(self):
        write(self.roms / "snes" / "Game (USA).sfc", 10)
        write(self.roms / "snes" / "game (Europe) [!].smc", 20)
        write(self.roms / "snes" / "G-a-m-e.7z", 30)
        snes = self.systems()["snes"]
        self.assertEqual(
            snes.duplicate_groups,
            [["G-a-m-e.7z", "game (Europe) [!].smc", "Game (USA).sfc"]],
        )
        self.assertEqual(snes.duplicate_files, 2)
        self.assertEqual(snes.duplicate_bytes, 30)

    def test_disc_and_disk_groups_are_kept(self):
        write(self.roms / "snes" / "Game (Disc 1).sfc", 30)
        write(self.roms / "snes" / "Game (DISC 1).smc", 20)
        write(self.roms / "snes" / "game (disc 1).7z", 10)
        write(self.roms / "snes" / "Game [Disk 1].sfc", 10)
        write(self.roms / "snes" / "Game [Disk 2].sfc", 10)
        snes = self.systems()["snes"]
        # The discs of a game are different games; the three copies of disc 1 are not.
        self.assertEqual(
            snes.duplicate_groups,
            [["Game (Disc 1).sfc", "Game (DISC 1).smc", "game (disc 1).7z"]],
        )
        self.assertEqual(snes.duplicate_files, 2)

    def test_files_lose_their_extension_but_folders_keep_their_name(self):
        write(self.roms / "snes" / "Game.sfc", 10)
        write(self.roms / "snes" / "Game.7z", 20)
        write(self.roms / "dreamcast" / "FolderGame.gdi", 10)
        write(self.roms / "dreamcast" / "Dotted.gdi" / "disc.gdi", 5)
        write(self.roms / "dreamcast" / "Dotted.cue", 5)
        by_name = self.systems()
        # Two files of one game, whatever their extension.
        self.assertEqual(by_name["snes"].duplicate_groups, [["Game.7z", "Game.sfc"]])
        # The folder "Dotted.gdi" keeps its extension: it is not "Dotted.cue".
        self.assertEqual(
            by_name["dreamcast"].duplicate_groups, [["FolderGame", "FolderGame.gdi"]]
        )
        self.assertEqual(by_name["dreamcast"].duplicate_files, 1)

    def test_entries_without_a_usable_key_are_ignored(self):
        write(self.roms / "snes" / "(USA).sfc", 10)
        write(self.roms / "snes" / "(Japan).sfc", 10)
        snes = self.systems()["snes"]
        self.assertEqual(snes.duplicate_files, 0)
        self.assertEqual(snes.duplicate_groups, [])

    def test_duplicate_files_and_bytes_with_three_sizes(self):
        write(self.roms / "snes" / "Game.sfc", 100)
        write(self.roms / "snes" / "Game (USA).7z", 50)
        write(self.roms / "snes" / "Game (Europe).smc", 20)
        snes = self.systems()["snes"]
        self.assertEqual(snes.duplicate_files, 2)
        self.assertEqual(snes.duplicate_bytes, 70)  # 170 bytes minus the largest
        self.assertEqual(
            snes.duplicate_groups,
            [["Game.sfc", "Game (USA).7z", "Game (Europe).smc"]],
        )

    def test_groups_are_ordered_and_capped(self):
        for index in range(9):
            write(self.roms / "snes" / f"Aaa ({index}).sfc", 10)
        write(self.roms / "snes" / "Bbb.sfc", 100)
        write(self.roms / "snes" / "Bbb (USA).sfc", 100)
        write(self.roms / "snes" / "Ccc.sfc", 1)
        write(self.roms / "snes" / "Ccc (USA).sfc", 1)
        snes = self.systems()["snes"]
        self.assertEqual(snes.duplicate_files, 10)
        self.assertEqual(snes.duplicate_bytes, 181)
        # Largest redundant bytes first; eight names at most inside a group.
        self.assertEqual(
            snes.duplicate_groups,
            [
                ["Bbb (USA).sfc", "Bbb.sfc"],
                [f"Aaa ({index}).sfc" for index in range(8)],
                ["Ccc (USA).sfc", "Ccc.sfc"],
            ],
        )

    def test_stored_groups_are_capped_at_two_hundred(self):
        for index in range(205):
            write(self.roms / "snes" / f"Game {index:03d}.sfc", 1)
            write(self.roms / "snes" / f"Game {index:03d} (USA).sfc", 1)
        snes = self.systems()["snes"]
        self.assertEqual(snes.duplicate_files, 205)
        self.assertEqual(snes.duplicate_bytes, 205)
        self.assertEqual(len(snes.duplicate_groups), 200)


class ScanProfileTests(ScannerFixture):
    def snes(self):
        return {s.name: s for s in self.scan().systems}["snes"]

    def test_genres_are_split_and_counted_once_per_rom(self):
        write(self.roms / "snes" / "Metroid.sfc", 30)
        write(self.roms / "snes" / "NoGenre.sfc", 30)
        write(
            self.roms / "snes" / "gamelist.xml",
            text=gamelist(
                game("./Mario.7z", genre="Action / Adventure"),
                game("./Zelda.sfc", genre="Action, RPG"),
                game("./Metroid.sfc", genre=" Action  /  Action , Platformer "),
                game("./NoGenre.sfc", genre=" / , "),
            ),
        )
        snes = self.snes()
        self.assertEqual(snes.with_genre, 3)
        self.assertEqual(
            snes.genres, {"Action": 3, "Adventure": 1, "RPG": 1, "Platformer": 1}
        )

    def test_release_years(self):
        for name in ("Metroid.sfc", "Other.sfc", "Third.sfc", "Fourth.sfc"):
            write(self.roms / "snes" / name, 30)
        write(
            self.roms / "snes" / "gamelist.xml",
            text=gamelist(
                game("./Mario.7z", releasedate="19940115T000000"),
                game("./Zelda.sfc", releasedate="1998"),
                game("./Metroid.sfc", releasedate="19"),
                game("./Other.sfc", releasedate="18991231T000000"),
                game("./Third.sfc", releasedate="2101"),
                game("./Fourth.sfc", releasedate="someday"),
            ),
        )
        snes = self.snes()
        self.assertEqual(snes.with_year, 2)
        self.assertEqual(snes.years, {"1994": 1, "1998": 1})


class ScanPlayTests(ScannerFixture):
    def test_playcount_gametime_lastplayed_and_favorite(self):
        write(self.roms / "snes" / "Metroid.sfc", 30)
        write(self.roms / "snes" / "Kirby.sfc", 30)
        write(
            self.roms / "snes" / "gamelist.xml",
            text=gamelist(
                game(
                    "./Mario.7z",
                    playcount="3",
                    gametime="7200",
                    lastplayed="20240115T103000",
                    favorite="true",
                ),
                game(
                    "./Zelda.sfc",
                    playcount="many",
                    gametime="-5",
                    lastplayed="",
                    favorite="no",
                ),
                game(
                    "./Metroid.sfc",
                    playcount="0",
                    gametime="60",
                    lastplayed="2024",
                    favorite=" YES ",
                ),
                game(
                    "./Kirby.sfc",
                    playcount="2",
                    gametime="0",
                    lastplayed="20231201T000000",
                    favorite="1",
                ),
            ),
        )
        snes = {s.name: s for s in self.scan().systems}["snes"]
        self.assertEqual(snes.played, 2)  # Mario and Kirby
        self.assertEqual(snes.play_seconds, 7260)
        self.assertEqual(snes.favorites, 3)
        self.assertEqual(
            snes.most_played,
            [
                PlayedGame("Mario", 3, 7200, "2024-01-15"),
                PlayedGame("Metroid", 0, 60, ""),
                PlayedGame("Kirby", 2, 0, "2023-12-01"),
            ],
        )

    def test_most_played_order_and_cap(self):
        entries = [
            ("Top.sfc", 9999, 1),
            ("Alpha.sfc", 600, 1),
            ("Beta.sfc", 600, 2),
            ("Gamma.sfc", 600, 2),
            ("Delta.sfc", 0, 5),
            ("Idle.sfc", 0, 0),
            *[(f"Fill {index}.sfc", 100 * index, 0) for index in range(1, 8)],
        ]
        games = []
        for name, gametime, playcount in entries:
            write(self.roms / "snes" / name, 10)
            fields = {"gametime": str(gametime), "playcount": str(playcount)}
            if name == "Top.sfc":
                fields["name"] = "Top Game"
            games.append(game(f"./{name}", **fields))
        write(self.roms / "snes" / "gamelist.xml", text=gamelist(*games))

        snes = {s.name: s for s in self.scan().systems}["snes"]
        # gametime desc, playcount desc, name asc; "Delta" and "Fill 1"
        # fall off the top ten. The four games at 600 s are told apart by
        # their play count, then by their name.
        self.assertEqual(
            [played.name for played in snes.most_played],
            [
                "Top Game",
                "Fill 7",
                "Beta",
                "Gamma",
                "Alpha",
                "Fill 6",
                "Fill 5",
                "Fill 4",
                "Fill 3",
                "Fill 2",
            ],
        )

    def test_folder_with_several_entries_counts_once(self):
        write(
            self.roms / "dreamcast" / "gamelist.xml",
            text=gamelist(
                game(
                    "./FolderGame/disc.gdi",
                    image="./a.png",
                    genre="Action",
                    playcount="1",
                    gametime="60",
                ),
                game(
                    "./FolderGame/track01.bin",
                    desc="second entry",
                    genre="RPG",
                    playcount="5",
                    gametime="600",
                    favorite="true",
                ),
            ),
        )
        dc = {s.name: s for s in self.scan().systems}["dreamcast"]
        self.assertEqual(dc.games, 1)
        self.assertEqual(dc.gamelist_entries, 2)
        # Coverage is true when any entry of the disk name has the field.
        self.assertEqual(dc.with_image, 1)
        self.assertEqual(dc.with_desc, 1)
        self.assertEqual(dc.missing_image_names, [])
        self.assertEqual(dc.missing_desc_names, [])
        self.assertEqual(dc.unlisted_names, [])
        # Per-ROM data comes from the first entry only.
        self.assertEqual(dc.genres, {"Action": 1})
        self.assertEqual(dc.with_genre, 1)
        self.assertEqual(dc.played, 1)
        self.assertEqual(dc.play_seconds, 60)
        self.assertEqual(dc.favorites, 0)
        self.assertEqual(dc.most_played, [PlayedGame("FolderGame", 1, 60, "")])


class SnapshotModelTests(ScannerFixture):
    def test_old_snapshot_dict_without_the_new_fields_loads_with_defaults(self):
        data = self.scan().to_dict()
        data["version"] = 1
        new_fields = (
            "unlisted_names",
            "missing_image_names",
            "missing_desc_names",
            "ghost_names",
            "duplicate_groups",
            "duplicate_files",
            "duplicate_bytes",
            "genres",
            "years",
            "with_genre",
            "with_year",
            "played",
            "play_seconds",
            "favorites",
            "most_played",
        )
        for system in data["systems"]:
            for key in new_fields:
                del system[key]

        restored = Snapshot.from_dict(data)
        self.assertEqual(restored.version, 1)
        self.assertEqual(
            sorted(s.name for s in restored.systems),
            ["dreamcast", "gb", "homebrew", "snes"],
        )
        for system in restored.systems:
            self.assertEqual(system.unlisted_names, [])
            self.assertEqual(system.missing_image_names, [])
            self.assertEqual(system.missing_desc_names, [])
            self.assertEqual(system.ghost_names, [])
            self.assertEqual(system.duplicate_groups, [])
            self.assertEqual(system.duplicate_files, 0)
            self.assertEqual(system.duplicate_bytes, 0)
            self.assertEqual(system.genres, {})
            self.assertEqual(system.years, {})
            self.assertEqual(system.with_genre, 0)
            self.assertEqual(system.with_year, 0)
            self.assertEqual(system.played, 0)
            self.assertEqual(system.play_seconds, 0)
            self.assertEqual(system.favorites, 0)
            self.assertEqual(system.most_played, [])

    def test_played_games_tolerate_unknown_and_missing_keys(self):
        data = self.scan().to_dict()
        data["systems"][0]["most_played"] = [
            {"name": "Known", "gametime": 5, "unknown": "x"},
            {"name": "Bare"},
        ]
        restored = Snapshot.from_dict(data)
        self.assertEqual(
            restored.systems[0].most_played,
            [PlayedGame("Known", gametime=5), PlayedGame("Bare")],
        )

    def test_roundtrip_rebuilds_played_games(self):
        write(
            self.roms / "snes" / "gamelist.xml",
            text=gamelist(
                game(
                    "./Mario.7z",
                    name="Super Mario",
                    playcount="2",
                    gametime="120",
                    lastplayed="20240115T103000",
                )
            ),
        )
        snap = self.scan()
        restored = Snapshot.from_json(snap.to_json())
        snes = next(s for s in restored.systems if s.name == "snes")
        self.assertEqual(
            snes.most_played, [PlayedGame("Super Mario", 2, 120, "2024-01-15")]
        )
        self.assertIsInstance(snes.most_played[0], PlayedGame)
        self.assertEqual(restored.to_dict(), snap.to_dict())


if __name__ == "__main__":
    unittest.main()
