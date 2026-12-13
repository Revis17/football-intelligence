"""Generate the opaque 1024x1024 iOS App Store icon required by
mobile/ios/App/App/Assets.xcassets/AppIcon.appiconset/Contents.json.
iOS icons must have NO transparency (App Store rejects alpha)."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = (Path(__file__).resolve().parents[1] / "mobile" / "ios" / "App" / "App"
       / "Assets.xcassets" / "AppIcon.appiconset" / "AppIcon-512@2x.png")

SIZE = 1024
img = Image.new("RGB", (SIZE, SIZE), (14, 17, 23))
d = ImageDraw.Draw(img)
# border ring
d.rounded_rectangle([18, 18, SIZE - 18, SIZE - 18], radius=120,
                    outline=(77, 163, 255), width=10)
cx, cy, r = SIZE // 2, int(SIZE * 0.38), int(SIZE * 0.16)
d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(230, 237, 243))
d.regular_polygon((cx, cy, r * 0.45), 5, fill=(14, 17, 23))
import math
for ang in (90, 210, 330):
    x = cx + int(r * math.cos(math.radians(ang)))
    y = cy + int(r * math.sin(math.radians(ang)))
    d.line([cx, cy, x, y], fill=(14, 17, 23), width=14)
try:
    font = ImageFont.truetype("arialbd.ttf", int(SIZE * 0.20))
except Exception:
    font = ImageFont.load_default()
d.text((SIZE // 2, int(SIZE * 0.68)), "FI", font=font, fill=(77, 163, 255), anchor="mm")

OUT.parent.mkdir(parents=True, exist_ok=True)
img.save(OUT)
print("wrote", OUT)
