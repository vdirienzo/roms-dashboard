import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from roms_dashboard.app import DashboardApp, ScanWorker, default_cache_path
from roms_dashboard.model import Snapshot, SystemStats, load_snapshot
from roms_dashboard.settings import Settings, load_settings
from roms_dashboard.ui.canvas import Canvas
from roms_dashboard.ui.state import SETTINGS_TAB, DashboardState


class FakeBackend:
    def __init__(self, script):
        self.script = list(script)
        self.presents = 0

    def present(self, canvas):
        self.presents += 1

    def poll_events(self, timeout_ms=0):
        if self.script:
            return self.script.pop(0)
        return ["quit"]


class FakeWorker:
    def __init__(self, finished=False, snapshot=None, error=None):
        self.finished = finished
        self.snapshot = snapshot
        self.error = error
        self.started = False

    def start(self):
        self.started = True


class ScanWorkerTests(unittest.TestCase):
    def test_worker_scans_in_background_and_reports_error(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "userdata"
            roms = root / "roms"
            (roms / "snes").mkdir(parents=True)
            (roms / "snes" / "Mario.sfc").write_bytes(b"1234")
            es_cfg = Path(td) / "es.cfg"
            es_cfg.write_text(
                "<systemList><system><name>snes</name><fullname>SNES</fullname>"
                "<extension>.sfc</extension></system></systemList>",
                encoding="utf-8",
            )
            worker = ScanWorker(roms, es_cfg, root)
            worker.start()
            deadline = time.time() + 3
            while not worker.finished and time.time() < deadline:
                time.sleep(0.01)
            self.assertTrue(worker.finished)
            self.assertIsNone(worker.error)
            self.assertEqual(worker.snapshot.systems[0].games, 1)

            bad = ScanWorker(roms, es_cfg, root)
            with mock.patch("roms_dashboard.app.scanner.scan", side_effect=RuntimeError("boom")):
                bad.start()
                deadline = time.time() + 3
                while not bad.finished and time.time() < deadline:
                    time.sleep(0.01)
            self.assertTrue(bad.finished)
            self.assertEqual(str(bad.error), "boom")


class DashboardAppTests(unittest.TestCase):
    def make_state(self):
        return DashboardState(
            Snapshot(
                systems=[
                    SystemStats(
                        name="snes",
                        display_name="SNES",
                        games=10,
                        size_bytes=100,
                        extensions={"sfc": 10},
                        ext_sizes={"sfc": 100},
                    ),
                    SystemStats(
                        name="gb",
                        display_name="Game Boy",
                        games=20,
                        size_bytes=200,
                        extensions={"gb": 20},
                        ext_sizes={"gb": 200},
                    ),
                ]
            )
        )

    def test_handle_action_and_run_loop(self):
        state = self.make_state()
        backend = FakeBackend([["right"], ["down"], ["quit"]])
        canvas = Canvas(640, 480, state.theme.bg)
        app = DashboardApp(state, backend, canvas)
        app.run()
        self.assertEqual(state.tab, 1)
        self.assertEqual(state.selected, 1)
        self.assertGreaterEqual(backend.presents, 3)

    def test_app_starts_animation_on_actions_and_new_data(self):
        state = self.make_state()
        app = DashboardApp(state, FakeBackend([]), Canvas(640, 480, state.theme.bg))
        self.assertIsNotNone(state.anim_started)
        first = state.anim_started
        app.handle_action("right")
        self.assertGreaterEqual(state.anim_started, first)
        state.anim_started = 123.0
        app.handle_action("down")
        self.assertEqual(state.selected, 1)
        self.assertIsNone(state.anim_started)  # navigating rows does not animate/carry bars
        app.handle_action("x")  # the extension filter option no longer exists
        self.assertIsNone(state.anim_started)
        self.assertIsNone(state.ext_filter)
        app.handle_action("a")  # the sort option no longer exists
        self.assertIsNone(state.anim_started)
        self.assertEqual(state.sort_key, "games")
        state.anim_started = None
        app.worker = FakeWorker(
            finished=True,
            snapshot=Snapshot(
                systems=[SystemStats(name="snes", display_name="SNES", games=1)]
            ),
        )
        app.check_worker()
        self.assertIsNotNone(state.anim_started)

    def test_scan_result_updates_state_and_saves_cache_atomically(self):
        with tempfile.TemporaryDirectory() as td:
            cache = os.path.join(td, "sub", "cache.json")
            state = self.make_state()
            backend = FakeBackend([])
            app = DashboardApp(state, backend, Canvas(640, 480, state.theme.bg), cache_path=cache)
            new_snap = Snapshot(
                systems=[
                    SystemStats(
                        name="psx",
                        display_name="PlayStation",
                        games=5,
                        size_bytes=50,
                        extensions={"chd": 5},
                        ext_sizes={"chd": 50},
                    )
                ]
            )
            worker = FakeWorker(finished=True, snapshot=new_snap)
            app.worker = worker
            state.scanning = True
            app.check_worker()
            self.assertFalse(state.scanning)
            self.assertFalse(state.status_error)
            self.assertEqual([s.name for s in state.snapshot.systems], ["psx"])
            loaded = load_snapshot(cache)
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded.systems[0].name, "psx")

    def test_scan_error_keeps_previous_snapshot(self):
        state = self.make_state()
        app = DashboardApp(state, FakeBackend([]), Canvas(640, 480, state.theme.bg))
        app.worker = FakeWorker(finished=True, error=RuntimeError("permission denied"))
        app.check_worker()
        self.assertFalse(state.scanning)
        self.assertTrue(state.status_error)
        self.assertIn("permission denied", state.status_text)
        self.assertEqual(len(state.snapshot.systems), 2)

    def test_default_cache_path_honours_environment(self):
        with mock.patch.dict(os.environ, {"ROM_DASHBOARD_CACHE": "/tmp/x.json"}):
            self.assertEqual(default_cache_path(), "/tmp/x.json")
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(
                default_cache_path(), "/userdata/system/tools/roms-dashboard/cache.json"
            )


