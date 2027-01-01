"""Deterministic, separate synthetic blur and delay trials."""
import json
import math
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aerotrace.delay_queue import DelayQueue
from aerotrace.frame_identity import CapturedFrame
from aerotrace.gazebo_camera import parse_image
from aerotrace.sensor_noise import add_uniform_noise

# Fixed settings keep the fixture small and make every trial reproducible.
DELAYS_NS = (0, 10, 20)
SIGMAS_PX = (0.0, 0.5, 1.0)
TIMES_NS = (0, 10, 20, 30)


def blur(image, sigma):
    """Gaussian convolution of a rectangular scalar image, nearest-edge extension."""
    if sigma not in SIGMAS_PX or isinstance(sigma, bool):
        raise ValueError('unsupported sigma')
    if sigma == 0:
        return [row[:] for row in image]
    radius = math.ceil(3 * sigma)
    weights = [math.exp(-(i * i) / (2 * sigma * sigma)) for i in range(-radius, radius + 1)]
    total = sum(weights)
    weights = [w / total for w in weights]
    height, width = len(image), len(image[0])
    clamp = lambda x, maximum: max(0, min(x, maximum - 1))
    return [[sum(weights[dy + radius] * weights[dx + radius] *
                 image[clamp(y + dy, height)][clamp(x + dx, width)]
                 for dy in range(-radius, radius + 1)
                 for dx in range(-radius, radius + 1))
             for x in range(width)] for y in range(height)]


def run():
    fixture = json.loads((Path(__file__).resolve().parents[1] / 'fixtures/gazebo-camera-synthetic.json').read_text())
    frame = parse_image(fixture['message'], topic=fixture['topic'], arrival_utc=fixture['arrival_utc'], provenance=fixture['evidence_type'])
    # Moving impulse: its location and intensity make timing and blur observable.
    images = [[[float(10 * (i + 1)) if (y, x) == (2, i + 1) else 0.0
                for x in range(6)] for y in range(5)] for i in range(4)]
    trials = []
    for delay in DELAYS_NS:
        queue = DelayQueue(delay, 4)
        rows = []
        for t in TIMES_NS:
            queue.push(CapturedFrame(f'capture-{t}', replace(frame, source_time_ns=t)))
            delivery = queue.deliver(t)
            if delivery is None:
                rows.append({'delivery_time_ns': t, 'status': 'missing_startup'})
            else:
                capture_time = delivery.frame.lineage.capture.frame.source_time_ns
                rows.append({'delivery_time_ns': t, 'status': 'delivered',
                             'capture_time_ns': capture_time, 'age_ns': delivery.age_ns,
                             'image': images[capture_time // 10]})
        trials.append({'config': {'kind': 'delay', 'delay_ns': delay, 'capacity': 4,
                                  'startup': 'missing', 'blur_sigma_px': 0.0}, 'deliveries': rows})
    for sigma in SIGMAS_PX:
        rows = [{'delivery_time_ns': t, 'status': 'delivered', 'capture_time_ns': t,
                 'age_ns': 0, 'image': blur(image, sigma)} for t, image in zip(TIMES_NS, images)]
        trials.append({'config': {'kind': 'blur', 'sigma_px': sigma, 'radius_px': math.ceil(3 * sigma),
                                  'boundary': 'nearest', 'delay_ns': 0}, 'deliveries': rows})
    seed, amplitude = 86, 2.0
    rows = [{'delivery_time_ns': t, 'status': 'delivered', 'capture_time_ns': t,
             'age_ns': 0, 'original_image': [row[:] for row in image],
             'image': add_uniform_noise(image, seed=seed + i, amplitude=amplitude),
             'seed': seed + i} for i, (t, image) in enumerate(zip(TIMES_NS, images))]
    trials.append({'config': {'kind': 'noise', 'distribution': 'uniform',
                              'amplitude_intensity': amplitude, 'seed_start': seed,
                              'seed_per_frame': 'seed_start + frame index',
                              'clipping': 'none', 'delay_ns': 0, 'blur_sigma_px': 0.0},
                   'deliveries': rows})
    return {'evidence_type': 'synthetic_open_loop_fixture', 'clock': 'synthetic simulation nanoseconds',
            'image_unit': 'synthetic intensity', 'trials': trials}


if __name__ == '__main__':
    print(json.dumps(run(), indent=2, allow_nan=False))
