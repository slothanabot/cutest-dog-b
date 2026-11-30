#!/usr/bin/env python3
"""Cutest Dog Picture Showdown entry (account B).

Draws, entirely in code with Pillow, a fluffy corgi puppy peeking out of a
wicker basket with autumn leaves, tongue out in a happy pant, big bright
eyes, warm golden-hour light. No image files, no network, no randomness
beyond a fixed seed: the output is byte-identical on every run.

Writes $MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png) and
self-checks the gate: PNG, 1024x1024, <= 1 MiB.
"""

import os
import random
from PIL import Image, ImageDraw, ImageFilter

W = H = 1024
RNG = random.Random(42)

# ---- palette -------------------------------------------------------------
SKY_TOP = (255, 233, 192)
SKY_MID = (252, 210, 152)
SKY_BOT = (246, 192, 132)
GROUND = (214, 154, 92)
GROUND_DARK = (188, 128, 72)
TAN = (216, 138, 74)        # corgi orange fur
TAN_LIGHT = (233, 168, 104)
TAN_DARK = (186, 108, 52)
CREAM = (252, 240, 220)     # white blaze / chest
CREAM_SHADOW = (238, 214, 188)
NOSE = (43, 28, 22)
EYE = (58, 32, 20)
TONGUE = (232, 122, 128)
TONGUE_DARK = (206, 96, 104)
WICKER = (164, 113, 58)
WICKER_DARK = (128, 84, 40)
WICKER_LIGHT = (196, 146, 86)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def vertical_gradient(top, mid, bottom):
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        if y < H // 2:
            c = lerp(top, mid, y / (H // 2))
        else:
            c = lerp(mid, bottom, (y - H // 2) / (H // 2))
        d.line([(0, y), (W, y)], fill=c)
    return img


def soft_blob(draw, cx, cy, rx, ry, color):
    """A solid ellipse; the caller blurs the layer it is drawn on."""
    draw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=color)


def maple_leaf(draw, cx, cy, size, color, angle_deg):
    """A stylised 5-lobed maple leaf, drawn as a polygon then rotated
    around its centre by drawing on a temp layer."""
    s = size
    pts = [
        (0, -1.00), (0.18, -0.62), (0.55, -0.78), (0.42, -0.38),
        (0.95, -0.30), (0.55, -0.05), (0.85, 0.42), (0.30, 0.30),
        (0.28, 0.95), (0.00, 0.45), (-0.28, 0.95), (-0.30, 0.30),
        (-0.85, 0.42), (-0.55, -0.05), (-0.95, -0.30), (-0.42, -0.38),
        (-0.55, -0.78), (-0.18, -0.62),
    ]
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    poly = [(cx + x * s, cy + y * s) for (x, y) in pts]
    ld.polygon(poly, fill=color)
    # centre vein
    ld.line([(cx, cy - s * 0.7), (cx, cy + s * 0.9)], fill=(120, 60, 20, 255), width=4)
    # stem
    ld.line([(cx, cy + s * 0.45), (cx + s * 0.12, cy + s * 1.25)],
            fill=(120, 60, 20, 255), width=5)
    layer = layer.rotate(angle_deg, center=(cx, cy), resample=Image.BICUBIC)
    return layer


def draw_background(img):
    d = ImageDraw.Draw(img, "RGBA")
    # golden-hour sun glow, top right
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    soft_blob(gd, 830, 130, 260, 260, (255, 214, 140, 120))
    soft_blob(gd, 830, 130, 150, 150, (255, 236, 180, 140))
    glow = glow.filter(ImageFilter.GaussianBlur(60))
    img.alpha_composite(glow)

    # distant autumn tree canopy, soft and out of focus
    trees = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(trees)
    blobs = [
        (90, 300, 150, 90, (196, 96, 44, 150)),
        (230, 260, 170, 100, (214, 128, 48, 150)),
        (420, 285, 150, 85, (176, 82, 38, 140)),
        (640, 265, 170, 95, (206, 116, 44, 150)),
        (880, 290, 160, 90, (188, 92, 40, 140)),
        (990, 320, 130, 80, (214, 128, 48, 130)),
        (40, 340, 120, 70, (150, 110, 52, 130)),
        (540, 300, 130, 70, (170, 120, 50, 120)),
    ]
    for (cx, cy, rx, ry, c) in blobs:
        soft_blob(td, cx, cy, rx, ry, c)
    trees = trees.filter(ImageFilter.GaussianBlur(28))
    img.alpha_composite(trees)

    # soft ground band
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, 760, W, H], fill=GROUND + (255,))
    d.rectangle([0, 760, W, 800], fill=(226, 172, 106, 255))
    # long soft shadows on the ground
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.ellipse([120, 880, 900, 960], fill=(150, 90, 40, 70))
    sh = sh.filter(ImageFilter.GaussianBlur(30))
    img.alpha_composite(sh)


def draw_leaf(layer, cx, cy, size, color, angle):
    layer.alpha_composite(maple_leaf(ImageDraw.Draw(layer), cx, cy, size, color, angle))


def draw_basket(img):
    """Wicker basket, trapezoid body with a thick woven rim."""
    d = ImageDraw.Draw(img, "RGBA")
    # body
    top_y, bot_y = 700, 968
    top_l, top_r = 196, 828
    bot_l, bot_r = 258, 766
    d.polygon([(top_l, top_y), (top_r, top_y), (bot_r, bot_y), (bot_l, bot_y)],
              fill=WICKER + (255,))
    # horizontal weave bands
    for i, y in enumerate(range(top_y + 18, bot_y - 10, 34)):
        t = (y - top_y) / (bot_y - top_y)
        xl = top_l + (bot_l - top_l) * t
        xr = top_r + (bot_r - top_r) * t
        col = WICKER_LIGHT if i % 2 == 0 else WICKER_DARK
        d.line([(xl, y), (xr, y)], fill=col + (255,), width=16)
    # vertical weave strands
    for i in range(15):
        t = i / 14.0
        x_top = top_l + (top_r - top_l) * t
        x_bot = bot_l + (bot_r - bot_l) * t
        col = WICKER_DARK if i % 2 == 0 else WICKER_LIGHT
        d.line([(x_top, top_y + 6), (x_bot, bot_y - 6)], fill=col + (255,), width=9)
    # thick rim: two stacked rounded bands
    d.rounded_rectangle([178, 676, 846, 730], radius=26, fill=WICKER_DARK + (255,))
    d.rounded_rectangle([186, 682, 838, 722], radius=22, fill=WICKER_LIGHT + (255,))
    # rim weave ticks
    for x in range(200, 830, 26):
        d.line([(x, 686), (x + 8, 718)], fill=WICKER_DARK + (255,), width=5)
    # soft shadow under basket
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.ellipse([220, 950, 804, 1000], fill=(120, 66, 28, 90))
    sh = sh.filter(ImageFilter.GaussianBlur(18))
    img.alpha_composite(sh)


def draw_corgi(img):
    d = ImageDraw.Draw(img, "RGBA")

    # ---- fluffy chest rising out of the basket -------------------------
    # scalloped fur edge: overlapping circles along the chest top
    for (cx, cy, r) in [(330, 716, 62), (400, 700, 70), (470, 694, 66),
                        (545, 694, 66), (615, 700, 70), (688, 716, 62)]:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=CREAM + (255,))
    d.ellipse([330, 640, 694, 780], fill=CREAM + (255,))
    # tan shoulder patches
    d.ellipse([300, 660, 420, 760], fill=TAN + (255,))
    d.ellipse([604, 660, 724, 760], fill=TAN + (255,))
    # chest fur strokes
    for i in range(9):
        x = 380 + i * 36
        d.arc([x - 18, 700, x + 18, 760], start=200, end=340,
              fill=CREAM_SHADOW + (255,), width=4)

    # ---- ears (behind head) --------------------------------------------
    def ear(cx, cy, angle):
        layer = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.ellipse([92, 36, 208, 264], fill=TAN + (255,))
        ld.ellipse([116, 92, 184, 226], fill=(232, 164, 150, 255))
        layer = layer.rotate(angle, resample=Image.BICUBIC, center=(150, 150))
        img.alpha_composite(layer, (cx - 150, cy - 150))

    ear(352, 252, -18)
    ear(672, 252, 18)
    d = ImageDraw.Draw(img, "RGBA")

    # ---- head -----------------------------------------------------------
    # main head mass
    d.ellipse([252, 210, 772, 640], fill=TAN + (255,))
    # cheek fluff: scallops along the lower sides
    for (cx, cy, r) in [(268, 520, 46), (292, 580, 52), (340, 620, 50),
                        (756, 520, 46), (732, 580, 52), (684, 620, 50)]:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=TAN + (255,))
    # soft top-light on the head
    hl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hl)
    hd.ellipse([330, 200, 700, 330], fill=(255, 214, 150, 70))
    hl = hl.filter(ImageFilter.GaussianBlur(30))
    img.alpha_composite(hl)
    d = ImageDraw.Draw(img, "RGBA")

    # white blaze down the centre of the face
    d.polygon([(512, 218), (556, 300), (540, 420), (560, 500), (512, 540),
               (464, 500), (484, 420), (468, 300)], fill=CREAM + (255,))
    # forehead fur tuft
    d.polygon([(500, 222), (512, 196), (524, 222)], fill=TAN_LIGHT + (255,))

    # ---- eyes: big, bright, looking slightly up ------------------------
    def eye(cx, cy):
        # warm brown iris ring
        d.ellipse([cx - 56, cy - 58, cx + 56, cy + 58], fill=(122, 72, 36, 255))
        # dark pupil
        d.ellipse([cx - 44, cy - 46, cx + 44, cy + 46], fill=EYE + (255,))
        # big sparkle highlights
        d.ellipse([cx - 26, cy - 34, cx + 2, cy - 6], fill=(255, 255, 255, 255))
        d.ellipse([cx + 12, cy + 8, cx + 30, cy + 26], fill=(255, 244, 220, 220))
        # lower lid line
        d.arc([cx - 56, cy - 20, cx + 56, cy + 66], start=20, end=160,
              fill=TAN_DARK + (255,), width=5)

    eye(408, 428)
    eye(616, 428)
    # happy eyebrow arcs
    d.arc([352, 330, 464, 400], start=200, end=340, fill=TAN_DARK + (255,), width=7)
    d.arc([560, 330, 672, 400], start=200, end=340, fill=TAN_DARK + (255,), width=7)
    # blush cheeks
    for (cx, cy) in [(330, 520), (694, 520)]:
        d.ellipse([cx - 34, cy - 20, cx + 34, cy + 20], fill=(238, 150, 120, 110))

    # ---- muzzle, nose, open happy mouth ---------------------------------
    # white muzzle
    d.ellipse([392, 480, 632, 640], fill=CREAM + (255,))
    # open mouth (dark, smiling)
    d.pieslice([432, 520, 592, 660], start=0, end=180, fill=(96, 48, 40, 255))
    # tongue, hanging out in a happy pant
    d.rounded_rectangle([478, 560, 546, 668], radius=30, fill=TONGUE + (255,))
    d.line([(512, 570), (512, 656)], fill=TONGUE_DARK + (255,), width=5)
    # nose
    d.rounded_rectangle([472, 486, 552, 540], radius=18, fill=NOSE + (255,))
    d.ellipse([486, 494, 504, 508], fill=(255, 255, 255, 200))
    # mouth corner smile lines
    d.arc([392, 520, 472, 600], start=300, end=20, fill=TAN_DARK + (255,), width=5)
    d.arc([552, 520, 632, 600], start=160, end=240, fill=TAN_DARK + (255,), width=5)

    # ---- front paws resting on the basket rim ---------------------------
    for (cx, cy) in [(392, 700), (632, 700)]:
        d.ellipse([cx - 62, cy - 34, cx + 62, cy + 34], fill=TAN + (255,))
        d.ellipse([cx - 62, cy - 34, cx + 62, cy - 6], fill=TAN_LIGHT + (255,))
        # toe lines
        for dx in (-24, 0, 24):
            d.line([(cx + dx, cy + 2), (cx + dx, cy + 26)],
                   fill=TAN_DARK + (255,), width=4)


