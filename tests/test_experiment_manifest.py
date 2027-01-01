import copy
import json
import tempfile
import unittest
from pathlib import Path

from aerotrace.experiment_manifest import audit_comparability, validate_experiment, write_experiment
from aerotrace.run_manifest import ManifestError
from test_run_manifest import example


def fixture():
    run = {"run_manifest": example(), "initial_conditions": {"frame": "world ENU", "state": {"position": [0, 0, 1]}, "units": "position: m"}, "settings": {"vehicle": "synthetic", "camera_hz": 10}, "perturbation": {"delay_ns": 0}, "timing": "synthetic simulation ns", "nondeterminism": "not measured"}
    other = copy.deepcopy(run)
    other["run_manifest"]["run_id"] = "synthetic-002"
    other["perturbation"]["delay_ns"] = 10
    return {"schema_version": 1, "baseline": run, "treatment": other, "changed_configuration": {"baseline": {"delay_ns": 0}, "treatment": {"delay_ns": 10}}}


class ExperimentTests(unittest.TestCase):
    def test_comparability_audit_surfaces_mismatches_and_evidence_gaps(self):
        data = fixture()
        audit = audit_comparability(data)
        self.assertFalse(audit["comparable"])
        self.assertEqual(audit["mismatches"], [])
        self.assertIn("baseline camera calibration identity/provenance", audit["missing_evidence"])
        self.assertIn("treatment recorded run outcome", audit["missing_evidence"])
        del data["baseline"]["settings"]["vehicle"]
        self.assertIn("baseline vehicle identity/configuration", audit_comparability(data)["missing_evidence"])
        data["treatment"]["settings"].update(vehicle={"model": "other"}, calibration={"id": "cal-1"})
        data["baseline"]["settings"].update(vehicle={"model": "x500"}, calibration={"id": "cal-1"})
        data["baseline"].update(outcome={"status": "ok"}, artifacts={"trace": "a.jsonl"})
        data["treatment"].update(outcome={"status": "ok"}, artifacts={"trace": "b.jsonl"})
        self.assertEqual(audit_comparability(data)["mismatches"], ["settings.vehicle"])

    def test_round_trip_and_repeat(self):
        data = fixture()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pair.json"
            write_experiment(path, data)
            self.assertEqual(json.loads(path.read_text()), data)
            with self.assertRaises(FileExistsError):
                write_experiment(path, data)
        data["treatment"]["perturbation"] = {"delay_ns": 0}
        data["changed_configuration"]["treatment"] = {"delay_ns": 0}
        validate_experiment(data)

    def test_mismatches_rejected(self):
        mutations = [lambda d: d["treatment"]["run_manifest"]["seeds"].update(scenario=1),
                     lambda d: d["treatment"]["run_manifest"]["scene"].update(revision="other"),
                     lambda d: d["treatment"]["run_manifest"]["policy"].update(version="other"),
                     lambda d: d["treatment"]["initial_conditions"]["state"].update(position=[0, 0, 2]),
                     lambda d: d["treatment"]["settings"].update(camera_hz=11),
                     lambda d: d["treatment"]["settings"].update(camera_hz=True),
                     lambda d: d["treatment"]["perturbation"].update(delay_ns=20),
                     lambda d: d["treatment"]["run_manifest"].update(run_id="synthetic-001"),
                     lambda d: d["treatment"].update(unexpected="x"),
                     lambda d: d["baseline"].update(timing=""),
                     lambda d: d["baseline"]["initial_conditions"].update(state={}),
                     lambda d: d["baseline"]["settings"].update(x=float("nan"))]
        for mutate in mutations:
            data = fixture()
            mutate(data)
            with self.subTest(mutation=mutate), self.assertRaises(ManifestError):
                validate_experiment(data)


if __name__ == "__main__":
    unittest.main()
