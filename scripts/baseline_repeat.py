#!/usr/bin/env python3
"""Repeat the synthetic baseline fixture and retain every trial outcome."""
import json
import statistics

from baseline_fixture import run


def repeat(count, runner=run):
    if count < 2:
        raise ValueError('at least two trials are required')
    trials = []
    for index in range(count):
        try:
            result = runner()
            trials.append({'trial_id': index + 1, 'status': 'completed', 'result': result})
        except Exception as exc:
            trials.append({'trial_id': index + 1, 'status': 'failed',
                           'error': {'type': type(exc).__name__, 'message': str(exc)}})
    completed = [trial['result'] for trial in trials if trial['status'] == 'completed']
    # Compare the same declared fixture offset; missing samples remain visible.
    values = []
    missing = 0
    for result in completed:
        matches = [sample for sample in result['samples'] if sample['fixture_offset_ns'] == 0]
        if len(matches) == 1 and isinstance(matches[0].get('right_m_s'), (int, float)):
            values.append(matches[0]['right_m_s'])
        else:
            missing += 1
    summary = {'metric': 'body-right velocity proposal at fixture offset 0', 'unit': 'm/s',
               'sample_count': len(values), 'missing_completed_trials': missing,
               'min': min(values) if values else None, 'max': max(values) if values else None,
               'mean': statistics.mean(values) if values else None,
               'range': max(values) - min(values) if values else None}
    return {'kind': 'synthetic_open_loop_no_perturbation_repeat',
            'fixed_factors': 'same hand-authored images and baseline defaults in one Python process',
            'perturbation': 'none', 'trials': trials, 'summary': summary}


if __name__ == '__main__':
    print(json.dumps(repeat(3), indent=2, allow_nan=False))
