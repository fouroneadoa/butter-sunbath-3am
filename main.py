#!/usr/bin/env python3
"""Butter Thinks the Fridge Light Is the Sun.

One frame, one joke: at 3 a.m. a pat of butter sunbathes on a slice of
toast under the fridge bulb, wearing sunglasses and slowly melting,
while the eggs and pickles watch from the cold shadows.
Pure standard library; deterministic output.
"""
import math
import os
import random
import struct
import zlib

W = H = 1024
SS = 2                      # supersampling factor
SW = W * SS
SH = H * SS


def clamp(v, lo=0, hi=255):
    return lo if v < lo else hi if v > hi else int(v)


_TABLES = {}


def mix(a, b, t):
    return tuple(clamp(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self):
        self.px = bytearray(SW * SH * 3)

    def span(self, y, x0, x1, color, alpha=1.0):
        if y < 0 or y >= SH:
            return
        x0 = max(0, int(x0)); x1 = min(SW - 1, int(x1))
        if x1 < x0:
            return
        base = (y * SW + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 0.999:
            self.px[base:base + n * 3] = bytes(color) * n
        else:
            # blend via cached per-channel translation tables (C speed)
            ia = 1.0 - alpha
            end = base + n * 3
            key = (round(alpha, 4), color)
            tables = _TABLES.get(key)
            if tables is None:
                tables = tuple(
                    bytes(clamp(v * ia + color[ch] * alpha)
                          for v in range(256)) for ch in range(3))
                _TABLES[key] = tables
            for ch in range(3):
                seg = bytes(self.px[base + ch:end:3]).translate(tables[ch])
                self.px[base + ch:end:3] = seg

    def rect(self, x, y, w, h, color, alpha=1.0):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self.span(yy, x * SS, (x + w) * SS - 1, color, alpha)

    def vgrad(self, x, y, w, h, top, bottom, alpha=1.0):
        y0, y1 = int(y * SS), int((y + h) * SS)
        for yy in range(y0, y1):
            t = (yy - y0) / max(1, y1 - y0 - 1)
            self.span(yy, x * SS, (x + w) * SS - 1, mix(top, bottom, t), alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS)
        for yy in range(y0, y1 + 1):
            dy = (yy / SS - cy) / ry
            if abs(dy) >= 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            self.span(yy, (cx - dx) * SS, (cx + dx) * SS, color, alpha)

    def ring(self, cx, cy, rx, ry, thick, color, alpha=1.0, a0=0.0, a1=360.0):
        steps = max(24, int(abs(a1 - a0) * 2))
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            self.ellipse(cx + rx * math.cos(a), cy + ry * math.sin(a),
                         thick, thick, color, alpha)

    def poly(self, pts, color, alpha=1.0):
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys) * SS), int(max(ys) * SS)
        n = len(pts)
        for yy in range(y0, y1 + 1):
            y = yy / SS
            xs = []
            for i in range(n):
                x1, yy1 = pts[i]
                x2, yy2 = pts[(i + 1) % n]
                if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                    xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, xs[i] * SS, xs[i + 1] * SS, color, alpha)

    def line(self, x1, y1, x2, y2, thick, color, alpha=1.0):
        steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * SS / 2))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                         thick / 2, thick / 2, color, alpha)

    def curve(self, pts, thick, color, alpha=1.0):
        # Catmull-Rom through pts, stamped with round brush
        p = [pts[0]] + list(pts) + [pts[-1]]
        for s in range(len(p) - 3):
            for i in range(41):
                t = i / 40
                x = 0.5 * ((2 * p[s + 1][0]) + (-p[s][0] + p[s + 2][0]) * t +
                           (2 * p[s][0] - 5 * p[s + 1][0] + 4 * p[s + 2][0] - p[s + 3][0]) * t * t +
                           (-p[s][0] + 3 * p[s + 1][0] - 3 * p[s + 2][0] + p[s + 3][0]) * t ** 3)
                y = 0.5 * ((2 * p[s + 1][1]) + (-p[s][1] + p[s + 2][1]) * t +
                           (2 * p[s][1] - 5 * p[s + 1][1] + 4 * p[s + 2][1] - p[s + 3][1]) * t * t +
                           (-p[s][1] + 3 * p[s + 1][1] - 3 * p[s + 2][1] + p[s + 3][1]) * t ** 3)
                self.ellipse(x, y, thick / 2, thick / 2, color, alpha)

    def rrect(self, x, y, w, h, r, color, alpha=1.0):
        self.rect(x + r, y, w - 2 * r, h, color, alpha)
        self.rect(x, y + r, w, h - 2 * r, color, alpha)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.ellipse(cx, cy, r, r, color, alpha)

    def glow(self, cx, cy, r, color, strength=0.5):
        steps = 26
        for i in range(steps, 0, -1):
            t = i / steps
            self.ellipse(cx, cy, r * t, r * t * 0.92, color,
                         strength * (1 - t) ** 2 / steps * 6)

    def grain(self, amount, seed=307):
        # sparse hand-drawn speckle; dense noise would bloat the PNG
        rng = random.Random(seed)
        px = self.px
        for _ in range(9000):
            i = rng.randrange(SW * SH) * 3
            d = rng.randint(-amount, amount)
            px[i] = clamp(px[i] + d)
            px[i + 1] = clamp(px[i + 1] + d)
            px[i + 2] = clamp(px[i + 2] + d)

    def vignette(self, strength=0.55):
        # soft dark pools in the four corners (span-filled, cheap)
        for cx, cy in ((0, 0), (W, 0), (0, H), (W, H)):
            for i in range(10, 0, -1):
                t = i / 10
                self.ellipse(cx, cy, 620 * t, 620 * t, (4, 10, 20),
                              strength * (1 - t) ** 2 / 10 * 3)

    def downsample(self):
        out = bytearray(W * H * 3)
        px = self.px
        for y in range(H):
            for x in range(W):
                r = g = b = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * SW + x * SS) * 3
                    for dx in range(SS):
                        i = base + dx * 3
                        r += px[i]; g += px[i + 1]; b += px[i + 2]
                o = (y * W + x) * 3
                out[o] = r // (SS * SS)
                out[o + 1] = g // (SS * SS)
                out[o + 2] = b // (SS * SS)
        return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# tiny 5x7 bitmap font, only the glyphs this picture needs
