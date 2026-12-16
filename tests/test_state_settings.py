import unittest

from roms_dashboard.model import Snapshot
from roms_dashboard.settings import LANGUAGES, THEME_NAMES, Settings
from roms_dashboard.ui.state import SETTINGS_ROWS, SETTINGS_TAB, TABS, DashboardState
from roms_dashboard.ui.theme import THEMES


def make_state(**kwargs) -> DashboardState:
    return DashboardState(Snapshot(), **kwargs)


class SettingsStateTests(unittest.TestCase):
    def test_defaults(self):
        state = make_state()
        self.assertEqual(state.settings, Settings())
        self.assertIs(state.theme, THEMES["cyberpunk"])
        self.assertEqual(state.tr("status.scanning"), "SCANNING")
        self.assertEqual(state.tab_title(0), "Overview")
        self.assertEqual(state.tab_title(SETTINGS_TAB), "Settings")
        self.assertEqual(state.settings_row, 0)
        self.assertFalse(state.pending_sync)
        self.assertFalse(state.settings_dirty)
        self.assertEqual(state.settings_error, "")
        self.assertTrue(state.sync_enabled)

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
        state.set_tab(2)
        state.handle_action("next_view")
        state.handle_action("next_view")
        self.assertEqual(state.tab, SETTINGS_TAB)
        state.handle_action("back")
        self.assertEqual(state.tab, 3)  # the tab we came from
        state.handle_action("prev_view")
        state.handle_action("left")
        state.handle_action("right")
        self.assertEqual(state.tab, 2)
        state.set_tab(SETTINGS_TAB)
        state.handle_action("back")
        self.assertEqual(state.tab, 2)

    def test_left_and_right_change_tabs_only_outside_settings(self):
        state = make_state()
        state.handle_action("right")
        self.assertEqual(state.tab, 1)
        state.set_tab(SETTINGS_TAB)
        state.handle_action("right")  # row 0: ON already, nothing changes
        self.assertEqual(state.tab, SETTINGS_TAB)
        self.assertIsNone(state.settings_to_save())
        state.handle_action("left")  # row 0: OFF
        self.assertFalse(state.settings.sync_on_start)
        self.assertEqual(state.tab, SETTINGS_TAB)

    def test_row_index_is_clamped(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        state.handle_action("up")
        self.assertEqual(state.settings_row, 0)
        for _ in range(10):
            state.handle_action("down")
        self.assertEqual(state.settings_row, len(SETTINGS_ROWS) - 1)
        self.assertEqual(
            SETTINGS_ROWS, ("sync_on_start", "force_sync", "language", "theme")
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
        self.assertFalse(state.settings_dirty)

    def test_language_row_cycles_and_wraps(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        state.handle_action("down")
        state.handle_action("down")
        self.assertEqual(SETTINGS_ROWS[state.settings_row], "language")
        seen = [state.settings.language]
        for _ in range(len(LANGUAGES) - 1):
            state.handle_action("right")
            seen.append(state.settings.language)
        self.assertEqual(seen, list(LANGUAGES))
        state.handle_action("right")
        self.assertEqual(state.settings.language, "en")
        state.handle_action("left")
        self.assertEqual(state.settings.language, "de")
        self.assertEqual(state.settings_to_save(), Settings(language="de"))

    def test_theme_row_cycles_and_wraps(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        for _ in range(3):
            state.handle_action("down")
        self.assertEqual(SETTINGS_ROWS[state.settings_row], "theme")
        seen = [state.settings.theme]
        for _ in range(len(THEME_NAMES) - 1):
            state.handle_action("accept")
            seen.append(state.settings.theme)
        self.assertEqual(seen, list(THEME_NAMES))
        self.assertIs(state.theme, THEMES["game_boy"])
        state.handle_action("accept")
        self.assertEqual(state.settings.theme, "cyberpunk")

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


if __name__ == "__main__":
    unittest.main()
