#!/usr/bin/env python3
"""Render DEAL brand PNGs (og card, favicon, apple-touch-icon) with Pillow.

DEAL = DEL (Delhi's airport code) with an A inserted — D E [A] L.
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
SLOT_BLEND = (66, 53, 35)        # 22% amber over navy
RING_BLEND = (36, 43, 92)        # 25% indigo over navy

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


def wordmark(draw, centers, baseline, size, a_size, fill=OFFWHITE, a_fill=AMBER):
    """Draw D E [A] L with the A highlighted. centers = (d, e, a, l) x positions."""
    f = load_font(size)
    fa = load_font(a_size)
    draw.text((centers[0], baseline), "D", font=f, fill=fill, anchor="ms")
    draw.text((centers[1], baseline), "E", font=f, fill=fill, anchor="ms")
    draw.text((centers[2], baseline), "A", font=fa, fill=a_fill, anchor="ms")
    draw.text((centers[3], baseline), "L", font=f, fill=fill, anchor="ms")


def make_og() -> None:
    im = Image.new("RGB", (1200, 630), NAVY)
    d = ImageDraw.Draw(im)

    # radar rings emanating from the A
    for r in (180, 300, 430):
        d.ellipse([710 - r, 300 - r, 710 + r, 300 + r], outline=RING_BLEND, width=2)
    d.ellipse([702, 112, 718, 128], fill=AMBER)
    d.ellipse([1002, 292, 1018, 308], fill=INDIGO)
    d.ellipse([702, 502, 718, 518], fill=GREEN)

    d.text((710, 172), "DEL + A", font=load_font(34), fill=AMBER, anchor="ms")
    wordmark(d, (340, 521, 710, 884), 372, 200, 218)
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
                        radius=120 * s, fill=NAVY, outline=NAVY_EDGE, width=max(6, int(12 * s)))
    # flip-board slot behind the inserted A
    d.rounded_rectangle([250 * s, 104 * s, 374 * s, 408 * s],
                        radius=28 * s, fill=SLOT_BLEND)
    wordmark(d, (96 * s, 196 * s, 312 * s, 424 * s), 320 * s,
             int(144 * s), int(160 * s))
    return im


if __name__ == "__main__":
    DOCS.mkdir(parents=True, exist_ok=True)
    make_og()
    badge(512).save(DOCS / "favicon.png", "PNG")
    print("favicon.png 512")
    badge(512).resize((180, 180), Image.LANCZOS).save(DOCS / "apple-touch-icon.png", "PNG")
    print("apple-touch-icon.png 180")
