"""Compare declared matched RGB8 camera samples; no rendering is performed."""


import math


def compare_frames(a, b):
    """Return encoded-channel differences and capture-time offset for two samples.

    Metadata equality is a prerequisite, not proof of calibration or synchronization.
    Pixel data is tightly packed RGB8 in row-major order.
    """
    required = ('scene_hash', 'frame', 'pose', 'intrinsics', 'width', 'height',
                'color_space', 'clock', 'capture_ns', 'pixels')
    for sample in (a, b):
        if any(key not in sample for key in required):
            raise ValueError('missing comparison metadata')
        for key in ('scene_hash', 'frame', 'color_space', 'clock'):
            if not isinstance(sample[key], str) or not sample[key].strip():
                raise ValueError('empty comparison metadata')
        for key in ('pose', 'intrinsics'):
            if not isinstance(sample[key], (tuple, list)) or not sample[key]:
                raise ValueError('missing camera metadata')
            if any(type(x) not in (int, float) or not math.isfinite(x) for x in sample[key]):
                raise ValueError('invalid camera metadata')
        if len(sample['pose']) != 7 or len(sample['intrinsics']) != 4:
            raise ValueError('pose and intrinsics must have 7 and 4 values')
        if any(type(sample[k]) is not int or sample[k] <= 0 for k in ('width', 'height')):
            raise ValueError('invalid image dimensions')
        if type(sample['capture_ns']) is not int or sample['capture_ns'] < 0:
            raise ValueError('invalid capture timestamp')
        if not isinstance(sample['pixels'], bytes) or len(sample['pixels']) != sample['width'] * sample['height'] * 3:
            raise ValueError('invalid RGB8 image')
    for key in ('scene_hash', 'frame', 'pose', 'intrinsics', 'width', 'height', 'color_space', 'clock'):
        if a[key] != b[key]:
            raise ValueError('unmatched ' + key)
    differences = [abs(x - y) for x, y in zip(a['pixels'], b['pixels'])]
    return {'capture_offset_ns': b['capture_ns'] - a['capture_ns'],
            'mean_absolute_channel_difference': sum(differences) / len(differences),
            'max_absolute_channel_difference': max(differences),
            'changed_channel_count': sum(d != 0 for d in differences),
            'channel_count': len(differences)}
