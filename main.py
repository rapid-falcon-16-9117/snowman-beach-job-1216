#!/usr/bin/env python3
"""Snowman on his first beach job: a brave, melting ice-cream seller.

Pure Python 3.13 standard library.  The scene is rasterised by hand
(filled ellipses, polygons, capsules and gradients) at twice the final
resolution, box-downsampled for smooth edges, and encoded as a PNG with
zlib + struct.  No third-party imaging library is used.
"""

import math
import os
import struct
import zlib

SIZE = 1024          # final image is SIZE x SIZE
SS = 2               # supersampling factor while drawing
W = SIZE * SS
H = SIZE * SS


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def _span(self, y, x0, x1, rgb):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        row = (y * W + x0) * 3
        n = x1 - x0 + 1
        self.px[row:row + n * 3] = bytes(rgb) * n

    def rect(self, x, y, w, h, rgb):
        x0, y0 = round(x * SS), round(y * SS)
        x1, y1 = round((x + w) * SS) - 1, round((y + h) * SS) - 1
        for yy in range(y0, y1 + 1):
            self._span(yy, x0, x1, rgb)

    def vgrad(self, x, y, w, h, top, bottom):
        steps = max(1, round(h * SS))
        for i in range(steps):
            t = i / max(1, steps - 1)
            rgb = tuple(round(top[c] + (bottom[c] - top[c]) * t)
                        for c in range(3))
            yy = round(y * SS) + i
            self._span(yy, round(x * SS), round((x + w) * SS) - 1, rgb)

    def ellipse(self, cx, cy, rx, ry, rgb):
        y0, y1 = round((cy - ry) * SS), round((cy + ry) * SS)
        for yy in range(y0, y1 + 1):
            t = ((yy / SS) - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._span(yy, round((cx - dx) * SS), round((cx + dx) * SS), rgb)

    def circle(self, cx, cy, r, rgb):
        self.ellipse(cx, cy, r, r, rgb)

    def poly(self, pts, rgb):
        ys = [p[1] for p in pts]
        y0, y1 = round(min(ys) * SS), round(max(ys) * SS)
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
                self._span(yy, round(xs[i] * SS), round(xs[i + 1] * SS), rgb)

    def capsule(self, x1, y1, x2, y2, width, rgb):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(dist * SS / 2))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                        width / 2, rgb)

    def arc(self, cx, cy, rx, ry, a0, a1, width, rgb):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 3))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev is not None:
                self.capsule(prev[0], prev[1], p[0], p[1], width, rgb)
            prev = p

    def rrect(self, x, y, w, h, r, rgb):
        self.rect(x + r, y, w - 2 * r, h, rgb)
        self.rect(x, y + r, w, h - 2 * r, rgb)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.circle(cx, cy, r, rgb)

    def downsample(self):
        out = bytearray(SIZE * SIZE * 3)
        src = self.px
        stride = W * 3
        for y in range(SIZE):
            base0 = (2 * y) * stride
            base1 = base0 + stride
            obase = y * SIZE * 3
            for x in range(SIZE):
                i0 = base0 + 6 * x
                i1 = base1 + 6 * x
                o = obase + 3 * x
                out[o] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
                out[o + 1] = (src[i0 + 1] + src[i0 + 4] +
                              src[i1 + 1] + src[i1 + 4]) >> 2
                out[o + 2] = (src[i0 + 2] + src[i0 + 5] +
                              src[i1 + 2] + src[i1 + 5]) >> 2
        return out


# ---------------------------------------------------------------- palette
SKY_T, SKY_B = (62, 168, 238), (176, 236, 252)
SEA_T, SEA_B = (18, 148, 188), (52, 204, 208)
SAND_T, SAND_B = (252, 220, 146), (238, 188, 102)
SUN, SUN_CORE, RAY = (255, 196, 38), (255, 232, 116), (255, 172, 44)
WHITE = (255, 255, 255)
SNOW_SH = (196, 231, 250)
MELT = (148, 218, 246)
MELT_D = (104, 196, 238)
RED, RED_D = (226, 52, 70), (178, 32, 52)
TEAL, TEAL_D = (34, 178, 168), (18, 128, 128)
PINK, PINK_L = (250, 110, 160), (255, 172, 184)
ORANGE = (246, 128, 32)
BROWN, BROWN_D = (146, 94, 52), (104, 64, 34)
INK = (38, 42, 58)
CREAM = (255, 244, 214)
YELLOW = (255, 206, 64)


