#!/usr/bin/env python3
"""CPU projection fixture for proposed metre-based UVs; not a scene renderer."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'scene/fixtures/texture-audit'


def uv(points, origin, u_axis, v_axis, repeat=1.0):
    delta = points - np.asarray(origin)
    return np.stack((delta @ np.asarray(u_axis), delta @ np.asarray(v_axis)), axis=-1) / repeat


def project(eye, target, origin, u_axis, v_axis, extent, texture):
    w, h = 800, 450
    eye, target = np.array(eye, float), np.array(target, float)
    forward = target - eye
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, [0, 0, 1]); right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    x, y = np.meshgrid((np.arange(w) + .5 - w / 2) / (h / 2), (h / 2 - np.arange(h) - .5) / (h / 2))
    rays = forward + (x[..., None] * right + y[..., None] * up) * np.tan(np.deg2rad(50) / 2)
    normal = np.cross(u_axis, v_axis)
    denom = rays @ normal
    t = np.divide(np.dot(np.array(origin) - eye, normal), denom, out=np.full_like(denom, -1), where=np.abs(denom) > 1e-9)
    coords = uv(eye + t[..., None] * rays, origin, u_axis, v_axis)
    valid = (t > 0) & (coords[..., 0] >= 0) & (coords[..., 0] <= extent[0]) & (coords[..., 1] >= 0) & (coords[..., 1] <= extent[1])
    tile = np.asarray(Image.open(texture).convert('RGB'))
    # Image rows increase downward: +V maps upward in the image.
    ix = (np.floor(np.mod(coords[..., 0], 1) * tile.shape[1]).astype(int)) % tile.shape[1]
    iy = (tile.shape[0] - 1 - np.floor(np.mod(coords[..., 1], 1) * tile.shape[0]).astype(int)) % tile.shape[0]
    pixels = np.full((h, w, 3), (35, 42, 48), dtype=np.uint8)
    pixels[valid] = tile[iy[valid], ix[valid]]
    return Image.fromarray(pixels)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    # Checker with asymmetric red +U and blue +V stripes, repeated every metre.
    tile = Image.new('RGB', (128, 128)); a = np.asarray(tile).copy()
    yy, xx = np.indices((128, 128)); a[:] = np.where(((xx // 32 + yy // 32) % 2)[..., None], 210, 80)
    a[112:124, 8:104] = (230, 50, 40); a[24:120, 8:20] = (35, 100, 240)
    checker = OUT / 'orientation-tile.png'; Image.fromarray(a).save(checker)
    cases = [
        ('concrete', [8,-7,1.5], [8,0,0], [-16,-15,0], [1,0,0], [0,1,0], [36,30]),
        ('asphalt', [-18,-14,1.5], [-18,-5,0], [-20,-15,0], [1,0,0], [0,1,0], [4,30]),
        ('facade', [-5,-2,2], [0,6,2], [-6,6,0], [1,0,0], [0,0,1], [12,4]),
    ]
    for name, eye, target, origin, ua, va, extent in cases:
        texture = ROOT / 'scene/material-swatches' / ('asphalt' if name == 'asphalt' else 'concrete')
        for label, path in [('checker', checker), ('material', Path(str(texture) + '-base-color.png'))]:
            image = project(eye, target, origin, ua, va, extent, path)
            ImageDraw.Draw(image).text((12, 12), f'CPU FIXTURE | {name} | {label} | 1 m repeat', fill='white', stroke_width=2, stroke_fill='black')
            image.save(OUT / f'{name}-{label}.png')

if __name__ == '__main__':
    main()
