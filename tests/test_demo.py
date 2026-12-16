import unittest

from roms_dashboard import aggregate
from roms_dashboard.demo import build_demo_snapshot
from roms_dashboard.model import Snapshot


class DemoDataTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = build_demo_snapshot()

    def test_every_health_finding_has_data_and_examples(self):
        findings = {finding.key: finding for finding in aggregate.findings(self.snapshot)}
        self.assertEqual(
            set(findings),
            {
                "warnings",
                "low_space",
                "unlisted",
                "ghosts",
                "missing_image",
                "missing_desc",
                "duplicates",
                "unconfigured",
            },
        )
        self.assertGreaterEqual(findings["low_space"].count, 90)
        self.assertTrue(findings["unconfigured"].items)
        self.assertIn("Homebrew", [name for name, _ in findings["unconfigured"].items])
        self.assertGreater(findings["duplicates"].bytes, 0)
        for key in (
            "warnings",
            "unlisted",
            "ghosts",
            "missing_image",
            "missing_desc",
            "duplicates",
        ):
            self.assertGreater(findings[key].count, 0, key)
        for key in ("unlisted", "ghosts", "missing_image", "missing_desc"):
            finding = findings[key]
            self.assertTrue(finding.items, key)
            self.assertTrue(finding.samples, key)
            for _, _, names in finding.samples:
                self.assertTrue(names, key)
        self.assertTrue(read_any(findings["duplicates"].samples))

    def test_profile_has_metadata_for_every_card_and_panel(self):
        p = aggregate.profile(self.snapshot)
        self.assertGreater(p.with_genre, 0)
        self.assertLessEqual(p.with_genre, p.games)
        self.assertGreaterEqual(len(p.genres), 5)
        self.assertGreater(p.with_year, 0)
        self.assertLessEqual(p.with_year, p.games)
        self.assertGreater(p.year_min, 1970)
        self.assertGreaterEqual(p.year_max, p.year_min)
        self.assertGreaterEqual(len(p.decades), 3)
        self.assertGreater(p.played, 0)
        self.assertGreater(p.play_seconds, 0)
        self.assertGreater(p.favorites, 0)
        self.assertGreaterEqual(len(p.most_played), 5)
        for _, game in p.most_played:
            self.assertTrue(game.name.strip())
            self.assertGreater(game.gametime, 0)
            self.assertGreater(game.playcount, 0)

    def test_every_system_counter_has_sample_names(self):
        for system in self.snapshot.systems:
            for count_name, names_name in (
                ("unlisted", "unlisted_names"),
                ("ghost", "ghost_names"),
                ("missing_image", "missing_image_names"),
                ("missing_desc", "missing_desc_names"),
            ):
                count = getattr(system, count_name)
                names = getattr(system, names_name)
                if count > 0:
                    self.assertTrue(names, f"{system.name}:{names_name}")
                    self.assertLessEqual(len(names), min(count, 3))
            if system.duplicate_groups:
                self.assertGreater(system.duplicate_files, 0)
                self.assertGreater(system.duplicate_bytes, 0)

    def test_demo_snapshot_round_trips_through_json(self):
        loaded = Snapshot.from_json(self.snapshot.to_json())
        self.assertEqual(loaded.to_dict(), self.snapshot.to_dict())


def read_any(samples) -> bool:
    return any(names for _, _, names in samples)


if __name__ == "__main__":
    unittest.main()
