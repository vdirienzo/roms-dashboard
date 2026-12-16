import unittest

from roms_dashboard.ui.i18n import STRINGS, tr
from roms_dashboard.ui.locales import en


class GermanCatalogTests(unittest.TestCase):
    def test_same_keys_as_english(self):
        self.assertEqual(set(STRINGS["de"]), set(en.STRINGS))

    def test_no_empty_strings(self):
        for key, text in STRINGS["de"].items():
            self.assertTrue(text.strip(), key)

    def test_spot_checks(self):
        self.assertEqual(tr("de", "status.synced", stamp="23:59"), "SYNCHRONISIERT 23:59")
        self.assertEqual(tr("de", "tab.health"), "Diagnose")
        self.assertEqual(tr("de", "tab.settings"), "Einstellungen")
        self.assertEqual(tr("de", "tab.profile"), "Profil")
        self.assertEqual(tr("de", "settings.export_report"), "Bericht exportieren")
        self.assertEqual(tr("de", "settings.export_confirm"), "Der Bericht wird gespeichert unter:")
        self.assertEqual(tr("de", "settings.cancel"), "Abbrechen")
        self.assertEqual(tr("de", "settings.on"), "AN")
        self.assertEqual(tr("de", "settings.idle_never"), "Nie")
        self.assertEqual(tr("de", "settings.idle_minutes", minutes="30"), "30 min")
        self.assertEqual(tr("de", "settings.show_battery"), "Batterie anzeigen")
        self.assertEqual(tr("de", "settings.show_clock"), "Uhr anzeigen")
        self.assertEqual(tr("de", "systems.name_unconfigured", name="x"), "x · nicht konfiguriert")


if __name__ == "__main__":
    unittest.main()
