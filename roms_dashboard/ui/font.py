"""Bitmap font loader from the embedded generated data."""

from __future__ import annotations

import base64
import zlib
from dataclasses import dataclass

from . import font_data


@dataclass
class Glyph:
    advance: int
    xoff: int
    yoff: int
    width: int
    height: int
    pixels: list[tuple[int, int, int]]
    _offsets: dict[int, list[tuple[int, int]]] | None = None

    def offsets(self, canvas_width: int) -> list[tuple[int, int]]:
        if self._offsets is None:
            self._offsets = {}
        cached = self._offsets.get(canvas_width)
        if cached is None:
            stride = canvas_width * 3
            cached = [(py * stride + px * 3, alpha) for px, py, alpha in self.pixels]
            self._offsets[canvas_width] = cached
        return cached


class Font:
    def __init__(self, raw: dict):
        self.px = raw["px"]
        self.ascent = raw["ascent"]
        self.line_height = raw["line_height"]
        self.glyphs: dict[str, Glyph] = {}
        for ch, item in raw["glyphs"].items():
            advance, xoff, yoff, width, height, packed = item
            data = zlib.decompress(base64.b85decode(packed.encode("ascii")))
            pixels = []
            for y in range(height):
                row = y * width
                for x in range(width):
                    alpha = data[row + x]
                    if alpha:
                        pixels.append((x, y, alpha))
            self.glyphs[ch] = Glyph(advance, xoff, yoff, width, height, pixels)

    def glyph(self, ch: str) -> Glyph:
        found = self.glyphs.get(ch)
        if found is None:
            found = self.glyphs.get("?")
        return found

    def text_width(self, text: str) -> int:
        return sum(self.glyph(ch).advance for ch in text)


_FONTS: dict[str, Font] = {}


def get_font(name: str) -> Font:
    font = _FONTS.get(name)
    if font is None:
        raw = font_data.load()
        if name not in raw:
            name = "normal"
        font = Font(raw[name])
        _FONTS[name] = font
    return font
