# Matched SITL runner (AT-171)

`scripts/run_matched_sitl.py` creates a fresh output directory, then invokes the same local mission adapter twice in sequence: baseline (`AEROTRACE_DELAY_NS=0`) and delayed (`AEROTRACE_DELAY_NS` from `--delay-ns`). Both invocations receive the required explicit nonnegative `--seed`, identical fixed-configuration JSON, and its SHA-256 digest. The adapter also receives condition and run ID. A nonzero baseline stops the pair. `pair.json` and per-arm logs are retained; existing output directories are refused.

Example:

```sh
python3 scripts/run_matched_sitl.py --output runs/pair-001 --seed 41 \
  --delay-ns 250000000 --fixed-config mission-config.json -- \
  python3 local_sitl_mission_adapter.py
```

The adapter is responsible for launching the pinned PX4/Gazebo SITL mission, applying the delay through the camera-to-policy input path, and capturing run manifests, actual initial state, outcomes, timing, failures and artifacts. It must consume the `AEROTRACE_*` contract; this runner cannot prove that it did. Use a fresh SITL instance/reset per arm and report any unmodeled nondeterminism. The config digest proves only equality of the supplied JSON bytes after canonical JSON serialization, not completeness or runtime application. This is orchestration support and does not satisfy P0-07 until actual matched outcomes are captured and validated.

The launch shape follows PX4's documented Gazebo SITL workflow and pinned vehicle model; this project does not own or replace PX4/Gazebo behavior ([PX4 v1.16 Gazebo simulation guide](https://docs.px4.io/v1.16/en/sim_gazebo_gz/), [PX4 v1.16 Gazebo vehicles](https://docs.px4.io/v1.16/en/sim_gazebo_gz/vehicles)).

Evidence recorded 2027-01-01 UTC: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_matched_sitl_runner` passed 4 tests for seed/config locking, arm-specific delay, sequential execution, failure stop, and no-overwrite behavior. `python3 scripts/run_matched_sitl.py --help` succeeded and `git diff --check` passed. `python3 scripts/preflight.py` found Python 3.10.18 and Gazebo Harmonic 8.16.0, but rejected Darwin 27.3.1 arm64 against the documented macOS 15 profile, found Ninja unavailable, and found no supplied PX4 checkout. No native SITL mission or real matched run was launched. Next integrate a concrete mission adapter with the actual delay queue and capture lifecycle, then rerun on the supported pinned host.
