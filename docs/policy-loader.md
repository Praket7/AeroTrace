# Trusted local policy loader

`aerotrace.policy_loader.run_plugin` executes a local `.py` file once in a fresh Python subprocess. It must export `policy(request)` and use the [version 1 adapter contract](policy-adapter.md). The caller supplies the manifest separately, an explicit `allowed_inputs` collection, per-axis velocity limits, positive wall-clock `timeout_s`, and positive integer `cpu_seconds`. Declared inputs must be a subset of the granted capabilities before plugin import; malformed or incompatible manifests and requests are rejected before any plugin code runs. The worker validates the response, and the parent validates it again. A timeout raises `TimeoutError`; a failed worker or invalid response raises `PolicyExecutionError`. Each call starts from scratch, so this interface does not support recurrent state across calls.

Example using the synthetic fixture (run from the repository root):

```python
from aerotrace.policy_loader import run_plugin

manifest = {'version': 1, 'name': 'zero', 'model_version': 'fixture-1',
            'inputs': ['camera'], 'update_rate_hz': 10, 'dependencies': [],
            'privileged_simulator_state': False}
request = {'version': 1, 'frame': {'frame_id': 'fixture-1', 'sim_time_ns': 0,
           'encoding': 'rgb8', 'width_px': 1, 'height_px': 1, 'data': b'\x00\x00\x00'}}
result = run_plugin('fixtures/policies/zero_velocity.py', manifest, request,
                    {'x': 1, 'y': 1, 'z': 1}, allowed_inputs=['camera'],
                    timeout_s=2, cpu_seconds=1)
```

The worker applies POSIX `RLIMIT_CPU` and `RLIMIT_FSIZE` before import; `max_output_bytes` defaults to 65536 bytes. The latter bounds individual files written by the worker, including its result. The parent enforces the wall deadline on the direct worker; Python documents the [subprocess timeout behavior](https://docs.python.org/3/library/subprocess.html#subprocess.run) and [resource limits and platform differences](https://docs.python.org/3/library/resource.html). The worker uses [importlib's source-file loading mechanism](https://docs.python.org/3/library/importlib.html#importing-a-source-file-directly). Failure to set a limit fails the worker rather than running without it. POSIX resource support is required.

This is **not a security sandbox**: load only trusted code. Capability declarations control data passed through the contract, not independent file, network, or simulator access. The worker inherits the caller's environment and privileges; child processes can outlive it. There is no memory limit, process-tree accounting, deterministic model configuration, rate enforcement, persistent model state, flight fallback, or integration with a simulator. CPU and file limits are per process and OS dependent. Dependencies are declarations, not installed or verified. Do not use this interface for untrusted code or flight hardware. A production runner needs stronger OS isolation, memory and descendant controls, a validated fallback and recorded failure events.

Evidence, 2027-01-01 11:57 UTC: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_policy_*.py' -v` exercises synthetic local loading, rejected version and capability before import, wall deadlines during import and invocation, CPU exhaustion, worker failure and invalid responses alongside existing adapter/replay/timeout tests. No learned model, live simulation, or physical flight has been validated.
