# Versioned experiment reproduction

Run a version 1 experiment declaration with its digest-pinned relative inputs:

```sh
python3 scripts/reproduce_experiment.py fixtures/experiment-reproduction/v1/experiment.json --output /tmp/aerotrace-reproduction-v1
```

The runner checks every listed input's SHA-256 before starting the declared argument vector. It exports `AEROTRACE_SEED`, canonical sorted `AEROTRACE_FIXED_CONFIG_JSON`, and its `AEROTRACE_FIXED_CONFIG_SHA256` to the command. It writes the combined command output to `stdout.log` and a `reproduction.json` record containing the source manifest digest, pinned input digests, exact command, seed, fixed configuration digest, exit status and output digest. Output directories must be new. A failed command is recorded with its exit code; the runner does not infer mission outcome or validate adapter behavior.

The example uses only a synthetic input and prints its own digest. For an actual experiment, pin every input file the adapter consumes and set its command to the supported simulator/mission adapter. The runner does not pin the host OS, Python installation, external executables or undeclared environment variables, and a stable configuration digest does not prove runtime determinism. It does not launch a simulator itself.

Focused evidence: `PYTHONPATH=tests PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_experiment_reproduction tests.test_experiment_manifest` checks input tampering rejection, manifest version rejection, environment configuration/seed propagation, and output/source digest recording using synthetic data. SHA-256 and subprocess behavior use Python's official [`hashlib`](https://docs.python.org/3/library/hashlib.html) and [`subprocess`](https://docs.python.org/3/library/subprocess.html) interfaces. The fixture is not a simulation or flight result.
