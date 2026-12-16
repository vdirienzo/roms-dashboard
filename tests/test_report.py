import os
import tempfile
import time
import unittest
from unittest import mock

from roms_dashboard import report
from roms_dashboard.model import PlayedGame, Snapshot, SystemStats
from roms_dashboard.report import build_report, default_report_path, write_report
from roms_dashboard.settings import default_settings_path

# A fixed local time, so the "Generated" line is the same in every time zone.
STAMP = time.mktime((2024, 5, 6, 7, 8, 0, 0, 0, -1))


def make_system(
    name,
    display_name=None,
    games=0,
    size_bytes=0,
    known=True,
    unlisted=0,
    ghost=0,
    missing_image=0,
    missing_desc=0,
    duplicate_files=None,
    duplicate_bytes=0,
    **fields,
):
    """A SystemStats whose per-ROM lists are filled in from its counters.

    Every list can be overridden through fields (unlisted_names, ghost_names,
    missing_image_names, missing_desc_names, duplicate_groups, most_played).
    """
    def default_names(prefix, count):
        return [f"{prefix}-{index}.rom" for index in range(count)]

    groups = fields.pop("duplicate_groups", [])
    if duplicate_files is None:
        duplicate_files = sum(len(group) - 1 for group in groups)
    values = dict(
        name=name,
        display_name=display_name or name,
        known=known,
        games=games,
        size_bytes=size_bytes,
        gamelist_entries=games - unlisted,
        with_image=games - missing_image,
        with_desc=games - missing_desc,
        unlisted=unlisted,
        ghost=ghost,
        missing_image=missing_image,
        missing_desc=missing_desc,
        unlisted_names=default_names("unlisted", unlisted),
        ghost_names=default_names("ghost", ghost),
        missing_image_names=default_names("noimage", missing_image),
        missing_desc_names=default_names("nodesc", missing_desc),
        duplicate_groups=groups,
        duplicate_files=duplicate_files,
        duplicate_bytes=duplicate_bytes,
    )
    values.update(fields)
    return SystemStats(**values)


def make_snapshot(systems, **fields):
    fields.setdefault("generated_at", STAMP)
    fields.setdefault("root", "/userdata/roms")
    return Snapshot(systems=list(systems), **fields)


def section(text, title):
    """The lines of the block that starts with title, up to the blank line."""
    lines = text.split("\n")
    start = lines.index(title)
    end = start + 1
    while end < len(lines) and lines[end] != "":
        end += 1
    return lines[start:end]


def rich_snapshot():
    """A snapshot that exercises every section of the report."""
    return make_snapshot(
        [
            make_system(
                "snes",
                "Super Nintendo",
                games=10,
                size_bytes=3 * 1024**3,
                unlisted=5,
                unlisted_names=["a.sfc", "b.sfc"],
                ghost=1,
                ghost_names=["ghost.sfc"],
                missing_image=2,
                missing_image_names=["noimage-0.rom", "noimage-1.rom"],
                missing_desc=3,
                duplicate_groups=[["x.zip", "x (2).zip"]],
                duplicate_files=2,
                duplicate_bytes=1024**2,
                most_played=[
                    PlayedGame("Game A", 12, 3 * 3600 + 5 * 60, "2024-01-02"),
                    PlayedGame("Game B", 1, 45, ""),
                ],
            ),
            make_system("gb", "Game Boy", games=2, size_bytes=1024**2, known=False),
        ],
        storage_total=100 * 1024**3,
        storage_free=25 * 1024**3,
        warnings=["first warning", "second warning"],
    )


class HeaderTests(unittest.TestCase):
    def test_title_generated_line_and_root(self):
        text = build_report(
            make_snapshot([make_system("snes", "Super Nintendo", games=1)])
        )
        lines = text.split("\n")
        self.assertEqual(lines[0], "ROMs Dashboard report")
        self.assertEqual(lines[1], "Generated: 2024-05-06 07:08")
        self.assertEqual(lines[2], "/userdata/roms")


