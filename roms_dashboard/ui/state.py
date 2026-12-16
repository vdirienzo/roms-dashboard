"""Pure navigation/filter/settings state for the dashboard (no SDL imports)."""

from __future__ import annotations

import time
from dataclasses import replace

from .. import aggregate
from ..model import Snapshot, SystemStats
from ..settings import LANGUAGES, THEME_NAMES, Settings
from .i18n import tr
from .theme import Theme, get_theme

ANIM_DURATION_MS = 520
ANIM_STAGGER_MS = 32
ANIM_TOTAL_MS = 900

# Tab identifiers; the visible titles come from the catalog (tab.<id>).
TABS = ("overview", "systems", "storage", "scraping", "settings")
SETTINGS_TAB = TABS.index("settings")
# Rows of the settings window, top to bottom.
SETTINGS_ROWS = ("sync_on_start", "force_sync", "language", "theme")

SORT_KEYS = aggregate.SORT_KEYS
SORT_LABELS = {
    "games": "ROMs",
    "size": "Size",
    "name": "Name",
    "coverage": "Coverage",
}
SCRAPE_FILTERS = aggregate.SCRAPE_FILTERS
SCRAPE_FILTER_LABELS = {
    "all": "All",
    "complete": "Complete",
    "missing_image": "Missing images",
    "missing_desc": "Missing descriptions",
    "unlisted": "Unlisted",
}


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
        self.anim_started: float | None = None
        # Settings window.
        self.settings_row = 0
        self.pending_sync = False
        self.settings_error = ""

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

    def _cycle(self, names: tuple[str, ...], field: str, delta: int) -> None:
        current = getattr(self.settings, field)
        index = names.index(current) if current in names else 0
        self._set(field, names[(index + delta) % len(names)])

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
        if self.ext_filter and self.ext_filter not in self.extension_options:
            self.ext_filter = None
        for tab in range(len(TABS)):
            count = len(self._systems_for_tab(tab))
            self._selection[tab] = min(self._selection[tab], max(0, count - 1))

    # ----- navigation -----

    @property
    def selected(self) -> int:
        return self._selection[self.tab]

    @selected.setter
    def selected(self, value: int) -> None:
        count = len(self.current_systems())
        if count <= 0:
            self._selection[self.tab] = 0
        else:
            self._selection[self.tab] = max(0, min(int(value), count - 1))

    def set_tab(self, index: int) -> None:
        target = index % len(TABS)
        if target == SETTINGS_TAB and self.tab != SETTINGS_TAB:
            self._prev_tab = self.tab
        self.tab = target

    def _systems_for_tab(self, tab: int) -> list[SystemStats]:
        systems = self.snapshot.systems
        if tab == 1:
            ordered = aggregate.sort_systems(systems, self.sort_key, self.ext_filter)
            if self.ext_filter is not None:
                ordered = [
                    s
                    for s in ordered
                    if aggregate.system_games_for_ext(s, self.ext_filter) > 0
                ]
            return ordered
        if tab == 2:
            return aggregate.sort_systems(systems, "size")
        if tab == 3:
            return aggregate.sort_systems(
                systems, "coverage", filter_name=self.scrape_filter
            )
        return []

    def current_systems(self) -> list[SystemStats]:
        return self._systems_for_tab(self.tab)

    def selected_system(self) -> SystemStats | None:
        systems = self.current_systems()
        if not systems:
            return None
        return systems[min(self.selected, len(systems) - 1)]

    def move(self, delta: int) -> None:
        count = len(self.current_systems())
        if count <= 0:
            self._selection[self.tab] = 0
            return
        self._selection[self.tab] = max(
            0, min(self._selection[self.tab] + delta, count - 1)
        )

    # ----- sort and filters (kept for a future definition) -----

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
        # accept and back are ignored outside the settings tab. The
        # face-button actions (sort, extension filter, scrape filter) are
        # not defined yet: no button is bound to them and the views do not
        # advertise them. The cycle_* helpers stay available for a future
        # definition.

    def _handle_settings_action(self, action: str) -> None:
        row = SETTINGS_ROWS[self.settings_row]
        if action == "up":
            self.settings_row = max(0, self.settings_row - 1)
        elif action == "down":
            self.settings_row = min(len(SETTINGS_ROWS) - 1, self.settings_row + 1)
        elif action == "left":
            self._change_row(row, -1)
        elif action == "right":
            self._change_row(row, 1)
        elif action == "accept":
            self._accept_row(row)
        elif action == "back":
            self.set_tab(self._prev_tab)

    def _change_row(self, row: str, delta: int) -> None:
        if row == "sync_on_start":
            self._set("sync_on_start", delta > 0)
        elif row == "language":
            self._cycle(LANGUAGES, "language", delta)
        elif row == "theme":
            self._cycle(THEME_NAMES, "theme", delta)
        # "force_sync": left and right do nothing.

    def _accept_row(self, row: str) -> None:
        if row == "sync_on_start":
            self._set("sync_on_start", not self.settings.sync_on_start)
        elif row == "force_sync":
            if self.sync_enabled and not self.scanning:
                self.pending_sync = True
        else:
            self._change_row(row, 1)
