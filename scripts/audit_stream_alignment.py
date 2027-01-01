#!/usr/bin/env python3
"""Audit available action and pose streams in a local PX4 ULog.

ULog does not contain camera records in this report. Timestamps are retained
in their PX4 boot clock domain and converted from microseconds to nanoseconds.
"""
import json
import sys
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aerotrace.stream_alignment_audit import audit_stream_alignment


def main(path):
    try:
        from pyulog import ULog
    except ImportError as exc:
        raise SystemExit('pyulog is required; install pyulog==1.2.3 in the active environment') from exc
    log = ULog(str(path), message_name_filter_list=['vehicle_local_position', 'vehicle_attitude_setpoint'])
    streams = {'camera': []}
    periods = {}
    for source_name, report_name in (('vehicle_attitude_setpoint', 'action'),
                                     ('vehicle_local_position', 'pose')):
        datasets = [dataset for dataset in log.data_list if dataset.name == source_name]
        timestamps_us = ([int(value) for value in datasets[0].data.get('timestamp', [])]
                         if datasets else [])
        timestamps_ns = [value * 1000 for value in timestamps_us]
        streams[report_name] = timestamps_ns
        if len(timestamps_ns) > 1:
            periods[report_name] = round(median(right - left for left, right in
                                                zip(timestamps_ns, timestamps_ns[1:])))
    report = audit_stream_alignment(streams, max_skew_ns=5_000_000,
                                    expected_period_ns=periods)
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(f'usage: {Path(sys.argv[0]).name} local-recording.ulg')
    main(sys.argv[1])
