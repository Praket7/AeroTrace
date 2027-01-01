"""Regenerate the original, deterministic courtyard ground color map.

Optional build-time dependencies: Pillow and NumPy. Runtime uses the checked-in
JPEG and does not require Python. The input is the included CC0 color map.
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1] / "scene" / "reference-materials"
SIZE = 2048
rng = np.random.default_rng(7214)
tile = Image.open(ROOT / "concrete_floor_diffuse.jpg").convert("L").resize(
    (round(SIZE / 9), round(SIZE / 8)), Image.Resampling.LANCZOS
)
base = Image.new("L", (SIZE, SIZE))
for y in range(0, SIZE, tile.height):
    for x in range(0, SIZE, tile.width):
        base.paste(tile, (x, y))
values = np.asarray(base, dtype=np.float32) * .82
for resolution, amplitude in [(8, 12), (24, 8), (72, 5), (210, 3)]:
    noise = rng.normal(0, 1, (resolution, resolution)).astype("float32")
    smooth = Image.fromarray(noise, mode="F").resize((SIZE, SIZE), Image.Resampling.BICUBIC)
    values += np.asarray(smooth) * amplitude
# Localized oil and water marks, concentrated along the service frontage.
stains = Image.new("L", (SIZE, SIZE))
draw = ImageDraw.Draw(stains)
for i in range(95):
    x = int(rng.uniform(0, SIZE))
    y = int(rng.uniform(.35, .68) * SIZE) if i < 65 else int(rng.uniform(0, SIZE))
    radius = rng.uniform(3, 26)
    for _ in range(int(rng.integers(2, 7))):
        cx, cy = x + rng.normal(0, radius * .7), y + rng.normal(0, radius * .5)
        r = radius * rng.uniform(.25, 1)
        draw.ellipse((cx-r, cy-r*.6, cx+r, cy+r*.6), fill=int(rng.uniform(8, 32)))
stains = stains.filter(ImageFilter.GaussianBlur(3))
values -= np.asarray(stains, dtype=np.float32) * .65
gray = np.clip(values, 0, 255).astype("uint8")
Image.fromarray(gray, "L").convert("RGB").save(ROOT / "courtyard_weathering.jpg", quality=93, subsampling=0)
