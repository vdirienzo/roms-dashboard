import unittest
from unittest import mock

from roms_dashboard import aggregate
from roms_dashboard.model import Snapshot, SystemStats
from roms_dashboard.settings import IDLE_TIMEOUTS, LANGUAGES, THEME_NAMES, Settings
from roms_dashboard.ui.state import (
    LIST_TABS,
    PAGE_STEPS,
    SCRAPE_FILTERS,
    SETTINGS_ROWS,
    SETTINGS_TAB,
    SORT_KEYS,
    TAB_HEALTH,
    TAB_OVERVIEW,
    TAB_PROFILE,
    TAB_SCRAPING,
    TAB_STORAGE,
    TAB_SYSTEMS,
    TABS,
    DashboardState,
)
from roms_dashboard.ui.theme import THEMES


def make_state(**kwargs) -> DashboardState:
    return DashboardState(Snapshot(), **kwargs)


def sample_snapshot() -> Snapshot:
    """Two systems with three extensions and five findings for Health."""
    return Snapshot(
        systems=[
            SystemStats(
                name="snes",
                display_name="Super Nintendo",
                known=True,
                games=10,
                extensions={"sfc": 7, "7z": 3},
                ext_sizes={"sfc": 700, "7z": 300},
                unlisted=3,
                ghost=1,
                missing_image=2,
            ),
            SystemStats(
                name="psx",
                display_name="PlayStation",
                known=True,
                games=4,
                extensions={"chd": 4},
                ext_sizes={"chd": 400},
            ),
        ],
        storage_total=100,
        storage_free=5,
        warnings=["one", "two"],
    )


def many_systems(count: int) -> list[SystemStats]:
    return [
        SystemStats(
            name=f"sys{index:02d}",
            display_name=f"System {index:02d}",
            known=True,
            games=count - index,
        )
        for index in range(count)
    ]


