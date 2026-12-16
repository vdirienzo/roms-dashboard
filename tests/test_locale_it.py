import unittest

from roms_dashboard.ui.i18n import STRINGS, tr
from roms_dashboard.ui.locales import en


class ItalianCatalogTests(unittest.TestCase):
    def test_same_keys_as_english(self):
        self.assertEqual(set(STRINGS["it"]), set(en.STRINGS))

    def test_no_empty_strings(self):
        for key, text in STRINGS["it"].items():
            self.assertTrue(text.strip(), key)

    def test_spot_checks(self):
        self.assertEqual(tr("it", "status.synced", stamp="23:59"), "SINCRONIZZATO 23:59")
        self.assertEqual(tr("it", "tab.health"), "Salute")
        self.assertEqual(tr("it", "tab.settings"), "Impostazioni")
        self.assertEqual(tr("it", "tab.profile"), "Profil")
        self.assertEqual(tr("it", "settings.export_report"), "Esporta rapporto")
        self.assertEqual(tr("it", "settings.export_confirm"), "Il rapporto verrà salvato in:")
        self.assertEqual(tr("it", "settings.cancel"), "Annulla")
        self.assertEqual(tr("it", "settings.on"), "SÌ")
        self.assertEqual(tr("it", "settings.idle_never"), "Mai")
        self.assertEqual(tr("it", "settings.idle_minutes", minutes="30"), "30 min")
        self.assertEqual(tr("it", "settings.show_battery"), "Mostra batteria")
        self.assertEqual(tr("it", "settings.show_clock"), "Mostra orologio")
        self.assertEqual(tr("it", "systems.name_unconfigured", name="x"), "x · non configurato")


if __name__ == "__main__":
    unittest.main()
