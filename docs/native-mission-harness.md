# Native mission harness increment

This increment adds safety primitives used by the forthcoming end-to-end native
mission runner. `OwnedSITL` owns only the pinned `make px4_sitl
gz_x500_mono_cam` process group it starts and reaps that group on close. Each
launch receives a unique `GZ_PARTITION` and `AEROTRACE_OWNER_ID`; cleanup sends
signals only to the process group created by that `Popen` session. PX4 stdin
remains a pipe for shell interaction. No system-wide process-name cleanup is
used, so unrelated simulator processes are outside the ownership boundary.
`require_loopback_identity` accepts only loopback traffic from PX4 system 1,
component 1. `load_calibration` accepts either a measured `offset_ns` mapping
or a validated `shared_clock_identity` mapping, with its source clock, evidence
digest and `body_frd` to `local_ned` transform; it never supplies an implicit
calibration. Shared-clock uncertainty remains unquantified. `MissionLauncher.arm_simulation` sends no arm command without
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
`native-mission-evidence.json`. After the recorder closes, the mission verifies
the closed manifest and persists the verification result and any primary or
cleanup errors in the evidence file. Failed attempts also write evidence when
a recorder was created. This is simulated-only behavior.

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
tests.test_run_native_cli tests.test_native_mission` passed (10 tests).

Full Python discovery: `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:tests python3
-m unittest discover -s tests -q` ran 407 tests, with 5 skipped, 2 failures and
1 error. The failures are the public asset provenance checks because the four
tracked Three.js build inputs under `node_modules/three` are absent in this
checkout. The error is `test_telemetry.MavlinkReceiverTests.test_zero_timeout_polls_available_loopback_datagram`, where the restricted environment did
not return the loopback datagram. These environment failures are outside this
mission increment; rerun full discovery after dependencies and loopback socket
access are available.
passed (22 tests). `git diff --check` passed.
Tests use constructed packets/processes and do not establish host simulator
behavior.