class SummaryTests(unittest.TestCase):
    def test_summary_figures(self):
        snapshot = make_snapshot(
            [
                make_system(
                    "snes",
                    "Super Nintendo",
                    games=600,
                    size_bytes=2 * 1024**3,
                    unlisted=5,
                    missing_image=150,
                    missing_desc=100,
                ),
                make_system(
                    "gb",
                    "Game Boy",
                    games=400,
                    size_bytes=1024**3 + 512 * 1024**2,
                    unlisted=5,
                ),
            ],
            storage_total=100 * 1024**3,
            storage_free=25 * 1024**3,
        )
        self.assertEqual(
            section(build_report(snapshot), "Summary"),
            [
                "Summary",
                "  ROMs: 1,000",
                "  Systems: 2",
                "  ROM size: 3.5 GB",
                "  Free space: 25.0 GB (25% of 100.0 GB)",
                "  With image: 85%",
                "  With description: 90%",
                "  Gamelist: 990 · Unlisted: 10",
            ],
        )

    def test_storage_figures(self):
        snapshot = make_snapshot(
            [make_system("snes", "Super Nintendo", games=1)],
            storage_total=100 * 1024**3,
            storage_free=25 * 1024**3,
        )
        block = section(build_report(snapshot), "Storage on /userdata")
        self.assertEqual(block[0], "Storage on /userdata")
        self.assertEqual(block[1], "Used 75.0 GB")
        # The free figure must be visible on the line.
        self.assertIn("25.0 GB", block[2])
        self.assertIn("Free", block[2])


class SystemsTableTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = make_snapshot(
            [
                make_system(
                    "gb",
                    "Game Boy",
                    games=2,
                    size_bytes=1024**2,
                    missing_desc=1,
                ),
                make_system(
                    "snes",
                    "Super Nintendo",
                    games=5,
                    size_bytes=3 * 1024**3,
                    missing_image=1,
                    missing_desc=3,
                ),
            ]
        )
        self.block = section(build_report(self.snapshot), "Systems")

    def test_header_row(self):
        self.assertEqual(self.block[0], "Systems")
        self.assertEqual(
            self.block[1].split(),
            ["SYSTEM", "ROMs", "Size", "Image", "Description"],
        )

    def test_rows_follow_the_games_order(self):
        # sort_systems(..., "games"): most ROMs first.
        self.assertTrue(self.block[2].startswith("Super Nintendo"))
        self.assertTrue(self.block[3].startswith("Game Boy"))
        self.assertEqual(len(self.block), 4)

    def test_columns_are_aligned_by_character_count(self):
        table = self.block[1:]
        self.assertEqual(len({len(line) for line in table}), 1)
        self.assertEqual(
            self.block[2],
            "Super Nintendo     5  3.0 GB    80%          40%",
        )
        self.assertEqual(
            self.block[3],
            "Game Boy           2  1.0 MB   100%          50%",
        )

    def test_percentages_come_from_the_system(self):
        self.assertEqual(self.block[2].split()[-2:], ["80%", "40%"])
        self.assertEqual(self.block[3].split()[-2:], ["100%", "50%"])


