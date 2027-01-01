"""Conservative image-space detector for the authored courtyard pad marking."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Detection:
    center_px: tuple[float, float]  # (u, v), right and down
    bounds_px: tuple[int, int, int, int]  # inclusive left, top, right, bottom
    confidence: float = 0.0  # normalized shape-fit margin in [0, 1]


@dataclass(frozen=True)
class NoDetection:
    reason: str
    confidence: float = 0.0


def detect_marker(frame, *, threshold=180):
    """Detect a complete, approximately axis-aligned marker in a CameraFrame.

    Returns NoDetection with a reason when no unambiguous match exists. RGB, BGR and mono frames may have
    row padding. Threshold and geometry tolerances are fixture-level defaults.
    """
    w, h, step, enc, data = frame.width_px, frame.height_px, frame.step_bytes, frame.encoding, frame.data
    channels = {'mono8': 1, 'rgb8': 3, 'bgr8': 3}.get(enc)
    if (type(w) is not int or type(h) is not int or type(step) is not int or
            not 0 < w <= 4096 or not 0 < h <= 4096 or channels is None or
            step < w * channels or not isinstance(data, bytes) or len(data) != step * h or
            type(threshold) is not int or not 0 <= threshold <= 255):
        raise ValueError('invalid image or threshold')
    mask = bytearray(w * h)
    for y in range(h):
        for x in range(w):
            i = y * step + x * channels
            # Require all channels bright; this rejects saturated colored objects.
            mask[y * w + x] = all(v >= threshold for v in data[i:i + channels])
    seen = bytearray(w * h)
    components = []
    for start in range(w * h):
        if not mask[start] or seen[start]:
            continue
        seen[start] = 1
        stack = [start]
        points = []
        while stack:
            p = stack.pop()
            x, y = p % w, p // w
            points.append((x, y))
            for nx, ny in ((x-1,y), (x+1,y), (x,y-1), (x,y+1)):
                if 0 <= nx < w and 0 <= ny < h:
                    q = ny*w + nx
                    if mask[q] and not seen[q]:
                        seen[q] = 1
                        stack.append(q)
        if len(points) >= 3:
            xs, ys = zip(*points)
            components.append((min(xs), min(ys), max(xs), max(ys), points))
    matches = []
    for left, top, right, bottom, points in components:
        bw, bh = right-left+1, bottom-top+1
        if min(bw, bh) < 20 or not .8 <= bw / bh <= 1.25 or left == 0 or top == 0 or right == w-1 or bottom == h-1:
            continue
        # Four long, thin sides and a mostly dark interior; reject filled shapes.
        border = max(1, round(min(bw, bh) * .10))
        if len(points) > bw * bh * .4:
            continue
        sides = [sum(mask[y*w+x] for x in range(left, right+1) for y in range(top, top+border)),
                 sum(mask[y*w+x] for x in range(left, right+1) for y in range(bottom-border+1, bottom+1)),
                 sum(mask[y*w+x] for y in range(top, bottom+1) for x in range(left, left+border)),
                 sum(mask[y*w+x] for y in range(top, bottom+1) for x in range(right-border+1, right+1))]
        coverages = [value / (length * border) for value, length in zip(sides, (bw,bw,bh,bh))]
        if any(value < .35 for value in coverages):
            continue
        # The separate orientation bar lies toward one side, within the outline.
        for a, b, c, d, bar in components:
            if not (left+border < a <= c < right-border and top+border < b <= d < bottom-border):
                continue
            barw, barh = c-a+1, d-b+1
            ratio = max(barw, barh) / min(barw, barh)
            cx, cy = (a+c)/2, (b+d)/2
            offset = max(abs(cx-(left+right)/2)/bw, abs(cy-(top+bottom)/2)/bh)
            if 1.5 <= ratio <= 4 and .08 <= max(barw/bw, barh/bh) <= .30 and .15 <= offset <= .4:
                # Score how completely the four outline bands are present. The
                # synthetic labeled suite checks this score against correctness.
                mean_coverage = sum(coverages) / 4
                confidence = min(1.0, max(0.0, (mean_coverage - .35) / .65))
                matches.append(Detection(((left+right)/2, (top+bottom)/2), (left, top, right, bottom), confidence))
                break
    if len(matches) == 1:
        return matches[0]
    return NoDetection('ambiguous' if len(matches) > 1 else 'no_valid_marker')
