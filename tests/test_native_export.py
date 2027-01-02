import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from aerotrace.bundle import BundleError, import_bundle
from aerotrace.bundle_replay import open_bundle_replay
from aerotrace.gazebo_camera import CameraFrame
from aerotrace.live_recorder import LiveRecorder
from aerotrace.native_export import export_native_recording
from test_run_manifest import example


class NativeExportTests(unittest.TestCase):
    def make_recording(self, root, *, clock="gazebo_sim_time_ns", telemetry_clock="px4_boot_ms", close=True):
        manifest = example()
        manifest["clock"]["simulation"] = "Gazebo simulation time, nanoseconds since simulation start"
        manifest["clock"]["simulation_clock_id"] = "gazebo_sim_time_ns"
        manifest["provenance"] = {"sources": [{"id": "native-fixture", "version": "1"}],
                                  "configuration": {}, "files": {}}
        recorder = LiveRecorder(root, manifest, "2027-01-01T00:00:01Z")
        frame = CameraFrame("/camera", 1, 2, 3, "rgb8", b"frame-one", 10, clock,
                            "2027-01-01T00:00:02Z", "native-camera", "cam-1")
        recorder.record_camera(frame)
        recorder.record_telemetry(SimpleNamespace(
            source_system=1, source_component=1, source_time_ms=3, source_clock=telemetry_clock,
            arrival_utc="2027-01-01T00:00:02Z", provenance="native-fixture",
            frame="px4_local_ned", position_m=(1.0, 2.0, 3.0), velocity_m_s=(0.1, 0.2, 0.3)))
        recorder.record_policy(timestamp_utc="2027-01-01T00:00:03Z",
                               request={"frame_id": "cam-1"}, response={"velocity": [0, 0, 0]})
        if close:
            recorder.close("2027-01-01T00:00:04Z")
            (recorder.path / "native-mission-evidence.json").write_text('{"status":"complete"}\n')
        else:
            recorder.queue.join()
        return recorder.path

    def test_export_import_and_seeks_keep_camera_bytes_and_metadata(self):
        with tempfile.TemporaryDirectory() as temp:
            recording = self.make_recording(temp)
            first = export_native_recording(recording, Path(temp) / "bundle-a")
            second = export_native_recording(recording, Path(temp) / "bundle-b")
            def snapshots(path):
                return {p.relative_to(path).as_posix(): p.read_bytes()
                        for p in path.rglob("*") if p.is_file()}
            self.assertEqual(snapshots(first), snapshots(second))
            manifest, artifacts = import_bundle(first)
            self.assertEqual(manifest["run_id"], "synthetic-001")
            frame = next(value for name, value in artifacts.items() if name.startswith("camera/"))
            self.assertEqual(frame, b"frame-one")
            self.assertEqual(hashlib.sha256(frame).hexdigest(),
                             json.loads(artifacts["camera-index.json"])[0]["sha256"])
            self.assertEqual(json.loads(artifacts["camera-index.json"])[0]["step_bytes"], 3)
            self.assertIn("policy-events.jsonl", artifacts)
            self.assertEqual(artifacts["native-source-manifest.json"],
                             (recording / "manifest.json").read_bytes())
            self.assertIn("native-mission-evidence.json", artifacts)
            _, index = open_bundle_replay(first)
            self.assertEqual([s.sim_time_ns for s in index.ordered()], [10])
            native_rows = [json.loads(line) for line in artifacts["native-telemetry.jsonl"].splitlines()]
            self.assertEqual(native_rows[0]["source_clock"], "px4_boot_ms")
            self.assertTrue(native_rows[0]["simulation_time_mapping"]["excluded_from_simulation_seeks"])
            self.assertEqual(index.between(0, 10)[0].stream, "camera")

    def test_exports_only_covered_same_event_clock_mapping(self):
        with tempfile.TemporaryDirectory() as temp:
            recording = self.make_recording(temp)
            evidence = {"evidence_type": "native_owned_sitl_observation",
                "clock_domain": "gazebo_sim_time_ns", "attitude_source": "PX4_ATTITUDE_QUATERNION",
                "paired_source_clock": "px4_boot_ms", "pairing_method": "synthetic same-event fixture",
                "clock_pairs": [{"pair_id": f"event-{i}", "source_clock": "px4_boot_ms",
                    "target_clock": "gazebo_sim_time_ns", "source_ns": i * 1_000_000,
                    "sim_time_ns": i * 1_000_000 + 7_000_000, "uncertainty_ns": 2_000,
                    "provenance": "constructed test pair"} for i in range(1, 6)]}
            (recording / "native-mission-evidence.json").write_text(json.dumps(evidence) + "\n")
            bundle = export_native_recording(recording, Path(temp) / "mapped")
            _, artifacts = import_bundle(bundle)
            mapping = json.loads(artifacts["clock-mapping.json"])
            row = json.loads(artifacts["native-telemetry.jsonl"].splitlines()[0])
            self.assertEqual(mapping["valid_source_interval_ns"], [1_000_000, 5_000_000])
            self.assertEqual(mapping["offset_ns"], 7_000_000)
            self.assertEqual(row["simulation_time_mapping"]["status"], "verified_conditional")
            self.assertEqual(row["simulation_time_mapping"]["value_ns"], 10_000_000)
            self.assertEqual(len(artifacts["telemetry.jsonl"].splitlines()), 1)

    def test_rejects_ambiguous_paired_clock_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            recording = self.make_recording(temp)
            evidence = {"evidence_type": "native_owned_sitl_observation",
                "clock_domain": "gazebo_sim_time_ns", "attitude_source": "PX4_ATTITUDE_QUATERNION",
                "paired_source_clock": "px4_boot_ms", "pairing_method": "arrival proximity",
                "clock_pairs": [{"pair_id": "x", "source_clock": "px4_boot_ms",
                    "target_clock": "gazebo_sim_time_ns", "source_ns": 3,
                    "sim_time_ns": 4, "uncertainty_ns": 1, "provenance": "arrival"}]}
            (recording / "native-mission-evidence.json").write_text(json.dumps(evidence) + "\n")
            with self.assertRaisesRegex(BundleError, "native clock mapping evidence is invalid"):
                export_native_recording(recording, Path(temp) / "mapped")

    def test_rejects_corrupt_camera_and_unsafe_path(self):
        with tempfile.TemporaryDirectory() as temp:
            recording = self.make_recording(temp)
            event_path = recording / "events.jsonl"
            rows = [json.loads(line) for line in event_path.read_text().splitlines()]
            (recording / rows[0]["artifact"]).write_bytes(b"bad")
            with self.assertRaisesRegex(BundleError, "hash mismatch"):
                export_native_recording(recording, Path(temp) / "out")
            rows[0]["artifact"] = "../escape"
            event_path.write_text("".join(json.dumps(row) + "\n" for row in rows))
            with self.assertRaises(BundleError):
                export_native_recording(recording, Path(temp) / "out")

    def test_rejects_interrupted_clock_mismatch_and_existing_output(self):
        with tempfile.TemporaryDirectory() as temp:
            interrupted = self.make_recording(temp, close=False)
            with self.assertRaisesRegex(BundleError, "not finalized"):
                export_native_recording(interrupted, Path(temp) / "out")
            second_root = Path(temp) / "second"
            second_root.mkdir()
            recording = self.make_recording(second_root, clock="unknown_camera_clock")
            with self.assertRaisesRegex(BundleError, "does not match"):
                export_native_recording(recording, Path(temp) / "clock-out")
            existing = Path(temp) / "exists"
            existing.mkdir()
            valid_root = Path(temp) / "valid"
            valid_root.mkdir()
            valid_recording = self.make_recording(valid_root)
            with self.assertRaises(FileExistsError):
                export_native_recording(valid_recording, existing)

    def test_rejects_unknown_manifest_clock_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            recording = self.make_recording(temp)
            manifest_path = recording / "manifest.json"
            manifest = json.loads(manifest_path.read_text())
            manifest["clock"]["simulation"] = "Gazebo-ish time in nanoseconds"
            manifest["clock"].pop("simulation_clock_id")
            # Re-sign fixture manifest using the project writer contract.
            manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
            with self.assertRaisesRegex(BundleError, "recognized machine-readable"):
                export_native_recording(recording, Path(temp) / "unknown-clock")


if __name__ == "__main__":
    unittest.main()
