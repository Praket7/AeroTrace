"""Import a versioned directory bundle into verified, immutable byte snapshots."""
import hashlib
import json
import os
import re
import stat

from aerotrace.run_manifest import ManifestError, validate_manifest


class BundleError(ValueError):
    """The bundle is incomplete, unsafe or inconsistent."""


def _json(data, name):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise BundleError(f"{name}: duplicate JSON key {key}")
            result[key] = value
        return result
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=pairs,
                          parse_constant=lambda value: (_ for _ in ()).throw(BundleError(f"{name}: invalid JSON constant")))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise BundleError(f"{name}: invalid UTF-8 JSON") from exc


def _path(value):
    if (not isinstance(value, str) or not value or "\\" in value or
            any(part in ("", ".", "..") for part in value.split("/")) or
            any(ord(c) < 32 or ord(c) == 127 for c in value) or
            re.match(r"^[A-Za-z]:", value)):
        raise BundleError(f"unsafe artifact path: {value!r}")
    return value.split("/")


def _read(root_fd, path, limit):
    parts = _path(path)
    opened = []
    try:
        parent = root_fd
        for part in parts[:-1]:
            parent = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            opened.append(parent)
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        opened.append(fd)
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise BundleError(f"{path}: not a regular file")
        with os.fdopen(os.dup(fd), "rb") as source:
            data = source.read(limit + 1)
        if len(data) > limit:
            raise BundleError(f"{path}: size limit exceeded")
        return data
    except OSError as exc:
        raise BundleError(f"{path}: cannot safely read artifact: {exc.strerror}") from exc
    finally:
        for fd in reversed(opened):
            os.close(fd)


def import_bundle(directory, *, max_bytes=64 * 1024 * 1024):
    """Return (run manifest, artifact bytes) after validating the entire inventory.

    max_bytes bounds the combined inventory and artifact bytes held in memory.
    The bundle directory itself is supplied by the caller and must be trusted.
    """
    if type(max_bytes) is not int or max_bytes < 1:
        raise ValueError("max_bytes must be a positive integer")
    if not all(hasattr(os, flag) for flag in ("O_DIRECTORY", "O_NOFOLLOW", "O_NONBLOCK")) or os.open not in os.supports_dir_fd:
        raise BundleError("safe directory-relative import is unsupported on this platform")
    try:
        root = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError as exc:
        raise BundleError(f"cannot open bundle directory: {exc.strerror}") from exc
    try:
        inventory_bytes = _read(root, "bundle.json", max_bytes)
        inventory = _json(inventory_bytes, "bundle.json")
        if not isinstance(inventory, dict) or set(inventory) != {"schema_version", "artifacts"} or type(inventory["schema_version"]) is not int or inventory["schema_version"] != 1:
            raise BundleError("unsupported or invalid bundle schema")
        entries = inventory["artifacts"]
        if not isinstance(entries, list) or not entries:
            raise BundleError("artifacts must be a nonempty list")
        artifacts = {}
        remaining = max_bytes - len(inventory_bytes)
        for entry in entries:
            if not isinstance(entry, dict) or set(entry) != {"path", "sha256"}:
                raise BundleError("invalid artifact entry")
            path, digest = entry["path"], entry["sha256"]
            _path(path)
            if path == "bundle.json" or path in artifacts:
                raise BundleError(f"reserved or duplicate artifact path: {path}")
            if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise BundleError(f"{path}: invalid SHA-256 digest")
            data = _read(root, path, remaining)
            remaining -= len(data)
            if hashlib.sha256(data).hexdigest() != digest:
                raise BundleError(f"{path}: SHA-256 mismatch")
            artifacts[path] = data
        if "manifest.json" not in artifacts:
            raise BundleError("missing manifest.json artifact")
        manifest = _json(artifacts["manifest.json"], "manifest.json")
        try:
            validate_manifest(manifest)
        except ManifestError as exc:
            raise BundleError(f"manifest.json: {exc}") from exc
        return manifest, artifacts
    finally:
        os.close(root)
