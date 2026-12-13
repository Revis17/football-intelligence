"""Render the Football Intelligence logo PNGs (PIL) matching static/logo.svg:
shield crest + football + probability bars on a deep-navy tile.
Outputs: static/logo-{512,192,180}.png and mobile/www/icons/* .
Run: python scripts/generate_logo.py"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
NAVY_TOP, NAVY_BOT = (27, 33, 80), (11, 14, 23)
VIOLET, CYAN = (124, 108, 255), (34, 211, 238)


def _lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def draw_logo(size: int, opaque: bool = False, pad_frac: float = 0.0) -> Image.Image:
    # vertical navy gradient tile
    img = Image.new("RGB", (size, size), NAVY_BOT)
    px = img.load()
    for y in range(size):
        c = _lerp(NAVY_TOP, NAVY_BOT, y / max(size - 1, 1))
        for x in range(size):
            px[x, y] = c
    if not opaque:
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1], radius=int(size * 0.22), fill=255)
        out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        out.paste(img, (0, 0), mask)
        img = out.convert("RGBA")
    else:
        img = img.convert("RGBA")
    d = ImageDraw.Draw(img)
    s = size / 512.0
    pad = pad_frac * size

    def P(x, y):
        return (pad + x * s * (1 - 2 * pad_frac), pad + y * s * (1 - 2 * pad_frac))

    # shield (drawn as polygon approximation of the SVG cubic shield)
    shield = [P(x, y) for x, y in [
        (256, 78), (410, 124), (410, 252), (392, 330), (344, 414), (256, 452),
        (168, 414), (120, 330), (102, 252), (102, 124)]]
    # accent outline: draw segments violet->cyan by interpolation along path
    for i in range(len(shield)):
        a, b = shield[i], shield[(i + 1) % len(shield)]
        col = _lerp(VIOLET, CYAN, i / len(shield)) + (255,)
        d.line([a, b], fill=col, width=max(2, int(9 * s)))
    # shield interior stays transparent (shows the navy gradient, like the SVG)

    # football
    cx, cy, r = P(256, 198)[0], P(256, 198)[1], 64 * s * (1 - 2 * pad_frac)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(232, 237, 245, 255))
    pent_r = 30 * s * (1 - 2 * pad_frac)
    verts = []
    for k in range(5):
        ang = math.radians(-90 + k * 72)
        verts.append((cx + pent_r * math.cos(ang), cy + pent_r * math.sin(ang)))
        ex, ey = cx + r * math.cos(ang), cy + r * math.sin(ang)
        d.line([verts[-1], (ex, ey)], fill=(11, 16, 38, 255), width=max(2, int(5 * s)))
    d.polygon(verts, fill=(11, 16, 38, 255))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(11, 16, 38, 90), width=max(1, int(3 * s)))

    # probability bars (violet -> cyan)
    for j, (bx, bh) in enumerate([(198, 36), (244, 62), (290, 90)]):
        x0, y1 = P(bx, 398)
        x1, _ = P(bx + 24, 398)
        _, y0 = P(bx, 398 - bh)
        col = _lerp(VIOLET, CYAN, j / 2) + (255,)
        d.rounded_rectangle([x0, y0, x1, y1], radius=int(8 * s), fill=col)
    x0, y1 = P(182, 403)
    x1, _ = P(330, 403)
    d.rounded_rectangle([x0, y1 - 6 * s, x1, y1], radius=int(3 * s), fill=(230, 234, 242, 90))
    return img


def save(img: Image.Image, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    print("wrote", path)


if __name__ == "__main__":
    save(draw_logo(512), ROOT / "static" / "logo-512.png")
    save(draw_logo(192), ROOT / "static" / "logo-192.png")
    save(draw_logo(180, opaque=True), ROOT / "static" / "logo-180.png")
    icons = ROOT / "mobile" / "www" / "icons"
    save(draw_logo(192), icons / "icon-192.png")
    save(draw_logo(512), icons / "icon-512.png")
    save(draw_logo(512, pad_frac=0.12), icons / "icon-512-maskable.png")
    save(draw_logo(180, opaque=True), icons / "icon-180.png")
