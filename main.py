#!/usr/bin/env python3
"""Cutest Dog Picture Showdown entry (account B) -- pure stdlib rewrite.

Draws, entirely in hand-rolled standard-library code, a fluffy corgi
puppy peeking out of a wicker basket with autumn leaves, tongue out in
a happy pant, big bright eyes, warm golden-hour light. No third-party
imports: the picture is painted into a flat RGB bytearray
by a small scanline rasterizer (spans, ovals, polygons, thick lines,
arcs), then written out by a hand-built PNG encoder on top of zlib.

No image files, no network, no randomness at all, so every run
produces a byte-identical PNG.

Writes $MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png) and
self-checks the gate: PNG, 1024x1024, <= 1 MiB.
"""

import hashlib
import math
import os
import struct
import sys
import zlib

W = H = 1024

# ---- palette (same picture as the earlier version) ----------------
SKY_TOP = (255, 233, 192)
SKY_MID = (252, 210, 152)
SKY_BOT = (246, 192, 132)
GROUND = (214, 154, 92)
GROUND_LITE = (226, 172, 106)
GROUND_SHADOW = (150, 90, 40)
TAN = (216, 138, 74)        # corgi orange fur
TAN_LIGHT = (233, 168, 104)
TAN_DARK = (186, 108, 52)
CREAM = (252, 240, 220)     # white blaze / chest / muzzle
CREAM_SHADOW = (238, 214, 188)
NOSE = (43, 28, 22)
EYE = (58, 32, 20)
IRIS = (122, 72, 36)
TONGUE = (232, 122, 128)
TONGUE_DARK = (206, 96, 104)
MOUTH = (96, 48, 40)
BLUSH = (238, 150, 120)
EAR_INNER = (232, 164, 150)
WICKER = (164, 113, 58)
WICKER_DARK = (128, 84, 40)
WICKER_LIGHT = (196, 146, 86)
LEAF_VEIN = (120, 60, 20)
VIGNETTE = (96, 62, 30)
BASKET_SHADOW = (120, 66, 28)


def lerp3(c0, c1, t):
    return (int(c0[0] + (c1[0] - c0[0]) * t),
            int(c0[1] + (c1[1] - c0[1]) * t),
            int(c0[2] + (c1[2] - c0[2]) * t))


