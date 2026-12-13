"""Generate app icons (192/512/maskable/Apple 180) into mobile/www/icons/.
Draws a dark rounded square with a ball + 'FI'. No external assets needed.
Run: python scripts/generate_app_icons.py"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[1] / "mobile" / "www" / "icons"


def make(size: int, path: Path, maskable: bool = False):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    inset = int(size * (0.22 if maskable else 0.02))  # maskable: safe-zone padding
    d.rounded_rectangle([inset, inset, size - inset, size - inset],
                        radius=int(size * 0.12), fill=(14, 17, 23, 255),
                        outline=(77, 163, 255, 255), width=max(2, size // 90))
    cx, cy, r = size // 2, int(size * 0.38), int(size * 0.16)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(230, 237, 243, 255))
    d.regular_polygon((cx, cy, r * 0.45), 5, fill=(14, 17, 23, 255))
    for ang in (90, 210, 330):
        import math
        x = cx + int(r * math.cos(math.radians(ang)))
        y = cy + int(r * math.sin(math.radians(ang)))
        d.line([cx, cy, x, y], fill=(14, 17, 23, 255), width=max(2, size // 140))
    text = "FI"
    try:
        font = ImageFont.truetype("arialbd.ttf", int(size * 0.20))
    except Exception:
        font = ImageFont.load_default()
    d.text((size // 2, int(size * 0.68)), text, font=font, fill=(77, 163, 255, 255), anchor="mm")
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    print("wrote", path)


if __name__ == "__main__":
    make(192, OUT / "icon-192.png")
    make(512, OUT / "icon-512.png")
    make(512, OUT / "icon-512-maskable.png", maskable=True)
    make(180, OUT / "icon-180.png")
