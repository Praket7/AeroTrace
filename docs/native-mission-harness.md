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

`MavlinkTelemetryReceiver.recv()` drains a bounded batch (64 datagrams by
default) and returns the newest advancing `LOCAL_POSITION_NED` sample. It
withholds a candidate if the packet cap is reached while more packets remain
queued, allowing subsequent calls to drain the backlog without labeling an
older batch live.
rejects repeated or backward `time_boot_ms` values and estimates source age
against the receiver's monotonic arrival anchor, with a default one-second
bound. The MAVLink common message definition specifies `time_boot_ms` as
milliseconds since boot ([`LOCAL_POSITION_NED`](https://mavlink.io/en/messages/common.html#LOCAL_POSITION_NED)).
`received_monotonic_s` is receiver arrival time; `source_age_s` is an
inferred PX4 boot-clock age, not a synchronized clock measurement. Initial
queue age cannot be established until an advancing sample has anchored the
stream, so this check does not replace a measured clock mapping. The mission's
existing takeoff deadline and fail-closed timeout remain in force.

The velocity sender encodes `SET_POSITION_TARGET_LOCAL_NED` in
`MAV_FRAME_LOCAL_NED` with mask `0x0DC7`: position, acceleration, yaw and yaw
rate ignored, velocity active. Mode acceptance still requires the command ACK
and a PX4 heartbeat reporting Offboard; arm still requires explicit
`simulation_opt_in=True` and an accepted arm ACK. These properties have
constructed and loopback test coverage; no native takeoff altitude or ACK is
claimed without a captured SITL mission log.

REPAIR-TELEMETRY-FRESHNESS verification:
`PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:tests python3 -m unittest discover -s
tests -q` passed 473 tests with 6 skips after `npm ci --ignore-scripts
--no-audit --no-fund` restored the locked Three.js inputs. Focused telemetry,
capture and SITL-control tests passed 47 tests before the setpoint-mask
assertion and bounded-drain test were added; the full suite includes those checks. `git diff
--check` passed. Preflight was retried and rejected this
host (macOS 27.3.1 rather than the documented macOS 15 target), missing Ninja,
and missing PX4 Makefile at the documented checkout. No PX4 process or mission
log was produced, so the reported takeoff timeout's actual altitude and ACKs
remain unverified. GitHub's latest completed `main` Checks run was successful
but predates this uncommitted change; current-commit GitHub checks cannot run
until the runner creates a commit and pushes it.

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

## Estimator stream readiness repair

Before arming, the local control client requests `LOCAL_POSITION_NED` (message
32) and `ESTIMATOR_STATUS` (message 230) at 20 Hz with
`MAV_CMD_SET_MESSAGE_INTERVAL`, then requires matching PX4 system 1/component 1
command acknowledgments. These requests use the configured local control
socket (`127.0.0.1:14540` to PX4 `127.0.0.1:14580`), not the separate GCS
telemetry listener on 14550. A serialized receive path routes command
acknowledgments, heartbeats, status text, local position and estimator status.
State messages are coalesced by source system, source component and type;
command acknowledgments retain command identity in a bounded queue, and
overflow fails explicitly instead of dropping an ACK. Other message types are
discarded and counted in `discarded_packets` and `discarded_by_type`. Heartbeat,
command and setpoint sends share a serialized writer.

The gate requires a fresh finite local-NED position and velocity sample plus
good attitude, horizontal and vertical velocity, absolute vertical position,
and either relative or absolute horizontal position estimator flags. It does
not require above-ground-level health. The return record includes the actual
position and velocity, PX4 boot timestamp, source identity, observed and
required flag masks, and latest observed status text. A missing stream, denied
interval request, or unhealthy flags fail closed; no force-arm command is used.
The flag meanings and interval parameters follow the [MAVLink common message
and command definitions](https://mavlink.io/en/messages/common.html) and the
PX4 v1.16 [EstimatorStatus definition](https://docs.px4.io/v1.16/en/msg_docs/EstimatorStatus).
Automated constructed-packet tests verify stream requests, source identity,
unrelated traffic accounting, a 700-packet irrelevant burst while waiting for
mode ACK and estimator samples, ACK overflow failure, healthy flags, AGL-only
rejection, request denial and timeout. This does not establish availability or
prearm behavior on a running PX4/Gazebo host.

On 2027-01-01, `PYTHONDONTWRITEBYTECODE=1
PYTHONPATH=.:tests python3 -m unittest discover -s tests -p 'test_*.py' -q`
passed 464 tests with 6 skipped. `npm run build`, both `build_scene.py --check`
variants, and `node --test tests/web/*.test.mjs` passed. An initial browser
suite run overlapped the public build and saw a transient missing file; the
standalone rerun passed all 21 tests. Live preflight did not qualify this host:
Darwin 27.3.1 is outside the documented macOS 15 profile, Ninja and a supplied
PX4 checkout are absent, and live topic names were not supplied. No host
simulation result is claimed.

## PX4 v1.16 message interval parameter repair

The control client requests `LOCAL_POSITION_NED` (32) and `ESTIMATOR_STATUS`
(230) at 20 Hz. PX4 v1.16.0's
[`set_message_interval`](https://github.com/PX4/PX4-Autopilot/blob/v1.16.0/src/modules/mavlink/mavlink_receiver.cpp#L2237)
rejects nonzero `param3`, `param4`, and `param7`; its response-target support is
limited to zero. The local `streams_list` in the same pinned source includes
both `MavlinkStreamLocalPositionNED` and `MavlinkStreamEstimatorStatus`, so
these message IDs are supported by the endpoint implementation. Unsupported
IDs and non-accepted command acknowledgments still fail explicitly.

The prior simulation-only host evidence ended at the first request for message
32 with `COMMAND_ACK` result 4. The encoded request used `param7=1`, matching
PX4's source-level rejection; it did not establish that either telemetry stream
was unavailable. The sender now encodes zero for `param3`, `param4`, `param5`,
`param6`, and `param7`. Tests decode the actual `COMMAND_LONG`, verify its
target, command, message ID and interval, ignore unrelated/wrong-source ACKs,
accept the matching PX4 ACK, and continue surfacing a rejected estimator-stream
request.

The bounded native runner in the external operations checkout temporarily edits
the PX4 simulator's `server.config` and launches binaries from that checkout.
It cannot be run from this isolated writable checkout without modifying files
outside it. The source-level support inspection and constructed MAVLink tests
therefore verify the repair; a post-fix simulation-only host retry remains
pending. No arm, flight, or successful mission is claimed here.

Evidence recorded 2027-01-01 23:58 UTC: the focused encoded-parameter and ACK
tests passed; `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:tests python3 -m
unittest discover -s tests -p 'test_*.py' -q` passed 468 tests (6 skipped)
after `npm ci --ignore-scripts --no-audit --no-fund` supplied the locked Three.js
build inputs. `npm run build`, `node --test tests/web/*.test.mjs` (21 passed),
`python3 scripts/build_scene.py --check`,
`python3 scripts/build_scene.py --service-yard --check`, and `git diff --check`
passed. No post-fix host simulation or GitHub Actions result is available from
this uncommitted isolated checkout.

## MAVLink dispatch repair

On 2027-01-01, the MissionLauncher dispatch repair passed 25 focused
`tests.test_sitl_control` tests. Full Python discovery passed 466 tests with 6
skipped after installing the locked web build inputs with `npm ci
--ignore-scripts --no-audit --no-fund`; the initial run failed only because
those `node_modules/three` build inputs were absent. `npm run build`, all 21
`tests/web/*.test.mjs` tests and `git diff --check` passed. The burst test
parsed 700 unrelated `SYS_STATUS` messages ahead of delayed mode/estimator
responses, preserved command-matched acknowledgments, and verified all 700
unrelated packets were counted. ACK queue overflow was verified to raise
explicitly. These are constructed-packet and local-loopback checks. A hosted
CI run was not available from this checkout. The local machine has Gazebo CLI
`gz`, but no configured PX4 checkout or Ninja, so a bounded simulation-only
host mission could not be launched; no live or physical behavior is claimed.