def draw_leaves(img):
    leaves = [
        # (cx, cy, size, color, angle) — on the ground and basket
        (150, 900, 46, (217, 79, 42, 255), 28),
        (880, 920, 52, (232, 134, 46, 255), -32),
        (120, 800, 38, (201, 138, 46, 255), 65),
        (916, 812, 40, (184, 58, 30, 255), -70),
        (700, 690, 34, (217, 79, 42, 255), 15),   # resting on basket rim
        (262, 838, 36, (232, 134, 46, 255), -18),
        (760, 940, 40, (201, 138, 46, 255), 48),
        # two floating in the golden light
        (140, 480, 40, (232, 134, 46, 255), 40),
        (896, 470, 44, (217, 79, 42, 255), -45),
    ]
    for (cx, cy, size, color, angle) in leaves:
        img.alpha_composite(maple_leaf(ImageDraw.Draw(img), cx, cy, size, color, angle))


def draw_vignette(img):
    mask = Image.new("L", (W, H), 255)
    md = ImageDraw.Draw(mask)
    md.ellipse([150, 150, W - 150, H - 150], fill=0)
    mask = mask.filter(ImageFilter.GaussianBlur(170))
    dark = Image.new("RGB", (W, H), (96, 62, 30))
    img.paste(Image.composite(dark, img, mask), (0, 0))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "entry.png")

    img = vertical_gradient(SKY_TOP, SKY_MID, SKY_BOT).convert("RGBA")
    draw_background(img)
    draw_basket(img)
    draw_corgi(img)
    draw_leaves(img)
    draw_vignette(img)

    img = img.convert("RGB")
    img.save(out_path, "PNG", optimize=True)

    # ---- gate self-check -------------------------------------------------
    size_bytes = os.path.getsize(out_path)
    with Image.open(out_path) as im:
        assert im.format == "PNG", im.format
        assert im.size == (1024, 1024), im.size
    assert size_bytes <= 1_048_576, size_bytes
    print(f"wrote {out_path}: 1024x1024 PNG, {size_bytes} bytes")


if __name__ == "__main__":
    main()
