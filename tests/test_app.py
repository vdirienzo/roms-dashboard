import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from roms_dashboard.app import DashboardApp, ScanWorker, default_cache_path
from roms_dashboard.model import Snapshot, SystemStats, load_snapshot
from roms_dashboard.power import Battery
from roms_dashboard.settings import Settings, load_settings
from roms_dashboard.ui.canvas import Canvas
from roms_dashboard.ui.state import (
    PAGE_STEPS,
    SETTINGS_ROWS,
    SETTINGS_TAB,
    TAB_HEALTH,
    TAB_OVERVIEW,
    TAB_PROFILE,
    TAB_SYSTEMS,
    DashboardState,
)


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


class ProgressWorker(FakeWorker):
    """A fake worker that reports how far the scan is."""

    def __init__(self, progress_done=0, progress_total=0, **kwargs):
        super().__init__(**kwargs)
        self.progress_done = progress_done
        self.progress_total = progress_total


class FakeClock:
    """A monotonic clock the tests move by hand, so no test ever sleeps."""

    def __init__(self, start=1000.0):
        self.start = start
        self.value = start
        self.elapsed = 0.0

    def __call__(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds
        self.elapsed += seconds


class FakeTime:
    """Stands in for the time module of roms_dashboard.app.

    The clock text follows the fake monotonic clock: one minute of fake time
    is one minute on the header.
    """

    def __init__(self, clock, hour=10, minute=0):
        self.monotonic = clock
        self._base = hour * 60 + minute

    def strftime(self, fmt):
        minutes = self._base + int(self.monotonic.elapsed // 60)
        return f"{minutes // 60:02d}:{minutes % 60:02d}"


class TickingBackend:
    """Polls without input and moves a fake clock forward every time.

    Each poll advances the clock by `step` seconds and returns the next
    scripted list of actions. An exhausted script keeps returning no input
    until `max_polls`, where it returns a quit action so a test can never
    hang on an app that should have stopped by itself.
    """

    def __init__(self, clock, step=1.0, script=(), max_polls=20):
        self.clock = clock
        self.step = step
        self.script = list(script)
        self.max_polls = max_polls
        self.polls = 0
        self.presents = 0
        self.logs = []

    def present(self, canvas):
        self.presents += 1

    def poll_events(self, timeout_ms=0):
        self.polls += 1
        self.clock.advance(self.step)
        if self.script:
            return self.script.pop(0)
        if self.polls >= self.max_polls:
            return ["quit"]
        return []

    def log(self, message):
        self.logs.append(message)


class SlowWorker:
    """A fake worker that finishes once the fake clock has moved past a point.

    It stands in for a scan that takes longer than the idle timeout, which
    the app must survive: the result has to stay on screen afterwards.
    """

    def __init__(self, clock, finish_after, snapshot):
        self.clock = clock
        self.finish_after = finish_after
        self.snapshot = snapshot
        self.error = None
        self.started = False
        self.progress_done = 0
        self.progress_total = 0

    @property
    def finished(self):
        return self.clock.elapsed >= self.finish_after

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
            ),
            **kwargs,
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
        # Systems: sort and filter change the list and replay the animation.
        self.assertEqual(state.tab, TAB_SYSTEMS)
        state.anim_started = None
        sort_key = state.sort_key
        app.handle_action("sort")
        self.assertNotEqual(state.sort_key, sort_key)
        self.assertIsNotNone(state.anim_started)
        state.anim_started = None
        app.handle_action("filter")
        self.assertIsNotNone(state.ext_filter)
        self.assertIsNotNone(state.anim_started)
        # Overview: both are ignored and nothing animates.
        state.set_tab(TAB_OVERVIEW)
        state.anim_started = None
        sort_key, ext_filter = state.sort_key, state.ext_filter
        app.handle_action("sort")
        app.handle_action("filter")
        self.assertEqual(state.sort_key, sort_key)
        self.assertEqual(state.ext_filter, ext_filter)
        self.assertIsNone(state.anim_started)
        state.anim_started = None
        app.worker = FakeWorker(
            finished=True,
            snapshot=Snapshot(
                systems=[SystemStats(name="snes", display_name="SNES", games=1)]
            ),
        )
        app.check_worker()
        self.assertIsNotNone(state.anim_started)

    def test_page_down_moves_a_page_on_systems_and_is_ignored_on_overview(self):
        state = DashboardState(
            Snapshot(
                systems=[
                    SystemStats(name=f"sys{i:02d}", display_name=f"System {i}", games=10)
                    for i in range(20)
                ]
            )
        )
        app = DashboardApp(state, FakeBackend([]), Canvas(640, 480, state.theme.bg))
        state.set_tab(TAB_SYSTEMS)
        app.handle_action("page_down")
        self.assertEqual(state.selected, PAGE_STEPS[TAB_SYSTEMS])
        app.handle_action("page_up")
        self.assertEqual(state.selected, 0)
        state.set_tab(TAB_OVERVIEW)
        app.handle_action("page_down")
        self.assertEqual(state.selected, 0)

    def test_run_publishes_scan_progress_into_the_state(self):
        state = self.make_state()
        worker = ProgressWorker(progress_done=3, progress_total=7)
        backend = FakeBackend([[], ["quit"]])
        app = DashboardApp(state, backend, Canvas(640, 480, state.theme.bg), worker=worker)
        app.run()
        self.assertTrue(state.scanning)  # the fake worker never finishes
        self.assertEqual((state.scan_done, state.scan_total), (3, 7))

    def test_run_keeps_the_progress_at_zero_without_a_reporting_worker(self):
        state = self.make_state()
        backend = FakeBackend([[], ["quit"]])
        app = DashboardApp(
            state, backend, Canvas(640, 480, state.theme.bg), worker=FakeWorker()
        )
        app.run()
        self.assertTrue(state.scanning)
        self.assertEqual((state.scan_done, state.scan_total), (0, 0))

    def test_check_worker_resets_the_progress(self):
        state = self.make_state()
        app = DashboardApp(state, FakeBackend([]), Canvas(640, 480, state.theme.bg))
        app.worker = ProgressWorker(
            progress_done=2,
            progress_total=5,
            finished=True,
            snapshot=Snapshot(
                systems=[SystemStats(name="gb", display_name="Game Boy", games=3)]
            ),
        )
        state.scanning = True
        state.scan_done = 2
        state.scan_total = 5
        app.check_worker()
        self.assertFalse(state.scanning)
        self.assertEqual((state.scan_done, state.scan_total), (0, 0))

    def test_start_scan_resets_the_progress_before_the_worker_starts(self):
        state = self.make_state()
        seen = []

        class RecordingWorker(FakeWorker):
            def start(self):
                seen.append((state.scan_done, state.scan_total))
                super().start()

        app = DashboardApp(
            state,
            FakeBackend([]),
            Canvas(640, 480, state.theme.bg),
            scan_factory=RecordingWorker,
        )
        state.scan_done = 4
        state.scan_total = 9
        state.set_tab(SETTINGS_TAB)
        app.handle_action("down")  # force_sync row
        app.handle_action("accept")
        self.assertEqual(seen, [(0, 0)])

    def test_change_summary_compares_with_the_previous_snapshot(self):
        state = self.make_state()  # 2 systems, 30 games, 300 bytes
        app = DashboardApp(state, FakeBackend([]), Canvas(640, 480, state.theme.bg))
        app.worker = FakeWorker(
            finished=True,
            snapshot=Snapshot(
                systems=[
                    SystemStats(
                        name="gb", display_name="Game Boy", games=25, size_bytes=300
                    )
                ]
            ),
        )
        state.scanning = True
        app.check_worker()
        self.assertIsNotNone(state.last_delta)
        self.assertEqual(state.last_delta.games, -5)
        self.assertEqual(state.last_delta.systems, -1)
        self.assertEqual(state.last_delta.size_bytes, 0)

    def test_change_summary_is_none_without_previous_data(self):
        for snapshot in (
            Snapshot(  # the "no data yet" placeholder of the first run
                generated_at=0.0,
                systems=[SystemStats(name="snes", display_name="SNES", games=10)],
            ),
            Snapshot(systems=[]),
        ):
            state = DashboardState(snapshot)
            app = DashboardApp(state, FakeBackend([]), Canvas(640, 480, state.theme.bg))
            app.worker = FakeWorker(
                finished=True,
                snapshot=Snapshot(
                    systems=[SystemStats(name="gb", display_name="Game Boy", games=3)]
                ),
            )
            state.scanning = True
            app.check_worker()
            self.assertIsNone(state.last_delta)

    def test_scan_error_leaves_the_change_summary_untouched(self):
        state = self.make_state()
        app = DashboardApp(state, FakeBackend([]), Canvas(640, 480, state.theme.bg))
        summary = object()
        state.last_delta = summary
        app.worker = FakeWorker(finished=True, error=RuntimeError("permission denied"))
        app.check_worker()
        self.assertIs(state.last_delta, summary)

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

    def test_cache_save_survives_a_snapshot_that_cannot_be_encoded(self):
        with tempfile.TemporaryDirectory() as td:
            cache = os.path.join(td, "cache.json")
            state = self.make_state()
            app = DashboardApp(
                state,
                FakeBackend([]),
                Canvas(640, 480, state.theme.bg),
                cache_path=cache,
            )

            class UnencodableSnapshot(Snapshot):
                """Stands in for a snapshot holding text that UTF-8 cannot encode."""

                def to_json(self):
                    raise ValueError("surrogates not allowed")

            app._save_cache(UnencodableSnapshot())  # must not raise
            self.assertFalse(os.path.exists(cache))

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

    def test_run_exits_after_the_idle_timeout_and_saves_the_settings(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            clock = FakeClock()
            state = self.make_state(settings=Settings(idle_timeout=60))
            backend = TickingBackend(clock, step=61.0)
            with mock.patch("roms_dashboard.app.time", FakeTime(clock)):
                app = DashboardApp(
                    state, backend, Canvas(640, 480, state.theme.bg), settings_path=path
                )
                state.set_tab(SETTINGS_TAB)
                app.handle_action("accept")  # sync_on_start OFF, not saved yet
                self.assertTrue(state.settings_dirty)
                app.run()
            self.assertFalse(app.running)
            self.assertEqual(backend.polls, 2)  # nothing at 0 s, exit at 61 s
            self.assertIn("idle exit after 61s", backend.logs)
            self.assertFalse(
                any(log.startswith("action=quit") for log in backend.logs)
            )
            self.assertEqual(
                load_settings(path), Settings(idle_timeout=60, sync_on_start=False)
            )

    def test_idle_exit_does_not_fire_while_scanning(self):
        clock = FakeClock()
        worker = FakeWorker(
            snapshot=Snapshot(
                systems=[SystemStats(name="gb", display_name="Game Boy", games=3)]
            )
        )
        with mock.patch("roms_dashboard.app.time", FakeTime(clock)):
            state = self.make_state(settings=Settings(idle_timeout=60))
            app = DashboardApp(
                state, FakeBackend([]), Canvas(640, 480, state.theme.bg), worker=worker
            )
            clock.advance(600)  # far past the timeout
            app._check_idle_exit(clock.value)
            self.assertTrue(app.running)  # a running scan postpones the exit
            worker.finished = True
            app.check_worker()  # the scan ended: the timer restarts
            app._check_idle_exit(clock.value)
            self.assertTrue(app.running)  # no exit at once
            clock.advance(59)
            app._check_idle_exit(clock.value)
            self.assertTrue(app.running)
            clock.advance(1)
            app._check_idle_exit(clock.value)
            self.assertFalse(app.running)  # one timeout after the scan ended

    def test_run_restarts_the_idle_timer_when_a_long_scan_finishes(self):
        timeout = 60
        clock = FakeClock()
        worker = SlowWorker(
            clock,
            finish_after=timeout + 10.0,  # the scan outlives the timeout
            snapshot=Snapshot(
                systems=[SystemStats(name="gb", display_name="Game Boy", games=3)]
            ),
        )
        state = self.make_state(settings=Settings(idle_timeout=timeout))
        backend = TickingBackend(clock, step=10.0, max_polls=40)
        with mock.patch("roms_dashboard.app.time", FakeTime(clock)):
            app = DashboardApp(
                state, backend, Canvas(640, 480, state.theme.bg), worker=worker
            )
            app.run()
        self.assertFalse(app.running)
        self.assertFalse(state.scanning)
        self.assertEqual([s.name for s in state.snapshot.systems], ["gb"])
        # The scan ends on the 7th poll, at 70 s: the app keeps running on
        # that frame and leaves one timeout later, at 130 s (the 14th poll).
        self.assertEqual(backend.polls, 14)
        self.assertIn(f"idle exit after {timeout}s", backend.logs)
        self.assertFalse(any(log.startswith("action=quit") for log in backend.logs))

    def test_idle_exit_does_not_fire_with_a_zero_timeout(self):
        clock = FakeClock()
        with mock.patch("roms_dashboard.app.time", FakeTime(clock)):
            state = self.make_state(settings=Settings(idle_timeout=0))
            app = DashboardApp(state, FakeBackend([]), Canvas(640, 480, state.theme.bg))
            clock.advance(100000)
            app._check_idle_exit(clock.value)
            self.assertTrue(app.running)

    def test_idle_exit_does_not_fire_when_disabled(self):
        clock = FakeClock()
        with mock.patch("roms_dashboard.app.time", FakeTime(clock)):
            state = self.make_state(settings=Settings(idle_timeout=60))
            app = DashboardApp(
                state, FakeBackend([]), Canvas(640, 480, state.theme.bg), idle_exit=False
            )
            clock.advance(600)
            app._check_idle_exit(clock.value)
            self.assertTrue(app.running)

    def test_idle_exit_does_not_fire_with_no_quit(self):
        clock = FakeClock()
        with mock.patch.dict(os.environ, {"ROM_DASHBOARD_NO_QUIT": "1"}), mock.patch(
            "roms_dashboard.app.time", FakeTime(clock)
        ):
            state = self.make_state(settings=Settings(idle_timeout=60))
            app = DashboardApp(state, FakeBackend([]), Canvas(640, 480, state.theme.bg))
            clock.advance(600)
            app._check_idle_exit(clock.value)
            self.assertTrue(app.running)

    def test_an_action_resets_the_idle_timer(self):
        clock = FakeClock()
        with mock.patch("roms_dashboard.app.time", FakeTime(clock)):
            state = self.make_state(settings=Settings(idle_timeout=60))
            app = DashboardApp(state, FakeBackend([]), Canvas(640, 480, state.theme.bg))
            clock.advance(59)
            app._check_idle_exit(clock.value)
            self.assertTrue(app.running)
            app.handle_action("down")  # input at 59 s restarts the countdown
            app._check_idle_exit(clock.value)
            self.assertTrue(app.running)
            clock.advance(59)
            app._check_idle_exit(clock.value)
            self.assertTrue(app.running)
            clock.advance(1)
            app._check_idle_exit(clock.value)
            self.assertFalse(app.running)

    def test_run_samples_the_battery_once_within_the_interval(self):
        clock = FakeClock()
        state = self.make_state(
            settings=Settings(idle_timeout=0, show_battery=True)
        )
        backend = TickingBackend(clock, step=9.0, script=[[], [], [], ["quit"]])
        with mock.patch("roms_dashboard.app.time", FakeTime(clock)), mock.patch(
            "roms_dashboard.app.power.read_battery", return_value=Battery(42, True)
        ) as read:
            app = DashboardApp(state, backend, Canvas(640, 480, state.theme.bg))
            app.run()
        self.assertEqual(backend.polls, 4)  # 27 s of fake time
        self.assertEqual(read.call_count, 1)  # the first iteration only
        self.assertEqual(state.battery, Battery(42, True))

    def test_run_samples_the_battery_again_after_the_interval(self):
        clock = FakeClock()
        state = self.make_state(
            settings=Settings(idle_timeout=0, show_battery=True)
        )
        backend = TickingBackend(clock, step=30.0, script=[[], ["quit"]])
        with mock.patch("roms_dashboard.app.time", FakeTime(clock)), mock.patch(
            "roms_dashboard.app.power.read_battery", return_value=Battery(7, False)
        ) as read:
            app = DashboardApp(state, backend, Canvas(640, 480, state.theme.bg))
            app.run()
        self.assertEqual(read.call_count, 2)  # first iteration, then 30 s later
        self.assertEqual(state.battery, Battery(7, False))

    def test_run_refreshes_the_clock_when_the_minute_changes(self):
        clock = FakeClock()
        state = self.make_state(
            settings=Settings(idle_timeout=0, show_clock=True)
        )
        backend = TickingBackend(clock, step=60.0, script=[[], [], ["quit"]])
        with mock.patch("roms_dashboard.app.time", FakeTime(clock)), mock.patch(
            "roms_dashboard.app.power.read_battery", return_value=None
        ):
            app = DashboardApp(state, backend, Canvas(640, 480, state.theme.bg))
            app.run()
        self.assertEqual(state.clock, "10:02")  # 10:00, 10:01, 10:02
        self.assertIsNone(state.battery)

    def test_sample_status_does_nothing_while_both_chips_are_hidden(self):
        clock = FakeClock()
        state = self.make_state(settings=Settings(idle_timeout=0))
        with mock.patch("roms_dashboard.app.time", FakeTime(clock)), mock.patch(
            "roms_dashboard.app.power.read_battery", return_value=Battery(42, True)
        ) as read:
            app = DashboardApp(state, FakeBackend([]), Canvas(640, 480, state.theme.bg))
            app.dirty = False
            app.sample_status(clock.value)
            self.assertEqual(state.clock, "")
            self.assertIsNone(state.battery)
            self.assertFalse(app.dirty)
            self.assertEqual(read.call_count, 0)

    def test_sample_status_marks_the_frame_dirty_only_on_a_change(self):
        clock = FakeClock()
        state = self.make_state(
            settings=Settings(
                idle_timeout=0, show_battery=True, show_clock=True
            )
        )
        with mock.patch("roms_dashboard.app.time", FakeTime(clock)), mock.patch(
            "roms_dashboard.app.power.read_battery", return_value=Battery(42, True)
        ) as read:
            app = DashboardApp(state, FakeBackend([]), Canvas(640, 480, state.theme.bg))
            app.dirty = False
            app.sample_status(clock.value)
            self.assertEqual(state.clock, "10:00")
            self.assertEqual(state.battery, Battery(42, True))
            self.assertTrue(app.dirty)  # both chips appear
            app.dirty = False
            app.sample_status(clock.value)
            self.assertFalse(app.dirty)  # same minute, same battery
            clock.advance(60)
            app.sample_status(clock.value)
            self.assertEqual(state.clock, "10:01")
            self.assertTrue(app.dirty)  # the minute changed
            self.assertEqual(read.call_count, 2)  # 60 s later: read again
            app.dirty = False
            clock.advance(30)
            with mock.patch(
                "roms_dashboard.app.power.read_battery", return_value=Battery(43, False)
            ):
                app.sample_status(clock.value)
            self.assertEqual(state.battery, Battery(43, False))
            self.assertEqual(state.clock, "10:01")
            self.assertTrue(app.dirty)  # only the battery changed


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
            for _ in range(SETTINGS_TAB):
                app.handle_action("next_view")
            self.assertEqual(state.tab, SETTINGS_TAB)
            app.handle_action("next_view")  # leaves to tab 0, nothing changed
            self.assertEqual(state.tab, 0)
            self.assertFalse(os.path.exists(path))
            for _ in range(SETTINGS_TAB):
                app.handle_action("next_view")
            for _ in range(3):
                app.handle_action("down")  # theme row
            app.handle_action("accept")  # open theme dropdown
            app.handle_action("down")
            app.handle_action("accept")  # matrix
            app.handle_action("back")  # leaves to the tab we came from and saves
            self.assertEqual(state.tab, TAB_PROFILE)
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

    def test_export_report_writes_next_to_the_settings_file(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            state = self.make_state()
            app = DashboardApp(
                state, FakeBackend([]), self.canvas(state), settings_path=path
            )
            state.set_tab(SETTINGS_TAB)
            for _ in range(SETTINGS_ROWS.index("export_report")):
                app.handle_action("down")  # export_report row
            report_path = os.path.join(td, "report.txt")
            self.assertFalse(state.pending_report)
            app.handle_action("accept")  # open confirmation modal
            self.assertTrue(state.report_confirm)
            self.assertEqual(state.report_confirm_choice, "cancel")
            self.assertEqual(state.report_target_path, report_path)
            self.assertFalse(os.path.exists(report_path))
            app.handle_action("right")  # select Export
            app.handle_action("accept")  # confirm and write
            self.assertFalse(state.report_confirm)
            self.assertFalse(state.pending_report)
            self.assertEqual(state.report_status, "done")
            self.assertEqual(state.report_path, report_path)
            self.assertEqual(state.report_error, "")
            self.assertTrue(os.path.getsize(report_path) > 0)

    def test_export_report_cancel_does_not_write(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            state = self.make_state()
            app = DashboardApp(
                state, FakeBackend([]), self.canvas(state), settings_path=path
            )
            state.set_tab(SETTINGS_TAB)
            state.settings_row = SETTINGS_ROWS.index("export_report")
            app.handle_action("accept")
            self.assertTrue(state.report_confirm)
            self.assertEqual(
                state.report_target_path, os.path.join(td, "report.txt")
            )
            app.handle_action("accept")  # Cancel is selected by default
            self.assertFalse(state.report_confirm)
            self.assertFalse(state.pending_report)
            self.assertEqual(state.report_status, "")
            self.assertFalse(os.path.exists(os.path.join(td, "report.txt")))
            app.handle_action("accept")  # reopen
            app.handle_action("back")  # B cancels
            self.assertFalse(state.report_confirm)
            self.assertFalse(os.path.exists(os.path.join(td, "report.txt")))

    def test_export_report_without_settings_uses_the_default_path(self):
        with tempfile.TemporaryDirectory() as td:
            target = os.path.join(td, "report.txt")
            state = self.make_state()
            app = DashboardApp(state, FakeBackend([]), self.canvas(state))
            state.set_tab(SETTINGS_TAB)
            for _ in range(SETTINGS_ROWS.index("export_report")):
                app.handle_action("down")
            with mock.patch(
                "roms_dashboard.app.report.default_report_path", return_value=target
            ):
                app.handle_action("accept")
                self.assertTrue(state.report_confirm)
                self.assertEqual(state.report_target_path, target)
                app.handle_action("right")
                app.handle_action("accept")
            self.assertEqual(state.report_status, "done")
            self.assertEqual(state.report_path, target)
            self.assertTrue(os.path.getsize(target) > 0)

    def test_export_report_failure_is_reported_and_keeps_the_app_alive(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            state = self.make_state()
            app = DashboardApp(
                state, FakeBackend([]), self.canvas(state), settings_path=path
            )
            state.set_tab(SETTINGS_TAB)
            for _ in range(SETTINGS_ROWS.index("export_report")):
                app.handle_action("down")
            with mock.patch(
                "roms_dashboard.app.report.write_report",
                side_effect=OSError("read-only"),
            ):
                app.handle_action("accept")
                app.handle_action("right")
                app.handle_action("accept")
            self.assertEqual(state.report_status, "error")
            self.assertIn("read-only", state.report_error)
            self.assertFalse(state.pending_report)
            self.assertTrue(app.running)
            self.assertFalse(os.path.exists(os.path.join(td, "report.txt")))

    def test_export_report_value_error_is_reported_and_keeps_the_app_alive(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            state = self.make_state()
            app = DashboardApp(
                state, FakeBackend([]), self.canvas(state), settings_path=path
            )
            state.set_tab(SETTINGS_TAB)
            for _ in range(SETTINGS_ROWS.index("export_report")):
                app.handle_action("down")
            with mock.patch(
                "roms_dashboard.app.report.write_report",
                side_effect=ValueError("surrogates not allowed"),
            ):
                app.handle_action("accept")
                app.handle_action("right")
                app.handle_action("accept")
            self.assertEqual(state.report_status, "error")
            self.assertIn("surrogates not allowed", state.report_error)
            self.assertFalse(state.pending_report)
            self.assertTrue(app.running)
            self.assertFalse(os.path.exists(os.path.join(td, "report.txt")))

    def test_entering_the_settings_tab_clears_the_previous_status(self):
        state = self.make_state()
        app = DashboardApp(state, FakeBackend([]), self.canvas(state))
        state.report_status = "done"
        state.report_path = os.path.join("userdata", "report.txt")
        state.report_error = "old"
        app.handle_action("next_view")
        self.assertEqual(state.report_status, "done")  # not the settings tab yet
        for _ in range(SETTINGS_TAB - 1):
            app.handle_action("next_view")
        self.assertEqual(state.tab, SETTINGS_TAB)
        self.assertEqual(state.report_status, "")
        self.assertEqual(state.report_error, "")
        # Staying on the tab keeps a new status.
        state.report_status = "error"
        app.handle_action("down")
        self.assertEqual(state.report_status, "error")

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
        app.handle_action("accept")  # open theme dropdown
        app.handle_action("down")
        app.handle_action("accept")  # matrix
        self.assertEqual(state.settings.theme, "matrix")
        self.assertIsNotNone(state.anim_started)
        app.handle_action("up")  # language row
        state.anim_started = None
        app.handle_action("accept")  # open language dropdown
        app.handle_action("down")
        app.handle_action("accept")  # es
        self.assertEqual(state.settings.language, "es")
        self.assertIsNone(state.anim_started)
        app.handle_action("down")  # moving a row does not animate either
        self.assertIsNone(state.anim_started)


if __name__ == "__main__":
    unittest.main()
