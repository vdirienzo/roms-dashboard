from __future__ import annotations

import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from roms_dashboard import aggregate, scanner
from roms_dashboard.model import Snapshot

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
        self.assertEqual(clock.calls, 2)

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


if __name__ == "__main__":
    unittest.main()
