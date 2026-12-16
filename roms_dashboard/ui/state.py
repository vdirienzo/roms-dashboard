"""Pure navigation/filter state for the dashboard (no SDL imports)."""

from __future__ import annotations

import time

from .. import aggregate
from ..model import Snapshot, SystemStats

ANIM_DURATION_MS = 520
ANIM_STAGGER_MS = 32
ANIM_TOTAL_MS = 900

TABS = ("Overview", "Systems", "Storage", "Scraping")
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
    def __init__(self, snapshot: Snapshot):
        self.snapshot = snapshot
        self.tab = 0
        self.sort_key = "games"
        self.ext_filter: str | None = None
        self.scrape_filter = "all"
        self._selection = {i: 0 for i in range(len(TABS))}
        self.scanning = False
        self.status_text = ""
        self.status_error = False
        self.anim_started: float | None = None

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
        self.tab = index % len(TABS)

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

    def handle_action(self, action: str) -> None:
        if action == "left":
            self.set_tab(self.tab - 1)
        elif action == "right":
            self.set_tab(self.tab + 1)
        elif action == "up":
            self.move(-1)
        elif action == "down":
            self.move(1)
        # The face-button actions (sort, extension filter, scrape filter) are
        # not defined yet: no button is bound to them and the views do not
        # advertise them. The cycle_* helpers stay available for a future
        # definition.
