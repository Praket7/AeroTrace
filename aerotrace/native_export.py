"""Export a finalized native recording as a deterministic replay bundle."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile
import ctypes
import errno
import sys

from aerotrace.bundle import BundleError, _path
from aerotrace.recording_lifecycle import inspect
from aerotrace.run_manifest import ManifestError, validate_manifest, verify_run_manifest
from aerotrace.telemetry_stream import validate_record
from aerotrace.native_preparation import paired_gazebo_clock, PreparationError


_KNOWN_LEGACY_SIMULATION_CLOCKS = {
    "Gazebo simulation time, nanoseconds since simulation start": "gazebo_sim_time_ns",
}


def _simulation_clock(manifest):
    clock = manifest.get("clock", {})
    identity = clock.get("simulation_clock_id")
    if identity is not None:
        return identity if identity == "gazebo_sim_time_ns" else None
    return _KNOWN_LEGACY_SIMULATION_CLOCKS.get(clock.get("simulation"))


def _canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode()


def _verified_clock_mapping(evidence):
    """Fit only the explicit, provenance-bearing acquisition pairs in evidence."""
    if not isinstance(evidence, dict) or not evidence.get("clock_pairs"):
        return None
    mapping = paired_gazebo_clock(evidence)
    rows = evidence["clock_pairs"]
    return {"status": "verified_conditional", "source_clock": mapping["source_clock"],
        "target_clock": "gazebo_sim_time_ns", "source_unit": "ns", "target_unit": "ns",
        "model": "affine", "slope": mapping["slope"], "offset_ns": mapping["offset_ns"],
        "drift_ppm": (mapping["slope"] - 1) * 1_000_000,
        "uncertainty_bound_ns": mapping["uncertainty_ns"],
        "uncertainty_semantics": mapping["uncertainty_semantics"],
        "valid_source_interval_ns": [rows[0]["source_ns"], rows[-1]["source_ns"]],
        "pair_count": mapping["sample_count"], "max_residual_ns": mapping["max_residual_ns"],
        "pairing_method": evidence["pairing_method"],
        "anchors": [{"event_id": row["pair_id"], "source_ns": row["source_ns"],
                     "sim_time_ns": row["sim_time_ns"], "uncertainty_ns": row["uncertainty_ns"],
                     "provenance": row["provenance"]} for row in rows]}


def _publish_no_replace(source, target):
    """Atomically publish a directory without replacing any existing entry."""
    libc = ctypes.CDLL(None, use_errno=True)
    if sys.platform == "darwin" and hasattr(libc, "renamex_np"):
        result = libc.renamex_np(os.fsencode(source), os.fsencode(target), 0x00000004)
    elif sys.platform.startswith("linux") and hasattr(libc, "renameat2"):
        result = libc.renameat2(-100, os.fsencode(source), -100, os.fsencode(target), 1)
    else:
        raise BundleError("atomic no-replace directory publication is unsupported on this platform")
    if result != 0:
        error = ctypes.get_errno()
        if error == errno.EEXIST:
            raise FileExistsError(target)
        raise OSError(error, os.strerror(error), target)


def _read_events(root, limit):
    path = root / "events.jsonl"
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode):
        raise BundleError("events.jsonl is not a regular file")
    if info.st_size > limit:
        raise BundleError("events.jsonl exceeds export byte limit")
    data = path.read_bytes()
    rows = []
    for number, line in enumerate(data.splitlines(keepends=True), 1):
        if not line.endswith(b"\n"):
            raise BundleError(f"events.jsonl line {number} is incomplete")
        try:
            row = json.loads(line)
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise BundleError(f"events.jsonl line {number} is invalid JSON") from exc
        if not isinstance(row, dict) or row.get("kind") not in ("camera", "telemetry", "policy"):
            raise BundleError(f"events.jsonl line {number} has unsupported event kind")
        rows.append(row)
    return rows


def export_native_recording(recording, output, *, max_bytes=64 * 1024 * 1024):
    """Export a complete, verified recording. Output must not already exist."""
    if type(max_bytes) is not int or max_bytes < 1:
        raise ValueError("max_bytes must be a positive integer")
    root, output = Path(recording), Path(output)
    if inspect(root).get("status") != "complete":
        raise BundleError("recording is not finalized complete")
    manifest_path = root / "manifest.json"
    if not stat.S_ISREG(manifest_path.lstat().st_mode):
        raise BundleError("manifest.json is not a regular file")
    try:
        manifest = verify_run_manifest(manifest_path)
    except (ManifestError, OSError, TypeError, AttributeError, KeyError) as exc:
        raise BundleError(f"native manifest verification failed: {exc}") from exc
    validate_manifest(manifest)
    simulation_clock = _simulation_clock(manifest)
    if simulation_clock is None:
        raise BundleError("manifest has no recognized machine-readable simulation clock identity")
    remaining = max_bytes
    manifest_bytes = manifest_path.read_bytes()
    remaining -= len(manifest_bytes)
    if remaining < 0:
        raise BundleError("recording exceeds export byte limit")
    rows = _read_events(root, remaining)
    artifacts = {"manifest.json": manifest_bytes,
                 "native-source-manifest.json": manifest_bytes}
    camera_entries = []
    telemetry_records = []
    native_telemetry = []
    policy_events = []
    evidence_path = root / "native-mission-evidence.json"
    try:
        evidence_data = None
        if evidence_path.exists():
            evidence_info = evidence_path.lstat()
            if not stat.S_ISREG(evidence_info.st_mode):
                raise BundleError("mission evidence is not a regular file")
            if evidence_info.st_size > remaining:
                raise BundleError("mission evidence exceeds export byte limit")
            evidence_data = json.loads(evidence_path.read_bytes())
        clock_mapping = _verified_clock_mapping(evidence_data)
    except BundleError:
        raise
    except (UnicodeError, json.JSONDecodeError, KeyError, TypeError, ValueError, PreparationError) as exc:
        raise BundleError(f"native clock mapping evidence is invalid: {exc}") from exc
    for number, row in enumerate(rows, 1):
        kind = row["kind"]
        if kind == "camera":
            source_clock = row.get("source_clock")
            time_ns = row.get("source_time_ns")
            if source_clock != simulation_clock:
                raise BundleError(f"camera event {number} clock {source_clock!r} does not match simulation clock {simulation_clock!r}")
            if type(time_ns) is not int or time_ns < 0:
                raise BundleError(f"camera event {number} has invalid source timestamp")
            rel = row.get("artifact")
            try:
                parts = _path(rel)
            except BundleError as exc:
                raise BundleError(f"camera event {number} has unsafe artifact path") from exc
            source = root.joinpath(*parts)
            info = source.lstat()
            if not stat.S_ISREG(info.st_mode):
                raise BundleError(f"camera event {number} artifact is not a regular file")
            if info.st_size > remaining:
                raise BundleError(f"camera event {number} artifact exceeds export byte limit")
            data = source.read_bytes()
            if len(data) > remaining or hashlib.sha256(data).hexdigest() != row.get("sha256"):
                raise BundleError(f"camera event {number} artifact exceeds limit or hash mismatch")
            remaining -= len(data)
            target = f"camera/{row['sha256']}.bin"
            artifacts[target] = data
            camera_entries.append({"path": target, "clock": source_clock,
                                   "source_time_ns": time_ns, "encoding": row.get("encoding"),
                                   "width_px": row.get("width_px"), "height_px": row.get("height_px"),
                                   "step_bytes": row.get("step_bytes"),
                                   "frame_id": row.get("frame_id"), "sha256": row["sha256"]})
        elif kind == "telemetry":
            clock = row.get("source_clock")
            if type(row.get("source_time_ms")) is not int or row["source_time_ms"] < 0:
                raise BundleError(f"telemetry event {number} has invalid source timestamp")
            if not isinstance(row.get("position_m"), list) or not isinstance(row.get("velocity_m_s"), list):
                raise BundleError(f"telemetry event {number} lacks recorded position or velocity")
            source_ns = row["source_time_ms"] * 1_000_000
            mapped_ns = None
            if clock == simulation_clock:
                mapped_ns = source_ns
                mapping_status = {"status": "identity", "clock": simulation_clock, "value_ns": mapped_ns}
            elif (clock_mapping and clock == clock_mapping["source_clock"] and
                  clock_mapping["valid_source_interval_ns"][0] <= source_ns <= clock_mapping["valid_source_interval_ns"][1]):
                mapped_ns = round(clock_mapping["slope"] * source_ns + clock_mapping["offset_ns"])
                mapping_status = {"status": "verified_conditional", "clock": "gazebo_sim_time_ns",
                    "value_ns": mapped_ns, "uncertainty_bound_ns": clock_mapping["uncertainty_bound_ns"]}
            else:
                mapping_status = {"status": "unavailable", "excluded_from_simulation_seeks": True,
                    "reason": "no verified mapping covers this source timestamp"}
            native_telemetry.append({**row, "simulation_time_mapping": mapping_status})
            if mapped_ns is None:
                continue
            telemetry_records.append({"schema_version": 1, "kind": "pose",
                "source_time": {"value": mapped_ns, "unit": "ns", "clock": simulation_clock},
                "arrival_utc": row.get("arrival_utc"), "source": row.get("provenance", "native_recorder"),
                "frame": row.get("frame", "NED"), "body_frame": "body FRD",
                "orientation_convention": "native telemetry orientation convention",
                "measurements": {"position": {"unit": "m", "value": row["position_m"]},
                                 "velocity": {"unit": "m/s", "value": row["velocity_m_s"]}}})
        else:
            policy_events.append(row)
    if not camera_entries:
        raise BundleError("recording has no camera frames")
    for record in telemetry_records:
        validate_record(record)
    # The legacy replay manifest has one camera slot; retain the full ordered camera index as an artifact.
    artifacts["camera-index.json"] = _canonical(camera_entries)
    artifacts["telemetry.jsonl"] = b"".join(_canonical(r) for r in telemetry_records)
    artifacts["native-telemetry.jsonl"] = b"".join(_canonical(r) for r in native_telemetry)
    if clock_mapping is not None:
        artifacts["clock-mapping.json"] = _canonical(clock_mapping)
    manifest = dict(manifest, artifacts={**manifest.get("artifacts", {}), "telemetry": "telemetry.jsonl"})
    artifacts["manifest.json"] = _canonical(manifest)
    if policy_events:
        artifacts["policy-events.jsonl"] = b"".join(_canonical(r) for r in policy_events)
    evidence = root / "native-mission-evidence.json"
    if evidence.exists():
        info = evidence.lstat()
        if not stat.S_ISREG(info.st_mode):
            raise BundleError("mission evidence is not a regular file")
        if info.st_size > remaining:
            raise BundleError("mission evidence exceeds export byte limit")
        data = evidence.read_bytes()
        if len(data) > remaining:
            raise BundleError("mission evidence exceeds export byte limit")
        try:
            json.loads(data)
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise BundleError("mission evidence is corrupt") from exc
        artifacts["native-mission-evidence.json"] = data
        remaining -= len(data)
    if sum(map(len, artifacts.values())) > max_bytes:
        raise BundleError("recording exceeds export byte limit")
    inventory = {"schema_version": 1, "artifacts": [
        {"path": name, "sha256": hashlib.sha256(data).hexdigest()}
        for name, data in sorted(artifacts.items())]}
    if sum(map(len, artifacts.values())) + len(_canonical(inventory)) > max_bytes:
        raise BundleError("exported bundle exceeds byte limit")
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(output)
    stage = Path(tempfile.mkdtemp(prefix=f".{output.name}.", dir=output.parent))
    try:
        for name, data in artifacts.items():
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        (stage / "bundle.json").write_bytes(_canonical(inventory))
        _publish_no_replace(stage, output)
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise
    return output