def drop(c, x, y, s, rgb=MELT):
    """A melt teardrop: pointed top, round bottom."""
    c.poly([(x, y - s * 1.7), (x - s * 0.72, y + s * 0.35),
            (x + s * 0.72, y + s * 0.35)], rgb)
    c.circle(x, y + s * 0.35, s * 0.72, rgb)
    c.circle(x - s * 0.25, y + s * 0.15, s * 0.2, WHITE)


def star(c, cx, cy, r, rgb, rot=-math.pi / 2):
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.48
        a = rot + i * math.pi / 5
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    c.poly(pts, rgb)


def draw_scene(c):
    # ------------------------------------------------ sky, sun, clouds
    c.vgrad(0, 0, SIZE, 500, SKY_T, SKY_B)
    sx, sy = 876, 128
    for i in range(12):
        a = i * math.pi / 6 + 0.18
        long = 196 if i % 2 == 0 else 158
        spread = 0.13
        c.poly([(sx + 62 * math.cos(a - spread), sy + 62 * math.sin(a - spread)),
                (sx + long * math.cos(a), sy + long * math.sin(a)),
                (sx + 62 * math.cos(a + spread), sy + 62 * math.sin(a + spread))],
               RAY)
    c.circle(sx, sy, 96, SUN)
    c.circle(sx, sy, 76, SUN_CORE)
    for cx, cy, s in ((118, 82, 0.82), (512, 52, 0.55), (668, 150, 0.5)):
        for dx, dy, rx, ry in ((-70, 14, 72, 30), (0, -12, 84, 40),
                               (72, 16, 66, 28), (0, 22, 96, 30)):
            c.ellipse(cx + dx * s, cy + dy * s, rx * s, ry * s, WHITE)

    # ------------------------------------------------ sea and sand
    c.vgrad(0, 472, SIZE, 196, SEA_T, SEA_B)
    for i, (wx, wy, wl) in enumerate((
            (60, 520, 90), (250, 556, 120), (700, 516, 110), (880, 560, 96),
            (120, 600, 130), (790, 612, 140), (430, 500, 80), (40, 468, 70))):
        c.arc(wx + wl / 2, wy, wl / 2, 13, math.pi * 1.08, math.pi * 1.92,
              7, WHITE if i % 2 else (168, 234, 240))
    c.vgrad(0, 648, SIZE, SIZE - 648, SAND_T, SAND_B)
    for i in range(9):                       # foamy shoreline scallops
        c.ellipse(58 + i * 116, 650, 76, 20, WHITE)
    c.ellipse(512, 642, 560, 16, (210, 244, 248))
    seed = 7                                  # deterministic sand speckles
    for _ in range(130):
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        x = seed % 1000 + 12
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        y = 690 + seed % 320
        c.ellipse(x, y, 5, 2.6, (226, 176, 96))

    # ------------------------------------------------ beach umbrella (left)
    c.capsule(138, 812, 188, 466, 13, BROWN)
    ux, uy, ur = 188, 472, 196
    for i in range(8):
        a0 = math.pi + i * math.pi / 8
        a1 = math.pi + (i + 1) * math.pi / 8
        pts = [(ux, uy)]
        for k in range(7):
            a = a0 + (a1 - a0) * k / 6
            pts.append((ux + ur * math.cos(a), uy + ur * 0.72 * math.sin(a)))
        c.poly(pts, RED if i % 2 == 0 else CREAM)
    for i in range(9):
        a = math.pi + i * math.pi / 8
        c.circle(ux + ur * math.cos(a), uy + ur * 0.72 * math.sin(a), 17,
                 RED if i % 2 == 0 else CREAM)
    c.capsule(ux, uy - ur * 0.72, ux, uy - ur * 0.72 - 34, 10, BROWN_D)
    c.circle(ux, uy - ur * 0.72 - 42, 13, YELLOW)

    # ------------------------------------------------ seagull eyeing the cone
    gx, gy = 288, 168
    c.arc(gx - 8, gy - 6, 86, 46, math.pi * 1.02, math.pi * 1.72, 17, WHITE)
    c.arc(gx + 66, gy - 26, 70, 40, math.pi * 1.18, math.pi * 1.86, 15,
          (226, 240, 248))
    c.ellipse(gx, gy, 66, 34, WHITE)
    c.ellipse(gx - 6, gy + 4, 44, 20, (206, 228, 240))
    c.circle(gx + 58, gy - 22, 27, WHITE)
    c.poly([(gx + 80, gy - 30), (gx + 128, gy - 12), (gx + 78, gy - 6)],
           ORANGE)
    c.circle(gx + 66, gy - 28, 6, INK)
    c.circle(gx + 68, gy - 30, 2, WHITE)
    c.poly([(gx - 60, gy - 8), (gx - 108, gy - 30), (gx - 96, gy + 8),
            (gx - 58, gy + 14)], (206, 228, 240))

    # ------------------------------------------------ shadow + melt puddle
    c.ellipse(512, 936, 392, 50, (222, 170, 94))
    c.ellipse(512, 928, 386, 56, MELT_D)
    c.ellipse(512, 922, 372, 52, MELT)
    c.ellipse(196, 936, 96, 30, MELT)
    c.ellipse(830, 934, 104, 32, MELT)
    c.ellipse(330, 952, 120, 26, MELT)
    c.ellipse(700, 954, 128, 26, MELT)
    for hx, hy, hr in ((330, 918, 60), (640, 906, 74), (828, 928, 40),
                       (470, 944, 52)):
        c.ellipse(hx, hy, hr, 9, WHITE)

    # ------------------------------------------------ snowman body and head
    c.ellipse(512, 612, 222, 212, SNOW_SH)
    c.ellipse(494, 600, 208, 202, WHITE)
    for bx, by, br in ((322, 700, 44), (368, 756, 38), (664, 706, 46),
                       (620, 762, 36)):       # melting lumps at the sides
        c.circle(bx, by, br, WHITE)
        c.circle(bx + 10, by + 8, br * 0.7, SNOW_SH)
    c.circle(512, 338, 162, SNOW_SH)
    c.circle(496, 326, 152, WHITE)
    c.ellipse(364, 436, 22, 58, WHITE)        # cheek slumping down
    c.ellipse(372, 484, 17, 34, SNOW_SH)
    drop(c, 382, 540, 15)
    drop(c, 646, 470, 13)

    # (the blazing sun and the melt drips sell the heat on their own)

    # ------------------------------------------------ drooping left arm
    c.capsule(352, 570, 238, 632, 17, BROWN)
    c.capsule(238, 632, 204, 736, 15, BROWN)
    c.ellipse(202, 748, 30, 44, WHITE)        # hand itself melting away
    c.ellipse(214, 768, 20, 32, SNOW_SH)
    for fx, fy in ((176, 788), (202, 800), (226, 786)):
        c.capsule(204, 736, fx, fy, 8, BROWN)
    drop(c, 182, 838, 14)
    drop(c, 220, 868, 11)
    drop(c, 200, 904, 9)

    # ------------------------------------------------ proud right arm + cone
    c.capsule(676, 562, 786, 500, 17, BROWN)
    c.capsule(786, 500, 824, 420, 15, BROWN)
    cone_x, cone_top = 824, 408
    c.poly([(cone_x - 62, cone_top), (cone_x + 62, cone_top),
            (cone_x, cone_top + 128)], (232, 166, 84))
    for i in range(-2, 3):                    # waffle cross-hatching
        c.capsule(cone_x + i * 26 - 18, cone_top + 8,
                  cone_x + i * 9, cone_top + 96, 5, (196, 128, 58))
        c.capsule(cone_x + i * 26 + 18, cone_top + 8,
                  cone_x + i * 9, cone_top + 96, 5, (196, 128, 58))
    c.ellipse(cone_x, cone_top + 2, 68, 22, (240, 186, 104))
    c.ellipse(cone_x - 56, cone_top + 40, 17, 23, WHITE)   # mitten hand
    c.circle(cone_x - 34, cone_top - 34, 44, PINK)
    c.circle(cone_x + 34, cone_top - 34, 44, PINK)
    c.circle(cone_x, cone_top - 66, 52, PINK)
    c.ellipse(cone_x - 18, cone_top - 88, 26, 15, PINK_L)
    c.ellipse(cone_x - 52, cone_top + 26, 15, 34, PINK)   # scoop dripping
    drop(c, cone_x - 52, cone_top + 84, 10, PINK)
    c.circle(cone_x + 6, cone_top - 122, 17, RED_D)       # cherry
    c.arc(cone_x + 16, cone_top - 140, 16, 18, -1.4, 0.7, 5, BROWN_D)
    for sx2, sy2, col in ((-30, -78, YELLOW), (18, -92, TEAL), (36, -52, WHITE),
                          (-8, -48, RED), (-44, -40, TEAL), (8, -70, YELLOW)):
        c.capsule(cone_x + sx2, cone_top + sy2, cone_x + sx2 + 13,
                  cone_top + sy2 + 6, 6, col)

    # chin shadow separates head from body
    c.arc(512, 452, 118, 52, math.pi * 0.14, math.pi * 0.86, 17, SNOW_SH)
    drop(c, 338, 664, 11)
    drop(c, 686, 660, 11)

    # ------------------------------------------------ apron, badge, bowtie
    c.capsule(452, 492, 414, 548, 12, TEAL_D)
    c.capsule(572, 492, 610, 548, 12, TEAL_D)
    c.poly([(402, 536), (622, 536), (668, 724), (356, 724)], TEAL)
    c.poly([(402, 536), (622, 536), (636, 610), (388, 610)], (84, 202, 188))
    c.capsule(402, 540, 360, 718, 9, CREAM)   # apron edge trim
    c.capsule(622, 540, 664, 718, 9, CREAM)
    c.rrect(452, 640, 120, 66, 14, TEAL_D)    # big pocket
    c.rrect(464, 652, 96, 42, 10, (24, 150, 146))
    c.rrect(452, 640, 120, 20, 10, (84, 202, 188))
    c.rrect(566, 552, 104, 76, 16, YELLOW)    # oversized blank name badge
    c.rrect(578, 564, 80, 52, 12, CREAM)
    star(c, 618, 590, 21, RED)
    c.circle(618, 556, 9, RED_D)
    c.poly([(512, 496), (430, 458), (430, 534)], RED)     # bowtie
    c.poly([(512, 496), (594, 458), (594, 534)], RED)
    c.poly([(512, 496), (446, 472), (446, 520)], RED_D)
    c.poly([(512, 496), (578, 472), (578, 520)], RED_D)
    c.circle(512, 496, 24, RED_D)
    for dx, dy in ((-58, -14), (-58, 16), (58, -14), (58, 16)):
        c.circle(512 + dx, 496 + dy, 7, WHITE)

    # ------------------------------------------------ face: brave grin
    c.ellipse(408, 392, 36, 24, PINK_L)       # rosy cheeks
    c.ellipse(620, 392, 36, 24, PINK_L)
    c.arc(456, 306, 40, 28, math.pi * 1.12, math.pi * 1.88, 11, INK)  # brows up
    c.arc(568, 306, 40, 28, math.pi * 1.12, math.pi * 1.88, 11, INK)
    c.ellipse(456, 334, 17, 24, INK)
    c.ellipse(568, 334, 17, 24, INK)
    c.circle(462, 325, 6, WHITE)
    c.circle(574, 325, 6, WHITE)
    # carrot nose, wilting downwards
    c.poly([(500, 344), (512, 386), (648, 428)], ORANGE)
    c.poly([(500, 344), (648, 428), (560, 372)], (250, 158, 62))
    for t in (0.3, 0.55, 0.78):
        nx = 512 + (648 - 512) * t
        ny = 365 + (428 - 365) * t
        c.capsule(nx, ny - 12 + t * 8, nx + 8, ny + 10 - t * 6, 5,
                   (206, 104, 28))
    drop(c, 640, 452, 10)                     # drip off the nose tip
    # wide open grin with teeth and tongue
    mouth = []
    for k in range(25):
        a = math.pi * k / 24
        mouth.append((512 + 86 * math.cos(a), 404 + 62 * math.sin(a)))
    c.poly(mouth, (122, 36, 48))
    c.ellipse(512, 448, 46, 20, PINK)
    c.rrect(458, 400, 108, 26, 10, WHITE)
    c.capsule(512, 404, 512, 424, 4, (214, 226, 236))
    drop(c, 430, 452, 11)                     # melt running down the chin

    # ------------------------------------------------ paper vendor hat
    c.poly([(404, 238), (624, 216), (596, 108), (432, 126)], WHITE)
    for i, hx in enumerate((448, 496, 544)):
        c.poly([(hx, 232 - i * 5), (hx + 26, 230 - i * 5),
                (hx + 12, 120 - i * 5), (hx - 8, 122 - i * 5)], RED)
    c.ellipse(514, 118, 84, 17, CREAM)
    c.poly([(378, 240), (652, 216), (658, 256), (384, 282)], RED)  # brim band
    c.poly([(378, 240), (652, 216), (654, 234), (380, 260)], (244, 96, 108))
    drop(c, 402, 312, 14)                     # drips off the hat brim
    drop(c, 632, 288, 12)
    drop(c, 520, 300, 9)

    # ------------------------------------------------ striped ice-cream cart
    for tx, col in ((330, PINK), (402, (140, 224, 190)), (624, YELLOW),
                    (696, (168, 140, 240))):  # tubs of flavours on the counter
        c.circle(tx, 664, 36, col)
        c.ellipse(tx - 11, 646, 16, 10, WHITE)
        c.rrect(tx - 40, 682, 80, 30, 8, (196, 214, 224))
    c.rrect(238, 700, 548, 42, 16, BROWN)     # counter top
    c.rrect(238, 700, 548, 16, 8, (178, 124, 74))
    c.rect(268, 742, 488, 168, CREAM)         # striped front panel
    for i in range(7):
        c.rect(268 + i * 72, 742, 36, 168, RED)
    c.rect(268, 742, 488, 14, TEAL_D)
    c.rect(268, 896, 488, 14, TEAL_D)
    c.ellipse(512, 826, 158, 66, TEAL_D)      # oval sign, cone icon, no text
    c.ellipse(512, 826, 144, 56, CREAM)
    c.poly([(486, 828), (538, 828), (512, 878)], (232, 166, 84))
    c.circle(512, 812, 30, PINK)
    c.circle(512, 786, 9, RED_D)
    drop(c, 300, 772, 11)                     # melt dripping over the cart
    drop(c, 724, 764, 10)
    for wx in (342, 682):                     # wheels standing in the puddle
        c.circle(wx, 922, 50, TEAL_D)
        c.circle(wx, 922, 38, (240, 248, 250))
        for k in range(6):
            a = k * math.pi / 3
            c.capsule(wx, 922, wx + 34 * math.cos(a), 922 + 34 * math.sin(a),
                      7, TEAL)
        c.circle(wx, 922, 14, YELLOW)

    # ------------------------------------------------ foreground beach bits
    star(c, 892, 952, 42, ORANGE, rot=0.4)
    c.circle(892, 952, 9, (250, 170, 80))
    c.poly([(92, 892), (196, 892), (182, 972), (106, 972)], RED)   # bucket
    c.rrect(86, 878, 116, 24, 10, RED_D)
    c.arc(144, 884, 52, 44, math.pi, math.pi * 2, 8, YELLOW)
    c.ellipse(144, 890, 44, 10, SAND_T)
    c.capsule(214, 966, 262, 922, 10, TEAL)   # spade
    c.ellipse(272, 914, 22, 15, TEAL)


# ---------------------------------------------------------------- PNG out
def encode_png(rgb):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def check_png(png):
    """Self-check the gate rules: PNG magic, exactly 1024x1024, <= 1 MiB."""
    if not png.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("not a PNG")
    width, height = struct.unpack(">II", png[16:24])
    if (width, height) != (SIZE, SIZE):
        raise ValueError(f"dimensions {width}x{height}, want {SIZE}x{SIZE}")
    if len(png) > 1024 * 1024:
        raise ValueError(f"PNG is {len(png)} bytes, over the 1 MiB cap")


def main():
    canvas = Canvas()
    draw_scene(canvas)
    png = encode_png(canvas.downsample())
    check_png(png)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(png)
    os.chmod(path, 0o644)
    print(f"wrote {path} ({len(png)} bytes, {SIZE}x{SIZE})")


if __name__ == "__main__":
    main()
