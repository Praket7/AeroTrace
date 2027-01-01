#!/usr/bin/env python3
"""Report timing from an explicitly labeled JSON capture/delivery inventory."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aerotrace.sensor_timing import measure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inventory', type=Path)
    args = parser.parse_args()
    data = json.loads(args.inventory.read_text())
    if data.get('evidence_type') not in ('synthetic_fixture', 'recorded', 'live_measurement'):
        parser.error('evidence_type must be synthetic_fixture, recorded, or live_measurement')
    if data.get('time_unit') != 'ns':
        parser.error('time_unit must be ns')
    report = measure(data['captures'], data['deliveries'], clock=data['clock'])
    report['evidence_type'] = data['evidence_type']
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