class SettingsAppTests(unittest.TestCase):
    def make_state(self, **kwargs):
        return DashboardState(
            Snapshot(
                systems=[
                    SystemStats(
                        name="snes",
                        display_name="SNES",
                        games=10,
                        size_bytes=100,
                        extensions={"sfc": 10},
                        ext_sizes={"sfc": 100},
                    )
                ]
            ),
            **kwargs,
        )

    def canvas(self, state):
        return Canvas(640, 480, state.theme.bg)

    def test_leaving_the_settings_tab_saves_only_when_something_changed(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            state = self.make_state()
            app = DashboardApp(
                state, FakeBackend([]), self.canvas(state), settings_path=path
            )
            for _ in range(4):
                app.handle_action("next_view")
            self.assertEqual(state.tab, SETTINGS_TAB)
            app.handle_action("next_view")  # leaves to tab 0, nothing changed
            self.assertEqual(state.tab, 0)
            self.assertFalse(os.path.exists(path))
            for _ in range(4):
                app.handle_action("next_view")
            for _ in range(3):
                app.handle_action("down")  # theme row
            app.handle_action("right")  # matrix
            app.handle_action("back")  # leaves to the tab we came from and saves
            self.assertEqual(state.tab, 3)
            self.assertEqual(load_settings(path), Settings(theme="matrix"))

    def test_quitting_saves(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            state = self.make_state()
            app = DashboardApp(
                state, FakeBackend([]), self.canvas(state), settings_path=path
            )
            state.set_tab(SETTINGS_TAB)
            app.handle_action("accept")  # sync_on_start OFF
            app.handle_action("quit")
            self.assertEqual(load_settings(path), Settings(sync_on_start=False))

    def test_save_error_is_kept_in_the_state_and_retried(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            state = self.make_state()
            app = DashboardApp(
                state, FakeBackend([]), self.canvas(state), settings_path=path
            )
            state.set_tab(SETTINGS_TAB)
            app.handle_action("accept")
            with mock.patch(
                "roms_dashboard.app.save_settings", side_effect=OSError("read-only")
            ):
                app.handle_action("back")
            self.assertIn("read-only", state.settings_error)
            self.assertTrue(state.settings_dirty)
            app.handle_action("quit")  # retries and succeeds
            self.assertEqual(state.settings_error, "")
            self.assertEqual(load_settings(path), Settings(sync_on_start=False))

    def test_no_settings_path_never_writes(self):
        state = self.make_state()
        app = DashboardApp(state, FakeBackend([]), self.canvas(state))
        state.set_tab(SETTINGS_TAB)
        app.handle_action("accept")
        app.handle_action("quit")
        self.assertTrue(state.settings_dirty)

    def test_force_sync_starts_one_worker_and_is_ignored_while_scanning(self):
        state = self.make_state()
        workers = []

        def factory():
            worker = FakeWorker()
            workers.append(worker)
            return worker

        app = DashboardApp(
            state, FakeBackend([]), self.canvas(state), scan_factory=factory
        )
        state.set_tab(SETTINGS_TAB)
        app.handle_action("down")  # force_sync row
        app.handle_action("accept")
        self.assertEqual(len(workers), 1)
        self.assertTrue(workers[0].started)
        self.assertTrue(state.scanning)
        app.handle_action("accept")  # ignored while scanning
        self.assertEqual(len(workers), 1)
        workers[0].finished = True
        workers[0].snapshot = Snapshot(
            systems=[SystemStats(name="gb", display_name="Game Boy", games=3)]
        )
        app.check_worker()
        self.assertFalse(state.scanning)
        self.assertEqual([s.name for s in state.snapshot.systems], ["gb"])
        app.handle_action("accept")  # a new scan starts
        self.assertEqual(len(workers), 2)
        self.assertTrue(workers[1].started)

    def test_force_sync_without_a_factory_does_nothing(self):
        state = self.make_state()
        app = DashboardApp(state, FakeBackend([]), self.canvas(state))
        state.set_tab(SETTINGS_TAB)
        app.handle_action("down")
        app.handle_action("accept")
        self.assertFalse(state.scanning)
        self.assertIsNone(app.worker)

    def test_theme_change_replays_the_animation_and_language_does_not(self):
        state = self.make_state()
        app = DashboardApp(state, FakeBackend([]), self.canvas(state))
        state.set_tab(SETTINGS_TAB)
        for _ in range(3):
            app.handle_action("down")  # theme row
        state.anim_started = None
        app.handle_action("right")  # matrix
        self.assertEqual(state.settings.theme, "matrix")
        self.assertIsNotNone(state.anim_started)
        app.handle_action("up")  # language row
        state.anim_started = None
        app.handle_action("right")  # es
        self.assertEqual(state.settings.language, "es")
        self.assertIsNone(state.anim_started)
        app.handle_action("down")  # moving a row does not animate either
        self.assertIsNone(state.anim_started)


if __name__ == "__main__":
    unittest.main()