class HealthTests(unittest.TestCase):
    def test_names_and_the_more_line(self):
        snapshot = make_snapshot(
            [
                make_system(
                    "snes",
                    "Super Nintendo",
                    games=10,
                    unlisted=5,
                    unlisted_names=["a.sfc", "b.sfc"],
                )
            ]
        )
        self.assertEqual(
            section(build_report(snapshot), "Health"),
            [
                "Health",
                "Unlisted ROMs: 5",
                "  Super Nintendo: 5",
                "    a.sfc",
                "    b.sfc",
                "    … and 3 more",
            ],
        )

    def test_no_more_line_when_every_name_is_listed(self):
        snapshot = make_snapshot(
            [
                make_system(
                    "snes",
                    "Super Nintendo",
                    games=10,
                    ghost=2,
                    ghost_names=["g1.sfc", "g2.sfc"],
                )
            ]
        )
        self.assertEqual(
            section(build_report(snapshot), "Health"),
            [
                "Health",
                "Ghost entries: 2",
                "  Super Nintendo: 2",
                "    g1.sfc",
                "    g2.sfc",
            ],
        )

    def test_missing_image_and_description_names(self):
        snapshot = make_snapshot(
            [
                make_system(
                    "snes",
                    "Super Nintendo",
                    games=10,
                    missing_image=1,
                    missing_image_names=["no-image.sfc"],
                    missing_desc=2,
                    missing_desc_names=["d1.sfc", "d2.sfc"],
                )
            ]
        )
        self.assertEqual(
            section(build_report(snapshot), "Health"),
            [
                "Health",
                "Missing images: 1",
                "  Super Nintendo: 1",
                "    no-image.sfc",
                "Missing descriptions: 2",
                "  Super Nintendo: 2",
                "    d1.sfc",
                "    d2.sfc",
            ],
        )

    def test_duplicates_groups_recoverable_size_and_more(self):
        snapshot = make_snapshot(
            [
                make_system(
                    "snes",
                    "Super Nintendo",
                    games=10,
                    duplicate_groups=[
                        ["x.zip", "x (2).zip", "x (3).zip"],
                        [f"g{index}.zip" for index in range(8)],
                    ],
                    duplicate_files=12,
                    duplicate_bytes=5 * 1024**2,
                )
            ]
        )
        self.assertEqual(
            section(build_report(snapshot), "Health"),
            [
                "Health",
                "Duplicate ROMs: 12 (Recoverable: 5.0 MB)",
                "  Super Nintendo: 12",
                "    x.zip + x (2).zip + x (3).zip",
                "    g0.zip + g1.zip + g2.zip + g3.zip + g4.zip + g5.zip + g6.zip + g7.zip…",
                "    … and 3 more",
            ],
        )

    def test_duplicates_without_hidden_files(self):
        snapshot = make_snapshot(
            [
                make_system(
                    "snes",
                    "Super Nintendo",
                    games=10,
                    duplicate_groups=[["x.zip", "x (2).zip"]],
                    duplicate_bytes=1024,
                )
            ]
        )
        block = section(build_report(snapshot), "Health")
        self.assertEqual(block[1], "Duplicate ROMs: 1 (Recoverable: 1.0 KB)")
        self.assertEqual(block[2], "  Super Nintendo: 1")
        self.assertEqual(block[3], "    x.zip + x (2).zip")
        self.assertEqual(len(block), 4)

    def test_warning_lines(self):
        snapshot = make_snapshot(
            [make_system("snes", "Super Nintendo", games=1)],
            warnings=["first warning", "second warning"],
        )
        self.assertEqual(
            section(build_report(snapshot), "Health"),
            [
                "Health",
                "Scanner warnings: 2",
                "    first warning",
                "    second warning",
            ],
        )

    def test_unconfigured_rows(self):
        snapshot = make_snapshot(
            [
                make_system("gb", "Game Boy", games=4, known=False),
                make_system("snes", "Super Nintendo", games=7),
            ]
        )
        self.assertEqual(
            section(build_report(snapshot), "Health"),
            ["Health", "Not configured: 1", "  Game Boy: 4"],
        )

    def test_every_system_behind_a_finding_is_listed(self):
        snapshot = make_snapshot(
            [
                make_system(
                    f"sys{index:02d}",
                    f"System {index:02d}",
                    games=20,
                    unlisted=12 - index,
                    unlisted_names=[
                        f"unlisted-{index}-a.rom",
                        f"unlisted-{index}-b.rom",
                    ],
                )
                for index in range(10)
            ]
        )
        expected = ["Health", "Unlisted ROMs: 75"]
        for index in range(10):
            expected.append(f"  System {index:02d}: {12 - index}")
            expected.append(f"    unlisted-{index}-a.rom")
            expected.append(f"    unlisted-{index}-b.rom")
            expected.append(f"    … and {10 - index} more")
        self.assertEqual(section(build_report(snapshot), "Health"), expected)

    def test_every_unconfigured_folder_is_listed(self):
        snapshot = make_snapshot(
            [
                make_system(
                    f"extra{index:02d}",
                    f"Extra {index:02d}",
                    games=20 - index,
                    known=False,
                )
                for index in range(13)
            ]
        )
        expected = ["Health", "Not configured: 13"]
        expected.extend(f"  Extra {index:02d}: {20 - index}" for index in range(13))
        self.assertEqual(section(build_report(snapshot), "Health"), expected)

    def test_same_display_name_and_count_keep_their_own_names(self):
        snapshot = make_snapshot(
            [
                make_system(
                    "snes-a",
                    "Super Nintendo",
                    games=4,
                    ghost=2,
                    ghost_names=["a1.sfc", "a2.sfc"],
                ),
                make_system(
                    "snes-b",
                    "Super Nintendo",
                    games=4,
                    ghost=2,
                    ghost_names=["b1.sfc", "b2.sfc"],
                ),
            ]
        )
        self.assertEqual(
            section(build_report(snapshot), "Health"),
            [
                "Health",
                "Ghost entries: 4",
                "  Super Nintendo: 2",
                "    a1.sfc",
                "    a2.sfc",
                "  Super Nintendo: 2",
                "    b1.sfc",
                "    b2.sfc",
            ],
        )

    def test_low_space_is_a_percentage(self):
        snapshot = make_snapshot(
            [make_system("snes", "Super Nintendo", games=1)],
            storage_total=1000,
            storage_free=50,
        )
        self.assertEqual(
            section(build_report(snapshot), "Health"),
            ["Health", "Low free space: 95%"],
        )

    def test_health_none_without_findings(self):
        snapshot = make_snapshot([make_system("snes", "Super Nintendo", games=2)])
        self.assertEqual(
            section(build_report(snapshot), "Health"),
            ["Health", "No issues found"],
        )


