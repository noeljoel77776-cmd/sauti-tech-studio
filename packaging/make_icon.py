"""Generate the Sauti Studio app icon (blue + yellow, sound-wave 'S')."""
import subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
S = 1024
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle((60, 60, S - 60, S - 60), 220, fill=(6, 31, 82))
d.rounded_rectangle((60, 60, S - 60, S - 60), 220, outline=(255, 204, 0), width=18)
bars = [180, 330, 520, 330, 180]
x0 = 250
for i, h in enumerate(bars):
    x = x0 + i * 110
    d.rounded_rectangle((x, S / 2 - h / 2, x + 70, S / 2 + h / 2), 35, fill=(255, 204, 0) if i == 2 else (255, 255, 255))
f = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Black.ttf", 120)
d.text((S / 2, S - 190), "SAUTI", font=f, fill=(255, 204, 0), anchor="mm")
iconset = out / "icon.iconset"; iconset.mkdir(exist_ok=True)
for s in (16, 32, 128, 256, 512):
    img.resize((s, s), Image.LANCZOS).save(iconset / f"icon_{s}x{s}.png")
    img.resize((s * 2, s * 2), Image.LANCZOS).save(iconset / f"icon_{s}x{s}@2x.png")
subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(out / "AppIcon.icns")], check=True)
img.save(out / "icon.png")
