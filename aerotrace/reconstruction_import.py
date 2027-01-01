"""Validate declared reconstruction evidence before a caller imports an asset."""
import hashlib
import json
import math
from pathlib import Path, PurePosixPath


class ReconstructionError(ValueError):
    """The declared import boundary is not satisfied."""


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ReconstructionError(f"{name} must be a nonempty string")


def _number(value, name, minimum=0):
    if type(value) not in (int, float) or not math.isfinite(value) or value < minimum:
        raise ReconstructionError(f"{name} must be finite and >= {minimum}")
    return value


def validate_reconstruction(manifest, root):
    """Check declarations and asset bytes; return scale and coverage results.

    This checks supplied evidence, not the truth of the evidence or mesh contents.
    """
    try:
        if type(manifest) is not dict or type(manifest['schema_version']) is not int or manifest['schema_version'] != 1:
            raise ReconstructionError('unsupported schema version')
        for key in ('description', 'capture_authorization', 'redistribution_permission', 'license', 'source_url', 'camera_calibration', 'reconstruction_version', 'privacy_review', 'collision_geometry', 'held_out_review'):
            _text(manifest[key], key)
        if manifest['permitted'] is not True or manifest['redistributable'] is not True:
            raise ReconstructionError('capture and redistribution must both be permitted')
        asset = manifest['asset']
        path = asset['path']
        _text(path, 'asset.path')
        parts = PurePosixPath(path)
        if parts.is_absolute() or '..' in parts.parts or '\\' in path:
            raise ReconstructionError('asset path must be relative and contained')
        base = Path(root).resolve()
        resolved = (base / path).resolve()
        if not resolved.is_relative_to(base) or not resolved.is_file():
            raise ReconstructionError('asset missing or outside root')
        digest = asset['sha256']
        if not isinstance(digest, str) or len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
            raise ReconstructionError('asset.sha256 must be lowercase SHA-256')
        if hashlib.sha256(resolved.read_bytes()).hexdigest() != digest:
            raise ReconstructionError('asset hash mismatch')
        frame = manifest['frame']
        for key in ('name', 'axes', 'origin'):
            _text(frame[key], 'frame.' + key)
        if frame['units'] != 'm':
            raise ReconstructionError('frame units must be m')
        scale = manifest['scale']
        _text(scale['reference'], 'scale.reference')
        _text(scale['uncertainty'], 'scale.uncertainty')
        if scale['independent_of_reconstruction'] is not True:
            raise ReconstructionError('scale reference must be independent of reconstruction')
        measured = _number(scale['reference_distance_m'], 'reference_distance_m')
        reconstructed = _number(scale['reconstructed_distance_m'], 'reconstructed_distance_m')
        tolerance = _number(scale['max_relative_error'], 'max_relative_error')
        if measured <= 0 or reconstructed <= 0 or tolerance >= 1:
            raise ReconstructionError('scale distances must be positive and tolerance below 1')
        error = abs(reconstructed - measured) / measured
        if error > tolerance:
            raise ReconstructionError('scale error exceeds declared tolerance')
        coverage = manifest['coverage']
        _text(coverage['view_envelope'], 'coverage.view_envelope')
        _text(coverage['method'], 'coverage.method')
        cells = coverage['cells']
        if not isinstance(cells, list) or not cells:
            raise ReconstructionError('coverage requires cells')
        ids = set()
        for cell in cells:
            _text(cell['id'], 'coverage cell id')
            if cell['id'] in ids:
                raise ReconstructionError('duplicate coverage cell')
            ids.add(cell['id'])
            if type(cell['views']) is not int or cell['views'] < 0:
                raise ReconstructionError('coverage views must be nonnegative integers')
        minimum = coverage['minimum_views_per_cell']
        if type(minimum) is not int or minimum < 1:
            raise ReconstructionError('minimum views must be a positive integer')
        if any(cell['views'] < minimum for cell in cells):
            raise ReconstructionError('coverage cell below declared minimum')
        return {'scale_relative_error': error, 'coverage_cells': len(cells), 'minimum_views_per_cell': minimum}
    except (KeyError, TypeError, OSError, ValueError) as exc:
        if isinstance(exc, ReconstructionError):
            raise
        raise ReconstructionError(f'invalid reconstruction manifest: {exc}') from exc


def load_reconstruction(path):
    """Load a JSON declaration and validate its asset relative to its directory."""
    path = Path(path)
    try:
        with path.open(encoding='utf-8') as stream:
            manifest = json.load(stream)
    except (OSError, ValueError) as exc:
        raise ReconstructionError(f'cannot read manifest: {exc}') from exc
    return validate_reconstruction(manifest, path.parent)
