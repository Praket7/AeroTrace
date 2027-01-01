#!/usr/bin/env python3
"""Ray-cast manifest boxes from the facade eye; diagnostic, not a Gazebo render."""
import json
from pathlib import Path
import numpy as np
from PIL import Image

root = Path(__file__).resolve().parents[1]
data = json.loads((root / 'scene/manifests/courtyard.json').read_text())
view = next(v for v in data['views'] if v['id'] == 'facade')
eye = np.array(view['eye_m'], dtype=float)
forward = np.array(view['target_m']) - eye; forward /= np.linalg.norm(forward)
right = np.cross(forward, [0, 0, 1]); right /= np.linalg.norm(right)
up = np.cross(right, forward)
w, h = 960, 640
x, y = np.meshgrid(np.linspace(-.7, .7, w), np.linspace(.467, -.467, h))
rays = forward + x[..., None]*right + y[..., None]*up
nearest = np.full((h,w), np.inf)
pixels = np.full((h,w,3), [185, 201, 210], dtype=np.uint8)
for obj in data['objects']:
    center = np.array(obj['center_m']); half = np.array(obj['size_m']) / 2
    with np.errstate(divide='ignore', invalid='ignore'):
        a = (center-half-eye) / rays; b = (center+half-eye) / rays
    entry = np.max(np.minimum(a,b), axis=2); exit = np.min(np.maximum(a,b), axis=2)
    hit = (exit >= np.maximum(entry, 0)) & (entry < nearest)
    nearest[hit] = entry[hit]
    pixels[hit] = np.array(obj['color'][:3]) * 255
Image.fromarray(pixels).save(root / 'scene/fixtures/facade-projection.png')
