"""Tiny software canvas (RGB bytearray) with the primitives needed by the UI.

It has no SDL dependency so the whole interface can be rendered and tested
headlessly; the SDL2 backend only blits the final buffer to the screen.
"""

from __future__ import annotations

import math
from typing import Sequence

from .font import get_font

Color = tuple[int, int, int]


class Canvas:
    def __init__(self, width: int, height: int, background: Color = (0, 0, 0)):
        self.width = width
        self.height = height
        self.buffer = bytearray(bytes(background) * (width * height))

    def clear(self, color: Color) -> None:
        self.buffer[:] = bytes(color) * (self.width * self.height)

    def fill_rect(self, x: int, y: int, w: int, h: int, color: Color) -> None:
        if w <= 0 or h <= 0:
            return
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.width, x + w)
        y1 = min(self.height, y + h)
        if x0 >= x1 or y0 >= y1:
            return
        row = bytes(color) * (x1 - x0)
        width = self.width
        for yy in range(y0, y1):
            start = (yy * width + x0) * 3
            self.buffer[start : start + len(row)] = row

    def rect(self, x: int, y: int, w: int, h: int, color: Color) -> None:
        if w <= 0 or h <= 0:
            return
        self.fill_rect(x, y, w, 1, color)
        self.fill_rect(x, y + h - 1, w, 1, color)
        self.fill_rect(x, y, 1, h, color)
        self.fill_rect(x + w - 1, y, 1, h, color)

    def hline(self, x: int, y: int, w: int, color: Color) -> None:
        self.fill_rect(x, y, w, 1, color)

    def vline(self, x: int, y: int, h: int, color: Color) -> None:
        self.fill_rect(x, y, 1, h, color)

    def line(
        self, x0: int, y0: int, x1: int, y1: int, color: Color, width: int = 1
    ) -> None:
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.fill_rect(x0, y0, width, width, color)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def fill_polygon(self, points: Sequence[tuple[int, int]], color: Color) -> None:
        if len(points) < 3:
            return
        min_y = max(0, int(math.floor(min(p[1] for p in points))))
        max_y = min(
            self.height - 1, int(math.ceil(max(p[1] for p in points)))
        )
        count = len(points)
        for y in range(min_y, max_y + 1):
            yc = y + 0.5
            crosses: list[float] = []
            for i in range(count):
                x1, y1 = points[i]
                x2, y2 = points[(i + 1) % count]
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    t = (yc - y1) / (y2 - y1)
                    crosses.append(x1 + t * (x2 - x1))
            crosses.sort()
            for i in range(0, len(crosses) - 1, 2):
                x_start = max(0, int(math.ceil(crosses[i] - 0.5)))
                x_end = min(self.width - 1, int(math.floor(crosses[i + 1] - 0.5)))
                if x_start <= x_end:
                    self.fill_rect(x_start, y, x_end - x_start + 1, 1, color)

    def _blend_pixel(self, x: int, y: int, color: tuple[int, int, int], alpha: int) -> None:
        idx = (y * self.width + x) * 3
        buf = self.buffer
        if alpha >= 255:
            buf[idx] = color[0]
            buf[idx + 1] = color[1]
            buf[idx + 2] = color[2]
            return
        inv = 255 - alpha
        buf[idx] = (color[0] * alpha + buf[idx] * inv) // 255
        buf[idx + 1] = (color[1] * alpha + buf[idx + 1] * inv) // 255
        buf[idx + 2] = (color[2] * alpha + buf[idx + 2] * inv) // 255

    def text_width(self, text: str, font: str = "normal") -> int:
        return get_font(font).text_width(text)

    def draw_text(
        self,
        x: int,
        y: int,
        text: str,
        color: Color,
        font: str = "normal",
    ) -> int:
        f = get_font(font)
        pen = x
        width = self.width
        height = self.height
        buf = self.buffer
        r, g, b = color
        for ch in text:
            glyph = f.glyph(ch)
            ox = pen + glyph.xoff
            oy = y + glyph.yoff
            if ox >= 0 and oy >= 0 and ox + glyph.width <= width and oy + glyph.height <= height:
                base = (oy * width + ox) * 3
                for offset, alpha in glyph.offsets(width):
                    idx = base + offset
                    if alpha >= 255:
                        buf[idx] = r
                        buf[idx + 1] = g
                        buf[idx + 2] = b
                    elif alpha:
                        inv = 255 - alpha
                        buf[idx] = (r * alpha + buf[idx] * inv) // 255
                        buf[idx + 1] = (g * alpha + buf[idx + 1] * inv) // 255
                        buf[idx + 2] = (b * alpha + buf[idx + 2] * inv) // 255
            else:
                for px, py, alpha in glyph.pixels:
                    gx = ox + px
                    gy = oy + py
                    if gx < 0 or gy < 0 or gx >= width or gy >= height:
                        continue
                    idx = (gy * width + gx) * 3
                    if alpha >= 255:
                        buf[idx] = r
                        buf[idx + 1] = g
                        buf[idx + 2] = b
                    elif alpha:
                        inv = 255 - alpha
                        buf[idx] = (r * alpha + buf[idx] * inv) // 255
                        buf[idx + 1] = (g * alpha + buf[idx + 1] * inv) // 255
                        buf[idx + 2] = (b * alpha + buf[idx + 2] * inv) // 255
            pen += glyph.advance
        return pen - x

    def draw_donut(
        self,
        cx: float,
        cy: float,
        r_out: float,
        r_in: float,
        fraction: float,
        color: Color,
        track: Color | None = None,
        start: float = -90.0,
    ) -> None:
        fraction = max(0.0, min(1.0, fraction))
        sweep = fraction * 360.0
        bb = int(math.ceil(r_out)) + 1
        x0 = max(0, int(cx) - bb)
        x1 = min(self.width - 1, int(cx) + bb)
        y0 = max(0, int(cy) - bb)
        y1 = min(self.height - 1, int(cy) + bb)
        ro2 = r_out * r_out
        ri2 = r_in * r_in
        width = self.width
        buf = self.buffer
        for py in range(y0, y1 + 1):
            dy = py + 0.5 - cy
            for px in range(x0, x1 + 1):
                dx = px + 0.5 - cx
                d2 = dx * dx + dy * dy
                if d2 < ri2 or d2 > ro2:
                    continue
                angle = (math.degrees(math.atan2(dy, dx)) - start) % 360.0
                chosen = color if angle <= sweep else track
                if chosen is None:
                    continue
                idx = (py * width + px) * 3
                buf[idx] = chosen[0]
                buf[idx + 1] = chosen[1]
                buf[idx + 2] = chosen[2]

    def draw_triangle(
        self, cx: int, cy: int, size: int, direction: str, color: Color
    ) -> None:
        half = max(1, size // 2)
        for i in range(size):
            if direction == "up":
                w = i + 1
                self.fill_rect(cx - w, cy - half + i, 2 * w, 1, color)
            elif direction == "down":
                w = size - i
                self.fill_rect(cx - w, cy - half + i, 2 * w, 1, color)
            elif direction == "left":
                h = i + 1
                self.fill_rect(cx - half + i, cy - h, 1, 2 * h, color)
            elif direction == "right":
                h = size - i
                self.fill_rect(cx - half + i, cy - h, 1, 2 * h, color)

    def save_ppm(self, path: str) -> None:
        header = f"P6\n{self.width} {self.height}\n255\n".encode("ascii")
        with open(path, "wb") as fh:
            fh.write(header)
            fh.write(self.buffer)
