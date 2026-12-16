import unittest

from roms_dashboard.ui.font import get_font

SIZES = ("small", "normal", "bold", "title", "huge")

# Characters the five languages need on top of ASCII.
SAMPLE = (
    "ÀÂÄÇÈÉÊËÌÍÎÏÑÒÓÔÖÙÚÛÜß"
    "àáâäçèéêëìíîïñòóôöùúûüÿ"
    "œŒĀāſ"
)


class FontGlyphTests(unittest.TestCase):
    def test_every_size_has_the_glyphs_of_the_five_languages(self):
        for size in SIZES:
            font = get_font(size)
            for ch in SAMPLE:
                self.assertIn(ch, font.glyphs, f"{size}: {ch!r}")

    def test_spaces_and_punctuation_used_by_the_ui(self):
        for size in SIZES:
            font = get_font(size)
            for ch in "\u00a0\u202f…—–·€≤≥":
                self.assertIn(ch, font.glyphs, f"{size}: {ch!r}")

    def test_ascii_is_complete(self):
        for size in SIZES:
            font = get_font(size)
            for code in range(32, 127):
                self.assertIn(chr(code), font.glyphs, f"{size}: {code}")

    def test_unknown_character_falls_back_to_question_mark(self):
        font = get_font("normal")
        self.assertIs(font.glyph("中"), font.glyph("?"))

    def test_monospace_advances(self):
        self.assertEqual(get_font("small").glyph("a").advance, 7)
        self.assertEqual(get_font("normal").glyph("a").advance, 8)
        self.assertEqual(get_font("bold").glyph("a").advance, 8)
        self.assertEqual(get_font("title").glyph("a").advance, 11)
        self.assertEqual(get_font("huge").glyph("a").advance, 20)


if __name__ == "__main__":
    unittest.main()
