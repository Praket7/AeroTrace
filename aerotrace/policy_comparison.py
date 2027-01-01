"""Shared capability and input-lineage contract for offline policy comparisons."""
import hashlib
import json

from .policy_adapter import VERSION


def validate_policy_descriptor(descriptor):
    expected = {'name', 'kind', 'contract_version', 'capabilities'}
    if not isinstance(descriptor, dict) or set(descriptor) != expected:
        raise ValueError('policy descriptor has invalid fields')
    if not isinstance(descriptor['name'], str) or not descriptor['name'].strip():
        raise ValueError('policy name must be nonempty')
    if descriptor['kind'] not in ('baseline', 'trusted_local'):
        raise ValueError('unsupported policy kind')
    if type(descriptor['contract_version']) is not int or descriptor['contract_version'] != VERSION:
        raise ValueError('unsupported policy contract version')
    capabilities = descriptor['capabilities']
    if not isinstance(capabilities, list) or not capabilities or any(
            item not in ('camera', 'simulator_state') for item in capabilities):
        raise ValueError('unsupported policy capabilities')
    if len(set(capabilities)) != len(capabilities):
        raise ValueError('duplicate policy capability')


def validate_comparison_pair(baseline, candidate):
    """Require compatible v1 camera-input declarations for an apples-to-apples pair."""
    validate_policy_descriptor(baseline)
    validate_policy_descriptor(candidate)
    if baseline['kind'] != 'baseline' or candidate['kind'] != 'trusted_local':
        raise ValueError('comparison requires baseline then trusted_local policies')
    if baseline['contract_version'] != candidate['contract_version']:
        raise ValueError('policy contract versions are incompatible')
    if baseline['capabilities'] != candidate['capabilities']:
        raise ValueError('policy capabilities are incompatible')
    if 'camera' not in baseline['capabilities']:
        raise ValueError('comparison requires camera capability')


def input_lineage_sha256(request):
    """Hash all v1 request fields, including exact image bytes and optional state."""
    def encode(value):
        if isinstance(value, bytes):
            return {'bytes_sha256': hashlib.sha256(value).hexdigest(), 'length': len(value)}
        if isinstance(value, dict):
            return {key: encode(value[key]) for key in sorted(value)}
        if isinstance(value, list):
            return [encode(item) for item in value]
        return value
    payload = json.dumps(encode(request), sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    return hashlib.sha256(payload).hexdigest()
