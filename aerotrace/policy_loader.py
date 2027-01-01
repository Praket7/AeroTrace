"""Load trusted local Python policies in a resource-bounded subprocess."""
import base64
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

from aerotrace.policy_adapter import invoke, validate_manifest


class PolicyExecutionError(RuntimeError):
    """The worker failed or produced an invalid result."""


def run_plugin(path, manifest, request, limits_m_s, *, allowed_inputs, timeout_s,
               cpu_seconds, max_output_bytes=65536):
    """Run a stateless plugin once; plugin code must be trusted by the caller."""
    validate_manifest(manifest)
    if not isinstance(allowed_inputs, (list, tuple, set, frozenset)) or any(
            not isinstance(item, str) for item in allowed_inputs):
        raise ValueError('allowed_inputs must be a collection of capability names')
    if not set(manifest['inputs']).issubset(allowed_inputs):
        raise ValueError('policy requires a capability not granted by caller')
    if isinstance(timeout_s, bool) or not isinstance(timeout_s, (int, float)) or not math.isfinite(timeout_s) or timeout_s <= 0:
        raise ValueError('timeout_s must be positive and finite')
    if type(cpu_seconds) is not int or cpu_seconds <= 0:
        raise ValueError('cpu_seconds must be a positive integer')
    if type(max_output_bytes) is not int or max_output_bytes < 1024:
        raise ValueError('max_output_bytes must be an integer of at least 1024')
    plugin = Path(path).resolve(strict=True)
    if not plugin.is_file() or plugin.suffix != '.py':
        raise ValueError('plugin must be a local Python source file')
    # Validate before launching any plugin code.
    invoke(lambda _: {'version': 1, 'velocity_ned_m_s': {'x': 0, 'y': 0, 'z': 0},
                      'diagnostics': {}}, manifest, request, limits_m_s)
    payload = dict(manifest=manifest, request={**request, 'frame': {**request['frame'],
                   'data': base64.b64encode(request['frame']['data']).decode('ascii')}},
                   limits=limits_m_s)
    worker = Path(__file__).with_name('_policy_worker.py')
    with tempfile.TemporaryDirectory(prefix='aerotrace-policy-') as directory:
        input_path, output_path = Path(directory) / 'input.json', Path(directory) / 'output.json'
        input_path.write_text(json.dumps(payload, allow_nan=False), encoding='utf-8')
        try:
            completed = subprocess.run([sys.executable, '-B', str(worker), str(plugin), str(input_path),
                                        str(output_path), str(cpu_seconds), str(max_output_bytes)],
                                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL, timeout=timeout_s, check=False)
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError('policy execution exceeded wall-clock deadline') from exc
        if completed.returncode != 0:
            raise PolicyExecutionError(f'policy worker failed (exit {completed.returncode})')
        try:
            if output_path.stat().st_size > max_output_bytes:
                raise ValueError('worker output exceeds limit')
            response = json.loads(output_path.read_text(encoding='utf-8'))
            return invoke(lambda _: response, manifest, request, limits_m_s)
        except (OSError, ValueError, TypeError) as exc:
            raise PolicyExecutionError('invalid policy worker response') from exc
