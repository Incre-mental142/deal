#!/usr/bin/env python3
"""Render DEAL brand PNGs (og card, favicon, apple-touch-icon) with Pillow.

DEAL = DEL (Delhi's airport code) with an A squeezing itself in:
D, E, L are uniform in one font & size; the A is smaller, amber and
slightly rotated — wedged in between the E and the L.
Run from repo root:  python3 scripts/make_brand_pngs.py
"""

import pathlib
from PIL import Image, ImageDraw, ImageFont

DOCS = pathlib.Path(__file__).resolve().parent.parent / "docs"

NAVY = (15, 23, 42)
NAVY_EDGE = (51, 65, 85)
OFFWHITE = (226, 232, 240)
AMBER = (245, 158, 11)
GRAY = (148, 163, 184)
INDIGO = (99, 102, 241)
GREEN = (52, 211, 153)
ROSE = (251, 113, 133)
AMBER_BRIGHT = (251, 191, 36)
GREEN_BRIGHT = (74, 222, 128)
RING_BLEND = (36, 43, 92)        # 25% indigo over navy
A_TILT = -10                     # degrees, the "squeezing in" lean

FONT_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Black.ttf",
    "/System/Library/Fonts/HelveticaNeue.ttc",
    "/System/Library/Fonts/Helvetica.ttc",
]


def load_font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        if pathlib.Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def tilted_a(im: Image.Image, center: tuple[float, float], size: int,
             fill: tuple = AMBER, angle: float = A_TILT) -> None:
    """Draw the small, rotated A pasted at an optical center."""
    f = load_font(size)
    tile = Image.new("RGBA", (size * 3, size * 3), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    d.text((tile.width / 2, tile.height / 2 + size * 0.55), "A",
           font=f, fill=fill, anchor="ms")
    tile = tile.rotate(angle, resample=Image.BICUBIC, expand=True)
    im.paste(tile, (int(center[0] - tile.width / 2),
                    int(center[1] - tile.height / 2)), tile)


def del_letters(draw, centers, baseline, size, fill=OFFWHITE):
    """Uniform D E L — one font, one size."""
    f = load_font(size)
    for ch, x in zip("DEL", centers):
        draw.text((x, baseline), ch, font=f, fill=fill, anchor="ms")


def make_og() -> None:
    im = Image.new("RGB", (1200, 630), NAVY)
    d = ImageDraw.Draw(im)

    # radar rings emanating from the A
    for r in (180, 300, 430):
        d.ellipse([700 - r, 300 - r, 700 + r, 300 + r], outline=RING_BLEND, width=2)
    d.ellipse([692, 112, 708, 128], fill=AMBER)
    d.ellipse([992, 292, 1008, 308], fill=INDIGO)
    d.ellipse([692, 502, 708, 518], fill=GREEN)

    d.text((700, 172), "DEL + A", font=load_font(34), fill=AMBER, anchor="ms")

    del_letters(d, (385, 567, 831), 372, 200)          # D E L uniform
    tilted_a(im, (700, 300), 135)                      # the A squeezes in
    d.text((600, 452), "daily airline-direct flight deals from Delhi (DEL)",
           font=load_font(34), fill=GRAY, anchor="ms")

    # discount-band legend line
    f = load_font(26)
    parts = [
        ("EPIC  35%+ below usual", ROSE),
        ("   ·   ", (100, 116, 139)),
        ("GREAT  25–34%", AMBER_BRIGHT),
        ("   ·   ", (100, 116, 139)),
        ("GOOD  15–24%", GREEN_BRIGHT),
    ]
    total = sum(d.textlength(t, font=f) for t, _ in parts)
    x = 600 - total / 2
    for t, c in parts:
        d.text((x, 562), t, font=f, fill=c, anchor="ls")
        x += d.textlength(t, font=f)

    im.save(DOCS / "og.png", "PNG")
    print("og.png", im.size)


def badge(size: int) -> Image.Image:
    im = Image.new("RGB", (size, size), NAVY)
    d = ImageDraw.Draw(im)
    s = size / 512
    d.rounded_rectangle([12 * s, 12 * s, size - 12 * s, size - 12 * s],
                        radius=120 * s, fill=NAVY, outline=NAVY_EDGE,
                        width=max(6, int(12 * s)))
    del_letters(d, (114 * s, 214 * s, 398 * s), 320 * s, int(144 * s))   # D E L
    tilted_a(im, (303 * s, 268 * s), max(24, int(98 * s)))               # A wedged in
    return im


if __name__ == "__main__":
    DOCS.mkdir(parents=True, exist_ok=True)
    make_og()
    badge(512).save(DOCS / "favicon.png", "PNG")
    print("favicon.png 512")
    badge(512).resize((180, 180), Image.LANCZOS).save(DOCS / "apple-touch-icon.png", "PNG")
    print("apple-touch-icon.png 180")
