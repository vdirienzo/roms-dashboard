import unittest

from roms_dashboard import aggregate
from roms_dashboard.model import Snapshot, SystemStats


def make_system(name, display_name=None, games=0, size_bytes=0, **fields):
    return SystemStats(
        name=name,
        display_name=display_name or name,
        games=games,
        size_bytes=size_bytes,
        **fields,
    )


class DeltaTests(unittest.TestCase):
    def setUp(self):
        self.old = Snapshot(
            systems=[
                make_system(
                    "snes",
                    "Super Nintendo",
                    games=2,
                    size_bytes=100,
                    with_image=1,
                    with_desc=0,
                )
            ],
            storage_total=1000,
            storage_free=500,
        )
        self.new = Snapshot(
            systems=[
                make_system(
                    "snes",
                    "Super Nintendo",
                    games=4,
                    size_bytes=300,
                    with_image=3,
                    with_desc=2,
                ),
                make_system(
                    "gb", "Game Boy", games=1, size_bytes=50, with_image=1, with_desc=1
                ),
            ],
            storage_total=1000,
            storage_free=200,
        )

    def test_growth_is_reported_as_a_positive_difference(self):
        d = aggregate.delta(self.old, self.new)
        self.assertEqual(d.games, 3)
        self.assertEqual(d.systems, 1)
        self.assertEqual(d.size_bytes, 250)
        self.assertAlmostEqual(d.coverage_image_pct, 30.0)
        self.assertAlmostEqual(d.coverage_desc_pct, 60.0)
        # Less free space is a negative change.
        self.assertEqual(d.storage_free, -300)

    def test_shrink_is_reported_as_a_negative_difference(self):
        d = aggregate.delta(self.new, self.old)
        self.assertEqual(d.games, -3)
        self.assertEqual(d.systems, -1)
        self.assertEqual(d.size_bytes, -250)
        self.assertAlmostEqual(d.coverage_image_pct, -30.0)
        self.assertAlmostEqual(d.coverage_desc_pct, -60.0)
        self.assertEqual(d.storage_free, 300)

    def test_identical_snapshots_have_no_difference(self):
        d = aggregate.delta(self.new, self.new)
        self.assertEqual(d, aggregate.Delta(0, 0, 0, 0.0, 0.0, 0))

    def test_empty_snapshots_have_no_difference(self):
        d = aggregate.delta(Snapshot(), Snapshot())
        self.assertEqual(d, aggregate.Delta(0, 0, 0, 0.0, 0.0, 0))

    def test_delta_is_the_difference_of_the_totals(self):
        d = aggregate.delta(self.old, self.new)
        before = aggregate.totals(self.old)
        after = aggregate.totals(self.new)
        self.assertEqual(d.games, after.games - before.games)
        self.assertEqual(d.systems, after.systems - before.systems)
        self.assertEqual(d.size_bytes, after.size_bytes - before.size_bytes)
        self.assertEqual(d.storage_free, after.storage_free - before.storage_free)
        self.assertAlmostEqual(
            d.coverage_image_pct, after.coverage_image_pct - before.coverage_image_pct
        )
        self.assertAlmostEqual(
            d.coverage_desc_pct, after.coverage_desc_pct - before.coverage_desc_pct
        )


