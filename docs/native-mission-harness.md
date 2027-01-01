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
Most automated transport tests use injected owners, camera, telemetry and
launcher objects; they establish ordering, opt-in rejection, cleanup and
evidence linkage. A real loopback UDP test binds separate 14550 telemetry and
14540/14580 control sockets and checks telemetry reception plus a matching
Offboard ACK. No successful native host flight bundle has been captured in
this work block. Keep the PX4 checkout read-only from this worker.
`scripts/sitl_supervisor.py` remains a launch supervisor, not a mission
acceptance command.

## MAVLink endpoint assumptions

The pinned PX4 v1.16.0 Gazebo SITL launch uses separate MAVLink paths. The
normal GCS telemetry stream sends to loopback UDP `14550`; the offboard control
transport in this harness remains fixed at local `127.0.0.1:14540` to PX4
`127.0.0.1:14580`. The telemetry receiver defaults to `14550` and rejects
either control port before SITL starts. Mission telemetry and capture CLIs
accept `--mavlink-port` for a deliberately reconfigured local PX4 endpoint;
changing the receiver alone does not reconfigure PX4, so the matching PX4
MAVLink output must also be configured to send to that port. This
single-instance assumption follows the [PX4 v1.16 Gazebo simulation
documentation](https://docs.px4.io/v1.16/en/sim_gazebo_gz/) and the [PX4 v1.16
simulation port table](https://docs.px4.io/v1.16/en/simulation/). No remote or
physical endpoint is supported.

Before starting the periodic setpoint sender, the mission launcher now waits
for a MAVLink `HEARTBEAT` from the pinned vehicle (system 1, component 1,
autopilot PX4). A bounded timeout prevents the UDP `send()` call from being
treated as proof of a receiver. PX4 documents Offboard's setpoint stream and
mode requirements in its [v1.16 Offboard guide](https://docs.px4.io/v1.16/en/flight_modes_fw/offboard).

## Focused verification

Focused verification: `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:tests python3
-m unittest -v tests.test_run_native_cli tests.test_native_mission
tests.test_sitl_control` passed (32 tests), including the local two-socket
loopback test. Initial full discovery found missing Three.js build inputs;
after `npm ci --ignore-scripts --no-audit --no-fund`, full discovery with
`PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:tests python3 -m unittest discover -s
tests -q` passed (457 tests, 6 skipped). `git diff --check` passed. The
automated tests do not establish host PX4/Gazebo mission behavior; actual host
mission acceptance remains pending.
