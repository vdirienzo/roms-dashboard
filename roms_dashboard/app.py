"""Interactive application loop and background scanner orchestration."""

from __future__ import annotations

import os
import threading
import time
from typing import Callable

from . import aggregate, power, report, scanner
from .model import Snapshot, load_snapshot, save_snapshot
from .settings import save_settings
from .ui import views
from .ui.state import SETTINGS_TAB, DashboardState

DEFAULT_CACHE = "/userdata/system/tools/roms-dashboard/cache.json"

# Seconds between two battery readings; the clock is refreshed on every frame.
BATTERY_INTERVAL = 30.0


def default_cache_path() -> str:
    return os.environ.get("ROM_DASHBOARD_CACHE") or DEFAULT_CACHE


class ScanWorker:
    def __init__(self, roms_root: str, es_systems_path: str, userdata: str):
        self.roms_root = roms_root
        self.es_systems_path = es_systems_path
        self.userdata = userdata
        self.snapshot: Snapshot | None = None
        self.error: BaseException | None = None
        self.finished = False
        self.started = False
        self.progress_done = 0
        self.progress_total = 0
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self.started:
            return
        self.started = True
        self._thread = threading.Thread(target=self._run, name="roms-scan", daemon=True)
        self._thread.start()

    def _report(self, done: int, total: int) -> None:
        """Store how far the scan is; the UI loop reads it on the next frame."""
        self.progress_done = done
        self.progress_total = total

    def _run(self) -> None:
        try:
            self.snapshot = scanner.scan(
                roms_root=self.roms_root,
                es_systems_path=self.es_systems_path,
                userdata=self.userdata,
                progress=self._report,
            )
        except BaseException as exc:  # noqa: BLE001 - report any scan failure to the UI
            self.error = exc
        finally:
            self.finished = True