class MostPlayedTests(unittest.TestCase):
    def test_time_plays_and_last_played(self):
        snapshot = make_snapshot(
            [
                make_system(
                    "snes",
                    "Super Nintendo",
                    games=2,
                    most_played=[
                        PlayedGame("Game B", 1, 45, ""),
                        PlayedGame("Game A", 12, 3 * 3600 + 5 * 60, "2024-01-02"),
                    ],
                )
            ]
        )
        self.assertEqual(
            section(build_report(snapshot), "Most played"),
            [
                "Most played",
                "1. Game A (Super Nintendo) — 3 h 05 min, 12 plays, last 2024-01-02",
                "2. Game B (Super Nintendo) — 45 s, 1 plays",
            ],
        )

    def test_no_section_when_nobody_played(self):
        snapshot = make_snapshot([make_system("snes", "Super Nintendo", games=2)])
        text = build_report(snapshot)
        self.assertNotIn("Most played", text)
        self.assertNotIn("1. ", text)


class LanguageTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = make_snapshot(
            [
                make_system(
                    "snes",
                    "Super Nintendo",
                    games=1234,
                    unlisted=3,
                    unlisted_names=["a.sfc"],
                    most_played=[PlayedGame("Game A", 2, 120, "2024-01-02")],
                )
            ]
        )
        self.text = build_report(self.snapshot, "es")

    def test_spanish_labels(self):
        self.assertIn("Informe de ROMs Dashboard", self.text)
        self.assertIn("Generado: 2024-05-06 07:08", self.text)
        self.assertIn("Resumen", self.text)
        self.assertIn("Sistemas", self.text)
        self.assertIn("SISTEMA", self.text)
        self.assertIn("Tamaño", self.text)
        self.assertIn("Descripción", self.text)
        self.assertIn("Salud", self.text)
        self.assertIn("ROMs no listados: 3", self.text)
        self.assertIn("… y 2 más", self.text)
        self.assertIn("Más jugados", self.text)
        self.assertIn("2 partidas", self.text)
        self.assertIn("última 2024-01-02", self.text)

    def test_spanish_numbers(self):
        self.assertIn("  ROMs: 1.234", self.text)

    def test_no_english_title(self):
        self.assertNotIn("ROMs Dashboard report", self.text)


