#!/usr/bin/env python3
"""Draw the 3 December 2026 world-news poster (1024x1024 PNG).

Pure Python standard library: the text comes from baked DejaVu glyph
bitmaps in font_data.py (baked ahead of time by bake_font.py), the picture
is drawn into an RGB buffer, and the PNG is encoded with zlib. No network,
no font files, no Pillow at run time. The program writes one image to
/output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png), deterministically:
two runs write the same bytes.

Run:  mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py
"""

import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import font_data

W, H = 1024, 1024

# Palette: a newspaper front page.
PAPER = (246, 241, 231)
NAVY = (14, 42, 71)
NAVY_DARK = (9, 30, 52)
GOLD = (198, 148, 42)
GOLD_LIGHT = (232, 196, 110)
INK = (26, 26, 26)
GREY = (92, 92, 92)
CARD = (255, 253, 248)
CARD_LINE = (216, 208, 189)
RED = (176, 34, 34)
TEAL = (24, 110, 138)
GREEN = (46, 92, 46)
ORANGE = (176, 92, 0)
WHITE = (255, 255, 255)
SKY = (174, 205, 226)

FONTS = font_data.load()


# ---------------------------------------------------------------- canvas

class Canvas:
    """An RGB buffer with rectangle, line, circle, polygon and text drawing."""

    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.buf = bytearray(w * h * 3)
        self.fill_rect(0, 0, w, h, bg)

    def _off(self, x, y):
        return (y * self.w + x) * 3

    def fill_rect(self, x, y, w, h, color):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        r, g, b = color
        row = bytes((r, g, b)) * (x1 - x0)
        for yy in range(y0, y1):
            o = self._off(x0, yy)
            self.buf[o:o + len(row)] = row

    def rect(self, x, y, w, h, color, t=1):
        self.fill_rect(x, y, w, t, color)
        self.fill_rect(x, y + h - t, w, t, color)
        self.fill_rect(x, y, t, h, color)
        self.fill_rect(x + w - t, y, t, h, color)

    def hline(self, x, y, w, color, t=1):
        self.fill_rect(x, y, w, t, color)

    def vline(self, x, y, h, color, t=1):
        self.fill_rect(x, y, t, h, color)

    def line(self, x0, y0, x1, y1, color, t=1):
        """A thick line: stepped along its length, stamping t x t squares."""
        dx = x1 - x0
        dy = y1 - y0
        steps = max(abs(dx), abs(dy), 1)
        half = t // 2
        for i in range(steps + 1):
            x = x0 + dx * i // steps
            y = y0 + dy * i // steps
            self.fill_rect(x - half, y - half, t, t, color)

    def circle(self, cx, cy, r, color):
        for dy in range(-r, r + 1):
            dx = int((r * r - dy * dy) ** 0.5)
            self.fill_rect(cx - dx, cy + dy, 2 * dx + 1, 1, color)

    def ring(self, cx, cy, r, color, t=2):
        for dy in range(-r, r + 1):
            dx = int((r * r - dy * dy) ** 0.5)
            inner = int(((r - t) * (r - t) - dy * dy) ** 0.5) if abs(dy) < r - t else 0
            self.fill_rect(cx - dx, cy + dy, dx - inner, 1, color)
            self.fill_rect(cx + inner + 1, cy + dy, dx - inner, 1, color)

    def polygon(self, points, color):
        """Scanline fill of a simple polygon (points in order)."""
        if len(points) < 3:
            return
        ys = [p[1] for p in points]
        for y in range(max(0, min(ys)), min(self.h, max(ys) + 1)):
            xs = []
            n = len(points)
            for i in range(n):
                x0, y0 = points[i]
                x1, y1 = points[(i + 1) % n]
                if y0 == y1:
                    continue
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.fill_rect(int(xs[i]), y, int(xs[i + 1]) - int(xs[i]) + 1, 1, color)

    # -- text ------------------------------------------------------------

    def text_width(self, font_name, text):
        font = FONTS[font_name]
        total = 0
        for ch in text:
            g = font["glyphs"].get(str(ord(ch)))
            if g is None:
                g = font["glyphs"].get(str(ord("?")))
            total += g[0] if g else 0
        return total

    def draw_text(self, font_name, x, y, text, color, align="left"):
        """Draw text with its top at y (top of the ascender line)."""
        font = FONTS[font_name]
        glyphs = font["glyphs"]
        if align == "center":
            x -= self.text_width(font_name, text) // 2
        elif align == "right":
            x -= self.text_width(font_name, text)
        r, g, b = color
        for ch in text:
            gl = glyphs.get(str(ord(ch)))
            if gl is None:
                gl = glyphs.get(str(ord("?")))
            if gl is None:
                continue
            adv, xoff, yoff, gw, gh, b64 = gl
            if gw and gh:
                import base64
                px = base64.b64decode(b64)
                for row in range(gh):
                    yy = y + yoff + row
                    if yy < 0 or yy >= self.h:
                        continue
                    base = (yy * self.w + x + xoff) * 3
                    for col in range(gw):
                        a = px[row * gw + col]
                        if a == 0:
                            continue
                        xx = x + xoff + col
                        if xx < 0 or xx >= self.w:
                            continue
                        o = base + col * 3
                        if a == 255:
                            self.buf[o] = r
                            self.buf[o + 1] = g
                            self.buf[o + 2] = b
                        else:
                            self.buf[o] = (r * a + self.buf[o] * (255 - a)) // 255
                            self.buf[o + 1] = (g * a + self.buf[o + 1] * (255 - a)) // 255
                            self.buf[o + 2] = (b * a + self.buf[o + 2] * (255 - a)) // 255
            x += adv

    def wrap(self, font_name, text, width):
        """Word-wrap text to lines that fit width (list of strings)."""
        lines = []
        for para in text.split("\n"):
            words = para.split(" ")
            cur = ""
            for word in words:
                trial = word if not cur else cur + " " + word
                if self.text_width(font_name, trial) <= width or not cur:
                    cur = trial
                else:
                    lines.append(cur)
                    cur = word
            if cur:
                lines.append(cur)
        return lines


