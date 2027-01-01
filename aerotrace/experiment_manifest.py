"""Validate and persist a pair of simulated closed-loop run declarations."""
import json
from pathlib import Path

from aerotrace.run_manifest import ManifestError, validate_manifest, validate_policy_disclosure


def _json_value(value, name):
    if value is None or type(value) in (bool, int, str):
        return
    if type(value) is float:
        import math
        if math.isfinite(value):
            return
    elif type(value) is list:
        for item in value:
            _json_value(item, name)
        return
    elif type(value) is dict and all(isinstance(k, str) and k for k in value):
        for item in value.values():
            _json_value(item, name)
        return
    raise ManifestError(f"{name} must contain finite JSON values with nonempty string keys")


def _same(left, right):
    # JSON booleans are not numbers; require matching types throughout.
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(_same(left[k], right[k]) for k in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(_same(a, b) for a, b in zip(left, right))
    return left == right


def validate_experiment(manifest):
    """Reject unmatched settings and undeclared perturbation changes; return manifest."""
    _json_value(manifest, "experiment")
    if not isinstance(manifest, dict) or set(manifest) != {"schema_version", "baseline", "treatment", "changed_configuration"}:
        raise ManifestError("experiment must contain schema_version, baseline, treatment and changed_configuration")
    if type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1:
        raise ManifestError("experiment schema_version must be 1")
    for role in ("baseline", "treatment"):
        run = manifest[role]
        if not isinstance(run, dict) or set(run) != {"run_manifest", "initial_conditions", "settings", "perturbation", "timing", "nondeterminism"}:
            raise ManifestError(f"{role} has missing or unexpected fields")
        validate_manifest(run["run_manifest"])
        validate_policy_disclosure(run["run_manifest"]["policy"])
        initial = run["initial_conditions"]
        if not isinstance(initial, dict) or set(initial) != {"frame", "state", "units"}:
            raise ManifestError(f"{role}.initial_conditions must declare frame, state and units")
        for key in ("frame", "units"):
            if not isinstance(initial[key], str) or not initial[key].strip():
                raise ManifestError(f"{role}.initial_conditions.{key} must be a nonempty string")
        if not isinstance(initial["state"], dict) or not initial["state"]:
            raise ManifestError(f"{role}.initial_conditions.state must be a nonempty object")
        for key in ("settings", "perturbation"):
            if not isinstance(run[key], dict) or not run[key]:
                raise ManifestError(f"{role}.{key} must be a nonempty object")
        for key in ("timing", "nondeterminism"):
            if not isinstance(run[key], str) or not run[key].strip():
                raise ManifestError(f"{role}.{key} must be a nonempty description")
    baseline, treatment = manifest["baseline"], manifest["treatment"]
    if baseline["run_manifest"]["run_id"] == treatment["run_manifest"]["run_id"]:
        raise ManifestError("paired run IDs must differ")
    # All provenance, including future fields, is compared except identity and creation time.
    for key in set(baseline["run_manifest"]) | set(treatment["run_manifest"]):
        if key not in ("run_id", "created_utc") and (key not in baseline["run_manifest"] or key not in treatment["run_manifest"] or not _same(baseline["run_manifest"][key], treatment["run_manifest"][key])):
            raise ManifestError(f"run_manifest.{key} mismatch")
    for key in ("initial_conditions", "settings"):
        if not _same(baseline[key], treatment[key]):
            raise ManifestError(f"{key} mismatch")
    change = manifest["changed_configuration"]
    if not isinstance(change, dict) or set(change) != {"baseline", "treatment"} or not _same(change["baseline"], baseline["perturbation"]) or not _same(change["treatment"], treatment["perturbation"]):
        raise ManifestError("changed_configuration must exactly declare both perturbations")
    return manifest


def audit_comparability(manifest):
    """Report shared-condition mismatches and evidence gaps in a run pair.

    This is deliberately diagnostic: it does not certify runtime behavior or
    replace ``validate_experiment``. It can audit incomplete declarations.
    """
    issues = []
    missing = []
    if not isinstance(manifest, dict):
        return {"comparable": False, "mismatches": ["experiment"], "missing_evidence": ["pair declaration"]}
    arms = [manifest.get("baseline"), manifest.get("treatment")]
    labels = ("baseline", "treatment")
    for label, arm in zip(labels, arms):
        if not isinstance(arm, dict):
            missing.append(f"{label} run declaration")
            continue
        run = arm.get("run_manifest")
        settings = arm.get("settings")
        if not isinstance(run, dict):
            missing.append(f"{label} run manifest")
            continue
        scene = run.get("scene")
        if not isinstance(scene, dict) or not scene.get("revision") or not scene.get("sha256"):
            missing.append(f"{label} scene revision and content hash")
        if not isinstance(run.get("policy"), dict) or not run["policy"].get("name") or not run["policy"].get("version"):
            missing.append(f"{label} policy identity and version")
        if not isinstance(settings, dict) or not settings.get("vehicle"):
            missing.append(f"{label} vehicle identity/configuration")
        if not isinstance(settings, dict) or not settings.get("calibration"):
            missing.append(f"{label} camera calibration identity/provenance")
        if not isinstance(arm.get("outcome"), dict):
            missing.append(f"{label} recorded run outcome")
        if not isinstance(arm.get("artifacts"), dict) or not arm["artifacts"]:
            missing.append(f"{label} run artifact references")
    if all(isinstance(arm, dict) for arm in arms):
        paths = (
            ("run_manifest.scene", lambda a: a.get("run_manifest", {}).get("scene") if isinstance(a.get("run_manifest"), dict) else None),
            ("run_manifest.policy", lambda a: a.get("run_manifest", {}).get("policy") if isinstance(a.get("run_manifest"), dict) else None),
            ("settings.vehicle", lambda a: a.get("settings", {}).get("vehicle") if isinstance(a.get("settings"), dict) else None),
            ("settings.calibration", lambda a: a.get("settings", {}).get("calibration") if isinstance(a.get("settings"), dict) else None),
            ("initial_conditions", lambda a: a.get("initial_conditions")),
        )
        for name, get_value in paths:
            left, right = get_value(arms[0]), get_value(arms[1])
            if left is not None and right is not None and not _same(left, right):
                issues.append(name)
    return {"comparable": not issues and not missing, "mismatches": issues, "missing_evidence": missing}


def write_experiment(path, manifest):
    """Write validated UTF-8 JSON once; do not overwrite evidence."""
    validate_experiment(manifest)
    data = json.dumps(manifest, indent=2, sort_keys=True, allow_nan=False) + "\n"
    with Path(path).open("x", encoding="utf-8") as output:
        output.write(data)
