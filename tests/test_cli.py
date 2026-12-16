import contextlib
import io
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from roms_dashboard import cli
from roms_dashboard.model import load_snapshot
from roms_dashboard.power import Battery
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
    # Walk to the settings tab however many tabs there are, switch sync on
    # start OFF, quit.
    script = tuple(["next_view"] * TABS.index("settings")) + ("accept", "quit")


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


class RecordingApp:
    """Stands in for DashboardApp and remembers how cli.main() built it."""

    instances = []

    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs
        type(self).instances.append(self)

    def run(self):
        pass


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

    def test_scan_only_report_writes_the_file(self):
        with tempfile.TemporaryDirectory() as td:
            root, roms, es_cfg = self.make_tree(td)
            report = os.path.join(td, "report.txt")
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
                        "--report",
                        report,
                    ]
                )
            self.assertEqual(rc, 0)
            self.assertIn(f"Report: {report}", out.getvalue())
            with open(report, "r", encoding="utf-8") as fh:
                text = fh.read()
            self.assertIn("ROMs Dashboard report", text)
            self.assertIn("Super Nintendo", text)
            self.assertTrue(text.endswith("\n"))

    def test_scan_only_report_with_an_undecodable_file_name(self):
        if sys.getfilesystemencoding().lower() != "utf-8":
            self.skipTest("file names are not decoded as UTF-8 here")
        with tempfile.TemporaryDirectory() as td:
            root, roms, es_cfg = self.make_tree(td)
            # A Latin-1 byte in the name: not valid UTF-8, so the str that
            # reaches the snapshot holds a lone surrogate.
            raw = os.path.join(os.fsencode(roms / "snes"), b"Caf\xe9.sfc")
            with open(raw, "wb") as fh:
                fh.write(b"x" * 10)
            cache = os.path.join(td, "cache.json")
            report = os.path.join(td, "report.txt")
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = cli.main(
                    [
                        "--scan-only",
                        "--root",
                        str(roms),
                        "--es-systems",
                        str(es_cfg),
                        "--userdata",
                        str(root),
                        "--cache",
                        cache,
                        "--report",
                        report,
                    ]
                )
            self.assertEqual(rc, 0, err.getvalue())
            with open(report, "rb") as fh:
                text = fh.read().decode("utf-8")
            self.assertIn("Caf?.sfc", text)
            saved = load_snapshot(cache)
            self.assertIsNotNone(saved)
            self.assertEqual(saved.systems[0].games, 2)

    def test_scan_only_with_an_undecodable_root_writes_the_cache(self):
        if sys.getfilesystemencoding().lower() != "utf-8":
            self.skipTest("file names are not decoded as UTF-8 here")
        with tempfile.TemporaryDirectory() as td:
            root, roms, es_cfg = self.make_tree(td)
            # The ROMs directory itself holds a Latin-1 byte: not valid UTF-8,
            # so the str that reaches the snapshot holds a lone surrogate.
            raw_roms = os.path.join(os.fsencode(root), b"roms\xe9")
            os.rename(os.fsencode(roms), raw_roms)
            cache = os.path.join(td, "cache.json")
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = cli.main(
                    [
                        "--scan-only",
                        "--root",
                        os.fsdecode(raw_roms),
                        "--es-systems",
                        str(es_cfg),
                        "--userdata",
                        str(root),
                        "--cache",
                        cache,
                    ]
                )
            self.assertEqual(rc, 0, err.getvalue())
            saved = load_snapshot(cache)
            self.assertIsNotNone(saved)
            self.assertEqual(saved.systems[0].name, "snes")
            self.assertEqual(saved.systems[0].games, 1)

    def test_report_without_scan_only_exits_2(self):
        with tempfile.TemporaryDirectory() as td:
            report = os.path.join(td, "report.txt")
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as ctx:
                    cli.main(["--report", report])
            self.assertEqual(ctx.exception.code, 2)
            self.assertFalse(os.path.exists(report))

    def test_scan_only_json_report_keeps_stdout_pure_json(self):
        with tempfile.TemporaryDirectory() as td:
            root, roms, es_cfg = self.make_tree(td)
            report = os.path.join(td, "report.txt")
            out = io.StringIO()
            err = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = cli.main(
                    [
                        "--scan-only",
                        "--no-cache",
                        "--json",
                        "--root",
                        str(roms),
                        "--es-systems",
                        str(es_cfg),
                        "--userdata",
                        str(root),
                        "--report",
                        report,
                    ]
                )
            self.assertEqual(rc, 0)
            # stdout must stay pure JSON: it has to parse as it is.
            data = json.loads(out.getvalue())
            self.assertEqual(data["systems"][0]["name"], "snes")
            self.assertIn("Report:", err.getvalue())
            self.assertTrue(os.path.isfile(report))

    def test_demo_scan_only_report(self):
        with tempfile.TemporaryDirectory() as td:
            report = os.path.join(td, "report.txt")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cli.main(["--demo", "--scan-only", "--report", report])
            self.assertEqual(rc, 0)
            self.assertIn(f"Report: {report}", out.getvalue())
            text = Path(report).read_text(encoding="utf-8")
            self.assertIn("ROMs Dashboard report", text)
            self.assertIn("MAME", text)

    def test_report_that_cannot_be_written_returns_1(self):
        with tempfile.TemporaryDirectory() as td:
            report = os.path.join(td, "report.txt")
            os.mkdir(report)
            err = io.StringIO()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
                err
            ):
                rc = cli.main(["--demo", "--scan-only", "--report", report])
            self.assertEqual(rc, 1)
            self.assertIn("ERROR: could not write the report:", err.getvalue())

    def _built_app(self, extra):
        """Run cli.main() with a stand-in app and return how it was built."""
        with tempfile.TemporaryDirectory() as td:
            args = [
                "--settings",
                os.path.join(td, "settings.json"),
                "--no-cache",
            ] + extra
            RecordingApp.instances = []
            with mock.patch(
                "roms_dashboard.ui.sdl.SdlBackend", FakeSdlBackend
            ), mock.patch("roms_dashboard.cli.DashboardApp", RecordingApp):
                rc = cli.main(args)
            self.assertEqual(rc, 0)
            self.assertEqual(len(RecordingApp.instances), 1)
            return RecordingApp.instances[0]

    def test_the_app_exits_when_idle_unless_demo(self):
        self.assertTrue(self._built_app([]).kwargs["idle_exit"])
        self.assertFalse(self._built_app(["--demo"]).kwargs["idle_exit"])

    def _preview_states(self, td, battery, settings=None):
        """The states _render_preview() builds, with a fixed battery reading."""
        states = []
        real_render = cli.views.render_dashboard

        def record(canvas, state, **kwargs):
            states.append(state)
            return real_render(canvas, state, **kwargs)

        with mock.patch(
            "roms_dashboard.cli.views.render_dashboard", record
        ), mock.patch(
            "roms_dashboard.cli.power.read_battery", return_value=battery
        ) as read, contextlib.redirect_stdout(io.StringIO()):
            cli._render_preview(
                cli.build_demo_snapshot(),
                td,
                Settings() if settings is None else settings,
                {},
                sync_enabled=False,
            )
        return states, read

    def test_preview_states_do_not_sample_hidden_chips(self):
        with tempfile.TemporaryDirectory() as td:
            states, read = self._preview_states(td, Battery(42, True))
            self.assertEqual(len(states), len(TABS))
            self.assertEqual(read.call_count, 0)
            for state in states:
                self.assertEqual(state.clock, "")
                self.assertIsNone(state.battery)

    def test_preview_states_carry_the_clock_and_the_battery(self):
        with tempfile.TemporaryDirectory() as td:
            states, read = self._preview_states(
                td,
                Battery(42, True),
                Settings(show_battery=True, show_clock=True),
            )
            self.assertEqual(len(states), len(TABS))
            self.assertEqual(read.call_count, len(TABS))
            for state in states:
                self.assertEqual(state.clock, time.strftime("%H:%M"))
                self.assertEqual(state.battery, Battery(42, True))

    def test_preview_states_have_no_battery_without_one(self):
        with tempfile.TemporaryDirectory() as td:
            states, _ = self._preview_states(
                td,
                None,
                Settings(show_battery=True, show_clock=True),
            )
            for state in states:
                self.assertEqual(state.clock, time.strftime("%H:%M"))
                self.assertIsNone(state.battery)


if __name__ == "__main__":
    unittest.main()