class TextShapeTests(unittest.TestCase):
    def setUp(self):
        self.text = build_report(rich_snapshot())

    def test_ends_with_exactly_one_newline(self):
        self.assertTrue(self.text.endswith("\n"))
        self.assertFalse(self.text.endswith("\n\n"))

    def test_line_endings_are_newlines_only(self):
        self.assertNotIn("\r", self.text)

    def test_no_line_has_trailing_spaces(self):
        for line in self.text.split("\n"):
            self.assertEqual(line, line.rstrip())

    def test_sections_are_separated_by_one_blank_line(self):
        self.assertNotIn("\n\n\n", self.text)

    def test_names_are_never_cut(self):
        long_name = "A very long ROM name that must never be cut.zip"
        snapshot = make_snapshot(
            [
                make_system(
                    "snes",
                    "Super Nintendo",
                    games=3,
                    unlisted=1,
                    unlisted_names=[long_name],
                )
            ]
        )
        self.assertIn("    " + long_name, build_report(snapshot))

    def test_the_report_is_utf8(self):
        self.assertIn("·", self.text)
        self.assertIn("…", self.text)


class WriteReportTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = rich_snapshot()

    def test_writes_the_file_and_leaves_no_temporary_file(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "report.txt")
            write_report(path, self.snapshot)
            self.assertEqual(os.listdir(td), ["report.txt"])
            with open(path, "r", encoding="utf-8") as fh:
                self.assertEqual(fh.read(), build_report(self.snapshot))

    def test_replaces_an_existing_file(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "report.txt")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("old content")
            write_report(path, self.snapshot)
            with open(path, "r", encoding="utf-8") as fh:
                self.assertEqual(fh.read(), build_report(self.snapshot))
            self.assertEqual(os.listdir(td), ["report.txt"])

    def test_creates_a_missing_directory(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "sub", "deep", "report.txt")
            write_report(path, self.snapshot)
            self.assertTrue(os.path.isfile(path))

    def test_directory_path_raises_and_leaves_no_temporary_file(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "report.txt")
            os.mkdir(path)
            with self.assertRaises(OSError):
                write_report(path, self.snapshot)
            self.assertEqual(os.listdir(td), ["report.txt"])

    def test_temporary_file_is_a_txt_next_to_the_target(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "report.txt")
            seen = []
            real_replace = os.replace

            def spy(source, target):
                seen.append(source)
                return real_replace(source, target)

            with mock.patch("roms_dashboard.atomic.os.replace", spy):
                write_report(path, self.snapshot)
            self.assertEqual(len(seen), 1)
            self.assertEqual(os.path.dirname(seen[0]), td)
            self.assertTrue(os.path.basename(seen[0]).startswith(".report-"))
            self.assertTrue(seen[0].endswith(".txt"))

    def test_the_language_reaches_the_file(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "report.txt")
            write_report(path, self.snapshot, "es")
            with open(path, "r", encoding="utf-8") as fh:
                self.assertIn("Informe de ROMs Dashboard", fh.read())


class DefaultPathTests(unittest.TestCase):
    def test_path_is_report_txt_in_the_settings_folder(self):
        with tempfile.TemporaryDirectory() as td:
            settings = os.path.join(td, "settings.json")
            with mock.patch.dict(
                os.environ, {"ROM_DASHBOARD_SETTINGS": settings}
            ):
                path = default_report_path()
            self.assertEqual(path, os.path.join(td, "report.txt"))
            self.assertEqual(os.path.basename(path), report.REPORT_NAME)
            self.assertEqual(os.path.dirname(path), os.path.dirname(settings))

    def test_path_is_next_to_the_application_by_default(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            path = default_report_path()
            settings_path = default_settings_path()
        self.assertEqual(os.path.dirname(path), os.path.dirname(settings_path))
        self.assertEqual(os.path.basename(path), "report.txt")


if __name__ == "__main__":
    unittest.main()
