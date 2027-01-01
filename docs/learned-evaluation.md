# Offline local model evaluation

`aerotrace.learned_evaluation.evaluate(adapter_path, model_path, requests)` compares a trusted user-supplied model against the classical marker detector and visual correction on identical RGB frames. Both sides declare the shared v1 contract and camera capability. The JSON-serializable report includes policy descriptors and, per sample, a SHA-256 digest of the complete request lineage along with hashes of the exact model, adapter, and frame, frame IDs and simulation-clock timestamps in nanoseconds, both proposed velocities, classical detection status, model diagnostics and model-minus-classical differences in m/s. The classical proposal is body forward/right; the report expresses it as NED north/east only under the explicitly recorded zero-yaw alignment assumption. No flight command is sent. See [policy comparison interface](policy-comparison.md).

The adapter is a Python source file defining `predict(model_bytes, request)`. It loads the supplied bytes using the user's chosen model framework and returns the version 1 response described in [the policy contract](policy-adapter.md). Requests follow that contract and contain tightly packed RGB8 bytes. For example, given existing `requests` and local files:

```python
import json
from aerotrace.learned_evaluation import evaluate

report = evaluate('my_adapter.py', 'my_model.bin', requests,
                  timeout_s=5, cpu_s=2, file_bytes=1048576)
with open('comparison.json', 'w') as output:
    json.dump(report, output, indent=2, allow_nan=False)
```

Each frame starts a fresh Python process and receives the same snapshotted adapter and model bytes. The adapter must therefore be stateless across frames. The evaluator validates requests and bounded finite NED outputs against the policy contract; invalid output or a failed invocation aborts the comparison rather than reporting a successful sample. Default limits are 5 seconds wall time and 2 seconds CPU time per frame, 1 MiB per created file, and 0.5 m/s absolute per velocity axis; all are recorded. CPU and file limits use Unix `resource.setrlimit`; the parent uses a subprocess deadline. Python documents [resource limits and their platform dependence](https://docs.python.org/3/library/resource.html) and [subprocess timeout behavior](https://docs.python.org/3/library/subprocess.html#subprocess.run). SHA-256 uses Python's [hashlib](https://docs.python.org/3/library/hashlib.html). Invocation includes interpreter and model initialization in the deadline.

This is **trusted code only**, not a security sandbox: the adapter can access files and network, spawn descendants, and ignore its declared input restriction. The limits do not bound memory, total disk consumption, descendant processes, or process creation time; a child can outlive the deadline. Model and frame bytes are held in memory. Use only trusted local adapters and models, with an external sandbox when stronger isolation is needed. Model dependencies and determinism are the adapter author's responsibility; fresh processes reset in-process state but do not guarantee deterministic framework behavior. The hash identifies model bytes, not external dependencies or files the adapter independently reads. The evaluator does not measure accuracy against ground truth, mission success, latency, closed-loop behavior, or physical performance. It does not integrate with SITL or claim a trained model exists. A failure raises an exception and produces no partial report; retain failures separately when conducting an experiment.

Evidence, 2027-01-01 12:55 UTC: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_learned_evaluation.py' -v` passed one synthetic test covering model hash, matched-frame difference, timeout, and rejected out-of-bounds output. The byte-valued fixture is not a trained model. Next steps: test a user-supplied trained model on recorded policy-camera frames, record its dependencies and deterministic settings, and compare against labeled data and a separate closed-loop trial.

Related regression checks, 2027-01-01 12:55 UTC: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_policy_adapter.py' -v` passed 5 tests; the same command with `test_visual_correction.py` passed 4 tests. These checks do not validate a trained model or a simulator run.
