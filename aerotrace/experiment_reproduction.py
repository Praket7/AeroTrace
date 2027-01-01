"""Reproduce a command from a versioned, digest-pinned experiment manifest."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

from aerotrace.run_manifest import ManifestError


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def validate_reproduction(manifest, root):
    if not isinstance(manifest, dict) or set(manifest) != {"schema_version", "command", "seed", "fixed_config", "inputs"}:
        raise ManifestError("reproduction manifest must declare schema_version, command, seed, fixed_config and inputs")
    if type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1:
        raise ManifestError("unsupported reproduction manifest version")
    if type(manifest["seed"]) is not int or manifest["seed"] < 0:
        raise ManifestError("seed must be a nonnegative integer")
    command, config, inputs = manifest["command"], manifest["fixed_config"], manifest["inputs"]
    if not isinstance(command, list) or not command or not all(isinstance(x, str) and x for x in command):
        raise ManifestError("command must be a nonempty argument list")
    if not isinstance(config, dict) or not config:
        raise ManifestError("fixed_config must be a nonempty object")
    if not isinstance(inputs, dict) or not inputs:
        raise ManifestError("inputs must map relative paths to SHA-256 digests")
    pinned = {}
    base = Path(root).resolve()
    for name, digest in inputs.items():
        if not isinstance(name, str) or not name or Path(name).is_absolute():
            raise ManifestError("input paths must be relative")
        path = (base / name).resolve()
        if not path.is_relative_to(base):
            raise ManifestError(f"input escapes manifest root: {name}")
        if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ManifestError(f"invalid SHA-256 for input: {name}")
        actual = _sha256(path.read_bytes())
        if actual != digest:
            raise ManifestError(f"pinned input digest mismatch: {name}")
        pinned[name] = actual
    return pinned


def reproduce(manifest_path, output_dir):
    manifest_path = Path(manifest_path).resolve()
    raw = manifest_path.read_bytes()
    manifest = json.loads(raw)
    root = manifest_path.parent
    pinned = validate_reproduction(manifest, root)
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=False)
    config_bytes = _canonical(manifest["fixed_config"])
    env = os.environ.copy()
    env.update({"AEROTRACE_SEED": str(manifest["seed"]),
                "AEROTRACE_FIXED_CONFIG_JSON": config_bytes.decode(),
                "AEROTRACE_FIXED_CONFIG_SHA256": _sha256(config_bytes)})
    completed = subprocess.run(manifest["command"], cwd=root, env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
    result = completed.stdout
    (output / "stdout.log").write_bytes(result)
    report = {"schema_version": 1, "evidence_type": "experiment_reproduction",
              "source_manifest": str(manifest_path.name), "source_manifest_sha256": _sha256(raw),
              "pinned_inputs": pinned, "command": manifest["command"], "seed": manifest["seed"],
              "fixed_config": manifest["fixed_config"], "fixed_config_sha256": _sha256(config_bytes),
              "returncode": completed.returncode, "stdout_sha256": _sha256(result)}
    (output / "reproduction.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report
