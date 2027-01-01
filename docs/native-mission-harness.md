# Native mission harness increment

This increment adds safety primitives used by the forthcoming end-to-end native
mission runner. `OwnedSITL` owns only the pinned `make px4_sitl
gz_x500_mono_cam` process group it starts and reaps that group on close.
`require_loopback_identity` accepts only loopback traffic from PX4 system 1,
component 1. `load_calibration` requires a versioned clock offset and a named,
validated `body_frd` to `local_ned` transform; it never supplies identity
calibration. `MissionLauncher.arm_simulation` sends no arm command without
`simulation_opt_in=True` and requires the matching PX4 command ACK.

The existing `SITLMissionRunner` continues to own periodic setpoint delivery,
reject stale/unmapped camera inputs, and retain input frame IDs. The added
`command_velocity` records bounded phase velocities with an input frame ID.
These pieces are covered by constructed deterministic tests only.

## Acceptance status

The CLI now has an opt-in simulated mission path. It owns only its launched
PX4 process group, validates loopback PX4 identity, requires the explicit
clock/frame calibration, waits for Offboard ACK and observed mode, and requires
arm/disarm ACKs. It runs bounded local-NED takeoff, hold or waypoint, and
landing phases; each phase decision carries the delivered camera frame ID.
Setpoint sends and ACK/mode evidence are written to
`native-mission-evidence.json`. Recorder shutdown and `verify_run_manifest`
must both succeed for a successful return. This is simulated-only behavior.

Use a prepared host shell with the PX4 v1.16.0 checkout, its supported Gazebo
Harmonic setup, and the environment's pymavlink/Qt dependencies. Set these
variables to paths on that host (no machine-specific path is required):

```sh
export AEROTRACE_ROOT="$(pwd)"
export PX4_DIR="/path/to/PX4-Autopilot"
export AEROTRACE_CALIBRATION="/path/to/native-calibration-v1.json"
export AEROTRACE_MANIFEST="$AEROTRACE_ROOT/tests/fixtures/synthetic_run/manifest.json"
export AEROTRACE_OUTPUT="$AEROTRACE_ROOT/runs/native"
export AEROTRACE_CAMERA_TOPIC="/world/default/model/x500_mono_cam_0/link/camera_link/sensor/imager/image"
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$AEROTRACE_ROOT" python3 \
  "$AEROTRACE_ROOT/scripts/run_native_mission.py" \
  --px4-dir "$PX4_DIR" --calibration "$AEROTRACE_CALIBRATION" \
  --manifest "$AEROTRACE_MANIFEST" --output-root "$AEROTRACE_OUTPUT" \
  --camera-topic "$AEROTRACE_CAMERA_TOPIC" --dialect common \
  --simulation-only --mission-phase hold
```

The fixture manifest in this example is synthetic metadata and does not make
the resulting host run a fixture or a physical flight. Replace it with the
host's validated run manifest before using the command as acceptance evidence.
This checkout's automated transport tests use injected owners, camera,
telemetry and launcher objects; they establish ordering, opt-in rejection,
cleanup and evidence linkage only. No successful native host flight bundle has
been captured in this work block. Keep the PX4 checkout read-only from this
worker. `scripts/sitl_supervisor.py` remains a launch supervisor, not a mission
acceptance command.

## Focused verification

`PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 -m unittest -v
tests.test_native_mission tests.test_sitl_control tests.test_native_capture`
passed (22 tests). `git diff --check` passed.
Tests use constructed packets/processes and do not establish host simulator
behavior.
