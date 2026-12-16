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
    LANGUAGES,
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
        self.assertEqual(LANGUAGES, ("en", "es", "fr", "it", "de"))
        self.assertEqual(DEFAULT_LANGUAGE, "en")
        self.assertEqual(
            THEME_NAMES,
            ("cyberpunk", "matrix", "amber_crt", "synthwave", "game_boy"),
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
                    "version": 1,
                    "language": "fr",
                    "theme": "synthwave",
                    "sync_on_start": False,
                },
            )
            self.assertEqual(
                load_settings(path),
                Settings(language="fr", theme="synthwave", sync_on_start=False),
            )

    def test_write_is_atomic_and_leaves_no_temporary_file(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            save_settings(path, Settings(language="it"))
            with mock.patch(
                "roms_dashboard.settings.os.replace", side_effect=OSError("boom")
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
