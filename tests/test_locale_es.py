import unittest

from roms_dashboard.ui.i18n import STRINGS, tr
from roms_dashboard.ui.locales import en


class SpanishCatalogTests(unittest.TestCase):
    def test_same_keys_as_english(self):
        self.assertEqual(set(STRINGS["es"]), set(en.STRINGS))

    def test_no_empty_strings(self):
        for key, text in STRINGS["es"].items():
            self.assertTrue(text.strip(), key)

    def test_spot_checks(self):
        self.assertEqual(tr("es", "status.synced", stamp="23:59"), "SINCRONIZADO 23:59")
        self.assertEqual(tr("es", "tab.health"), "Salud")
        self.assertEqual(tr("es", "tab.settings"), "Ajustes")
        self.assertEqual(tr("es", "tab.profile"), "Perfil")
        self.assertEqual(tr("es", "settings.export_report"), "Exportar informe")
        self.assertEqual(tr("es", "settings.export_confirm"), "El informe se guardará en:")
        self.assertEqual(tr("es", "settings.cancel"), "Cancelar")
        self.assertEqual(tr("es", "settings.on"), "SÍ")
        self.assertEqual(tr("es", "settings.idle_never"), "Nunca")
        self.assertEqual(tr("es", "settings.idle_minutes", minutes="30"), "30 min")
        self.assertEqual(tr("es", "settings.show_battery"), "Mostrar batería")
        self.assertEqual(tr("es", "settings.show_clock"), "Mostrar reloj")
        self.assertEqual(tr("es", "systems.name_unconfigured", name="x"), "x · no configurado")


if __name__ == "__main__":
    unittest.main()
