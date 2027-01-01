"""Generate original, periodic PBR study maps. Requires NumPy and Pillow."""
import argparse
import hashlib
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'scene/material-swatches'
SPECS = {
    'concrete': ((150, 148, 140), 0.86, 0.0, 12, 7),
    'painted-steel': ((77, 104, 116), 0.48, 0.0, 5, 2),
    'bare-metal': ((190, 192, 194), 0.32, 1.0, 4, 2),
    'asphalt': ((67, 69, 66), 0.91, 0.0, 16, 9),
}


def generate():
    size = 128
    outputs = {}
    entries = {}
    for index, (name, (color, roughness, metalness, variation, relief)) in enumerate(SPECS.items()):
        rng = np.random.default_rng(6300 + index)
        # Periodic filtering ensures derivatives also wrap at tile boundaries.
        h = rng.normal(size=(size, size))
        for _ in range(2):
            h = (h + np.roll(h, 1, 0) + np.roll(h, -1, 0) + np.roll(h, 1, 1) + np.roll(h, -1, 1)) / 5
        h /= max(abs(h.min()), abs(h.max()))
        base = np.clip(np.array(color)[None, None, :] + h[:, :, None] * variation, 0, 255).astype('uint8')
        rough = np.clip((roughness + h * 0.025) * 255, 0, 255).astype('uint8')
        dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * relief / 20
        dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * relief / 20
        normal = np.stack((-dx, -dy, np.ones_like(h)), axis=-1)
        normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
        normal = np.clip((normal * .5 + .5) * 255, 0, 255).astype('uint8')
        files = {}
        for channel, pixels in [('base-color', base), ('roughness', rough), ('normal', normal)]:
            path = f'{name}-{channel}.png'
            buf = io.BytesIO(); Image.fromarray(pixels).save(buf, format='PNG', optimize=False)
            outputs[path] = buf.getvalue()
            files[channel] = {'path': path, 'sha256': hashlib.sha256(outputs[path]).hexdigest()}
        entries[name] = {'base_color_space': 'sRGB', 'data_map_color_space': 'linear', 'metalness': metalness,
                         'roughness_mean_target': roughness, 'normal_convention': 'tangent-space +X +Y +Z',
                         'texture_repeat_m': [1.0, 1.0], 'maps': files}
    manifest = {'version': 1, 'resolution_px': [size, size], 'source': 'original procedural generation',
                'license': 'MIT', 'source_url': None, 'materials': entries}
    outputs['manifest.json'] = (json.dumps(manifest, indent=2) + '\n').encode()
    return outputs


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--check', action='store_true'); args = parser.parse_args()
    outputs = generate()
    if args.check:
        bad = [p for p, data in outputs.items() if not (OUT / p).is_file() or (OUT / p).read_bytes() != data]
        if bad: raise SystemExit('Missing or stale: ' + ', '.join(bad))
        print('Material swatches match generated outputs.')
    else:
        OUT.mkdir(parents=True, exist_ok=True)
        for p, data in outputs.items(): (OUT / p).write_bytes(data)
        print('Generated', len(outputs), 'files in', OUT)

if __name__ == '__main__': main()
