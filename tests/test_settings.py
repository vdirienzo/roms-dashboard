import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from roms_dashboard import settings as settings_mod
from roms_dashboard.settings import (
    DEFAULT_LANGUAGE,
    DEFAULT_THEME,
    IDLE_TIMEOUTS,
    LANGUAGES,
    SETTINGS_VERSION,
    THEME_NAMES,
    Settings,
    default_settings_path,
    load_settings,
    save_settings,
)


class SettingsDefaultsTests(unittest.TestCase):
    def test_defaults(self):
        s = Settings()
        self.assertEqual(s.language, "en")
        self.assertEqual(s.theme, "cyberpunk")
        self.assertTrue(s.sync_on_start)
        self.assertEqual(s.idle_timeout, 300)
        self.assertFalse(s.show_battery)
        self.assertFalse(s.show_clock)
        self.assertEqual(IDLE_TIMEOUTS, (0, 60, 300, 600, 1800))
        self.assertEqual(SETTINGS_VERSION, 3)
        self.assertEqual(LANGUAGES, ("en", "es", "fr", "it", "de"))
        self.assertEqual(DEFAULT_LANGUAGE, "en")
        self.assertEqual(
            THEME_NAMES,
            ("cyberpunk", "matrix", "amber_crt", "synthwave", "game_boy", "knulli"),
        )
        self.assertEqual(DEFAULT_THEME, "cyberpunk")

    def test_default_path_is_next_to_the_application(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            path = default_settings_path()
        expected = Path(settings_mod.__file__).resolve().parent.parent / "settings.json"
        self.assertEqual(Path(path), expected)
        self.assertEqual(os.path.basename(path), "settings.json")

    def test_default_path_honours_environment(self):
        with mock.patch.dict(os.environ, {"ROM_DASHBOARD_SETTINGS": "/tmp/x.json"}):
            self.assertEqual(default_settings_path(), "/tmp/x.json")


class LoadSettingsTests(unittest.TestCase):
    def test_missing_file_yields_defaults(self):
        with tempfile.TemporaryDirectory() as td:
            s = load_settings(os.path.join(td, "nope.json"))
        self.assertEqual(s, Settings())

    def test_broken_file_yields_defaults(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            Path(path).write_text("{not json", encoding="utf-8")
            self.assertEqual(load_settings(path), Settings())
            Path(path).write_text("[1, 2, 3]", encoding="utf-8")
            self.assertEqual(load_settings(path), Settings())
            Path(path).write_bytes(b"\xff\xfe\x00\x01")
            self.assertEqual(load_settings(path), Settings())
            Path(path).write_text("[" * 100000, encoding="utf-8")
            self.assertEqual(load_settings(path), Settings())

    def test_invalid_values_fall_back_per_field(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            Path(path).write_text(
                json.dumps(
                    {
                        "version": 1,
                        "language": "pt",
                        "theme": "neon",
                        "sync_on_start": "yes",
                    }
                ),
                encoding="utf-8",
            )
            s = load_settings(path)
        self.assertEqual(s, Settings())
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            Path(path).write_text(
                json.dumps(
                    {"language": "es", "theme": "matrix", "sync_on_start": False}
                ),
                encoding="utf-8",
            )
            s = load_settings(path)
        self.assertEqual(s, Settings(language="es", theme="matrix", sync_on_start=False))

    def test_unknown_keys_and_version_are_ignored(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            Path(path).write_text(
                json.dumps({"version": 99, "language": "de", "extra": [1]}),
                encoding="utf-8",
            )
            s = load_settings(path)
        self.assertEqual(s, Settings(language="de"))

    def test_idle_timeout_loads_only_from_the_allowed_values(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            for value in IDLE_TIMEOUTS:
                Path(path).write_text(
                    json.dumps({"idle_timeout": value}), encoding="utf-8"
                )
                self.assertEqual(load_settings(path).idle_timeout, value, value)

    def test_invalid_idle_timeout_falls_back_to_the_default(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            # A file without the field keeps the default too.
            Path(path).write_text(json.dumps({"language": "de"}), encoding="utf-8")
            self.assertEqual(load_settings(path).idle_timeout, 300)
            for value in (None, True, False, "300", 300.0, 120, -60, [300]):
                Path(path).write_text(
                    json.dumps({"idle_timeout": value}), encoding="utf-8"
                )
                self.assertEqual(load_settings(path).idle_timeout, 300, repr(value))

    def test_show_battery_and_show_clock_load_real_booleans(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            for value in (True, False):
                Path(path).write_text(
                    json.dumps({"show_battery": value, "show_clock": value}),
                    encoding="utf-8",
                )
                s = load_settings(path)
                self.assertIs(s.show_battery, value)
                self.assertIs(s.show_clock, value)

    def test_invalid_show_battery_and_show_clock_fall_back_to_false(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            for value in (None, "true", "false", 1, 0, 1.0, [], {}):
                Path(path).write_text(
                    json.dumps({"show_battery": value, "show_clock": value}),
                    encoding="utf-8",
                )
                s = load_settings(path)
                self.assertIs(s.show_battery, False, repr(value))
                self.assertIs(s.show_clock, False, repr(value))

    def test_old_version_file_loads_existing_fields_and_defaults_new_fields(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            Path(path).write_text(
                json.dumps(
                    {
                        "version": 2,
                        "language": "es",
                        "theme": "matrix",
                        "sync_on_start": False,
                        "idle_timeout": 600,
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(
                load_settings(path),
                Settings(
                    language="es",
                    theme="matrix",
                    sync_on_start=False,
                    idle_timeout=600,
                    show_battery=False,
                    show_clock=False,
                ),
            )


class SaveSettingsTests(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "sub", "settings.json")
            save_settings(
                path, Settings(language="fr", theme="synthwave", sync_on_start=False)
            )
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            self.assertEqual(
                data,
                {
                    "version": SETTINGS_VERSION,
                    "language": "fr",
                    "theme": "synthwave",
                    "sync_on_start": False,
                    "idle_timeout": 300,
                    "show_battery": False,
                    "show_clock": False,
                },
            )
            self.assertEqual(
                load_settings(path),
                Settings(language="fr", theme="synthwave", sync_on_start=False),
            )

    def test_show_battery_and_show_clock_round_trip(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            for battery in (False, True):
                for clock in (False, True):
                    save_settings(
                        path, Settings(show_battery=battery, show_clock=clock)
                    )
                    data = json.loads(Path(path).read_text(encoding="utf-8"))
                    self.assertEqual(data["version"], 3)
                    self.assertIs(data["show_battery"], battery)
                    self.assertIs(data["show_clock"], clock)
                    loaded = load_settings(path)
                    self.assertIs(loaded.show_battery, battery)
                    self.assertIs(loaded.show_clock, clock)

    def test_every_idle_timeout_round_trips(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            for value in IDLE_TIMEOUTS:
                save_settings(path, Settings(idle_timeout=value))
                data = json.loads(Path(path).read_text(encoding="utf-8"))
                self.assertEqual(data["version"], SETTINGS_VERSION)
                self.assertEqual(data["idle_timeout"], value, value)
                self.assertEqual(load_settings(path).idle_timeout, value, value)

    def test_write_is_atomic_and_leaves_no_temporary_file(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            save_settings(path, Settings(language="it"))
            with mock.patch(
                "roms_dashboard.atomic.os.replace", side_effect=OSError("boom")
            ):
                with self.assertRaises(OSError):
                    save_settings(path, Settings(language="de"))
            self.assertEqual(load_settings(path).language, "it")
            self.assertEqual(os.listdir(td), ["settings.json"])

    def test_every_language_and_theme_round_trips(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            for lang in LANGUAGES:
                for theme in THEME_NAMES:
                    save_settings(path, Settings(language=lang, theme=theme))
                    loaded = load_settings(path)
                    self.assertEqual((loaded.language, loaded.theme), (lang, theme))


if __name__ == "__main__":
    unittest.main()
