import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from roms_dashboard import cli
from roms_dashboard.model import load_snapshot
from roms_dashboard.settings import Settings, load_settings, save_settings
from roms_dashboard.ui.state import TABS


class FakeSdlBackend:
    """Stands in for SdlBackend so cli.main() runs without a display."""

    script = ()

    def __init__(self, width=640, height=480, fullscreen=True, title=""):
        self.closed = False
        self.actions = list(type(self).script)

    def present(self, canvas):
        pass

    def poll_events(self, timeout_ms=0):
        if self.actions:
            return [self.actions.pop(0)]
        return ["quit"]

    def log(self, message):
        pass

    def close(self):
        self.closed = True


class SettingsScriptBackend(FakeSdlBackend):
    # tab 0 -> 1 -> 2 -> 3 -> 4 -> 5 (settings), sync on start OFF, quit
    script = (
        "next_view",
        "next_view",
        "next_view",
        "next_view",
        "next_view",
        "accept",
        "quit",
    )


class FakeWorker:
    """Never finishes, so the app loop stays in the scanning state."""

    created = 0

    def __init__(self, *args, **kwargs):
        FakeWorker.created += 1
        self.finished = False
        self.snapshot = None
        self.error = None
        self.started = False

    def start(self):
        self.started = True


class CliTests(unittest.TestCase):
    def make_tree(self, td):
        root = Path(td) / "userdata"
        roms = root / "roms"
        (roms / "snes").mkdir(parents=True)
        (roms / "snes" / "Mario.sfc").write_bytes(b"x" * 50)
        (roms / "snes" / "gamelist.xml").write_text(
            "<gameList><game><path>./Mario.sfc</path><image>./a.png</image>"
            "<desc>Plumber</desc></game></gameList>",
            encoding="utf-8",
        )
        es_cfg = Path(td) / "es.cfg"
        es_cfg.write_text(
            "<systemList><system><name>snes</name><fullname>Super Nintendo</fullname>"
            "<extension>.sfc .smc</extension></system></systemList>",
            encoding="utf-8",
        )
        return root, roms, es_cfg

    def test_scan_only_json_writes_cache(self):
        with tempfile.TemporaryDirectory() as td:
            root, roms, es_cfg = self.make_tree(td)
            cache = os.path.join(td, "cache.json")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cli.main(
                    [
                        "--scan-only",
                        "--json",
                        "--root",
                        str(roms),
                        "--es-systems",
                        str(es_cfg),
                        "--userdata",
                        str(root),
                        "--cache",
                        cache,
                    ]
                )
            self.assertEqual(rc, 0)
            data = json.loads(out.getvalue())
            self.assertEqual(data["systems"][0]["name"], "snes")
            self.assertEqual(data["systems"][0]["games"], 1)
            saved = load_snapshot(cache)
            self.assertIsNotNone(saved)
            self.assertEqual(saved.systems[0].display_name, "Super Nintendo")

    def test_scan_only_human_and_no_cache(self):
        with tempfile.TemporaryDirectory() as td:
            root, roms, es_cfg = self.make_tree(td)
            cache = os.path.join(td, "cache.json")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cli.main(
                    [
                        "--scan-only",
                        "--no-cache",
                        "--root",
                        str(roms),
                        "--es-systems",
                        str(es_cfg),
                        "--userdata",
                        str(root),
                        "--cache",
                        cache,
                    ]
                )
            self.assertEqual(rc, 0)
            text = out.getvalue()
            self.assertIn("ROMs: 1", text)
            self.assertIn("Systems: 1", text)
            self.assertIn("Super Nintendo", text)
            self.assertFalse(os.path.exists(cache))

    def test_demo_preview_writes_every_view(self):
        with tempfile.TemporaryDirectory() as td:
            settings = os.path.join(td, "settings.json")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cli.main(["--demo", "--preview", td, "--settings", settings])
            self.assertEqual(rc, 0)
            for tab in range(len(TABS)):
                path = os.path.join(td, f"tab{tab}.ppm")
                self.assertTrue(os.path.isfile(path))
                self.assertGreater(os.path.getsize(path), 1000)
            self.assertIn("tab5.ppm", out.getvalue())

    def test_preview_honours_theme_and_language(self):
        with tempfile.TemporaryDirectory() as td:
            default_dir = os.path.join(td, "default")
            matrix_dir = os.path.join(td, "matrix")
            spanish_dir = os.path.join(td, "spanish")
            # A missing file inside the temp dir yields the default settings,
            # so the ambient default path never decides what is rendered.
            settings = os.path.join(td, "settings.json")
            with contextlib.redirect_stdout(io.StringIO()):
                cli.main(["--demo", "--preview", default_dir, "--settings", settings])
                cli.main(
                    [
                        "--demo",
                        "--preview",
                        matrix_dir,
                        "--settings",
                        settings,
                        "--theme",
                        "matrix",
                        "--lang",
                        "es",
                    ]
                )
                cli.main(
                    [
                        "--demo",
                        "--preview",
                        spanish_dir,
                        "--settings",
                        settings,
                        "--lang",
                        "es",
                    ]
                )
            with open(os.path.join(default_dir, "tab0.ppm"), "rb") as fh:
                default = fh.read()
            with open(os.path.join(matrix_dir, "tab0.ppm"), "rb") as fh:
                matrix = fh.read()
            with open(os.path.join(spanish_dir, "tab0.ppm"), "rb") as fh:
                spanish = fh.read()
            self.assertNotEqual(default, matrix)
            # Same theme as the reference: only the language may differ, so a
            # --lang that does nothing fails here.
            self.assertNotEqual(default, spanish)

    def test_scan_only_does_not_touch_settings(self):
        with tempfile.TemporaryDirectory() as td:
            root, roms, es_cfg = self.make_tree(td)
            settings = os.path.join(td, "settings.json")
            with contextlib.redirect_stdout(io.StringIO()):
                rc = cli.main(
                    [
                        "--scan-only",
                        "--no-cache",
                        "--settings",
                        settings,
                        "--root",
                        str(roms),
                        "--es-systems",
                        str(es_cfg),
                        "--userdata",
                        str(root),
                    ]
                )
            self.assertEqual(rc, 0)
            self.assertFalse(os.path.exists(settings))

    def _run_ui(self, extra):
        with tempfile.TemporaryDirectory() as td:
            root, roms, es_cfg = self.make_tree(td)
            args = [
                "--root",
                str(roms),
                "--es-systems",
                str(es_cfg),
                "--userdata",
                str(root),
                "--no-cache",
            ]
            if "--settings" not in extra:
                # Never fall back to the default path: an ambient
                # <repo>/settings.json or $ROM_DASHBOARD_SETTINGS must not
                # decide what this test sees.
                args += ["--settings", os.path.join(td, "settings.json")]
            args += extra
            FakeWorker.created = 0
            with mock.patch(
                "roms_dashboard.ui.sdl.SdlBackend", FakeSdlBackend
            ), mock.patch("roms_dashboard.cli.ScanWorker", FakeWorker):
                rc = cli.main(args)
            return rc

    def test_sync_on_start_off_starts_no_scan(self):
        with tempfile.TemporaryDirectory() as td:
            settings = os.path.join(td, "settings.json")
            save_settings(settings, Settings(sync_on_start=False))
            rc = self._run_ui(["--settings", settings])
            self.assertEqual(rc, 0)
            self.assertEqual(FakeWorker.created, 0)

    def test_sync_on_start_on_starts_one_scan(self):
        with tempfile.TemporaryDirectory() as td:
            settings = os.path.join(td, "settings.json")
            save_settings(settings, Settings(sync_on_start=True))
            rc = self._run_ui(["--settings", settings])
            self.assertEqual(rc, 0)
            self.assertEqual(FakeWorker.created, 1)

    def test_settings_are_saved_on_quit_and_overrides_are_not(self):
        with tempfile.TemporaryDirectory() as td:
            settings = os.path.join(td, "settings.json")
            save_settings(settings, Settings())
            with mock.patch(
                "roms_dashboard.ui.sdl.SdlBackend", SettingsScriptBackend
            ), mock.patch("roms_dashboard.cli.ScanWorker", FakeWorker):
                rc = cli.main(
                    [
                        "--settings",
                        settings,
                        "--lang",
                        "es",
                        "--theme",
                        "matrix",
                        "--root",
                        str(Path(td) / "userdata" / "roms"),
                        "--es-systems",
                        str(Path(td) / "es.cfg"),
                        "--userdata",
                        str(Path(td) / "userdata"),
                        "--no-cache",
                    ]
                )
            self.assertEqual(rc, 0)
            self.assertEqual(load_settings(settings), Settings(sync_on_start=False))

    def test_no_settings_never_writes(self):
        with tempfile.TemporaryDirectory() as td:
            settings = os.path.join(td, "settings.json")
            with mock.patch(
                "roms_dashboard.ui.sdl.SdlBackend", SettingsScriptBackend
            ), mock.patch("roms_dashboard.cli.ScanWorker", FakeWorker):
                rc = cli.main(
                    [
                        "--settings",
                        settings,
                        "--no-settings",
                        "--root",
                        str(Path(td) / "userdata" / "roms"),
                        "--es-systems",
                        str(Path(td) / "es.cfg"),
                        "--userdata",
                        str(Path(td) / "userdata"),
                        "--no-cache",
                    ]
                )
            self.assertEqual(rc, 0)
            self.assertFalse(os.path.exists(settings))


if __name__ == "__main__":
    unittest.main()
