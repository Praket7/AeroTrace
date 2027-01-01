#!/usr/bin/env python3
"""Validate native clock/attitude evidence and emit a calibration snapshot.

The input is raw evidence from an owned local PX4/Gazebo observation session;
this command never starts a vehicle or sends flight commands.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aerotrace.native_preparation import PreparationError, calibration_snapshot, fit_clock


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence', type=Path, help='raw native observation JSON; retain privately')
    parser.add_argument('--output', type=Path, required=True, help='new calibration JSON path')
    parser.add_argument('--body-origin', required=True, help='measured PX4 body origin definition')
    parser.add_argument('--ned-origin', required=True, help='PX4 local-NED estimator origin definition')
    args = parser.parse_args(argv)
    try:
        raw = args.evidence.read_bytes()
        data = json.loads(raw)
        if data.get('evidence_type') != 'native_owned_sitl_observation':
            raise PreparationError('evidence_type must identify an owned native SITL observation')
        if data.get('clock_domain') != 'gazebo_sim_time_ns':
            raise PreparationError('evidence must include observed Gazebo simulation clock samples')
        if data.get('attitude_source') != 'PX4_ATTITUDE_QUATERNION':
            raise PreparationError('actual PX4 ATTITUDE_QUATERNION observations are required')
        samples = data.get('clock_pairs')
        clock = fit_clock(samples)
        attitude = data.get('attitude_wxyz')
        position = data.get('position_ned_m')
        result = calibration_snapshot(attitude_wxyz=attitude, position_ned_m=position,
            body_origin=args.body_origin, ned_origin=args.ned_origin,
            clock_source='gazebo_sim_time_ns', clock=clock)
        result['raw_evidence'] = {'sha256': hashlib.sha256(raw).hexdigest(),
            'file_name': args.evidence.name,
            'note': 'Keep source evidence private; hash alone does not authenticate it.'}
        if args.output.exists():
            raise PreparationError('refusing to overwrite calibration output')
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    except (OSError, ValueError, TypeError) as exc:
        parser.exit(2, f'native preparation failed: {type(exc).__name__}: {exc}\n')
    print(json.dumps({'status': 'calibration_snapshot_written', 'output': str(args.output),
                      'clock_uncertainty_ns': clock['uncertainty_ns'],
                      'samples': clock['sample_count'], 'raw_evidence_sha256': result['raw_evidence']['sha256']}, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
