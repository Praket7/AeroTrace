"""Offline matched-frame comparison of a trusted local model and classical controller."""
import base64
import hashlib
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

from .gazebo_camera import CameraFrame
from .policy_adapter import invoke
from .policy_comparison import input_lineage_sha256, validate_comparison_pair
from .visual_correction import visual_correction

MANIFEST = {'version': 1, 'name': 'local-model', 'model_version': 'user-supplied',
            'inputs': ['camera'], 'update_rate_hz': 1, 'dependencies': [],
            'privileged_simulator_state': False}
LIMITS = {'x': 0.5, 'y': 0.5, 'z': 0.5}
BASELINE_POLICY = {'name': 'classical-visual-correction', 'kind': 'baseline',
                   'contract_version': 1, 'capabilities': ['camera']}
LOCAL_POLICY = {'name': 'user-supplied-model', 'kind': 'trusted_local',
                'contract_version': 1, 'capabilities': ['camera']}


def evaluate(adapter_path, model_path, requests, *, timeout_s=5, cpu_s=2, file_bytes=1048576):
    """Evaluate stateless requests independently; raise on any failed invocation."""
    validate_comparison_pair(BASELINE_POLICY, LOCAL_POLICY)
    if (isinstance(timeout_s, bool) or not isinstance(timeout_s, (int, float)) or
            not math.isfinite(timeout_s) or timeout_s <= 0 or
            type(cpu_s) is not int or cpu_s <= 0 or type(file_bytes) is not int or file_bytes <= 0):
        raise ValueError('resource limits must be positive')
    adapter = Path(adapter_path).read_bytes()
    model = Path(model_path).read_bytes()
    requests = list(requests)
    if not requests:
        raise ValueError('at least one frame is required')
    rows = []
    previous = -1
    for request in requests:
        # Validate the input using the existing contract before entering user code.
        invoke(lambda _: {'version': 1, 'velocity_ned_m_s': dict.fromkeys('xyz', 0),
                          'diagnostics': {}}, MANIFEST, request, LIMITS)
        f = request['frame']
        if f['width_px'] < 2 or f['height_px'] < 2 or f['sim_time_ns'] < previous:
            raise ValueError('frames must have dimensions >= 2 and ordered simulation timestamps')
        previous = f['sim_time_ns']
        camera = CameraFrame('offline', f['width_px'], f['height_px'], f['width_px'] * 3,
                             'rgb8', f['data'], f['sim_time_ns'], 'simulation', '', 'offline')
        baseline = visual_correction(camera)
        # Assumes body forward/right aligned with NED north/east (zero yaw).
        classical = {'x': baseline.forward_m_s, 'y': baseline.right_m_s, 'z': 0.0}
        wire = dict(request, frame=dict(f, data=base64.b64encode(f['data']).decode('ascii')))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'adapter.py').write_bytes(adapter)
            (root / 'model.bin').write_bytes(model)
            (root / 'input.json').write_text(json.dumps(wire))
            worker = Path(__file__).with_name('learned_worker.py')
            try:
                result = subprocess.run([sys.executable, str(worker), str(root), str(cpu_s), str(file_bytes)],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=timeout_s)
            except subprocess.TimeoutExpired as exc:
                raise RuntimeError('model invocation exceeded wall-clock deadline') from exc
            if result.returncode != 0:
                raise RuntimeError(f'model invocation failed (exit {result.returncode})')
            try:
                response = json.loads((root / 'output.json').read_text())
            except (OSError, ValueError) as exc:
                raise RuntimeError('model invocation produced invalid output') from exc
        # Revalidate across the process boundary.
        response = invoke(lambda _: response, MANIFEST, request, LIMITS)
        learned = response['velocity_ned_m_s']
        rows.append({'frame_id': f['frame_id'], 'sim_time_ns': f['sim_time_ns'],
                     'frame_sha256': hashlib.sha256(f['data']).hexdigest(),
                     'input_lineage_sha256': input_lineage_sha256(request),
                     'classical_velocity_ned_m_s': classical, 'classical_status': baseline.status,
                     'model_velocity_ned_m_s': learned, 'model_diagnostics': response['diagnostics'],
                     'difference_m_s': {a: learned[a] - classical[a] for a in 'xyz'}})
    return {'kind': 'offline_matched_frame_comparison',
            'policies': {'baseline': dict(BASELINE_POLICY), 'candidate': dict(LOCAL_POLICY)},
            'model_sha256': hashlib.sha256(model).hexdigest(),
            'adapter_sha256': hashlib.sha256(adapter).hexdigest(),
            'limits': {'wall_time_s_per_frame': timeout_s, 'cpu_s_per_frame': cpu_s,
                       'file_bytes_per_file': file_bytes, 'velocity_ned_m_s': LIMITS.copy()},
            'frame_assumption': 'body forward/right aligned with NED north/east; zero yaw',
            'samples': rows}
