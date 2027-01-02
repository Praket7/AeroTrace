"""Validate and write explicit metadata for an AeroTrace run."""
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

from aerotrace.policy_adapter import privilege_disclosure


class ManifestError(ValueError):
    """Required run metadata is missing or invalid."""


CURRENT_SCHEMA_VERSION = 2
SUPPORTED_SCHEMA_VERSIONS = (1, 2)


def migrate_manifest(manifest):
    """Return a v2 copy plus an auditable report; v1 migration is idempotent."""
    if not isinstance(manifest, dict):
        raise ManifestError("manifest must be an object")
    version = manifest.get("schema_version")
    if type(version) is not int:
        raise ManifestError("schema_version must be an integer")
    if version not in SUPPORTED_SCHEMA_VERSIONS:
        raise ManifestError(f"unsupported run manifest schema_version: {version}")
    validate_manifest(manifest)
    migrated = dict(manifest)
    changes = []
    if version == 1:
        migrated["schema_version"] = CURRENT_SCHEMA_VERSION
        changes.append({"field": "schema_version", "from": 1, "to": 2})
    return migrated, {"source_schema_version": version,
                      "target_schema_version": CURRENT_SCHEMA_VERSION,
                      "changes": changes}


def scene_sha256(path):
    """Hash the exact scene file bytes, not its referenced assets."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validate_manifest(manifest):
    """Validate the v1 metadata contract; return the supplied manifest."""
    def obj(value, name):
        if not isinstance(value, dict):
            raise ManifestError(f"{name} must be an object")
        return value

    def string(value, name):
        if not isinstance(value, str) or not value.strip():
            raise ManifestError(f"{name} must be a nonempty string")

    root = obj(manifest, "manifest")
    if type(root.get("schema_version")) is not int or root["schema_version"] not in SUPPORTED_SCHEMA_VERSIONS:
        raise ManifestError(f"schema_version must be one of {SUPPORTED_SCHEMA_VERSIONS}")
    for key in ("run_id", "code_revision"):
        string(root.get(key), key)
    versions = obj(root.get("versions"), "versions")
    for key in ("px4", "gazebo"):
        string(versions.get(key), f"versions.{key}")
    scene = obj(root.get("scene"), "scene")
    for key in ("revision", "rendering_settings"):
        string(scene.get(key), f"scene.{key}")
    if not isinstance(scene.get("sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", scene["sha256"]):
        raise ManifestError("scene.sha256 must be a lowercase SHA-256 hex digest")
    policy = obj(root.get("policy"), "policy")
    for key in ("name", "version"):
        string(policy.get(key), f"policy.{key}")
    if "disclosure" in policy:
        validate_policy_disclosure(policy)
    seeds = obj(root.get("seeds"), "seeds")
    if not seeds:
        raise ManifestError("seeds must identify at least one random seed")
    for key, value in seeds.items():
        string(key, "seeds key")
        if isinstance(value, bool) or not isinstance(value, int):
            raise ManifestError(f"seeds.{key} must be an integer")
    if "scenario_preset" in root:
        scenario = obj(root["scenario_preset"], "scenario_preset")
        for key in ("layout", "generator_version"):
            string(scenario.get(key), f"scenario_preset.{key}")
        if type(scenario.get("seed")) is not int or scenario["seed"] != seeds.get("scenario"):
            raise ManifestError("scenario_preset.seed must match seeds.scenario")
        for key in ("source_manifest_sha256", "scene_sha256"):
            if not isinstance(scenario.get(key), str) or not re.fullmatch(r"[0-9a-f]{64}", scenario[key]):
                raise ManifestError(f"scenario_preset.{key} must be a lowercase SHA-256 digest")
        if scenario["scene_sha256"] != scene["sha256"]:
            raise ManifestError("scenario_preset.scene_sha256 must match scene.sha256")
        generated = scenario.get("generated_scene_sha256")
        expected_files = {"scene.json", "scene.sdf", "browser-scene.json"}
        if (not isinstance(generated, dict) or set(generated) != expected_files or
                any(not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
                    for value in generated.values()) or generated.get("scene.sdf") != scene["sha256"]):
            raise ManifestError("scenario_preset.generated_scene_sha256 is invalid or inconsistent")
    clock = obj(root.get("clock"), "clock")
    for key in ("simulation", "arrival", "mapping"):
        string(clock.get(key), f"clock.{key}")
    if "provenance" in root:
        provenance = obj(root["provenance"], "provenance")
        sources = provenance.get("sources")
        if not isinstance(sources, list) or not sources:
            raise ManifestError("provenance.sources must be a nonempty list")
        for index, source in enumerate(sources):
            source = obj(source, f"provenance.sources[{index}]")
            for key in ("id", "version"):
                string(source.get(key), f"provenance.sources[{index}].{key}")
        obj(provenance.get("configuration"), "provenance.configuration")
        files = obj(provenance.get("files"), "provenance.files")
        for name, reference in files.items():
            string(name, "provenance.files key")
            reference = obj(reference, f"provenance.files.{name}")
            string(reference.get("path"), f"provenance.files.{name}.path")
            if not isinstance(reference.get("sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", reference["sha256"]):
                raise ManifestError(f"provenance.files.{name}.sha256 must be a lowercase SHA-256 digest")
    timestamp = root.get("created_utc")
    if not isinstance(timestamp, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z", timestamp):
        raise ManifestError("created_utc must be a UTC timestamp ending in Z")
    try:
        datetime.fromisoformat(timestamp[:-1] + "+00:00")
    except ValueError as exc:
        raise ManifestError("created_utc is not a valid timestamp") from exc
    return manifest


def verify_run_manifest(path):
    """Validate declared file references and hashes; this detects edits but does not authenticate authorship."""
    path = Path(path)
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ManifestError("run manifest cannot be read as JSON") from exc
    validate_manifest(manifest)
    provenance = manifest.get("provenance")
    if provenance is None:
        raise ManifestError("run manifest has no file provenance")
    root = path.parent.resolve()
    for name, reference in provenance["files"].items():
        candidate = (root / reference["path"]).resolve()
        if candidate == root or root not in candidate.parents:
            raise ManifestError(f"provenance file escapes run directory: {name}")
        try:
            digest = scene_sha256(candidate)
        except OSError as exc:
            raise ManifestError(f"provenance file is missing: {name}") from exc
        if digest != reference["sha256"]:
            raise ManifestError(f"provenance file hash mismatch: {name}")
    events = root / "events.jsonl"
    if events.exists():
        try:
            with events.open(encoding="utf-8") as stream:
                for line_number, line in enumerate(stream, 1):
                    event = json.loads(line)
                    if event.get("kind") != "camera":
                        continue
                    artifact = event.get("artifact")
                    digest = event.get("sha256")
                    if not isinstance(artifact, str) or not isinstance(digest, str):
                        raise ManifestError(f"camera event {line_number} has no artifact reference or hash")
                    candidate = (root / artifact).resolve()
                    if root not in candidate.parents:
                        raise ManifestError(f"camera event {line_number} escapes run directory")
                    try:
                        actual = scene_sha256(candidate)
                    except OSError as exc:
                        raise ManifestError(f"camera event {line_number} artifact is missing") from exc
                    if actual != digest:
                        raise ManifestError(f"camera event {line_number} artifact hash mismatch")
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ManifestError("events.jsonl cannot be verified") from exc
    return manifest


def validate_policy_disclosure(policy):
    disclosure = policy.get("disclosure")
    if not isinstance(disclosure, dict) or set(disclosure) != {"inputs", "privileged_simulator_state"}:
        raise ManifestError("policy.disclosure must declare inputs and privileged_simulator_state")
    privileged = disclosure["privileged_simulator_state"]
    if type(privileged) is not bool:
        raise ManifestError("policy.disclosure.privileged_simulator_state must be boolean")
    expected = ["camera", "simulator_state"] if privileged else ["camera"]
    if disclosure["inputs"] != expected:
        raise ManifestError("policy.disclosure inputs must match declared privileges")


def policy_metadata(manifest):
    """Build run metadata from the same policy declaration used by the adapter."""
    disclosure = privilege_disclosure(manifest)
    return {"name": manifest["name"], "version": manifest["model_version"],
            "disclosure": disclosure}


def write_manifest(path, manifest):
    """Validate before creating a new UTF-8 JSON manifest; never overwrite one."""
    validate_manifest(manifest)
    validate_policy_disclosure(manifest["policy"])
    try:
        data = json.dumps(manifest, indent=2, sort_keys=True, allow_nan=False) + "\n"
    except (TypeError, ValueError) as exc:
        raise ManifestError("manifest must contain finite JSON values") from exc
    with Path(path).open("x", encoding="utf-8") as output:
        output.write(data)
