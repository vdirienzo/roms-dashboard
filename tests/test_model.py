import json
import os
import tempfile
import unittest
from pathlib import Path

from roms_dashboard.model import (
    PlayedGame,
    SCHEMA_VERSION,
    Snapshot,
    SystemStats,
    load_snapshot,
    save_snapshot,
)


def make_snapshot():
    return Snapshot(
        generated_at=1700000000.0,
        root="/userdata/roms",
        systems=[
            SystemStats(
                name="snes",
                display_name="Super Nintendo",
                known=True,
                games=2,
                size_bytes=100,
                extensions={".sfc": 2},
                ext_sizes={".sfc": 100},
                unlisted=1,
                unlisted_names=["Homebrew.sfc"],
                duplicate_groups=[["A.sfc", "B.sfc"]],
                duplicate_files=1,
                duplicate_bytes=50,
                genres={"Action": 2},
                years={"1994": 2},
                most_played=[PlayedGame("Zelda", 2, 200, "2024-01-15")],
            )
        ],
        storage_total=1000,
        storage_free=500,
        warnings=["snes: unreadable gamelist.xml"],
        scan_seconds=1.5,
    )


class LoadSnapshotTests(unittest.TestCase):
    def write_cache(self, td, text, name="cache.json"):
        path = os.path.join(td, name)
        Path(path).write_text(text, encoding="utf-8")
        return path

    def test_saved_snapshot_loads_back_unchanged(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "cache.json")
            snapshot = make_snapshot()
            save_snapshot(path, snapshot)
            loaded = load_snapshot(path)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.to_dict(), snapshot.to_dict())

    def test_caches_of_other_schema_versions_are_rejected(self):
        data = make_snapshot().to_dict()
        # The versions before and after the current one, and a cache with no
        # version at all.
        for label, document in (
            ("version 1", dict(data, version=1)),
            ("version 3", dict(data, version=3)),
            ("no version", {k: v for k, v in data.items() if k != "version"}),
        ):
            with self.subTest(label):
                with tempfile.TemporaryDirectory() as td:
                    path = self.write_cache(td, json.dumps(document))
                    self.assertIsNone(load_snapshot(path))

    def test_a_top_level_that_is_not_an_object_is_rejected(self):
        for label, text in (("list", "[]"), ("number", "42")):
            with self.subTest(label):
                with tempfile.TemporaryDirectory() as td:
                    path = self.write_cache(td, text)
                    self.assertIsNone(load_snapshot(path))

    def test_corrupt_json_and_a_missing_file_are_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            corrupt = self.write_cache(td, "{not json")
            self.assertIsNone(load_snapshot(corrupt))
            self.assertIsNone(load_snapshot(os.path.join(td, "missing.json")))

    def test_a_system_entry_that_is_not_an_object_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            path = self.write_cache(td, json.dumps({"version": SCHEMA_VERSION, "systems": [1]}))
            self.assertIsNone(load_snapshot(path))

    def test_from_dict_and_from_json_still_accept_any_dict(self):
        # The version check belongs to load_snapshot, not to the model.
        data = make_snapshot().to_dict()
        data["version"] = 1
        self.assertEqual(Snapshot.from_dict(data).to_dict(), data)
        self.assertEqual(Snapshot.from_json(json.dumps(data)).to_dict(), data)


if __name__ == "__main__":
    unittest.main()