# ---------------------------------------------------------------- raster
class Canvas:
    """Flat RGB buffer with scanline fill primitives."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.buf = bytearray(w * h * 3)

    def span(self, y, x0, x1, rgb):
        """Opaque horizontal run (fast slice fill)."""
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        n = x1 - x0 + 1
        i = (y * self.w + x0) * 3
        self.buf[i:i + 3 * n] = bytes(rgb) * n

    def span_a(self, y, x0, x1, rgb, a):
        """Translucent horizontal run, a in [0, 1]."""
        if y < 0 or y >= self.h or a <= 0.0:
            return
        if a >= 1.0:
            self.span(y, x0, x1, rgb)
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        k = int(a * 256)
        m = 256 - k
        r, g, b = rgb
        buf = self.buf
        i = (y * self.w + x0) * 3
        for _ in range(x1 - x0 + 1):
            buf[i] = (r * k + buf[i] * m) >> 8
            buf[i + 1] = (g * k + buf[i + 1] * m) >> 8
            buf[i + 2] = (b * k + buf[i + 2] * m) >> 8
            i += 3

    def rect(self, x0, y0, x1, y1, rgb, a=1.0):
        for y in range(max(0, int(y0)), min(self.h - 1, int(y1)) + 1):
            self.span_a(y, x0, x1, rgb, a)

    def oval(self, cx, cy, rx, ry, rgb, a=1.0):
        """Filled ellipse, scanline by scanline."""
        rx, ry = int(rx), int(ry)
        if rx <= 0 or ry <= 0:
            return
        for y in range(max(0, cy - ry), min(self.h - 1, cy + ry) + 1):
            t = (y - cy) / ry
            dx = int(rx * math.sqrt(max(0.0, 1.0 - t * t)))
            self.span_a(y, cx - dx, cx + dx, rgb, a)

    def disc(self, cx, cy, r, rgb, a=1.0):
        self.oval(cx, cy, r, r, rgb, a)

    def poly(self, pts, rgb, a=1.0):
        """Scanline polygon fill (even-odd via sorted intersections)."""
        n = len(pts)
        if n < 3:
            return
        edges = []
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if y0 != y1:
                edges.append((y0, y1, x0, x1))
        if not edges:
            return
        lo = max(0, int(min(p[1] for p in pts)))
        hi = min(self.h - 1, int(max(p[1] for p in pts)))
        for y in range(lo, hi + 1):
            xs = []
            for y0, y1, x0, x1 in edges:
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) / (y1 - y0) * (x1 - x0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span_a(y, math.ceil(xs[i]), math.floor(xs[i + 1]),
                            rgb, a)

    def rot_oval(self, cx, cy, rx, ry, ang_deg, rgb, a=1.0):
        """Ellipse rotated by ang_deg, rasterized as a 36-gon."""
        th = math.radians(ang_deg)
        ca, sa = math.cos(th), math.sin(th)
        pts = []
        for k in range(36):
            t = 2 * math.pi * k / 36
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * ca - ey * sa,
                        cy + ex * sa + ey * ca))
        self.poly(pts, rgb, a)

    def rrect(self, x0, y0, x1, y1, r, rgb, a=1.0):
        """Rounded rectangle: two bars plus four corner discs."""
        self.rect(x0 + r, y0, x1 - r, y1, rgb, a)
        self.rect(x0, y0 + r, x1, y1 - r, rgb, a)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.disc(cx, cy, r, rgb, a)

    def line(self, x0, y0, x1, y1, w, rgb, a=1.0):
        """Thick line as a quad with round caps."""
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        if ln == 0:
            self.disc(int(x0), int(y0), max(1, int(w // 2)), rgb, a)
            return
        nx, ny = -dy / ln * w / 2.0, dx / ln * w / 2.0
        self.poly([(x0 + nx, y0 + ny), (x0 - nx, y0 - ny),
                   (x1 - nx, y1 - ny), (x1 + nx, y1 + ny)], rgb, a)
        cap = max(1, int(w // 2))
        self.disc(int(x0), int(y0), cap, rgb, a)
        self.disc(int(x1), int(y1), cap, rgb, a)

    def polyline(self, pts, w, rgb, a=1.0):
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                      w, rgb, a)

    def arc(self, cx, cy, rx, ry, a0, a1, w, rgb, a=1.0, steps=28):
        """Elliptical arc; angles in degrees, 0 = 3 o'clock, clockwise
        (y grows downwards), wrapping past 360 when a1 < a0."""
        if a1 < a0:
            a1 += 360
        pts = []
        for i in range(steps + 1):
            t = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
        self.polyline(pts, w, rgb, a)


# ---------------------------------------------------------------- scene
def paint_sky(cv):
    # Golden-hour vertical gradient, one precomputed colour per row.
    for y in range(H):
        if y < H // 2:
            c = lerp3(SKY_TOP, SKY_MID, y / (H // 2))
        else:
            c = lerp3(SKY_MID, SKY_BOT, (y - H // 2) / (H // 2))
        cv.span(y, 0, W - 1, c)
    # Sun glow, top right: three nested faint halos, so the edge feathers
    # out instead of drawing a visible disc rim.
    cv.oval(830, 130, 300, 300, (255, 214, 140), 0.16)
    cv.oval(830, 130, 220, 220, (255, 224, 160), 0.18)
    cv.oval(830, 130, 140, 140, (255, 236, 180), 0.22)
    # Distant autumn canopy, soft and out of focus: each blob is three
    # nested translucent ovals, so it feathers instead of showing a rim.
    blobs = [
        (90, 300, 150, 90, (196, 96, 44)),
        (230, 260, 170, 100, (214, 128, 48)),
        (420, 285, 150, 85, (176, 82, 38)),
        (640, 265, 170, 95, (206, 116, 44)),
        (880, 290, 160, 90, (188, 92, 40)),
        (990, 320, 130, 80, (214, 128, 48)),
        (40, 340, 120, 70, (150, 110, 52)),
        (540, 300, 130, 70, (170, 120, 50)),
    ]
    for (cx, cy, rx, ry, c) in blobs:
        cv.oval(cx, cy, rx, ry, c, 0.16)
        cv.oval(cx, cy, int(rx * 0.68), int(ry * 0.68), c, 0.16)
        cv.oval(cx, cy, int(rx * 0.42), int(ry * 0.42), c, 0.16)
    # Ground band and its long soft shadow.
    cv.rect(0, 760, W - 1, H - 1, GROUND)
    cv.rect(0, 760, W - 1, 800, GROUND_LITE)
    cv.oval(510, 920, 390, 40, GROUND_SHADOW, 0.27)


def paint_basket(cv):
    # Soft shadow under the basket (drawn first, body covers its top).
    cv.oval(512, 975, 292, 25, BASKET_SHADOW, 0.35)
    # Trapezoid body.
    cv.poly([(196, 700), (828, 700), (766, 968), (258, 968)], WICKER)
    # Horizontal weave bands, clipped to the trapezoid width at each row.
    for i, y in enumerate(range(718, 958, 34)):
        t = (y - 700) / 268.0
        xl = 196 + (258 - 196) * t
        xr = 828 + (766 - 828) * t
        col = WICKER_LIGHT if i % 2 == 0 else WICKER_DARK
        cv.line(xl, y, xr, y, 16, col)
    # Vertical weave strands.
    for i in range(15):
        t = i / 14.0
        x_top = 196 + (828 - 196) * t
        x_bot = 258 + (766 - 258) * t
        col = WICKER_DARK if i % 2 == 0 else WICKER_LIGHT
        cv.line(x_top, 706, x_bot, 962, 9, col)
    # Thick rim: two stacked rounded bands, plus weave ticks.
    cv.rrect(178, 676, 846, 730, 26, WICKER_DARK)
    cv.rrect(186, 682, 838, 722, 22, WICKER_LIGHT)
    for x in range(200, 830, 26):
        cv.line(x, 686, x + 8, 718, 5, WICKER_DARK)


def paint_corgi(cv):
    # ---- fluffy chest rising out of the basket -------------------------
    for (cx, cy, r) in [(330, 716, 62), (400, 700, 70), (470, 694, 66),
                        (545, 694, 66), (615, 700, 70), (688, 716, 62)]:
        cv.disc(cx, cy, r, CREAM)
    cv.oval(512, 710, 182, 70, CREAM)
    # Tan shoulder patches.
    cv.oval(360, 710, 60, 50, TAN)
    cv.oval(664, 710, 60, 50, TAN)
    # Chest fur strokes: little arcs along the chest top.
    for i in range(9):
        x = 380 + i * 36
        cv.arc(x, 730, 18, 30, 200, 340, 4, CREAM_SHADOW)

    # ---- ears (behind head) --------------------------------------------
    for cx, ang in ((352, -18), (672, 18)):
        cv.rot_oval(cx, 252, 58, 114, ang, TAN)
        cv.rot_oval(cx, 258, 34, 67, ang, EAR_INNER)

    # ---- head -----------------------------------------------------------
    cv.oval(512, 425, 260, 215, TAN)
    # Cheek fluff: scallops along the lower sides.
    for (cx, cy, r) in [(268, 520, 46), (292, 580, 52), (340, 620, 50),
                        (756, 520, 46), (732, 580, 52), (684, 620, 50)]:
        cv.disc(cx, cy, r, TAN)
    # Soft top-light on the head: two layered faint ovals.
    cv.oval(515, 265, 185, 65, (255, 214, 150), 0.18)
    cv.oval(515, 255, 140, 45, (255, 214, 150), 0.20)

    # White blaze down the centre of the face.
    cv.poly([(512, 218), (556, 300), (540, 420), (560, 500), (512, 540),
             (464, 500), (484, 420), (468, 300)], CREAM)
    # Forehead fur tuft.
    cv.poly([(500, 222), (512, 196), (524, 222)], TAN_LIGHT)

    # ---- eyes: big, bright, looking slightly up ------------------------
    for cx in (408, 616):
        cy = 428
        cv.oval(cx, cy, 56, 58, IRIS)                 # warm brown ring
        cv.oval(cx, cy, 44, 46, EYE)                  # dark eye centre
        cv.oval(cx - 12, cy - 20, 14, 14, (255, 255, 255))  # sparkle
        cv.oval(cx + 21, cy + 17, 9, 9, (255, 244, 220), 0.86)
        cv.arc(cx, cy + 23, 56, 43, 20, 160, 5, TAN_DARK)  # lower lid
    # Happy eyebrow arcs.
    cv.arc(408, 365, 56, 35, 200, 340, 7, TAN_DARK)
    cv.arc(616, 365, 56, 35, 200, 340, 7, TAN_DARK)
    # Pink blush cheeks.
    cv.oval(330, 520, 34, 20, BLUSH, 0.43)
    cv.oval(694, 520, 34, 20, BLUSH, 0.43)

    # ---- muzzle, nose, open happy mouth ---------------------------------
    cv.oval(512, 560, 120, 80, CREAM)                 # white muzzle
    # Open mouth: dark oval with its top half covered back in cream,
    # leaving a smiling crescent below.
    cv.oval(512, 592, 80, 68, MOUTH)
    cv.oval(512, 546, 84, 34, CREAM)
    # Tongue, hanging out in a happy pant.
    cv.rrect(478, 566, 546, 668, 30, TONGUE)
    cv.line(512, 574, 512, 656, 5, TONGUE_DARK)
    # Nose with a glossy highlight dot.
    cv.rrect(472, 486, 552, 540, 18, NOSE)
    cv.oval(495, 501, 9, 7, (255, 255, 255), 0.78)
    # Mouth corner smile lines.
    cv.arc(432, 560, 40, 40, 300, 380, 5, TAN_DARK)
    cv.arc(592, 560, 40, 40, 160, 240, 5, TAN_DARK)

    # ---- front paws resting on the basket rim ---------------------------
    for cx in (392, 632):
        cy = 700
        cv.oval(cx, cy, 62, 34, TAN)
        cv.oval(cx, cy - 14, 62, 20, TAN_LIGHT)
        for dx in (-24, 0, 24):                        # toe lines
            cv.line(cx + dx, cy + 2, cx + dx, cy + 26, 4, TAN_DARK)


# Stylised 5-lobed maple leaf outline, unit size, point-up.
LEAF_PTS = [
    (0, -1.00), (0.18, -0.62), (0.55, -0.78), (0.42, -0.38),
    (0.95, -0.30), (0.55, -0.05), (0.85, 0.42), (0.30, 0.30),
    (0.28, 0.95), (0.00, 0.45), (-0.28, 0.95), (-0.30, 0.30),
    (-0.85, 0.42), (-0.55, -0.05), (-0.95, -0.30), (-0.42, -0.38),
    (-0.55, -0.78), (-0.18, -0.62),
]


def maple_leaf(cv, cx, cy, size, color, angle_deg):
    th = math.radians(angle_deg)
    ca, sa = math.cos(th), math.sin(th)

    def rot(px, py):
        return (cx + px * ca - py * sa, cy + px * sa + py * ca)

    cv.poly([rot(x * size, y * size) for (x, y) in LEAF_PTS], color)
    x0, y0 = rot(0, -0.70 * size)
    x1, y1 = rot(0, 0.90 * size)
    cv.line(int(x0), int(y0), int(x1), int(y1), 4, LEAF_VEIN)
    sx0, sy0 = rot(0, 0.45 * size)
    sx1, sy1 = rot(0.12 * size, 1.25 * size)
    cv.line(int(sx0), int(sy0), int(sx1), int(sy1), 5, LEAF_VEIN)


def paint_leaves(cv):
    leaves = [
        (150, 900, 46, (217, 79, 42), 28),
        (880, 920, 52, (232, 134, 46), -32),
        (120, 800, 38, (201, 138, 46), 65),
        (916, 812, 40, (184, 58, 30), -70),
        (700, 690, 34, (217, 79, 42), 15),   # resting on basket rim
        (262, 838, 36, (232, 134, 46), -18),
        (760, 940, 40, (201, 138, 46), 48),
        (140, 480, 40, (232, 134, 46), 40),  # floating in golden light
        (896, 470, 44, (217, 79, 42), -45),
    ]
    for (cx, cy, size, color, angle) in leaves:
        maple_leaf(cv, cx, cy, size, color, angle)


def paint_vignette(cv):
    # Gentle vignette: three nested dark translucent ovals drifting in
    # from each corner, so the darkening feathers instead of showing a
    # hard disc rim; the corgi in the middle pops.
    for cx, cy in ((0, 0), (W, 0), (0, H), (W, H)):
        cv.oval(cx, cy, 470, 370, VIGNETTE, 0.10)
        cv.oval(cx, cy, 380, 300, VIGNETTE, 0.10)
        cv.oval(cx, cy, 290, 230, VIGNETTE, 0.10)


# ---------------------------------------------------------------- PNG out
def encode_png(cv):
    """Hand-built PNG: signature, IHDR, one zlib IDAT, IEND."""
    raw = bytearray()
    row_len = cv.w * 3
    for y in range(cv.h):
        raw.append(0)  # filter type: none
        raw += cv.buf[y * row_len:(y + 1) * row_len]
    packed = zlib.compress(bytes(raw), 6)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        return out + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR",
                  struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", packed)
    png += chunk(b"IEND", b"")
    return png


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")

    cv = Canvas(W, H)
    paint_sky(cv)
    paint_basket(cv)
    paint_corgi(cv)
    paint_leaves(cv)
    paint_vignette(cv)

    data = encode_png(cv)
    with open(path, "wb") as f:
        f.write(data)

    # ---- gate self-check -------------------------------------------------
    size_bytes = len(data)
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        print("gate failed: not a PNG", file=sys.stderr)
        return 1
    w, h = struct.unpack(">II", data[16:24])
    if (w, h) != (1024, 1024):
        print(f"gate failed: size is {w}x{h}", file=sys.stderr)
        return 1
    if size_bytes > 1_048_576:
        print(f"gate failed: {size_bytes} bytes > 1 MiB", file=sys.stderr)
        return 1
    digest = hashlib.sha256(data).hexdigest()
    print(f"wrote {path}: 1024x1024 PNG, {size_bytes} bytes, "
          f"sha256={digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
