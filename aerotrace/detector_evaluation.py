"""Manifest-driven detector threshold calibration and held-out evaluation."""
import json
from pathlib import Path

from .gazebo_camera import CameraFrame
from .marker_detector import Detection, detect_marker


def _frame(case, sequence_id):
    width, height = 120, 100
    pixels = bytearray([40] * (width * height))

    def rect(x0, y0, x1, y1):
        for y in range(y0, y1):
            for x in range(x0 + case.get('shift', 0), x1 + case.get('shift', 0)):
                pixels[y * width + x] = case.get('intensity', 230)

    if case['kind'] != 'absent':
        rect(25, 20, 85, 23)
        if case['kind'] != 'partial':
            rect(25, 77, 85, 80)
        rect(25, 23, 28, 77)
        rect(82, 23, 85, 77)
        rect(52, 27, 58, 40)
    return CameraFrame('/fixture/camera', width, height, width, 'mono8', bytes(pixels), 0,
                       'fixture_offset', '2027-01-01T00:00:00Z', f'synthetic:{sequence_id}')


def _load(path):
    data = json.loads(Path(path).read_text())
    if not isinstance(data.get('sequences'), list) or not data['sequences']:
        raise ValueError('manifest must contain nonempty sequences')
    ids = []
    cases = []
    for sequence in data['sequences']:
        sid = sequence.get('sequence_id')
        samples = sequence.get('samples')
        if not isinstance(sid, str) or not sid or not isinstance(samples, list) or not samples:
            raise ValueError('each sequence needs a sequence_id and nonempty samples')
        ids.append(sid)
        for sample in samples:
            if (not isinstance(sample.get('case_id'), str) or sample.get('kind') not in ('complete', 'partial', 'absent')
                    or type(sample.get('label_present')) is not bool):
                raise ValueError(f'invalid sample in sequence {sid}')
            cases.append((sid, sample))
    if len(ids) != len(set(ids)):
        raise ValueError('duplicate sequence_id within manifest')
    return data, cases, set(ids)


def evaluate(calibration_manifest, held_out_manifest):
    calibration, train, train_ids = _load(calibration_manifest)
    held_out, test, test_ids = _load(held_out_manifest)
    overlap = sorted(train_ids & test_ids)
    if overlap:
        raise ValueError(f'calibration and held-out sequence IDs overlap: {overlap}')
    thresholds = calibration.get('threshold_candidates')
    if not isinstance(thresholds, list) or not thresholds or any(type(t) is not int or not 0 <= t <= 255 for t in thresholds):
        raise ValueError('calibration manifest needs integer threshold_candidates in [0, 255]')

    def run(cases, threshold):
        reports = []
        for sid, sample in cases:
            result = detect_marker(_frame(sample, sid), threshold=threshold)
            predicted = isinstance(result, Detection)
            reports.append({'sequence_id': sid, 'case_id': sample['case_id'], 'label_present': sample['label_present'],
                            'predicted_present': predicted, 'failure': predicted != sample['label_present'],
                            'detector_status': 'detected' if predicted else result.reason})
        return reports

    tuning = []
    for threshold in thresholds:
        reports = run(train, threshold)
        tuning.append({'threshold': threshold, 'failures': sum(r['failure'] for r in reports), 'cases': len(reports)})
    chosen = min(tuning, key=lambda item: (item['failures'], item['threshold']))['threshold']
    reports = run(test, chosen)
    tp = sum(r['label_present'] and r['predicted_present'] for r in reports)
    tn = sum(not r['label_present'] and not r['predicted_present'] for r in reports)
    fp = sum(not r['label_present'] and r['predicted_present'] for r in reports)
    fn = sum(r['label_present'] and not r['predicted_present'] for r in reports)
    return {'data_kind': 'hand_authored_synthetic_fixture', 'calibration_sequence_ids': sorted(train_ids),
            'held_out_sequence_ids': sorted(test_ids), 'threshold_selection': tuning, 'selected_threshold': chosen,
            'held_out': {'cases': len(reports), 'failures': sum(r['failure'] for r in reports),
                         'true_positive': tp, 'true_negative': tn, 'false_positive': fp, 'false_negative': fn,
                         'samples': reports}}
