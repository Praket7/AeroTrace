"""Run a locked-seed baseline/delayed pair through a SITL mission adapter."""
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import time


def paired_plan(seed, delay_ns, fixed_config):
    if type(seed) is not int or seed < 0:
        raise ValueError("seed must be a nonnegative integer")
    if type(delay_ns) is not int or delay_ns <= 0:
        raise ValueError("delay_ns must be a positive integer")
    if not isinstance(fixed_config, dict) or not fixed_config:
        raise ValueError("fixed_config must be a nonempty JSON object")
    locked = json.dumps(fixed_config, sort_keys=True, separators=(",", ":"), allow_nan=False)
    digest = hashlib.sha256(locked.encode()).hexdigest()
    return [{"run_id": role, "condition": role, "seed": seed,
             "delay_ns": 0 if role == "baseline" else delay_ns,
             "fixed_config": json.loads(locked), "fixed_config_sha256": digest}
            for role in ("baseline", "delayed")]


def run_pair(command, output_dir, seed, delay_ns, fixed_config, *, runner=None):
    """Run each condition sequentially; command must honor the exported contract env."""
    if not command or not all(isinstance(arg, str) and arg for arg in command):
        raise ValueError("command must be a nonempty argument list")
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=False)
    invoke = runner or subprocess.run
    plan = paired_plan(seed, delay_ns, fixed_config)
    results = []
    for run in plan:
        env = os.environ.copy()
        env.update({"AEROTRACE_RUN_ID": run["run_id"],
                    "AEROTRACE_CONDITION": run["condition"],
                    "AEROTRACE_SEED": str(seed),
                    "AEROTRACE_DELAY_NS": str(run["delay_ns"]),
                    "AEROTRACE_FIXED_CONFIG_JSON": json.dumps(run["fixed_config"], sort_keys=True),
                    "AEROTRACE_FIXED_CONFIG_SHA256": run["fixed_config_sha256"]})
        log_path = output / f"{run['run_id']}.log"
        with log_path.open("x", encoding="utf-8") as log:
            started_ns = time.perf_counter_ns()
            try:
                completed = invoke(command, env=env, stdout=log, stderr=subprocess.STDOUT,
                                   check=False, text=True)
                code = completed.returncode
                error = None
            except OSError as exc:
                code, error = 127, f"{type(exc).__name__}: {exc}"
                log.write(error + "\n")
            elapsed_ns = time.perf_counter_ns() - started_ns
        results.append({**run, "status": "completed" if code == 0 else "failed",
                        "returncode": code, "log": log_path.name, "error": error,
                        "adapter_elapsed_ns": elapsed_ns,
                        "outcome": None,
                        "outcome_source": "not supplied by adapter",
                        "uncertainty": None,
                        "uncertainty_source": "not supplied by adapter",
                        "failure_reason": error if error else (None if code == 0 else f"adapter exited {code}")})
        if code != 0:
            break
    report = {"schema_version": 1, "evidence_type": "sitl_adapter_execution",
              "seed": seed, "delay_ns": delay_ns, "command": command,
              "fixed_config_sha256": plan[0]["fixed_config_sha256"], "runs": results}
    (output / "pair.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report
