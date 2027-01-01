#!/usr/bin/env python3
"""Build a native-claim manifest from explicit measurements and calibration evidence."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aerotrace.run_manifest import ManifestError, validate_manifest, write_manifest


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def measured(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ManifestError(f'{name} must be explicitly supplied')
    if re.search(r'(?i)(synthetic|fixture|placeholder|unknown|todo|example)', value):
        raise ManifestError(f'{name} cannot be synthetic or a placeholder')
    return value.strip()


def build_manifest(*, scene_path, calibration_path, policy_path, px4_version,
                   gazebo_version, code_revision, scene_revision, rendering_settings,
                   seed, run_id):
    scene_path, calibration_path, policy_path = map(Path, (scene_path, calibration_path, policy_path))
    try:
        calibration = json.loads(calibration_path.read_text(encoding='utf-8'))
        policy = json.loads(policy_path.read_text(encoding='utf-8'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ManifestError(f'input JSON cannot be read: {exc}') from exc
    evidence = calibration.get('raw_evidence') if isinstance(calibration, dict) else None
    digest = evidence.get('sha256') if isinstance(evidence, dict) else None
    if not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{64}', digest):
        raise ManifestError('calibration must include a native raw_evidence SHA-256 from prepare_native_calibration.py')
    clock = calibration.get('clock') if isinstance(calibration, dict) else None
    sample_count = clock.get('sample_count', 0) if isinstance(clock, dict) else 0
    if calibration.get('schema_version') != 1 or type(sample_count) is not int or sample_count < 2:
        raise ManifestError('calibration must be a measured schema v1 snapshot with at least two clock samples')
    if clock.get('mapping') == 'shared_clock_identity':
        if (sample_count < 5 or clock.get('uncertainty_ns') is not None or
                clock.get('uncertainty_semantics') != 'unquantified; identity follows the declared shared Gazebo simulation-clock convention; observed clock bounds establish coverage only and do not measure timestamp error' or
                clock.get('clock_sample_count', 0) < 1):
            raise ManifestError('shared-clock calibration requires camera coverage, observed clock samples, and explicit unquantified uncertainty semantics')
    elif type(clock.get('uncertainty_ns')) is not int or clock['uncertainty_ns'] <= 0:
        raise ManifestError('paired clock calibration requires positive measured uncertainty')
    if not isinstance(policy, dict):
        raise ManifestError('policy configuration must be a JSON object')
    # Keep only declared policy metadata; configuration must be directly serializable and reviewable.
    manifest = {
        'schema_version': 2,
        'run_id': measured(run_id, 'run_id'),
        'code_revision': measured(code_revision, 'code_revision'),
        'versions': {'px4': measured(px4_version, 'px4_version'), 'gazebo': measured(gazebo_version, 'gazebo_version')},
        'scene': {'revision': measured(scene_revision, 'scene_revision'), 'sha256': sha256(scene_path),
                  'rendering_settings': measured(rendering_settings, 'rendering_settings')},
        'policy': policy,
        'seeds': {'scenario': seed},
        'clock': {'simulation': 'Gazebo simulation time, nanoseconds since simulation start',
                  'arrival': 'UTC RFC 3339 timestamp',
                  'mapping': f"calibration snapshot {clock.get('mapping')}; uncertainty semantics recorded in calibration evidence"},
        'created_utc': datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z'),
        'native_evidence': {'calibration_sha256': sha256(calibration_path),
                            'raw_observation_sha256': digest,
                            'calibration_path': calibration_path.name},
    }
    validate_manifest(manifest)
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scene', required=True, type=Path)
    parser.add_argument('--calibration', required=True, type=Path)
    parser.add_argument('--policy', required=True, type=Path, help='JSON policy metadata including disclosure')
    parser.add_argument('--px4-version', required=True)
    parser.add_argument('--gazebo-version', required=True)
    parser.add_argument('--code-revision', required=True)
    parser.add_argument('--scene-revision', required=True)
    parser.add_argument('--rendering-settings', required=True)
    parser.add_argument('--seed', required=True, type=int)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        manifest = build_manifest(scene_path=args.scene, calibration_path=args.calibration,
            policy_path=args.policy, px4_version=args.px4_version, gazebo_version=args.gazebo_version,
            code_revision=args.code_revision, scene_revision=args.scene_revision,
            rendering_settings=args.rendering_settings, seed=args.seed, run_id=args.run_id)
        write_manifest(args.output, manifest)
    except (ManifestError, OSError, ValueError) as exc:
        parser.exit(2, f'native manifest failed: {type(exc).__name__}: {exc}\n')
    print(f'validated native manifest {args.output} (scene sha256 {manifest["scene"]["sha256"]})')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