class DashboardApp:
    def __init__(
        self,
        state: DashboardState,
        backend,
        canvas,
        worker: ScanWorker | None = None,
        cache_path: str | None = None,
        scan_factory: Callable[[], ScanWorker | None] | None = None,
        settings_path: str | None = None,
        idle_exit: bool = True,
    ):
        self.state = state
        self.backend = backend
        self.canvas = canvas
        self.worker = worker
        self.cache_path = cache_path
        self.scan_factory = scan_factory
        self.settings_path = settings_path
        self.idle_exit = idle_exit
        self.running = True
        self.dirty = True
        self._worker_handled = False
        self._last_input = time.monotonic()
        self._battery_read_at: float | None = None
        # Diagnostic switches (see ui/sdl.py): log every action and optionally
        # keep the loop alive so a full button sequence can be recorded.
        self._no_quit = bool(os.environ.get("ROM_DASHBOARD_NO_QUIT"))
        if worker is not None:
            self.state.scanning = True
            worker.start()
        self.state.start_animation()

    def _save_cache(self, snapshot: Snapshot) -> None:
        if not self.cache_path:
            return
        try:
            save_snapshot(self.cache_path, snapshot)
        except (OSError, ValueError):
            pass

    def _save_settings(self) -> None:
        pending = self.state.settings_to_save()
        if pending is None or not self.settings_path:
            return
        try:
            save_settings(self.settings_path, pending)
        except OSError as exc:
            self.state.settings_error = str(exc)
            self._log(f"settings save failed: {exc}")
            return
        self.state.mark_settings_saved(pending)
        self._log(f"settings saved path={self.settings_path}")

    def _report_path(self) -> str:
        """The target of the text report, shown in the confirmation modal."""
        if self.settings_path:
            return os.path.join(os.path.dirname(self.settings_path), "report.txt")
        return report.default_report_path()

    def _export_report(self) -> None:
        """Write the text report next to the settings file, or to its default path."""
        path = self._report_path()
        try:
            report.write_report(path, self.state.snapshot, self.state.settings.language)
        except (OSError, ValueError) as exc:
            self.state.report_status = "error"
            self.state.report_error = str(exc)
            self._log(f"report export failed: {exc}")
            return
        self.state.report_status = "done"
        self.state.report_path = path
        self.state.report_error = ""

    def _start_scan(self) -> None:
        if self.state.scanning or self.scan_factory is None:
            return
        worker = self.scan_factory()
        if worker is None:
            return
        self.worker = worker
        self._worker_handled = False
        self.state.scanning = True
        self.state.scan_done = 0
        self.state.scan_total = 0
        worker.start()

    def check_worker(self) -> None:
        worker = self.worker
        if worker is None or self._worker_handled or not worker.finished:
            return
        self._worker_handled = True
        # A finished scan restarts the idle timer, so its result stays on
        # screen for a full timeout however long the scan took.
        self._last_input = time.monotonic()
        self.state.scanning = False
        self.state.scan_done = 0
        self.state.scan_total = 0
        if worker.error is not None:
            self.state.status_error = True
            self.state.status_text = f"Scan error: {worker.error}"
        elif worker.snapshot is not None:
            previous = self.state.snapshot
            if previous.systems and previous.generated_at > 0:
                self.state.last_delta = aggregate.delta(previous, worker.snapshot)
            else:
                self.state.last_delta = None
            self.state.update_snapshot(worker.snapshot)
            self.state.status_error = False
            self.state.status_text = ""
            self.state.start_animation()
            self._save_cache(worker.snapshot)
        self.dirty = True

    def _log(self, message: str) -> None:
        logger = getattr(self.backend, "log", None)
        if logger is not None:
            logger(message)

    def sample_status(self, now: float) -> None:
        """Refresh the enabled header chips.

        The clock is refreshed on every call when Show clock is on; the
        battery is read at most every BATTERY_INTERVAL seconds (the first
        call reads it) when Show battery is on. Hidden chips are not sampled.
        """
        if self.state.settings.show_battery and (
            self._battery_read_at is None
            or now - self._battery_read_at >= BATTERY_INTERVAL
        ):
            self._battery_read_at = now
            battery = power.read_battery()
            if battery != self.state.battery:
                self.state.battery = battery
                self.dirty = True
        if self.state.settings.show_clock:
            clock = time.strftime("%H:%M")
            if clock != self.state.clock:
                self.state.clock = clock
                self.dirty = True

    def _check_idle_exit(self, now: float) -> None:
        """Leave the app after the configured time without input.

        A running scan postpones the exit, and a finished scan restarts the
        timer (see check_worker), so the user gets a full timeout to look at
        the result of a scan that took longer than the timeout.
        """
        timeout = self.state.settings.idle_timeout
        if not self.idle_exit or self._no_quit or timeout <= 0:
            return
        if self.state.scanning:
            return
        idle = now - self._last_input
        if idle < timeout:
            return
        self._log(f"idle exit after {int(idle)}s")
        self._save_settings()
        self.running = False

    def handle_action(self, action: str) -> None:
        self._last_input = time.monotonic()
        if action == "quit":
            self._log(f"action=quit no_quit={self._no_quit}")
            self._save_settings()
            if not self._no_quit:
                self.running = False
            return
        before_selected = self.state.selected
        before_tab = self.state.tab
        before = (
            self.state.tab,
            self.state.sort_key,
            self.state.ext_filter,
            self.state.scrape_filter,
            self.state.settings.theme,
        )
        self.state.handle_action(action)
        if self.state.report_confirm:
            self.state.report_target_path = self._report_path()
        after = (
            self.state.tab,
            self.state.sort_key,
            self.state.ext_filter,
            self.state.scrape_filter,
            self.state.settings.theme,
        )
        if after != before:
            self.state.start_animation()
        elif self.state.selected != before_selected:
            # Moving inside the current deck updates the detail panel in place;
            # it must not replay the bar-grow animation.
            self.state.anim_started = None
        if before_tab != SETTINGS_TAB and self.state.tab == SETTINGS_TAB:
            # Every visit of the settings window starts without an old result.
            self.state.report_status = ""
            self.state.report_error = ""
        if before_tab == SETTINGS_TAB and self.state.tab != SETTINGS_TAB:
            self._save_settings()
        if self.state.pending_sync:
            self.state.pending_sync = False
            self._start_scan()
        if self.state.pending_report:
            self.state.pending_report = False
            self._export_report()
        self._log(
            f"action={action} tab={self.state.tab} selected={self.state.selected}"
            f" sort={self.state.sort_key} ext={self.state.ext_filter}"
            f" scrape={self.state.scrape_filter}"
            f" lang={self.state.settings.language} theme={self.state.settings.theme}"
            f" row={self.state.settings_row}"
            f" dropdown={self.state.settings_dropdown}"
            f" sync_on_start={self.state.settings.sync_on_start}"
            f" show_battery={self.state.settings.show_battery}"
            f" show_clock={self.state.settings.show_clock}"
            f" report={self.state.report_status}"
        )
        self.dirty = True

    def run(self) -> None:
        last_pulse = 0.0
        was_animating = False
        while self.running:
            if self.state.scanning and self.worker is not None:
                done = getattr(self.worker, "progress_done", 0)
                total = getattr(self.worker, "progress_total", 0)
                if (done, total) != (self.state.scan_done, self.state.scan_total):
                    self.state.scan_done = done
                    self.state.scan_total = total
                    self.dirty = True
            now = time.monotonic()
            self.sample_status(now)
            animating = self.state.is_animating(now)
            if animating or was_animating:
                self.dirty = True
            was_animating = animating
            if self.state.scanning and now - last_pulse >= 0.4:
                self.dirty = True
                last_pulse = now
            if self.dirty:
                views.render_dashboard(self.canvas, self.state, now=now)
                self.backend.present(self.canvas)
                self.dirty = False
            if animating:
                timeout = 16
            elif self.state.scanning:
                timeout = 50
            else:
                timeout = 120
            actions = self.backend.poll_events(timeout)
            for action in actions:
                self.handle_action(action)
                if not self.running:
                    break
            self.check_worker()
            self._check_idle_exit(now)
        self._save_settings()
