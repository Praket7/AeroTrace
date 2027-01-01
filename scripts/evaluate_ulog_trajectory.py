#!/usr/bin/env python3
"""Report descriptive metrics for imported PX4 local-position estimates."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aerotrace.trajectory_metrics import trajectory_profile
from aerotrace.ulog_import import import_ulog


def evaluate(path):
    imported = import_ulog(path)
    reports = []
    for instance in imported['instances']:
        reset_fields = instance['reset_counter_fields']
        samples = []
        for sample in instance['samples']:
            samples.append({
                'time_ns': sample['timestamp_us'] * 1000,
                'position_m': sample['position_ned_m'],
                'reset_counters': sample.get('reset_counters', {}),
            })
        report = trajectory_profile(
            samples, frame='px4_local_ned', clock='px4_boot_clock_unaligned',
            reset_counter_fields=reset_fields)
        report.update({
            'instance': instance['instance'],
            'reset_counter_fields': reset_fields,
            'unavailable_component_counts': instance['unavailable_component_counts'],
        })
        reports.append(report)
    return {
        'source': imported['source'],
        'trajectory_estimates': reports,
        'recorded_dropouts': imported['dropouts'],
        'interpretation': 'descriptive PX4 estimator stream metrics; not estimator error or accuracy',
        'assumptions': [
            'Position uses PX4 local NED metres and the ULog timestamp uses PX4 boot-clock microseconds.',
            'Times are scaled to nanoseconds for the metric API; no clock mapping or origin transform is applied.',
            'Invalid position components stay unavailable; 3-D path length requires all components at both adjacent records.',
            'Adjacent path increments are omitted across any imported reset-counter change.',
            'Dropout marks are listed as recorded parser anchors and are not converted to trajectory gap boundaries.',
        ],
    }


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(f'usage: {Path(sys.argv[0]).name} local-recording.ulg')
    print(json.dumps(evaluate(sys.argv[1]), indent=2, sort_keys=True))