class SettingsStateTests(unittest.TestCase):
    def test_defaults(self):
        state = make_state()
        self.assertEqual(state.settings, Settings())
        self.assertIs(state.theme, THEMES["cyberpunk"])
        self.assertEqual(state.tr("status.scanning"), "SCANNING")
        self.assertEqual(state.tab_title(TAB_OVERVIEW), "Overview")
        self.assertEqual(state.tab_title(TAB_HEALTH), "Health")
        self.assertEqual(state.tab_title(SETTINGS_TAB), "Settings")
        self.assertEqual(state.settings_row, 0)
        self.assertFalse(state.settings.show_battery)
        self.assertFalse(state.settings.show_clock)
        self.assertIsNone(state.settings_dropdown)
        self.assertEqual(state.settings_dropdown_index, 0)
        self.assertFalse(state.report_confirm)
        self.assertEqual(state.report_confirm_choice, "cancel")
        self.assertEqual(state.report_target_path, "")
        self.assertFalse(state.pending_sync)
        self.assertFalse(state.pending_report)
        self.assertEqual(state.report_status, "")
        self.assertEqual(state.report_path, "")
        self.assertEqual(state.report_error, "")
        self.assertFalse(state.settings_dirty)
        self.assertEqual(state.settings_error, "")
        self.assertTrue(state.sync_enabled)
        self.assertIsNone(state.battery)
        self.assertEqual(state.clock, "")

    def test_settings_and_overrides(self):
        loaded = Settings(language="fr", theme="matrix", sync_on_start=False)
        state = make_state(settings=loaded, overrides={"language": "es"})
        self.assertEqual(state.settings.language, "es")
        self.assertEqual(state.settings.theme, "matrix")
        self.assertFalse(state.settings.sync_on_start)
        self.assertIs(state.theme, THEMES["matrix"])
        # The loaded object is not mutated and the override is not saved.
        self.assertEqual(loaded.language, "fr")
        self.assertIsNone(state.settings_to_save())

    def test_unknown_override_names_are_ignored(self):
        state = make_state(overrides={"sync_on_start": "no"})
        self.assertTrue(state.settings.sync_on_start)

    def test_theme_follows_the_settings(self):
        state = make_state(settings=Settings(theme="game_boy"))
        self.assertIs(state.theme, THEMES["game_boy"])
        state.settings.theme = "matrix"
        self.assertIs(state.theme, THEMES["matrix"])

    def test_enter_settings_and_leave_with_back(self):
        state = make_state()
        state.set_tab(TAB_STORAGE)
        for _ in range(SETTINGS_TAB - TAB_STORAGE):
            state.handle_action("next_view")
        self.assertEqual(state.tab, SETTINGS_TAB)
        state.handle_action("back")
        self.assertEqual(state.tab, TAB_PROFILE)  # the tab we came from
        state.handle_action("prev_view")
        self.assertEqual(state.tab, TAB_HEALTH)
        state.handle_action("left")
        self.assertEqual(state.tab, TAB_SCRAPING)
        state.handle_action("right")
        self.assertEqual(state.tab, TAB_HEALTH)
        state.set_tab(SETTINGS_TAB)
        state.handle_action("back")
        self.assertEqual(state.tab, TAB_HEALTH)

    def test_left_and_right_switch_tabs_including_from_settings(self):
        state = make_state()
        state.handle_action("right")
        self.assertEqual(state.tab, TAB_SYSTEMS)
        state.set_tab(SETTINGS_TAB)
        state.handle_action("right")  # wraps from Settings to Overview
        self.assertEqual(state.tab, TAB_OVERVIEW)
        self.assertIsNone(state.settings_to_save())
        state.handle_action("left")  # and back to Settings
        self.assertEqual(state.tab, SETTINGS_TAB)
        state.handle_action("left")  # to the previous tab (Profile)
        self.assertEqual(state.tab, TAB_PROFILE)
        self.assertTrue(state.settings.sync_on_start)
        self.assertIsNone(state.settings_to_save())

    def test_dropdown_owns_left_right_while_open(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        state.settings_row = SETTINGS_ROWS.index("language")
        state.handle_action("accept")
        self.assertEqual(state.settings_dropdown, "language")
        state.handle_action("right")
        self.assertEqual(state.tab, SETTINGS_TAB)
        self.assertEqual(state.settings_dropdown_index, 1)
        state.handle_action("left")
        self.assertEqual(state.settings_dropdown_index, 0)
        self.assertEqual(state.tab, SETTINGS_TAB)

    def test_row_index_is_clamped(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        state.handle_action("up")
        self.assertEqual(state.settings_row, 0)
        for _ in range(12):
            state.handle_action("down")
        self.assertEqual(state.settings_row, len(SETTINGS_ROWS) - 1)
        self.assertEqual(len(SETTINGS_ROWS), 8)
        self.assertEqual(
            SETTINGS_ROWS,
            (
                "sync_on_start",
                "force_sync",
                "language",
                "theme",
                "show_battery",
                "show_clock",
                "export_report",
                "idle_timeout",
            ),
        )

    def test_toggle_row(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        state.handle_action("accept")
        self.assertFalse(state.settings.sync_on_start)
        self.assertTrue(state.settings_dirty)
        self.assertEqual(state.settings_to_save(), Settings(sync_on_start=False))
        state.handle_action("accept")
        self.assertTrue(state.settings.sync_on_start)
        # Back to the saved value: nothing to write.
        self.assertFalse(state.settings_dirty)
        self.assertIsNone(state.settings_to_save())
        state.handle_action("right")
        state.handle_action("left")
        self.assertFalse(state.settings_dirty)

    def test_show_battery_and_show_clock_default_off_and_toggle_with_accept(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        for row_name in ("show_battery", "show_clock"):
            state.settings_row = SETTINGS_ROWS.index(row_name)
            self.assertFalse(getattr(state.settings, row_name))
            state.handle_action("accept")
            self.assertTrue(getattr(state.settings, row_name))
            self.assertTrue(state.settings_dirty)
            state.handle_action("accept")
            self.assertFalse(getattr(state.settings, row_name))
            self.assertFalse(state.settings_dirty)

    def test_language_dropdown_opens_chooses_with_arrows_and_accepts_with_a(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        state.settings_row = SETTINGS_ROWS.index("language")
        state.handle_action("right")
        state.handle_action("left")
        self.assertIsNone(state.settings_dropdown)
        self.assertEqual(state.settings.language, "en")
        self.assertIsNone(state.settings_to_save())

        state.handle_action("accept")
        self.assertEqual(state.settings_dropdown, "language")
        self.assertEqual(state.settings_dropdown_index, 0)
        options = state.settings_dropdown_options()
        self.assertEqual([value for value, _ in options], list(LANGUAGES))
        self.assertEqual([label for _, label in options][:2], ["English", "Español"])

        state.handle_action("down")
        self.assertEqual(state.settings_dropdown_index, 1)
        self.assertEqual(state.settings.language, "en")  # not applied yet
        state.handle_action("up")
        state.handle_action("up")  # wraps to the last language
        self.assertEqual(state.settings_dropdown_index, len(LANGUAGES) - 1)
        state.handle_action("accept")
        self.assertIsNone(state.settings_dropdown)
        self.assertEqual(state.settings.language, "de")
        self.assertEqual(state.settings_to_save(), Settings(language="de"))

    def test_dropdown_can_be_cancelled_with_back(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        state.settings_row = SETTINGS_ROWS.index("theme")
        state.handle_action("accept")
        state.handle_action("down")
        self.assertEqual(state.settings_dropdown, "theme")
        state.handle_action("back")
        self.assertIsNone(state.settings_dropdown)
        self.assertEqual(state.settings.theme, "cyberpunk")
        self.assertIsNone(state.settings_to_save())
        self.assertEqual(state.tab, SETTINGS_TAB)

    def test_theme_dropdown_opens_at_current_value_and_applies(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        state.settings_row = SETTINGS_ROWS.index("theme")
        state.handle_action("accept")
        self.assertEqual(state.settings_dropdown, "theme")
        self.assertEqual(
            [label for _, label in state.settings_dropdown_options()],
            ["Cyberpunk", "Matrix", "Amber CRT", "Synthwave", "Game Boy", "Knulli"],
        )
        state.handle_action("down")
        state.handle_action("accept")
        self.assertEqual(state.settings.theme, "matrix")
        self.assertIs(state.theme, THEMES["matrix"])
        self.assertIsNone(state.settings_dropdown)
        self.assertEqual(state.settings_to_save(), Settings(theme="matrix"))

    def test_idle_timeout_dropdown_opens_at_current_value_and_applies(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        state.settings_row = SETTINGS_ROWS.index("idle_timeout")
        state.handle_action("accept")
        self.assertEqual(state.settings_dropdown, "idle_timeout")
        options = state.settings_dropdown_options()
        self.assertEqual([value for value, _ in options], list(IDLE_TIMEOUTS))
        self.assertEqual([label for _, label in options], ["Never", "1 min", "5 min", "10 min", "30 min"])
        self.assertEqual(state.settings_dropdown_index, 2)  # 5 min
        state.handle_action("down")
        state.handle_action("accept")
        self.assertEqual(state.settings.idle_timeout, 600)
        self.assertIsNone(state.settings_dropdown)
        self.assertEqual(state.settings_to_save(), Settings(idle_timeout=600))

    def test_dropdown_closes_when_leaving_the_settings_tab(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        state.settings_row = SETTINGS_ROWS.index("language")
        state.handle_action("accept")
        self.assertEqual(state.settings_dropdown, "language")
        state.handle_action("next_view")
        self.assertEqual(state.tab, 0)
        self.assertIsNone(state.settings_dropdown)
        state.set_tab(SETTINGS_TAB)
        state.handle_action("accept")
        state.handle_action("prev_view")
        self.assertEqual(state.tab, TAB_PROFILE)
        self.assertIsNone(state.settings_dropdown)

    def test_force_sync_row(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        state.handle_action("down")
        self.assertEqual(SETTINGS_ROWS[state.settings_row], "force_sync")
        state.handle_action("left")
        state.handle_action("right")
        self.assertFalse(state.pending_sync)
        self.assertIsNone(state.settings_to_save())
        state.handle_action("accept")
        self.assertTrue(state.pending_sync)
        self.assertIsNone(state.settings_to_save())

        busy = make_state()
        busy.set_tab(SETTINGS_TAB)
        busy.handle_action("down")
        busy.scanning = True
        busy.handle_action("accept")
        self.assertFalse(busy.pending_sync)

        demo = make_state(sync_enabled=False)
        demo.set_tab(SETTINGS_TAB)
        demo.handle_action("down")
        demo.handle_action("accept")
        self.assertFalse(demo.pending_sync)

    def test_export_report_opens_a_cancel_by_default_confirmation_modal(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        for _ in range(SETTINGS_ROWS.index("export_report")):
            state.handle_action("down")
        self.assertEqual(SETTINGS_ROWS[state.settings_row], "export_report")
        self.assertFalse(state.pending_report)
        state.handle_action("accept")
        self.assertTrue(state.report_confirm)
        self.assertEqual(state.report_confirm_choice, "cancel")
        self.assertFalse(state.pending_report)
        self.assertIsNone(state.settings_to_save())

        # Left selects Cancel; right selects Export.
        state.handle_action("right")
        self.assertEqual(state.report_confirm_choice, "export")
        state.handle_action("left")
        self.assertEqual(state.report_confirm_choice, "cancel")
        state.handle_action("down")
        self.assertEqual(state.report_confirm_choice, "export")
        state.handle_action("up")
        self.assertEqual(state.report_confirm_choice, "cancel")

        # Accepting Cancel closes the modal without asking for a report.
        state.handle_action("accept")
        self.assertFalse(state.report_confirm)
        self.assertFalse(state.pending_report)

    def test_export_report_confirm_exports_and_back_cancels(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        state.settings_row = SETTINGS_ROWS.index("export_report")
        state.handle_action("accept")
        state.handle_action("back")
        self.assertFalse(state.report_confirm)
        self.assertFalse(state.pending_report)

        state.handle_action("accept")
        state.handle_action("right")
        self.assertEqual(state.report_confirm_choice, "export")
        state.handle_action("accept")
        self.assertFalse(state.report_confirm)
        self.assertTrue(state.pending_report)
        self.assertIsNone(state.settings_to_save())

        # The other rows never open the report confirmation.
        for row, name in enumerate(SETTINGS_ROWS):
            if name == "export_report":
                continue
            other = make_state()
            other.set_tab(SETTINGS_TAB)
            for _ in range(row):
                other.handle_action("down")
            other.handle_action("accept")
            self.assertFalse(other.pending_report, name)
            self.assertFalse(other.report_confirm, name)

        # Writing the report also works in --demo.
        demo = make_state(sync_enabled=False)
        demo.set_tab(SETTINGS_TAB)
        demo.settings_row = SETTINGS_ROWS.index("export_report")
        demo.handle_action("accept")
        demo.handle_action("right")
        demo.handle_action("accept")
        self.assertTrue(demo.pending_report)

    def test_report_confirmation_closes_when_leaving_the_settings_tab(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        state.settings_row = SETTINGS_ROWS.index("export_report")
        state.handle_action("accept")
        self.assertTrue(state.report_confirm)
        state.handle_action("next_view")
        self.assertEqual(state.tab, 0)
        self.assertFalse(state.report_confirm)
        state.set_tab(SETTINGS_TAB)
        state.handle_action("accept")
        self.assertTrue(state.report_confirm)
        state.handle_action("right")
        self.assertEqual(state.report_confirm_choice, "export")
        state.handle_action("left")  # modal owns left/right: selects Cancel
        self.assertEqual(state.tab, SETTINGS_TAB)
        self.assertEqual(state.report_confirm_choice, "cancel")
        state.handle_action("next_view")
        self.assertEqual(state.tab, 0)
        self.assertFalse(state.report_confirm)

    def test_save_keeps_overridden_fields_that_were_not_changed(self):
        loaded = Settings(language="fr", theme="matrix", sync_on_start=True)
        state = make_state(
            settings=loaded, overrides={"language": "es", "theme": "amber_crt"}
        )
        state.set_tab(SETTINGS_TAB)
        state.handle_action("accept")  # sync_on_start -> False
        self.assertEqual(
            state.settings_to_save(),
            Settings(language="fr", theme="matrix", sync_on_start=False),
        )
        state.mark_settings_saved(state.settings_to_save())
        self.assertFalse(state.settings_dirty)
        self.assertIsNone(state.settings_to_save())

    def test_mark_settings_saved_clears_the_error(self):
        state = make_state()
        state.settings_error = "boom"
        state.set_tab(SETTINGS_TAB)
        state.handle_action("accept")
        state.mark_settings_saved(state.settings_to_save())
        self.assertEqual(state.settings_error, "")


class ListActionTests(unittest.TestCase):
    def test_tab_layout(self):
        self.assertEqual(
            TABS,
            (
                "overview",
                "systems",
                "storage",
                "scraping",
                "health",
                "profile",
                "settings",
            ),
        )
        self.assertEqual(SETTINGS_TAB, len(TABS) - 1)
        self.assertEqual(
            (TAB_OVERVIEW, TAB_SYSTEMS, TAB_STORAGE, TAB_SCRAPING, TAB_HEALTH),
            (0, 1, 2, 3, 4),
        )
        self.assertEqual(TAB_PROFILE, 5)
        self.assertEqual(SETTINGS_TAB, 6)
        self.assertEqual(
            LIST_TABS, (TAB_SYSTEMS, TAB_STORAGE, TAB_SCRAPING, TAB_HEALTH)
        )
        self.assertEqual(
            PAGE_STEPS,
            {TAB_SYSTEMS: 12, TAB_STORAGE: 9, TAB_SCRAPING: 9, TAB_HEALTH: 12},
        )

    def test_scan_progress_and_delta_default_to_nothing(self):
        state = make_state()
        self.assertEqual(state.scan_done, 0)
        self.assertEqual(state.scan_total, 0)
        self.assertIsNone(state.last_delta)

    def test_sort_action_cycles_only_on_systems(self):
        state = DashboardState(sample_snapshot())
        state.set_tab(TAB_SYSTEMS)
        seen = [state.sort_key]
        for _ in range(len(SORT_KEYS) - 1):
            state.handle_action("sort")
            seen.append(state.sort_key)
        self.assertEqual(seen, list(SORT_KEYS))
        state.handle_action("sort")
        self.assertEqual(state.sort_key, "games")
        for tab in (TAB_OVERVIEW, TAB_STORAGE, TAB_SCRAPING, TAB_HEALTH, SETTINGS_TAB):
            state.set_tab(tab)
            state.handle_action("sort")
            self.assertEqual(state.sort_key, "games", tab)
            self.assertEqual(state.selected, 0, tab)

    def test_filter_action_cycles_the_extension_on_systems(self):
        state = DashboardState(sample_snapshot())
        state.set_tab(TAB_SYSTEMS)
        seen = [state.ext_filter]
        for _ in range(3):
            state.handle_action("filter")
            seen.append(state.ext_filter)
        self.assertEqual(seen, [None, "sfc", "chd", "7z"])
        state.handle_action("filter")
        self.assertIsNone(state.ext_filter)
        self.assertEqual(state.scrape_filter, "all")

    def test_filter_action_cycles_the_scrape_filter_on_scraping(self):
        state = DashboardState(sample_snapshot())
        state.set_tab(TAB_SCRAPING)
        seen = [state.scrape_filter]
        for _ in range(len(SCRAPE_FILTERS) - 1):
            state.handle_action("filter")
            seen.append(state.scrape_filter)
        self.assertEqual(seen, list(SCRAPE_FILTERS))
        state.handle_action("filter")
        self.assertEqual(state.scrape_filter, "all")
        self.assertIsNone(state.ext_filter)

    def test_filter_action_is_ignored_on_the_other_tabs(self):
        state = DashboardState(sample_snapshot())
        for tab in (
            TAB_OVERVIEW,
            TAB_STORAGE,
            TAB_HEALTH,
            TAB_PROFILE,
            SETTINGS_TAB,
        ):
            state.set_tab(tab)
            state.handle_action("filter")
            self.assertIsNone(state.ext_filter, tab)
            self.assertEqual(state.scrape_filter, "all", tab)
            self.assertEqual(state.selected, 0, tab)

    def test_page_actions_move_one_screen_and_clamp_on_the_system_lists(self):
        state = DashboardState(Snapshot(systems=many_systems(40)))
        for tab in (TAB_SYSTEMS, TAB_STORAGE, TAB_SCRAPING):
            state.set_tab(tab)
            step = PAGE_STEPS[tab]
            state.handle_action("page_down")
            self.assertEqual(state.selected, step, tab)
            state.handle_action("page_down")
            self.assertEqual(state.selected, 2 * step, tab)
            state.handle_action("page_up")
            self.assertEqual(state.selected, step, tab)
            state.handle_action("page_up")
            state.handle_action("page_up")
            self.assertEqual(state.selected, 0, tab)
            for _ in range(10):
                state.handle_action("page_down")
            self.assertEqual(state.selected, 39, tab)

    def test_page_actions_clamp_on_health(self):
        state = DashboardState(sample_snapshot())
        state.set_tab(TAB_HEALTH)
        rows = len(state.current_findings())
        self.assertEqual(rows, 5)
        state.handle_action("page_down")
        self.assertEqual(state.selected, rows - 1)
        state.handle_action("page_down")
        self.assertEqual(state.selected, rows - 1)
        state.handle_action("page_up")
        self.assertEqual(state.selected, 0)
        state.handle_action("page_up")
        self.assertEqual(state.selected, 0)

    def test_page_actions_are_ignored_outside_the_list_tabs(self):
        state = DashboardState(sample_snapshot())
        for tab in (TAB_OVERVIEW, TAB_PROFILE, SETTINGS_TAB):
            state.set_tab(tab)
            state.handle_action("page_down")
            state.handle_action("page_up")
            self.assertEqual(state.tab, tab)
            self.assertEqual(state.selected, 0, tab)
            self.assertEqual(state.settings_row, 0, tab)


class HealthRowsTests(unittest.TestCase):
    def test_health_lists_the_findings_of_the_snapshot(self):
        snapshot = sample_snapshot()
        state = DashboardState(snapshot)
        expected = aggregate.findings(snapshot)
        self.assertEqual(len(expected), 5)
        state.set_tab(TAB_HEALTH)
        self.assertEqual(state.current_findings(), expected)
        self.assertEqual(state.current_systems(), [])
        self.assertIsNone(state.selected_system())

    def test_findings_are_computed_once_per_snapshot(self):
        snapshot = sample_snapshot()
        with mock.patch.object(
            aggregate, "findings", wraps=aggregate.findings
        ) as findings:
            state = DashboardState(snapshot)
            self.assertEqual(findings.call_count, 1)
            state.set_tab(TAB_HEALTH)
            for _ in range(3):
                state.current_findings()
                state.selected_finding()
                state.move(1)
            self.assertEqual(findings.call_count, 1)
            state.update_snapshot(sample_snapshot())
            self.assertEqual(findings.call_count, 2)

    def test_selection_moves_and_clamps_on_health(self):
        state = DashboardState(sample_snapshot())
        state.set_tab(TAB_HEALTH)
        rows = state.current_findings()
        self.assertEqual(state.selected, 0)
        self.assertIs(state.selected_finding(), rows[0])
        state.handle_action("down")
        state.handle_action("down")
        self.assertEqual(state.selected, 2)
        self.assertIs(state.selected_finding(), rows[2])
        state.move(10)
        self.assertEqual(state.selected, len(rows) - 1)
        self.assertIs(state.selected_finding(), rows[-1])
        state.move(-10)
        self.assertEqual(state.selected, 0)
        state.selected = 99
        self.assertEqual(state.selected, len(rows) - 1)
        state.selected = -1
        self.assertEqual(state.selected, 0)

    def test_selected_finding_is_none_outside_health_and_when_empty(self):
        state = DashboardState(sample_snapshot())
        for tab in (
            TAB_OVERVIEW,
            TAB_SYSTEMS,
            TAB_STORAGE,
            TAB_SCRAPING,
            TAB_PROFILE,
            SETTINGS_TAB,
        ):
            state.set_tab(tab)
            self.assertEqual(state.current_findings(), [])
            self.assertIsNone(state.selected_finding())
        empty = DashboardState(Snapshot())
        empty.set_tab(TAB_HEALTH)
        self.assertEqual(empty.current_findings(), [])
        self.assertIsNone(empty.selected_finding())
        empty.move(1)
        empty.handle_action("down")
        self.assertEqual(empty.selected, 0)

    def test_selection_is_clamped_after_update_snapshot(self):
        state = DashboardState(sample_snapshot())
        state.set_tab(TAB_HEALTH)
        state.selected = 4
        state.update_snapshot(Snapshot())  # a library without issues
        self.assertEqual(state.current_findings(), [])
        self.assertIsNone(state.selected_finding())
        self.assertEqual(state.selected, 0)

        state = DashboardState(sample_snapshot())
        state.set_tab(TAB_SYSTEMS)
        state.selected = 1
        state.update_snapshot(Snapshot(systems=sample_snapshot().systems[:1]))
        self.assertEqual(len(state.current_systems()), 1)
        self.assertEqual(state.selected, 0)


if __name__ == "__main__":
    unittest.main()
