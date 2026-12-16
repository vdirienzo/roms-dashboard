import os
import tempfile
import unittest
from pathlib import Path

from roms_dashboard.power import DEFAULT_POWER_SUPPLY, Battery, read_battery


def entry(root: str, name: str, **files: object) -> Path:
    """Create one power supply entry; every value is the content of a file."""
    directory = Path(root) / name
    directory.mkdir()
    for filename, content in files.items():
        path = directory / filename
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(str(content), encoding="utf-8")
    return directory


class ReadBatteryTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = self._tmp.name

    def supply(self, name: str) -> str:
        """An empty power supply directory of its own for one case."""
        root = os.path.join(self.root, name)
        os.mkdir(root)
        return root

    def test_default_root(self):
        self.assertEqual(DEFAULT_POWER_SUPPLY, "/sys/class/power_supply")

    def test_reads_capacity_and_status(self):
        root = self.supply("tree")
        entry(root, "battery", capacity="42\n", status="Discharging\n")
        entry(root, "ac", online="1")
        self.assertEqual(read_battery(root), Battery(42, False))
        self.assertEqual(read_battery(Path(root)), Battery(42, False))

    def test_first_matching_entry_in_sorted_order_wins(self):
        root = self.supply("tree")
        # Sorted: BAT0, ac, battery.
        entry(root, "battery", capacity="42", status="Discharging")
        entry(root, "BAT0", capacity="87", status="Charging")
        entry(root, "ac", capacity="0", status="Full")
        self.assertEqual(read_battery(root), Battery(87, True))

    def test_charging_only_for_charging_and_full(self):
        for index, status in enumerate(
            ("Charging", "Full", "charging", "full", " FULL \n")
        ):
            with self.subTest(status=status):
                root = self.supply(f"charging{index}")
                entry(root, "battery", capacity="50", status=status)
                self.assertTrue(read_battery(root).charging)
        for index, status in enumerate(
            ("Discharging", "Not charging", "Unknown", "", "Full of errors")
        ):
            with self.subTest(status=status):
                root = self.supply(f"idle{index}")
                entry(root, "battery", capacity="50", status=status)
                self.assertFalse(read_battery(root).charging)

    def test_missing_status_is_not_charging(self):
        root = self.supply("tree")
        entry(root, "battery", capacity="50")
        self.assertEqual(read_battery(root), Battery(50, False))

    def test_missing_or_non_numeric_capacity_gives_none(self):
        cases = (
            {},
            {"capacity": "abc"},
            {"capacity": ""},
            {"capacity": "50.5"},
            {"capacity": "  \n"},
            {"capacity": b"\xff\xfe"},
        )
        for index, files in enumerate(cases):
            with self.subTest(files=files):
                root = self.supply(f"capacity{index}")
                entry(root, "battery", **files)
                self.assertIsNone(read_battery(root))

    def test_the_first_matching_entry_wins_even_when_broken(self):
        root = self.supply("tree")
        entry(root, "BAT0", status="Charging")
        entry(root, "battery", capacity="42", status="Charging")
        self.assertIsNone(read_battery(root))

    def test_no_battery_entry_gives_none(self):
        root = self.supply("tree")
        entry(root, "ac", online="1")
        entry(root, "usb", online="0")
        self.assertIsNone(read_battery(root))
        self.assertIsNone(read_battery(self.supply("empty")))

    def test_root_with_an_embedded_nul_byte_gives_none(self):
        self.assertIsNone(read_battery(os.path.join(self.root, "nul\0byte")))

    def test_missing_root_gives_none(self):
        self.assertIsNone(read_battery(os.path.join(self.root, "nope")))
        plain = Path(self.root) / "file"
        plain.write_text("not a directory", encoding="utf-8")
        self.assertIsNone(read_battery(str(plain)))

    def test_capacity_is_clamped(self):
        for index, (raw, expected) in enumerate(
            (("150", 100), ("100", 100), ("0", 0), ("-5", 0), ("101", 100))
        ):
            with self.subTest(raw=raw):
                root = self.supply(f"clamp{index}")
                entry(root, "battery", capacity=raw)
                self.assertEqual(read_battery(root).capacity, expected)

    def test_never_raises(self):
        """Odd trees give None or a Battery, never an exception."""
        trees = {}

        root = self.supply("file")
        (Path(root) / "bat-file").write_text("x", encoding="utf-8")
        trees["the entry is a file"] = root

        root = self.supply("dirs")
        (Path(root) / "BAT0" / "capacity").mkdir(parents=True)
        (Path(root) / "BAT0" / "status").mkdir()
        trees["capacity and status are directories"] = root

        root = self.supply("undecodable")
        entry(root, "battery", capacity="50", status=b"\xff\xfe\x00")
        trees["undecodable status"] = root

        root = self.supply("huge")
        entry(root, "battery", capacity="9" * 5000)
        trees["huge capacity"] = root

        for name, tree in trees.items():
            with self.subTest(tree=name):
                try:
                    battery = read_battery(tree)
                except Exception as error:  # the point of the test
                    self.fail(f"{name}: {error!r}")
                self.assertTrue(battery is None or isinstance(battery, Battery))


if __name__ == "__main__":
    unittest.main()
