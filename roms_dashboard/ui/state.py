"""Pure navigation/filter/settings state for the dashboard (no SDL imports)."""

from __future__ import annotations

import time
from dataclasses import replace

from .. import aggregate, power
from ..model import Snapshot, SystemStats
from ..settings import IDLE_TIMEOUTS, LANGUAGES, THEME_NAMES, Settings
from .i18n import LANGUAGE_NAMES, tr
from .theme import THEME_LABELS, Theme, get_theme

ANIM_DURATION_MS = 520
ANIM_STAGGER_MS = 32
ANIM_TOTAL_MS = 900

# Tab identifiers; the visible titles come from the catalog (tab.<id>).
TABS = (
    "overview",
    "systems",
    "storage",
    "scraping",
    "health",
    "profile",
    "settings",
)
SETTINGS_TAB = TABS.index("settings")
TAB_OVERVIEW = TABS.index("overview")
TAB_SYSTEMS = TABS.index("systems")
TAB_STORAGE = TABS.index("storage")
TAB_SCRAPING = TABS.index("scraping")
TAB_HEALTH = TABS.index("health")
TAB_PROFILE = TABS.index("profile")
# Tabs with a selectable list, and the rows each list shows on one screen.
LIST_TABS = (TAB_SYSTEMS, TAB_STORAGE, TAB_SCRAPING, TAB_HEALTH)
PAGE_STEPS = {TAB_SYSTEMS: 12, TAB_STORAGE: 9, TAB_SCRAPING: 9, TAB_HEALTH: 12}
# Rows of the settings window, top to bottom.
SETTINGS_ROWS = (
    "sync_on_start",
    "force_sync",
    "language",
    "theme",
    "show_battery",
    "show_clock",
    "export_report",
    "idle_timeout",
)
SETTINGS_CHOICE_ROWS = ("language", "theme", "idle_timeout")
REPORT_CHOICE_CANCEL = "cancel"
REPORT_CHOICE_EXPORT = "export"

SORT_KEYS = aggregate.SORT_KEYS
SCRAPE_FILTERS = aggregate.SCRAPE_FILTERS