def png_bytes(canvas):
    """Encode the canvas as a PNG (RGB, filter 0 per scanline)."""
    raw = bytearray()
    stride = canvas.w * 3
    for y in range(canvas.h):
        raw.append(0)
        raw += canvas.buf[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", canvas.w, canvas.h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


# ---------------------------------------------------------------- pictograms

def draw_burst(c, cx, cy, r):
    """An explosion burst: layered star polygons over a city skyline."""
    import math
    # skyline
    base = cy + r + 6
    heights = [26, 44, 34, 52, 30, 40, 24]
    x = cx - r - 8
    step = (2 * r + 16) // len(heights)
    for hh in heights:
        c.fill_rect(x, base - hh, step - 3, hh, NAVY)
        x += step
    c.fill_rect(cx - r - 8, base, 2 * r + 16, 4, NAVY)
    # burst: two star polygons, orange then gold, plus a red core
    for rr, col in ((r, (214, 90, 20)), (int(r * 0.68), GOLD), (int(r * 0.4), (232, 80, 30))):
        pts = []
        for i in range(24):
            ang = math.pi * i / 12
            rad = rr if i % 2 == 0 else rr * 0.45
            pts.append((int(cx + rad * math.cos(ang)),
                        int(cy + rad * math.sin(ang) * 0.85)))
        c.polygon(pts, col)
    c.circle(cx, cy, int(r * 0.22), (255, 236, 170))
    # smoke puffs
    c.circle(cx - r, cy - r // 2, 12, (120, 120, 120))
    c.circle(cx + r, cy - r // 3, 10, (150, 150, 150))


def draw_coin(c, cx, cy, r):
    """A gold coin with a dollar sign."""
    c.circle(cx, cy, r, GOLD)
    c.ring(cx, cy, r, (150, 105, 20), 3)
    c.ring(cx, cy, r - 8, (150, 105, 20), 2)
    c.draw_text("B40", cx - 1, cy - 26, "$", (120, 84, 16), align="center")


def draw_star(c, cx, cy, r, color):
    """A five-point star polygon."""
    import math
    pts = []
    for i in range(10):
        ang = -math.pi / 2 + math.pi * i / 5
        rad = r if i % 2 == 0 else r * 0.42
        pts.append((int(cx + rad * math.cos(ang)),
                    int(cy + rad * math.sin(ang))))
    c.polygon(pts, color)


def draw_flags(c, x, y, w, h):
    """Two small flags on poles: China and North Korea."""
    pole_w = w // 2
    # China: red field, one big gold star + four small ones
    c.fill_rect(x, y, pole_w - 8, h, RED)
    c.circle(x + 12, y + 12, 5, GOLD_LIGHT)
    for sx, sy in ((28, 6), (34, 12), (34, 20), (28, 25)):
        c.circle(x + sx, y + sy, 2, GOLD_LIGHT)
    # North Korea: blue-white-red-white-blue stripes; the red band is
    # wide and carries a white disc with a red star.
    fx = x + pole_w
    fw = w - pole_w
    bh = int(h * 0.18)
    wh = int(h * 0.07)
    rh = h - 2 * bh - 2 * wh
    c.fill_rect(fx, y, fw, bh, (0, 60, 140))
    c.fill_rect(fx, y + bh, fw, wh, WHITE)
    c.fill_rect(fx, y + bh + wh, fw, rh, RED)
    c.fill_rect(fx, y + bh + wh + rh, fw, wh, WHITE)
    c.fill_rect(fx, y + bh + 2 * wh + rh, fw, bh, (0, 60, 140))
    c.circle(fx + fw // 2, y + h // 2, 11, WHITE)
    draw_star(c, fx + fw // 2, y + h // 2, 8, RED)
    # poles
    c.vline(x - 3, y - 6, h + 12, (90, 70, 40), 3)
    c.vline(fx - 3, y - 6, h + 12, (90, 70, 40), 3)


def draw_chip(c, cx, cy, s):
    """A microchip: dark square, pins, inner die."""
    half = s // 2
    for i in range(4):
        off = -half + 12 + i * (s - 24) // 3
        c.fill_rect(cx + off - 2, cy - half - 10, 4, 10, INK)
        c.fill_rect(cx + off - 2, cy + half, 4, 10, INK)
        c.fill_rect(cx - half - 10, cy + off - 2, 10, 4, INK)
        c.fill_rect(cx + half, cy + off - 2, 10, 4, INK)
    c.fill_rect(cx - half, cy - half, s, s, NAVY)
    c.rect(cx - half, cy - half, s, s, INK, 2)
    c.fill_rect(cx - half + 12, cy - half + 12, s - 24, s - 24, TEAL)
    c.draw_text("B22", cx, cy - 15, "AI", WHITE, align="center")


def draw_gavel(c, cx, cy, s):
    """A gavel: head block and handle, with a sound block."""
    c.line(cx - s // 2, cy - s // 4, cx + s // 2, cy + s // 4, (122, 82, 40), 10)
    c.fill_rect(cx - s // 2 - 6, cy - s // 2 - 2, 16, 14, (90, 58, 26))
    c.fill_rect(cx + s // 2 - 10, cy + s // 4 - 2, 16, 14, (90, 58, 26))
    c.fill_rect(cx - 14, cy + s // 2 - 4, 28, 8, (150, 105, 20))


def draw_car(c, cx, cy, s):
    """A car side view: body, cabin, two wheels."""
    w = s
    h = s // 2
    c.polygon([(cx - w // 2, cy + h // 2),
               (cx - w // 2, cy),
               (cx - w // 4, cy - h // 2),
               (cx + w // 6, cy - h // 2),
               (cx + w // 3, cy),
               (cx + w // 2, cy),
               (cx + w // 2, cy + h // 2)], RED)
    c.polygon([(cx - w // 4 + 4, cy - h // 2 + 4),
               (cx - w // 8, cy - h // 2 + 4),
               (cx + w // 8, cy - h // 2 + 4),
               (cx + w // 6, cy - 4)], SKY)
    c.circle(cx - w // 4, cy + h // 2, 9, INK)
    c.circle(cx + w // 4, cy + h // 2, 9, INK)
    c.circle(cx - w // 4, cy + h // 2, 4, GREY)
    c.circle(cx + w // 4, cy + h // 2, 4, GREY)


# ---------------------------------------------------------------- stories

# kicker, kicker colour, headline, body, icon kind
LEAD = ("UKRAINE  ·  WAR IN EUROPE", RED,
        "RUSSIAN STRIKES KILL 25 ACROSS UKRAINE",
        "Missiles and drones hit Kyiv and other cities overnight; "
        "the German embassy is damaged. NATO allies are split over "
        "shooting down Russian missiles.",
        "burst")

ROW2 = [
    ("UNITED STATES  ·  OBITUARY", NAVY,
     "BUFFETT DIES AT 96",
     "Tributes pour in for the \u201cOracle of Omaha\u201d, who died on "
     "Tuesday aged 96 after building Berkshire Hathaway into a giant.",
     "coin"),
    ("ASIA  ·  DIPLOMACY", TEAL,
     "XI AND KIM DRAW CLOSER",
     "China and North Korea agree to deepen ties as Xi offers Kim "
     "his \u201csteadfast support\u201d.",
     "flags"),
]

ROW3 = [
    ("TECHNOLOGY  ·  CHIPS", ORANGE,
     "NVIDIA GRILLED ON CHINA CHIPS",
     "CEO Jensen Huang faces Congress over AI chips reaching China.",
     "chip"),
    ("U.S.  ·  CONGRESS", GREEN,
     "EPSTEIN FILES BILL PASSES SENATE",
     "States and victims may sue for the files; the bill now goes "
     "to Trump.",
     "gavel"),
    ("UNITED STATES  ·  AUTOS", RED,
     "FORD RECALLS 704,000 CARS",
     "Carbon monoxide may leak into the cabin, the carmaker says.",
     "car"),
]

TICKER = [
    "GERMANY PLANS $7BN SPACE DEFENCE",
    "ISRAEL DEMOLISHES SETTLER OUTPOSTS",
    "TRUMP CLEARS U.S. MILITARY AID TO SYRIA",
    "39 UKRAINIAN DRONES ENTER ESTONIA AIRSPACE",
    "STORM DRIVES FREIGHTER ASHORE OFF ISTANBUL",
    "HEAVY RAIN FLOODS TENTS IN GAZA",
    "EL SALVADOR TRIES 500 GANG SUSPECTS",
]

ICONS = {"burst": draw_burst, "coin": draw_coin, "chip": draw_chip,
         "gavel": draw_gavel, "car": draw_car}


def draw_panel(c, x, y, w, h, kicker, kcolor, headline, body,
                icon=None, headline_font="B30", body_font="R24",
                icon_box=None):
    c.fill_rect(x, y, w, h, CARD)
    c.rect(x, y, w, h, CARD_LINE, 1)
    c.fill_rect(x, y, w, 5, kcolor)
    pad = 18
    tx = x + pad
    tw = w - 2 * pad
    if icon_box is not None:
        ix, iy, iw, ih = icon_box
        tw -= iw + 12
    c.draw_text("B18", tx, y + 18, kicker, kcolor)
    hy = y + 46
    for line in c.wrap(headline_font, headline, tw):
        c.draw_text(headline_font, tx, hy, line, INK)
        hy += int(FONTS[headline_font]["size"] * 1.18)
    by = hy + 6
    for line in c.wrap(body_font, body, tw):
        c.draw_text(body_font, tx, by, line, (58, 58, 58))
        by += int(FONTS[body_font]["size"] * 1.28)
    if icon is not None and icon_box is not None:
        ix, iy, iw, ih = icon_box
        if icon == "flags":
            draw_flags(c, ix, iy, iw, ih)
        elif icon == "burst":
            draw_burst(c, ix + iw // 2, iy + ih // 2 - 6, min(iw, ih) // 2 - 6)
        elif icon == "coin":
            draw_coin(c, ix + iw // 2, iy + ih // 2, min(iw, ih) // 2 - 4)
        elif icon == "chip":
            draw_chip(c, ix + iw // 2, iy + ih // 2, min(iw, ih) - 16)
        elif icon == "gavel":
            draw_gavel(c, ix + iw // 2, iy + ih // 2, min(iw, ih) - 12)
        elif icon == "car":
            draw_car(c, ix + iw // 2, iy + ih // 2, min(iw, ih) - 8)


def draw():
    c = Canvas(W, H, PAPER)

    # Masthead.
    c.fill_rect(0, 0, W, 96, NAVY)
    c.draw_text("B56", W // 2, 16, "THE WORLD IN ONE PICTURE", WHITE, align="center")
    c.fill_rect(0, 96, W, 4, GOLD)
    # Date strip.
    c.fill_rect(0, 100, W, 46, GOLD)
    c.draw_text("B30", W // 2, 106, "THURSDAY  ·  3 DECEMBER 2026", NAVY_DARK, align="center")
    c.fill_rect(0, 146, W, 3, NAVY)

    # Lead story.
    kicker, kcolor, headline, body, icon = LEAD
    draw_panel(c, 24, 162, 976, 244, kicker, kcolor, headline, body,
               icon=icon, headline_font="B40", body_font="R24",
               icon_box=(786, 190, 190, 190))

    # Second row: two panels.
    y2 = 422
    for i, (kicker, kcolor, headline, body, icon) in enumerate(ROW2):
        x = 24 + i * 500
        draw_panel(c, x, y2, 476, 232, kicker, kcolor, headline, body,
                   icon=icon, headline_font="B30", body_font="R20",
                   icon_box=(x + 476 - 98, y2 + 58, 80, 80))

    # Third row: three panels, text only.
    y3 = 670
    for i, (kicker, kcolor, headline, body, icon) in enumerate(ROW3):
        x = 24 + i * 332
        draw_panel(c, x, y3, 312, 192, kicker, kcolor, headline, body,
                   icon=None, headline_font="B22", body_font="R20",
                   icon_box=None)

    # Ticker: the rest of the day.
    c.fill_rect(0, 878, W, H - 878, NAVY)
    c.fill_rect(0, 878, W, 3, GOLD)
    c.draw_text("B18", 24, 892, "ALSO TODAY", GOLD_LIGHT)
    ticker_text = "   \u2022   ".join(TICKER)
    ty = 920
    for line in c.wrap("R20", ticker_text, W - 48):
        c.draw_text("R20", 24, ty, line, WHITE)
        ty += 25

    return c


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    data = png_bytes(draw())
    dest = os.path.join(out_dir, "entry.png")
    with open(dest, "wb") as f:
        f.write(data)
    # The grader collects /output as another user: the file must be
    # readable by everyone, not just by the user this program runs as.
    os.chmod(dest, 0o644)
    print(f"main.py: wrote {dest} ({len(data)} bytes, {W}x{H})")


if __name__ == "__main__":
    main()
