import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from aerotrace.bundle import BundleError, import_bundle, replay_bundle
from test_run_manifest import example


class BundleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.files = {"manifest.json": json.dumps(example()).encode(), "frames/frame.bin": b"synthetic frame"}
        for path, data in self.files.items():
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        self.entries = [{"path": path, "sha256": hashlib.sha256(data).hexdigest()} for path, data in self.files.items()]
        self.write_inventory()

    def write_inventory(self, version=1):
        (self.root / "bundle.json").write_text(json.dumps({"schema_version": version, "artifacts": self.entries}))

    def test_import_and_snapshot(self):
        manifest, artifacts = import_bundle(self.root)
        self.assertEqual(manifest, example())
        (self.root / "frames/frame.bin").write_bytes(b"changed")
        self.assertEqual(artifacts["frames/frame.bin"], b"synthetic frame")
        with self.assertRaisesRegex(BundleError, "mismatch"):
            import_bundle(self.root)

    def test_missing_and_bad_versions(self):
        (self.root / "frames/frame.bin").unlink()
        with self.assertRaises(BundleError): import_bundle(self.root)
        self.write_inventory(2)
        with self.assertRaisesRegex(BundleError, "schema"): import_bundle(self.root)
        self.files["manifest.json"] = json.dumps({**example(), "schema_version": 99}).encode()
        (self.root / "manifest.json").write_bytes(self.files["manifest.json"])
        self.entries = [{"path": "manifest.json", "sha256": hashlib.sha256(self.files["manifest.json"]).hexdigest()}]
        self.write_inventory()
        with self.assertRaisesRegex(BundleError, "schema_version"): import_bundle(self.root)

    def test_unsafe_paths_and_duplicates(self):
        for path in ("../secret", "/etc/passwd", "a/../b", "a//b", "a\\b", "C:/secret", "./file", "bundle.json"):
            with self.subTest(path=path):
                self.entries.append({"path": path, "sha256": "0" * 64})
                self.write_inventory()
                with self.assertRaises(BundleError): import_bundle(self.root)
                self.entries.pop()
        self.entries.append(self.entries[0])
        self.write_inventory()
        with self.assertRaisesRegex(BundleError, "duplicate"): import_bundle(self.root)

    def test_symlinks_and_nonregular_files(self):
        target = self.root / "frames/frame.bin"
        target.unlink()
        target.symlink_to(self.root / "manifest.json")
        with self.assertRaises(BundleError): import_bundle(self.root)
        target.unlink()
        (self.root / "frames").rmdir()
        (self.root / "frames").symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(BundleError): import_bundle(self.root)

    def test_invalid_inventory_and_limits(self):
        (self.root / "bundle.json").write_text('{"schema_version":1,"schema_version":1,"artifacts":[]}')
        with self.assertRaisesRegex(BundleError, "duplicate"): import_bundle(self.root)
        self.write_inventory()
        with self.assertRaisesRegex(BundleError, "size limit"): import_bundle(self.root, max_bytes=30)
        self.entries[0]["sha256"] = "invalid"
        self.write_inventory()
        with self.assertRaisesRegex(BundleError, "digest"): import_bundle(self.root)

    def test_missing_manifest_entry(self):
        self.entries = self.entries[1:]
        self.write_inventory()
        with self.assertRaisesRegex(BundleError, "missing manifest"): import_bundle(self.root)

    def test_replay_reports_truncated_stream_and_preserves_verified_artifacts(self):
        telemetry = b'{"schema_version":1,"kind":"event"'  # no terminating newline
        self.files["telemetry.jsonl"] = telemetry
        (self.root / "telemetry.jsonl").write_bytes(telemetry)
        manifest = example()
        manifest["artifacts"] = {"telemetry": "telemetry.jsonl"}
        encoded = json.dumps(manifest).encode()
        self.files["manifest.json"] = encoded
        (self.root / "manifest.json").write_bytes(encoded)
        self.entries = [{"path": path, "sha256": hashlib.sha256(data).hexdigest()}
                        for path, data in self.files.items()]
        self.write_inventory()
        result = replay_bundle(self.root)
        self.assertIn("incomplete line", result["errors"]["telemetry"])
        self.assertIn("frames/frame.bin", result["artifacts"])
        self.assertEqual(result["records"], [])

    def test_replay_reports_missing_or_mismatched_events_without_dropping_camera(self):
        manifest = example()
        manifest["artifacts"] = {"telemetry": "events.jsonl"}
        encoded = json.dumps(manifest).encode()
        (self.root / "manifest.json").write_bytes(encoded)
        camera = self.files["frames/frame.bin"]
        self.entries = [{"path": "manifest.json", "sha256": hashlib.sha256(encoded).hexdigest()},
                        {"path": "frames/frame.bin", "sha256": hashlib.sha256(camera).hexdigest()},
                        {"path": "events.jsonl", "sha256": "0" * 64}]
        self.write_inventory()
        result = replay_bundle(self.root)
        self.assertIn("cannot safely read", result["errors"]["telemetry"])
        self.assertEqual(result["artifacts"]["frames/frame.bin"], camera)

    def test_replay_preserves_manifest_and_camera_when_later_artifact_exceeds_budget(self):
        manifest = example()
        manifest["artifacts"] = {"telemetry": "events.jsonl"}
        encoded = json.dumps(manifest).encode()
        camera = self.files["frames/frame.bin"]
        telemetry = b"x" * 100
        (self.root / "manifest.json").write_bytes(encoded)
        (self.root / "events.jsonl").write_bytes(telemetry)
        self.entries = [
            {"path": "frames/frame.bin", "sha256": hashlib.sha256(camera).hexdigest()},
            {"path": "events.jsonl", "sha256": hashlib.sha256(telemetry).hexdigest()},
            {"path": "manifest.json", "sha256": hashlib.sha256(encoded).hexdigest()},
        ]
        self.write_inventory()
        limit = len((self.root / "bundle.json").read_bytes()) + len(encoded) + len(camera) + 10
        result = replay_bundle(self.root, max_bytes=limit)
        self.assertIn("manifest.json", result["artifacts"])
        self.assertEqual(result["artifacts"]["frames/frame.bin"], camera)
        self.assertIn("size limit exceeded", result["errors"]["events.jsonl"])
        (self.root / "events.jsonl").write_bytes(b"event bytes")
        result = replay_bundle(self.root)
        self.assertIn("SHA-256 mismatch", result["errors"]["telemetry"])
        self.assertEqual(result["artifacts"]["frames/frame.bin"], camera)