class DashboardState:
    def __init__(
        self,
        snapshot: Snapshot,
        settings: Settings | None = None,
        overrides: dict[str, str] | None = None,
        sync_enabled: bool = True,
    ):
        self.snapshot = snapshot
        # What a save writes when nothing changed in the window.
        self._saved = replace(settings) if settings is not None else Settings()
        # Effective settings: the loaded ones plus the one-run overrides.
        self.settings = replace(self._saved)
        for name, value in (overrides or {}).items():
            if name in ("language", "theme"):
                setattr(self.settings, name, value)
        self._dirty_fields: set[str] = set()
        # False in --demo, where Force sync is disabled.
        self.sync_enabled = sync_enabled
        self.tab = 0
        self._prev_tab = 0
        self.sort_key = "games"
        self.ext_filter: str | None = None
        self.scrape_filter = "all"
        self._selection = {i: 0 for i in range(len(TABS))}
        self.scanning = False
        self.status_text = ""
        self.status_error = False
        # Header chips: filled in by the app and by the preview.
        self.battery: power.Battery | None = None
        self.clock = ""
        # Progress of the running scan and the change summary of the last one.
        self.scan_done = 0
        self.scan_total = 0
        self.last_delta: aggregate.Delta | None = None
        # Findings of the current snapshot, computed once per snapshot.
        self._findings = aggregate.findings(snapshot)
        self.anim_started: float | None = None
        # Settings window.
        self.settings_row = 0
        # Row whose dropdown is open, and the option highlighted in it.
        self.settings_dropdown: str | None = None
        self.settings_dropdown_index = 0
        self.pending_sync = False
        self.settings_error = ""
        # Text report: confirmation modal, then written by the app.
        self.report_confirm = False
        self.report_confirm_choice = REPORT_CHOICE_CANCEL
        self.report_target_path = ""
        self.pending_report = False
        self.report_status = ""  # "" | "done" | "error"
        self.report_path = ""
        self.report_error = ""

    # ----- theme, language and saving -----

    @property
    def theme(self) -> Theme:
        return get_theme(self.settings.theme)

    def tr(self, key: str, **params: object) -> str:
        return tr(self.settings.language, key, **params)

    def tab_title(self, index: int) -> str:
        return self.tr(f"tab.{TABS[index]}")

    def settings_to_save(self) -> Settings | None:
        """The settings to write, or None when nothing changed in the window."""
        if not self._dirty_fields:
            return None
        pending = replace(
            self._saved,
            **{name: getattr(self.settings, name) for name in self._dirty_fields},
        )
        return pending if pending != self._saved else None

    @property
    def settings_dirty(self) -> bool:
        return self.settings_to_save() is not None

    def mark_settings_saved(self, settings: Settings) -> None:
        self._saved = replace(settings)
        self._dirty_fields.clear()
        self.settings_error = ""

    def _set(self, field: str, value: object) -> None:
        if getattr(self.settings, field) == value:
            return
        setattr(self.settings, field, value)
        self._dirty_fields.add(field)

    def settings_dropdown_options(
        self, row: str | None = None
    ) -> list[tuple[object, str]]:
        """The (value, label) options of a choice row's dropdown."""
        row = self.settings_dropdown if row is None else row
        if row == "language":
            return [(code, LANGUAGE_NAMES[code]) for code in LANGUAGES]
        if row == "theme":
            return [(name, THEME_LABELS[name]) for name in THEME_NAMES]
        if row == "idle_timeout":
            options: list[tuple[object, str]] = []
            for seconds in IDLE_TIMEOUTS:
                if seconds == 0:
                    label = self.tr("settings.idle_never")
                else:
                    label = self.tr(
                        "settings.idle_minutes", minutes=str(seconds // 60)
                    )
                options.append((seconds, label))
            return options
        return []

    def _open_settings_dropdown(self, row: str) -> None:
        options = self.settings_dropdown_options(row)
        if not options:
            return
        current = getattr(self.settings, row)
        values = [value for value, _ in options]
        self.settings_dropdown = row
        self.settings_dropdown_index = values.index(current) if current in values else 0

    # ----- animation and data -----

    def start_animation(self, now: float | None = None) -> None:
        self.anim_started = time.monotonic() if now is None else now

    def is_animating(self, now: float | None = None) -> bool:
        if self.anim_started is None:
            return False
        current = time.monotonic() if now is None else now
        return (current - self.anim_started) * 1000.0 < ANIM_TOTAL_MS

    def update_snapshot(self, snapshot: Snapshot) -> None:
        self.snapshot = snapshot
        self._findings = aggregate.findings(snapshot)
        if self.ext_filter and self.ext_filter not in self.extension_options:
            self.ext_filter = None
        for tab in range(len(TABS)):
            count = len(self._rows_for_tab(tab))
            self._selection[tab] = min(self._selection[tab], max(0, count - 1))

    # ----- navigation -----

    @property
    def selected(self) -> int:
        return self._selection[self.tab]

    @selected.setter
    def selected(self, value: int) -> None:
        count = len(self._rows_for_tab(self.tab))
        if count <= 0:
            self._selection[self.tab] = 0
        else:
            self._selection[self.tab] = max(0, min(int(value), count - 1))

    def set_tab(self, index: int) -> None:
        target = index % len(TABS)
        if target != self.tab:
            self.settings_dropdown = None
            self.report_confirm = False
            self.report_confirm_choice = REPORT_CHOICE_CANCEL
        if target == SETTINGS_TAB and self.tab != SETTINGS_TAB:
            self._prev_tab = self.tab
        self.tab = target

    def _systems_for_tab(self, tab: int) -> list[SystemStats]:
        systems = self.snapshot.systems
        if tab == TAB_SYSTEMS:
            ordered = aggregate.sort_systems(systems, self.sort_key, self.ext_filter)
            if self.ext_filter is not None:
                ordered = [
                    s
                    for s in ordered
                    if aggregate.system_games_for_ext(s, self.ext_filter) > 0
                ]
            return ordered
        if tab == TAB_STORAGE:
            return aggregate.sort_systems(systems, "size")
        if tab == TAB_SCRAPING:
            return aggregate.sort_systems(
                systems, "coverage", filter_name=self.scrape_filter
            )
        return []

    def _rows_for_tab(self, tab: int) -> list[SystemStats] | list[aggregate.Finding]:
        """The selectable rows of a tab: findings on Health, systems elsewhere."""
        if tab == TAB_HEALTH:
            return self._findings
        return self._systems_for_tab(tab)

    def current_systems(self) -> list[SystemStats]:
        return self._systems_for_tab(self.tab)

    def current_findings(self) -> list[aggregate.Finding]:
        return self._findings if self.tab == TAB_HEALTH else []

    def selected_system(self) -> SystemStats | None:
        systems = self.current_systems()
        if not systems:
            return None
        return systems[min(self.selected, len(systems) - 1)]

    def selected_finding(self) -> aggregate.Finding | None:
        findings = self.current_findings()
        if not findings:
            return None
        return findings[min(self.selected, len(findings) - 1)]

    def move(self, delta: int) -> None:
        count = len(self._rows_for_tab(self.tab))
        if count <= 0:
            self._selection[self.tab] = 0
            return
        self._selection[self.tab] = max(
            0, min(self._selection[self.tab] + delta, count - 1)
        )

    # ----- sort and filters -----

    def cycle_sort(self) -> None:
        idx = SORT_KEYS.index(self.sort_key)
        self.sort_key = SORT_KEYS[(idx + 1) % len(SORT_KEYS)]
        self._selection[self.tab] = 0

    @property
    def extension_options(self) -> list[str | None]:
        return [None] + aggregate.all_extensions(self.snapshot.systems)

    def cycle_extension(self) -> None:
        options = self.extension_options
        try:
            idx = options.index(self.ext_filter)
        except ValueError:
            idx = 0
        self.ext_filter = options[(idx + 1) % len(options)]
        self._selection[self.tab] = 0

    def clear_extension(self) -> None:
        self.ext_filter = None
        self._selection[self.tab] = 0

    def cycle_scrape_filter(self) -> None:
        idx = SCRAPE_FILTERS.index(self.scrape_filter)
        self.scrape_filter = SCRAPE_FILTERS[(idx + 1) % len(SCRAPE_FILTERS)]
        self._selection[self.tab] = 0

    # ----- actions -----

    def handle_action(self, action: str) -> None:
        if action == "prev_view":
            self.set_tab(self.tab - 1)
        elif action == "next_view":
            self.set_tab(self.tab + 1)
        elif self.tab == SETTINGS_TAB:
            self._handle_settings_action(action)
        elif action == "left":
            self.set_tab(self.tab - 1)
        elif action == "right":
            self.set_tab(self.tab + 1)
        elif action == "up":
            self.move(-1)
        elif action == "down":
            self.move(1)
        elif action == "sort":
            if self.tab == TAB_SYSTEMS:
                self.cycle_sort()
        elif action == "filter":
            if self.tab == TAB_SYSTEMS:
                self.cycle_extension()
            elif self.tab == TAB_SCRAPING:
                self.cycle_scrape_filter()
        elif action in ("page_up", "page_down") and self.tab in LIST_TABS:
            step = PAGE_STEPS.get(self.tab, 1)
            self.move(-step if action == "page_up" else step)
        # accept and back are ignored outside the settings tab, and so are
        # unknown actions and the face-button actions on the tabs that do
        # not use them.

    def _handle_settings_action(self, action: str) -> None:
        if self.settings_dropdown is not None:
            self._handle_settings_dropdown_action(action)
            return
        if self.report_confirm:
            self._handle_report_confirm_action(action)
            return
        row = SETTINGS_ROWS[self.settings_row]
        if action == "up":
            self.settings_row = max(0, self.settings_row - 1)
        elif action == "down":
            self.settings_row = min(len(SETTINGS_ROWS) - 1, self.settings_row + 1)
        elif action == "left":
            self.set_tab(self.tab - 1)
        elif action == "right":
            self.set_tab(self.tab + 1)
        elif action == "accept":
            self._accept_row(row)
        elif action == "back":
            self.set_tab(self._prev_tab)

    def _handle_report_confirm_action(self, action: str) -> None:
        if action in ("left", "up"):
            self.report_confirm_choice = REPORT_CHOICE_CANCEL
        elif action in ("right", "down"):
            self.report_confirm_choice = REPORT_CHOICE_EXPORT
        elif action == "accept":
            self.pending_report = self.report_confirm_choice == REPORT_CHOICE_EXPORT
            self.report_confirm = False
            self.report_confirm_choice = REPORT_CHOICE_CANCEL
        elif action == "back":
            self.report_confirm = False
            self.report_confirm_choice = REPORT_CHOICE_CANCEL

    def _handle_settings_dropdown_action(self, action: str) -> None:
        row = self.settings_dropdown
        options = self.settings_dropdown_options(row)
        if not options:
            self.settings_dropdown = None
            return
        count = len(options)
        if action in ("up", "left"):
            self.settings_dropdown_index = (self.settings_dropdown_index - 1) % count
        elif action in ("down", "right"):
            self.settings_dropdown_index = (self.settings_dropdown_index + 1) % count
        elif action == "accept":
            value = options[self.settings_dropdown_index][0]
            self.settings_dropdown = None
            self._set(row, value)
        elif action == "back":
            self.settings_dropdown = None

    def _accept_row(self, row: str) -> None:
        if row in ("sync_on_start", "show_battery", "show_clock"):
            self._set(row, not getattr(self.settings, row))
        elif row == "force_sync":
            if self.sync_enabled and not self.scanning:
                self.pending_sync = True
        elif row == "export_report":
            # Ask first; the app fills in the target path shown in the modal.
            self.report_confirm = True
            self.report_confirm_choice = REPORT_CHOICE_CANCEL
            self.report_target_path = ""
        elif row in SETTINGS_CHOICE_ROWS:
            self._open_settings_dropdown(row)