class FindingsTests(unittest.TestCase):
    def full_snapshot(self):
        return Snapshot(
            systems=[
                make_system(
                    "snes",
                    "Super Nintendo",
                    games=10,
                    unlisted=3,
                    ghost=1,
                    missing_image=4,
                    missing_desc=5,
                    known=True,
                ),
                make_system(
                    "gb",
                    "Game Boy",
                    games=5,
                    unlisted=2,
                    ghost=0,
                    missing_image=1,
                    missing_desc=0,
                    known=False,
                ),
            ],
            storage_total=1000,
            storage_free=50,
            warnings=["snes: unreadable gamelist.xml", "gb: could not read directory"],
        )

    def by_key(self, snapshot):
        return {f.key: f for f in aggregate.findings(snapshot)}

    def test_findings_keep_the_documented_order(self):
        keys = [f.key for f in aggregate.findings(self.full_snapshot())]
        self.assertEqual(
            keys,
            [
                "warnings",
                "low_space",
                "unlisted",
                "ghosts",
                "missing_image",
                "missing_desc",
                "unconfigured",
            ],
        )

    def test_counts_units_and_items(self):
        found = self.by_key(self.full_snapshot())

        warnings = found["warnings"]
        self.assertEqual(warnings.count, 2)
        self.assertEqual(warnings.unit, "count")
        self.assertEqual(
            warnings.lines,
            ["snes: unreadable gamelist.xml", "gb: could not read directory"],
        )
        self.assertEqual(warnings.items, [])

        low_space = found["low_space"]
        self.assertEqual(low_space.count, 95)
        self.assertEqual(low_space.unit, "pct")
        self.assertEqual(low_space.items, [])
        self.assertEqual(low_space.lines, [])

        unlisted = found["unlisted"]
        self.assertEqual(unlisted.count, 5)
        self.assertEqual(unlisted.items, [("Super Nintendo", 3), ("Game Boy", 2)])

        ghosts = found["ghosts"]
        self.assertEqual(ghosts.count, 1)
        self.assertEqual(ghosts.items, [("Super Nintendo", 1)])

        missing_image = found["missing_image"]
        self.assertEqual(missing_image.count, 5)
        self.assertEqual(missing_image.items, [("Super Nintendo", 4), ("Game Boy", 1)])

        # Game Boy has no missing description, so it is not part of the finding.
        missing_desc = found["missing_desc"]
        self.assertEqual(missing_desc.count, 5)
        self.assertEqual(missing_desc.items, [("Super Nintendo", 5)])

        unconfigured = found["unconfigured"]
        self.assertEqual(unconfigured.count, 1)
        self.assertEqual(unconfigured.items, [("Game Boy", 5)])

        for finding in found.values():
            self.assertEqual(finding.samples, [])
            if finding.key != "low_space":
                self.assertEqual(finding.unit, "count")

    def test_empty_snapshot_has_no_findings(self):
        self.assertEqual(aggregate.findings(Snapshot()), [])

    def test_clean_snapshot_has_no_findings(self):
        snap = Snapshot(
            systems=[
                make_system(
                    "snes",
                    "Super Nintendo",
                    games=4,
                    with_image=4,
                    with_desc=4,
                    known=True,
                )
            ],
            storage_total=1000,
            storage_free=900,
        )
        self.assertEqual(aggregate.findings(snap), [])

    def test_only_the_findings_with_a_count_are_returned(self):
        snap = Snapshot(
            systems=[
                make_system(
                    "gb",
                    "Game Boy",
                    games=3,
                    unlisted=2,
                    missing_image=3,
                    known=True,
                )
            ],
            storage_total=1000,
            storage_free=900,
        )
        self.assertEqual(
            [f.key for f in aggregate.findings(snap)], ["unlisted", "missing_image"]
        )

    def test_low_space_appears_from_ninety_percent_used(self):
        below = Snapshot(storage_total=100, storage_free=11)
        self.assertEqual(aggregate.findings(below), [])

        at_threshold = Snapshot(storage_total=100, storage_free=10)
        found = aggregate.findings(at_threshold)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].key, "low_space")
        self.assertEqual(found[0].count, 90)
        self.assertEqual(found[0].unit, "pct")
        self.assertEqual(found[0].items, [])
        self.assertEqual(found[0].lines, [])

    def test_low_space_count_is_the_rounded_percentage(self):
        snap = Snapshot(storage_total=1000, storage_free=37)
        found = aggregate.findings(snap)
        self.assertEqual([(f.key, f.count) for f in found], [("low_space", 96)])

    def test_low_space_is_ignored_without_a_measured_filesystem(self):
        self.assertEqual(
            aggregate.findings(Snapshot(storage_total=0, storage_free=0)), []
        )

    def test_warning_lines_are_capped(self):
        warnings = [f"warning {index}" for index in range(60)]
        found = aggregate.findings(Snapshot(warnings=warnings))
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].key, "warnings")
        self.assertEqual(found[0].count, 60)
        self.assertEqual(len(found[0].lines), 50)
        self.assertEqual(found[0].lines, warnings[:50])

    def test_items_are_the_top_eight_systems(self):
        systems = [
            make_system(
                f"sys{index:02d}",
                f"System {index:02d}",
                games=20,
                unlisted=10 - index,
                known=True,
            )
            for index in range(10)
        ]
        found = self.by_key(Snapshot(systems=systems))
        self.assertEqual(sorted(found), ["unlisted"])
        unlisted = found["unlisted"]
        self.assertEqual(unlisted.count, 55)
        self.assertEqual(len(unlisted.items), 8)
        self.assertEqual(unlisted.items[0], ("System 00", 10))
        self.assertEqual(unlisted.items[-1], ("System 07", 3))

    def test_ties_are_ordered_by_folder_name(self):
        systems = [
            make_system("zeta", "Zeta", games=5, unlisted=2, known=True),
            make_system("alpha", "Alpha", games=5, unlisted=2, known=True),
            make_system("mid", "Mid", games=5, unlisted=4, known=True),
        ]
        found = self.by_key(Snapshot(systems=systems))
        self.assertEqual(
            found["unlisted"].items, [("Mid", 4), ("Alpha", 2), ("Zeta", 2)]
        )

    def test_unconfigured_systems_are_listed_with_their_games(self):
        systems = [
            make_system("homebrew", "Homebrew", games=7, known=False),
            make_system("snes", "Super Nintendo", games=10, known=True),
            make_system("ports", "Ports", games=3, known=False),
        ]
        found = self.by_key(Snapshot(systems=systems))
        self.assertEqual(sorted(found), ["unconfigured"])
        unconfigured = found["unconfigured"]
        self.assertEqual(unconfigured.count, 2)
        self.assertEqual(unconfigured.items, [("Homebrew", 7), ("Ports", 3)])

    def test_unconfigured_items_are_capped(self):
        systems = [
            make_system(
                f"extra{index:02d}", f"Extra {index:02d}", games=20 - index, known=False
            )
            for index in range(14)
        ]
        found = self.by_key(Snapshot(systems=systems))
        unconfigured = found["unconfigured"]
        self.assertEqual(unconfigured.count, 14)
        self.assertEqual(len(unconfigured.items), 12)
        self.assertEqual(unconfigured.items[0], ("Extra 00", 20))
        self.assertEqual(unconfigured.items[-1], ("Extra 11", 9))


if __name__ == "__main__":
    unittest.main()
