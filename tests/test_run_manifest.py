import copy
import json
import tempfile
import unittest
from pathlib import Path

from aerotrace.run_manifest import ManifestError, migrate_manifest, policy_metadata, scene_sha256, validate_manifest, verify_run_manifest, write_manifest


def example():
    return {"schema_version": 1, "run_id": "synthetic-001", "code_revision": "fixture-revision",
            "versions": {"px4": "fixture", "gazebo": "fixture"},
            "scene": {"revision": "fixture", "sha256": "0" * 64, "rendering_settings": "fixture preset"},
            "policy": {"name": "fixture", "version": "1", "disclosure": {"inputs": ["camera"], "privileged_simulator_state": False}}, "seeds": {"scenario": 0},
            "clock": {"simulation": "nanoseconds since simulation start", "arrival": "UTC", "mapping": "unavailable"},
            "created_utc": "2027-01-01T00:00:00Z"}


class RunManifestTests(unittest.TestCase):
    def test_versioned_migration_is_idempotent_and_dry_run_is_pure(self):
        legacy = example()
        migrated, report = migrate_manifest(legacy)
        self.assertEqual(legacy["schema_version"], 1)
        self.assertEqual(migrated["schema_version"], 2)
        self.assertEqual(report["changes"], [{"field": "schema_version", "from": 1, "to": 2}])
        twice, second_report = migrate_manifest(migrated)
        self.assertEqual(twice, migrated)
        self.assertEqual(second_report["changes"], [])

    def test_migration_rejects_unknown_future_version(self):
        future = example()
        future["schema_version"] = 99
        with self.assertRaisesRegex(ManifestError, "unsupported.*99"):
            migrate_manifest(future)

    def test_write_round_trip_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "manifest.json"
            data = example()
            write_manifest(path, data)
            self.assertEqual(json.loads(path.read_text()), data)
            with self.assertRaises(FileExistsError):
                write_manifest(path, data)

    def test_required_fields(self):
        for parent, key in [(None, "run_id"), (None, "code_revision"), (None, "versions"),
                            ("versions", "px4"), ("versions", "gazebo"), (None, "scene"),
                            ("scene", "revision"), ("scene", "sha256"), ("scene", "rendering_settings"),
                            (None, "policy"), ("policy", "name"), ("policy", "version"),
                            (None, "seeds"), (None, "clock"), ("clock", "simulation"),
                            ("clock", "arrival"), ("clock", "mapping"), (None, "created_utc"),
                            (None, "schema_version")]:
            data = copy.deepcopy(example())
            del (data if parent is None else data[parent])[key]
            with self.subTest(parent=parent, key=key), self.assertRaises(ManifestError):
                validate_manifest(data)

    def test_invalid_values_and_no_file(self):
        for key, value in [("seeds", {"scenario": True}), ("created_utc", "2027-02-30T00:00:00Z"),
                           ("scene", {"revision": "x", "rendering_settings": "x", "sha256": "oops"}),
                           ("extra", float("nan"))]:
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "manifest.json"
                data = example()
                data[key] = value
                with self.subTest(key=key), self.assertRaises(ManifestError):
                    write_manifest(path, data)
                self.assertFalse(path.exists())

    def test_schema_version_requires_integer(self):
        for value in (1.0, True, "1"):
            data = example()
            data["schema_version"] = value
            with self.subTest(value=value), self.assertRaises(ManifestError):
                validate_manifest(data)

    def test_disclosure_recording_and_legacy_read(self):
        for privileged in (False, True):
            inputs = ["camera", "simulator_state"] if privileged else ["camera"]
            declaration = dict(version=1, name="fixture", model_version="v1", inputs=inputs,
                               update_rate_hz=10, dependencies=[], privileged_simulator_state=privileged)
            data = example()
            data["policy"] = policy_metadata(declaration)
            inputs.append("unexpected")
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "manifest.json"
                write_manifest(path, data)
                self.assertEqual(json.loads(path.read_text())["policy"], data["policy"])
        legacy = example()
        del legacy["policy"]["disclosure"]
        validate_manifest(legacy)
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(ManifestError):
            write_manifest(Path(directory) / "manifest.json", legacy)
        for disclosure in ({}, {"inputs": ["camera", "simulator_state"], "privileged_simulator_state": False},
                           {"inputs": ["camera"], "privileged_simulator_state": 1}):
            data = example()
            data["policy"]["disclosure"] = disclosure
            with self.subTest(disclosure=disclosure), self.assertRaises(ManifestError):
                validate_manifest(data)

    def test_scene_hash_is_of_exact_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scene"
            path.write_bytes(b"abc")
            self.assertEqual(scene_sha256(path), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
            original = scene_sha256(path)
            path.write_bytes(b"abc\n")
            self.assertNotEqual(scene_sha256(path), original)

    def test_run_provenance_resolves_and_detects_tampering(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / 'settings.json'
            config.write_bytes(b'{"exposure":"fixed"}')
            data = example()
            data['provenance'] = {
                'sources': [{'id': 'gazebo-sim', 'version': 'fixture-1'}],
                'configuration': {'camera': '640x480 RGB8'},
                'files': {'camera-config': {'path': 'settings.json', 'sha256': scene_sha256(config)}}}
            manifest = root / 'manifest.json'
            write_manifest(manifest, data)
            self.assertEqual(verify_run_manifest(manifest)['provenance'], data['provenance'])
            config.write_bytes(b'{"exposure":"changed"}')
            with self.assertRaisesRegex(ManifestError, 'hash mismatch'):
                verify_run_manifest(manifest)

    def test_run_provenance_rejects_missing_and_escaping_references(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            outside = root.parent / 'outside-at144'
            data = example()
            data['provenance'] = {'sources': [{'id': 'fixture', 'version': '1'}],
                                  'configuration': {}, 'files': {
                                      'escape': {'path': str(outside), 'sha256': '0' * 64}}}
            manifest = root / 'manifest.json'
            write_manifest(manifest, data)
            with self.assertRaisesRegex(ManifestError, 'escapes'):
                verify_run_manifest(manifest)
            data['provenance']['files']['missing'] = {'path': 'missing.bin', 'sha256': '0' * 64}
            data['provenance']['files'].pop('escape')
            manifest.unlink()
            write_manifest(manifest, data)
            with self.assertRaisesRegex(ManifestError, 'missing'):
                verify_run_manifest(manifest)


if __name__ == "__main__":
    unittest.main()
