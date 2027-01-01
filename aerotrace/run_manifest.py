"""Validate and write explicit metadata for an AeroTrace run."""
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path


class ManifestError(ValueError):
    """Required run metadata is missing or invalid."""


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
    if root.get("schema_version") != 1 or isinstance(root.get("schema_version"), bool):
        raise ManifestError("schema_version must be 1")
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
    seeds = obj(root.get("seeds"), "seeds")
    if not seeds:
        raise ManifestError("seeds must identify at least one random seed")
    for key, value in seeds.items():
        string(key, "seeds key")
        if isinstance(value, bool) or not isinstance(value, int):
            raise ManifestError(f"seeds.{key} must be an integer")
    clock = obj(root.get("clock"), "clock")
    for key in ("simulation", "arrival", "mapping"):
        string(clock.get(key), f"clock.{key}")
    timestamp = root.get("created_utc")
    if not isinstance(timestamp, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z", timestamp):
        raise ManifestError("created_utc must be a UTC timestamp ending in Z")
    try:
        datetime.fromisoformat(timestamp[:-1] + "+00:00")
    except ValueError as exc:
        raise ManifestError("created_utc is not a valid timestamp") from exc
    return manifest


def write_manifest(path, manifest):
    """Validate before creating a new UTF-8 JSON manifest; never overwrite one."""
    validate_manifest(manifest)
    try:
        data = json.dumps(manifest, indent=2, sort_keys=True, allow_nan=False) + "\n"
    except (TypeError, ValueError) as exc:
        raise ManifestError("manifest must contain finite JSON values") from exc
    with Path(path).open("x", encoding="utf-8") as output:
        output.write(data)
