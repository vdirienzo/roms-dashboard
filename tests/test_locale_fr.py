import unittest

from roms_dashboard.ui.i18n import STRINGS, tr
from roms_dashboard.ui.locales import en


class FrenchCatalogTests(unittest.TestCase):
    def test_same_keys_as_english(self):
        self.assertEqual(set(STRINGS["fr"]), set(en.STRINGS))

    def test_no_empty_strings(self):
        for key, text in STRINGS["fr"].items():
            self.assertTrue(text.strip(), key)

    def test_spot_checks(self):
        self.assertEqual(tr("fr", "status.synced", stamp="23:59"), "SYNCHRONISÉ 23:59")
        self.assertEqual(tr("fr", "tab.health"), "Santé")
        self.assertEqual(tr("fr", "tab.settings"), "Réglages")
        self.assertEqual(tr("fr", "tab.profile"), "Profil")
        self.assertEqual(tr("fr", "settings.export_report"), "Exporter le rapport")
        self.assertEqual(tr("fr", "settings.export_confirm"), "Le rapport sera enregistré dans :")
        self.assertEqual(tr("fr", "settings.cancel"), "Annuler")
        self.assertEqual(tr("fr", "settings.on"), "OUI")
        self.assertEqual(tr("fr", "settings.idle_never"), "Jamais")
        self.assertEqual(tr("fr", "settings.idle_minutes", minutes="30"), "30 min")
        self.assertEqual(tr("fr", "settings.show_battery"), "Afficher la batterie")
        self.assertEqual(tr("fr", "settings.show_clock"), "Afficher l'horloge")
        self.assertEqual(tr("fr", "systems.name_unconfigured", name="x"), "x · non configuré")


if __name__ == "__main__":
    unittest.main()
