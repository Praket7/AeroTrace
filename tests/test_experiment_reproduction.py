import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import subprocess

from aerotrace.experiment_reproduction import reproduce, validate_reproduction
from aerotrace.run_manifest import ManifestError


class ReproductionTests(unittest.TestCase):
    def setup_manifest(self, root):
        pinned = root / "input.json"
        pinned.write_text('{"value":7}\n')
        manifest = {"schema_version": 1, "command": ["adapter", "--run"], "seed": 7,
                    "fixed_config": {"rate_hz": 20, "scenario": "fixture"},
                    "inputs": {"input.json": hashlib.sha256(pinned.read_bytes()).hexdigest()}}
        path = root / "experiment-v1.json"
        path.write_text(json.dumps(manifest, sort_keys=True) + "\n")
        return path, manifest

    def test_reproduction_records_input_and_output_provenance_and_locked_config(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path, manifest = self.setup_manifest(root)
            output = root / "evidence"
            def run(command, **kwargs):
                self.assertEqual(command, manifest["command"])
                self.assertEqual(kwargs["env"]["AEROTRACE_SEED"], "7")
                config = json.dumps(manifest["fixed_config"], sort_keys=True, separators=(",", ":"))
                self.assertEqual(kwargs["env"]["AEROTRACE_FIXED_CONFIG_JSON"], config)
                self.assertEqual(kwargs["env"]["AEROTRACE_FIXED_CONFIG_SHA256"], hashlib.sha256(config.encode()).hexdigest())
                return subprocess.CompletedProcess(command, 0, b"synthetic-result\n")
            with patch("aerotrace.experiment_reproduction.subprocess.run", side_effect=run):
                report = reproduce(path, output)
            self.assertEqual(report["source_manifest_sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual(report["pinned_inputs"], manifest["inputs"])
            self.assertEqual(report["stdout_sha256"], hashlib.sha256(b"synthetic-result\n").hexdigest())
            self.assertEqual(json.loads((output / "reproduction.json").read_text()), report)

    def test_changed_input_and_unsupported_version_rejected_before_execution(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path, manifest = self.setup_manifest(root)
            (root / "input.json").write_text("changed")
            with self.assertRaisesRegex(ManifestError, "digest mismatch"):
                validate_reproduction(manifest, root)
            manifest["schema_version"] = 2
            with self.assertRaisesRegex(ManifestError, "version"):
                validate_reproduction(manifest, root)


if __name__ == "__main__":
    unittest.main()
