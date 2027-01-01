"""Seeded additive uniform noise for synthetic scalar images."""
import math
import random


def add_uniform_noise(image, *, seed, amplitude):
    """Return a new image with independent noise in [-amplitude, amplitude]."""
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise ValueError('seed must be a nonnegative integer')
    if isinstance(amplitude, bool) or not isinstance(amplitude, (int, float)) or not math.isfinite(amplitude) or amplitude < 0:
        raise ValueError('amplitude must be finite and nonnegative')
    if not isinstance(image, (list, tuple)) or not image or not all(isinstance(row, (list, tuple)) and len(row) == len(image[0]) and row for row in image):
        raise ValueError('image must be a nonempty rectangular scalar image')
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) for row in image for value in row):
        raise ValueError('pixels must be finite numbers')
    rng = random.Random(seed)
    return [[value + amplitude * (2 * rng.random() - 1) for value in row] for row in image]
