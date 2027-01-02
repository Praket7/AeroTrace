import json
import tempfile
import unittest
from pathlib import Path

from aerotrace.run_manifest import ManifestError, validate_manifest, verify_run_manifest, write_manifest
from scripts.build_native_manifest import build_manifest
from scripts.scenario_preset import LAYOUT, build as build_preset
from scripts.build_scene import MANIFEST
import hashlib
from aerotrace.native_mission import _scenario_launch_env


class NativeManifestBuilderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.scene = self.root / 'world.sdf'
        self.scene.write_text('<sdf/>')
        self.calibration = self.root / 'calibration.json'
        self.calibration.write_text(json.dumps({'schema_version': 1,
            'clock': {'mapping': 'offset_ns', 'source_clock': 'camera_hw_clock',
                'offset_ns': 12, 'slope': 1.0, 'sample_count': 5, 'uncertainty_ns': 12,
                'uncertainty_semantics': 'measured paired observation bound'},
            'raw_evidence': {'sha256': 'a' * 64}}))
        self.policy = self.root / 'policy.json'
        self.policy.write_text(json.dumps({'name': 'vision', 'version': '2',
            'disclosure': {'inputs': ['camera'], 'privileged_simulator_state': False}}))

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, **overrides):
        args = dict(scene_path=self.scene, calibration_path=self.calibration,
            policy_path=self.policy, px4_version='PX4 v1.15.4', gazebo_version='Gazebo Harmonic 8.9',
            code_revision='abc1234', scene_revision='yard-2027-01', rendering_settings='ogre2 shadows on',
            seed=0, run_id='native-001')
        args.update(overrides)
        return build_manifest(**args)

    def test_builds_valid_manifest_with_hashes_and_portable_reference(self):
        result = self.build()
        validate_manifest(result)
        self.assertEqual(result['native_evidence']['raw_observation_sha256'], 'a' * 64)
        self.assertEqual(result['native_evidence']['calibration_path'], 'calibration.json')
        self.assertEqual(result['provenance']['configuration']['policy_sha256'],
                         result['native_evidence']['policy_sha256'])
        self.assertNotIn(str(self.root), json.dumps(result))
        self.assertEqual(result['seeds']['scenario'], 0)

    def test_built_manifest_verifies_after_write(self):
        result = self.build()
        path = self.root / 'manifest.json'
        write_manifest(path, result)
        self.assertEqual(verify_run_manifest(path)['run_id'], 'native-001')

    def test_rejects_fixture_calibration_and_synthetic_versions(self):
        self.calibration.write_text(json.dumps({'schema_version': 1, 'clock': {'sample_count': 3}}))
        with self.assertRaisesRegex(ManifestError, 'native raw_evidence'):
            self.build()
        self.calibration.write_text(json.dumps({'schema_version': 1, 'clock': {'sample_count': 3, 'uncertainty_ns': 12},
            'raw_evidence': {'sha256': 'b' * 64}}))
        self.calibration.write_text(json.dumps({'schema_version': 1,
            'clock': {'mapping': 'offset_ns', 'source_clock': 'camera_hw_clock',
                'offset_ns': 12, 'slope': 1.0, 'sample_count': 5, 'uncertainty_ns': 12,
                'uncertainty_semantics': 'measured paired observation bound'},
            'raw_evidence': {'sha256': 'b' * 64}}))
        with self.assertRaisesRegex(ManifestError, 'synthetic'):
            self.build(px4_version='synthetic fixture')

    def test_policy_disclosure_is_validated(self):
        self.policy.write_text(json.dumps({'name': 'vision', 'version': '2',
            'disclosure': {'inputs': ['camera', 'simulator_state'], 'privileged_simulator_state': False}}))
        with self.assertRaises(ManifestError):
            self.build()

    def test_accepts_shared_clock_snapshot_with_unquantified_uncertainty(self):
        self.calibration.write_text(json.dumps({'schema_version': 1,
            'clock': {'mapping': 'shared_clock_identity', 'sample_count': 5,
                'source_clock': 'gazebo_sim_time_ns', 'offset_ns': 0, 'slope': 1.0,
                'observed_bounds_ns': [0, 700], 'clock_sample_count': 8, 'uncertainty_ns': None,
                'uncertainty_semantics': 'unquantified; identity follows the declared shared Gazebo simulation-clock convention; observed clock bounds establish coverage only and do not measure timestamp error'},
            'raw_evidence': {'sha256': 'c' * 64}}))
        result = self.build()
        self.assertIn('shared_clock_identity', result['clock']['mapping'])

    def test_rejects_inconsistent_identity_and_missing_source_clock(self):
        self.calibration.write_text(json.dumps({'schema_version': 1,
            'clock': {'mapping': 'shared_clock_identity', 'source_clock': 'gazebo_sim_time_ns',
                'offset_ns': 1, 'slope': 1.0, 'sample_count': 5, 'clock_sample_count': 8,
                'observed_bounds_ns': [0, 700], 'uncertainty_ns': None,
                'uncertainty_semantics': 'unquantified; identity follows the declared shared Gazebo simulation-clock convention; observed clock bounds establish coverage only and do not measure timestamp error'},
            'raw_evidence': {'sha256': 'd' * 64}}))
        with self.assertRaises(ManifestError):
            self.build()

    def test_binds_preset_identity_and_rejects_tampered_scene_or_seed(self):
        files, report = build_preset(MANIFEST.read_bytes(), LAYOUT, 0)
        self.scene.write_bytes(files['scene.sdf'])
        preset_report = self.root / 'preset-report.json'
        preset_report.write_text(json.dumps(report))
        result = self.build(scenario_preset_report_path=preset_report)
        self.assertEqual(result['scenario_preset']['scene_sha256'], hashlib.sha256(files['scene.sdf']).hexdigest())
        self.assertEqual(result['scenario_preset']['seed'], result['seeds']['scenario'])
        self.scene.write_text('<sdf tampered="yes"/>')
        with self.assertRaisesRegex(ManifestError, 'scene hash'):
            self.build(scenario_preset_report_path=preset_report)
        self.scene.write_bytes(files['scene.sdf'])
        with self.assertRaisesRegex(ManifestError, 'seed'):
            self.build(seed=1, scenario_preset_report_path=preset_report)

    def test_legacy_manifest_without_preset_identity_remains_valid(self):
        legacy = self.build()
        self.assertNotIn('scenario_preset', legacy)
        self.assertIsNone(_scenario_launch_env(legacy, None))

    def test_launch_preflight_requires_and_checks_exact_preset_scene(self):
        files, report = build_preset(MANIFEST.read_bytes(), LAYOUT, 0)
        self.scene.write_bytes(files['scene.sdf'])
        report_path = self.root / 'preset-report.json'
        report_path.write_text(json.dumps(report))
        manifest = self.build(scenario_preset_report_path=report_path)
        with self.assertRaisesRegex(ValueError, 'requires its generated scene'):
            _scenario_launch_env(manifest, None)
        self.assertEqual(_scenario_launch_env(manifest, self.scene),
                         {'PX4_GZ_WORLD': 'world', 'GZ_SIM_RESOURCE_PATH': str(self.root.resolve())})
        self.scene.write_text('<sdf tampered="yes"/>')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            _scenario_launch_env(manifest, self.scene)


if __name__ == '__main__':
    unittest.main()