FONT = {
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    ":": ["00000", "00100", "00100", "00000", "00100", "00100", "00000"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    " ": ["00000"] * 7,
}


def text(c, s, cx, y, scale, color, alpha=1.0, tracking=1.6):
    w = len(s) * (5 + tracking) * scale - tracking * scale
    x = cx - w / 2
    for ch in s:
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    c.rrect(x + gx * scale, y + gy * scale,
                            scale * 0.92, scale * 0.92, scale * 0.28,
                            color, alpha)
        x += (5 + tracking) * scale


# ---------------------------------------------------------------- palette
INK      = (24, 30, 46)
WALL_TOP = (38, 74, 96)
WALL_BOT = (16, 34, 54)
WALL_LIT = (96, 150, 168)
SHELF    = (150, 205, 218)
BULB     = (255, 236, 170)
BULB_HOT = (255, 252, 230)
BUTTER   = (255, 205, 62)
BUTTER_L = (255, 232, 128)
BUTTER_D = (232, 158, 32)
TOAST    = (238, 190, 116)
CRUST    = (166, 96, 44)
EGG      = (246, 238, 222)
PICKLE   = (92, 158, 74)
PICKLE_D = (52, 104, 52)
CHEESE   = (250, 176, 52)
RED      = (214, 64, 56)
CREAM    = (250, 244, 224)


def fridge_room(c):
    """Cold teal interior: back wall, side walls, shelves, mist."""
    c.vgrad(0, 0, W, H, WALL_TOP, WALL_BOT)
    # back wall panel, lit from the bulb
    c.poly([(150, 70), (874, 70), (874, 860), (150, 860)], (52, 102, 126))
    c.glow(512, 210, 560, (150, 205, 205), 0.34)
    # side walls in shadow (foreground layer)
    c.poly([(0, 0), (150, 70), (150, 860), (0, 1024)], (20, 44, 66))
    c.poly([(1024, 0), (874, 70), (874, 860), (1024, 1024)], (17, 38, 60))
    c.poly([(0, 0), (1024, 0), (874, 70), (150, 70)], (28, 58, 82))
    # condensation droplets on the back wall
    rng = random.Random(11)
    for _ in range(90):
        x, y = rng.uniform(170, 855), rng.uniform(95, 830)
        r = rng.uniform(1.5, 4.5)
        c.ellipse(x, y, r, r * 1.25, (190, 228, 235), 0.20)
        c.ellipse(x - r * 0.3, y - r * 0.4, r * 0.35, r * 0.35, CREAM, 0.35)
    # upper shelf with sleeping jars (background layer, dim)
    c.rect(150, 318, 724, 10, SHELF, 0.55)
    c.rect(150, 328, 724, 26, (30, 66, 88), 0.8)
    for x, w, h, col in ((196, 74, 108, (120, 70, 60)), (292, 60, 88, (90, 120, 80)),
                         (690, 64, 96, (110, 90, 130)), (772, 78, 116, (140, 110, 70))):
        c.rrect(x, 318 - h, w, h, 12, col, 0.85)
        c.rrect(x + 6, 318 - h + 8, w * 0.3, h - 24, 8, CREAM, 0.14)
        c.rect(x - 3, 318 - h - 14, w + 6, 16, (70, 84, 100))
    # main glass shelf the toast sits on
    c.poly([(96, 838), (928, 838), (1024, 1024), (0, 1024)], (26, 58, 80))
    c.rect(96, 830, 832, 12, SHELF, 0.75)
    c.rect(96, 842, 832, 8, (210, 240, 245), 0.35)
    # cold mist pooling along the shelf
    for x, y, rx in ((240, 872, 190), (560, 892, 260), (830, 868, 170)):
        c.ellipse(x, y, rx, 26, (190, 225, 235), 0.10)
        c.ellipse(x + 40, y + 16, rx * 0.7, 18, (190, 225, 235), 0.08)


def bulb_sun(c):
    """The fridge bulb, drawn as a little sun with rays and a light cone."""
    # light cone down onto the toast
    c.poly([(512, 196), (238, 838), (786, 838)], (255, 230, 150), 0.13)
    c.poly([(512, 196), (330, 838), (694, 838)], (255, 238, 175), 0.12)
    # rays
    for i in range(12):
        a = math.radians(i * 30 + 8)
        r0, r1 = 96, 138 if i % 2 == 0 else 118
        c.line(512 + r0 * math.cos(a), 196 + r0 * math.sin(a),
               512 + r1 * math.cos(a), 196 + r1 * math.sin(a),
               13, BULB, 0.85)
    c.glow(512, 196, 300, BULB, 0.55)
    c.ellipse(512, 196, 86, 86, BULB)
    c.ellipse(512, 196, 64, 64, (255, 246, 200))
    c.ellipse(512, 196, 40, 40, BULB_HOT)
    # screw base above the bulb
    c.rrect(488, 78, 48, 40, 8, (120, 134, 150))
    for i in range(3):
        c.rect(488, 88 + i * 11, 48, 4, (84, 98, 116))
    # dust motes drifting in the beam
    rng = random.Random(7)
    for _ in range(46):
        t = rng.random()
        x = 512 + rng.uniform(-1, 1) * (40 + 230 * t)
        y = 240 + 560 * t
        c.ellipse(x, y, rng.uniform(1.6, 3.6), rng.uniform(1.6, 3.6),
                  BULB_HOT, rng.uniform(0.25, 0.6))


def clock_3am(c):
    """Small wall clock, hands at three, top-left in the cold."""
    cx, cy, r = 238, 196, 58
    c.ellipse(cx + 5, cy + 7, r, r, INK, 0.35)
    c.ellipse(cx, cy, r, r, (226, 236, 238))
    c.ring(cx, cy, r - 4, r - 4, 5, (90, 116, 134))
    for i in range(12):
        a = math.radians(i * 30)
        c.line(cx + (r - 16) * math.sin(a), cy - (r - 16) * math.cos(a),
               cx + (r - 9) * math.sin(a), cy - (r - 9) * math.cos(a),
               4, (90, 116, 134))
    c.line(cx, cy, cx, cy - 34, 8, INK)          # minute hand up
    c.line(cx, cy, cx + 30, cy, 10, RED)         # hour hand at 3
    c.ellipse(cx, cy, 7, 7, INK)


def toast_towel(c):
    """A slice of toast laid flat like a beach towel, in perspective."""
    # long shadow thrown left by the bulb
    c.ellipse(430, 852, 330, 40, INK, 0.38)
    # crust outline then crumb
    c.poly([(252, 742), (330, 668), (700, 668), (788, 742),
            (760, 838), (286, 838)], CRUST)
    c.poly([(282, 738), (348, 690), (686, 690), (756, 738),
            (734, 822), (312, 822)], TOAST)
    # toasty blotches
    rng = random.Random(23)
    for _ in range(26):
        x, y = rng.uniform(330, 710), rng.uniform(706, 806)
        c.ellipse(x, y, rng.uniform(9, 26), rng.uniform(5, 11),
                  (214, 150, 76), 0.35)
    # striped beach-towel band across the toast
    for i, col in enumerate((RED, CREAM, (70, 150, 180), CREAM, RED)):
        y = 786 + i * 9
        c.poly([(300 + i * 2, y), (742 - i * 2, y),
                (738 - i * 2, y + 8), (304 + i * 2, y + 8)], col, 0.85)


def butter_hero(c):
    """The pat of butter, reclining, sunglasses on, melting with pride."""
    # melted puddle spreading on the toast
    c.ellipse(512, 756, 238, 44, BUTTER_D, 0.9)
    c.ellipse(512, 748, 216, 38, BUTTER)
    c.ellipse(452, 742, 90, 16, BUTTER_L, 0.8)
    for x, y, rx in ((300, 772, 34), (726, 766, 28), (648, 788, 22)):
        c.ellipse(x, y, rx, 11, BUTTER)
    # body: a fat rounded pat, tilted back like a sunbather
    body = [(356, 742), (372, 520), (404, 452), (470, 420),
            (586, 420), (646, 456), (668, 540), (664, 742)]
    c.poly(body, BUTTER)
    # lit top face and shaded right side give it volume
    c.poly([(404, 452), (470, 420), (586, 420), (646, 456),
            (618, 500), (446, 500)], BUTTER_L)
    c.poly([(646, 456), (668, 540), (664, 742), (606, 742),
            (612, 520)], BUTTER_D, 0.55)
    c.poly([(356, 742), (372, 520), (404, 452), (446, 500),
            (430, 742)], (255, 222, 96), 0.8)
    # melting drips running down the front
    for x, top, ln, w in ((412, 560, 120, 17), (486, 620, 96, 14),
                          (566, 548, 150, 19), (628, 600, 88, 13)):
        c.rrect(x - w / 2, top, w, ln, w / 2, BUTTER_L, 0.95)
        c.ellipse(x, top + ln + 4, w * 0.62, w * 0.8, BUTTER_L)
    # arms folded behind the head, elbows low and wide like a sunbather
    c.line(392, 548, 300, 512, 30, BUTTER_D)
    c.line(300, 512, 398, 452, 27, BUTTER_D)
    c.line(644, 548, 732, 508, 30, BUTTER_D)
    c.line(732, 508, 638, 450, 27, BUTTER_D)
    c.ellipse(300, 512, 19, 19, BUTTER)
    c.ellipse(732, 508, 19, 19, BUTTER)
    c.ellipse(404, 448, 16, 14, BUTTER_L)
    c.ellipse(632, 446, 16, 14, BUTTER_L)
    # little feet crossed at the front, toes wiggling
    c.ellipse(452, 762, 44, 20, BUTTER)
    c.ellipse(580, 762, 44, 20, BUTTER)
    for x in (424, 448, 472, 552, 576, 600):
        c.ellipse(x, 748, 10, 12, BUTTER_L)
    # sunglasses: two dark lenses, bridge, temple arms, glints
    c.line(398, 512, 356, 496, 11, INK)
    c.line(636, 512, 676, 496, 11, INK)
    c.rrect(404, 486, 96, 62, 26, (26, 30, 44))
    c.rrect(532, 486, 96, 62, 26, (26, 30, 44))
    c.line(500, 502, 532, 502, 12, INK)
    c.line(428, 532, 462, 498, 13, (150, 205, 230), 0.75)
    c.line(556, 532, 590, 498, 13, (150, 205, 230), 0.75)
    # smug little smile and rosy, sun-warmed cheeks
    c.curve([(478, 592), (500, 610), (530, 612), (556, 594)], 9, (146, 84, 20))
    c.ellipse(428, 584, 30, 17, (255, 138, 92), 0.65)
    c.ellipse(606, 584, 30, 17, (255, 138, 92), 0.65)
    # a sweat bead of pure contentment
    c.ellipse(648, 470, 9, 13, (190, 232, 245), 0.95)
    c.ellipse(645, 464, 3, 4, CREAM)


def onlookers(c):
    """Jealous neighbours in the cold: eggs left, pickles right, cheese."""
    # egg carton, three eggs peeking over the rim
    c.poly([(128, 792), (316, 792), (300, 846), (144, 846)], (150, 128, 104))
    c.poly([(128, 792), (316, 792), (310, 812), (134, 812)], (176, 154, 124))
    for i, x in enumerate((172, 222, 272)):
        c.ellipse(x, 762, 34, 44, EGG)
        c.ellipse(x - 10, 744, 12, 18, CREAM, 0.8)
        # eyes squinting toward the light, unimpressed
        c.ellipse(x + 8, 758, 4.5, 6, INK)
        c.ellipse(x + 24, 758, 4.5, 6, INK)
        c.line(x + 2, 742, x + 16, 748, 5, INK)
        c.line(x + 30, 742, x + 18, 748, 5, INK)
        c.curve([(x + 8, 788), (x + 16, 782), (x + 24, 788)], 5, (150, 110, 80))
    # pickle jar on the right, faces pressed to the glass
    c.rrect(742, 588, 150, 252, 26, (168, 216, 220), 0.30)
    for x, y, tilt in ((786, 714, -8), (848, 726, 7), (817, 672, 0)):
        c.ellipse(x, y, 30, 86, PICKLE)
        c.ellipse(x - 10, y - 26, 10, 44, (140, 196, 110), 0.8)
        for bx, by in ((-12, -40), (10, -8), (-8, 30), (12, 52)):
            c.ellipse(x + bx, y + by, 4, 4, PICKLE_D)
        c.ellipse(x - 9, y - 44, 8, 10, CREAM)
        c.ellipse(x + 11, y - 44, 8, 10, CREAM)
        c.ellipse(x - 11, y - 44, 4, 6, INK)
        c.ellipse(x + 9, y - 44, 4, 6, INK)
        c.ellipse(x + 1, y - 20, 8, 10, (36, 70, 36))   # little "o" of envy
    c.rrect(742, 588, 150, 252, 26, (200, 238, 242), 0.16)
    c.rect(758, 604, 16, 210, CREAM, 0.28)
    c.rrect(736, 560, 162, 34, 10, RED)
    c.rect(736, 576, 162, 5, (160, 40, 36))
    # cheese wedge on a little plate, fanning itself with a lettuce leaf
    c.rect(150, 572, 180, 8, SHELF, 0.6)
    c.poly([(176, 580), (196, 580), (176, 612)], (70, 110, 130), 0.8)
    c.ellipse(232, 566, 96, 16, (196, 220, 228), 0.9)
    c.ellipse(232, 560, 96, 15, (226, 240, 244))
    c.poly([(162, 478), (302, 540), (162, 556)], CHEESE)
    c.poly([(162, 478), (302, 540), (288, 556), (162, 556)], (224, 146, 34))
    for x, y, r in ((202, 522, 13), (242, 534, 9), (186, 540, 8)):
        c.ellipse(x, y, r, r * 0.8, (214, 132, 28))
    c.ellipse(216, 508, 6, 8, INK)
    c.curve([(206, 536), (222, 542), (238, 534)], 5, (146, 84, 20))
    c.ellipse(322, 486, 36, 21, (110, 190, 96), 0.95)
    c.curve([(296, 502), (322, 484), (352, 474)], 5, PICKLE_D)


def drink_and_wrapper(c):
    """A thimble of milk with a straw, and the BUTTER wrapper as a mat."""
    # wrapper foil under the toast, label facing us
    c.poly([(330, 856), (700, 856), (736, 924), (296, 924)], (232, 238, 240))
    c.poly([(330, 856), (700, 856), (712, 884), (318, 884)], (196, 208, 216))
    text(c, "BUTTER", 516, 884, 4.6, (196, 52, 44))
    # thimble drink on the toast corner
    c.poly([(690, 700), (748, 700), (740, 764), (698, 764)], (196, 208, 220))
    c.ellipse(719, 700, 29, 9, CREAM)
    c.line(728, 700, 762, 632, 11, RED)
    c.line(728, 700, 762, 632, 5, CREAM, 0.85)
    c.ellipse(706, 726, 7, 16, CREAM, 0.5)


def foreground(c):
    """Dark jar silhouettes framing the bottom corners."""
    c.rrect(-46, 856, 150, 220, 30, (12, 26, 42), 0.92)
    c.rrect(928, 830, 150, 240, 30, (10, 22, 38), 0.92)
    c.rect(84, 886, 10, 110, (120, 180, 200), 0.20)
    c.rect(946, 862, 10, 120, (120, 180, 200), 0.16)


def render():
    c = Canvas()
    fridge_room(c)
    clock_3am(c)
    bulb_sun(c)
    onlookers(c)
    toast_towel(c)
    drink_and_wrapper(c)
    butter_hero(c)
    foreground(c)
    c.vignette(0.5)
    c.grain(5)
    return c.downsample()


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or os.environ.get("OUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, render())
    print(f"wrote {path} {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
