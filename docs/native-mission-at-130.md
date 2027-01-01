# First native mission attempt (AT-130)

## Attempt and outcome

At 2027-01-01 16:04 UTC, the bounded attempt used the pinned profile in
[`environment.json`](../environment.json), the commands in
[`compatibility.md`](compatibility.md#launch-and-smoke-evidence), and the
documented local checkout path `/Users/pcg/src/PX4-Autopilot`:

```sh
python3 scripts/preflight.py --px4-dir /Users/pcg/src/PX4-Autopilot
python3 scripts/sitl_supervisor.py --px4-dir /Users/pcg/src/PX4-Autopilot \
  --startup-timeout 30 --log "$TMPDIR/aerotrace-sitl/camera-sitl.log"
```

Observed inventory: CPython 3.10.18; macOS 27.3.1 arm64; `gz-sim` 8.16.0;
Git 2.55.0; GNU Make 3.81; CMake 4.5.1; Apple clang 21.0.0; Ninja unavailable.
The PX4 path had no checkout/Makefile. Preflight therefore failed the pinned
host profile, Ninja tool check and PX4 checkout check. The supervisor rejected
the missing Makefile before starting a child process. No build, Gazebo launch,
camera/odometry messages, mission, or log file was produced. This is an
actionable environment blocker, not a failed flight. P0-01 and P0-04 remain
open.

The diagnostic now stops at a missing PX4 Makefile with a specific blocker,
instead of issuing follow-up Git commands against a nonexistent path. For a
clean PX4 v1.16.0 install, preflight recommends explicitly installing
`px4-sim` before running the tagged setup helper because the helper may skip
that formula when it is absent. The pinned [PX4 v1.16.0 macOS setup
script](https://github.com/PX4/PX4-Autopilot/blob/v1.16.0/Tools/setup/macos.sh)
is the primary source for that branch behavior. Supported-host details and
install commands are in [compatibility](compatibility.md#clean-setup).

## Focused verification

At 2027-01-01 16:05 UTC,
`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_preflight
tests.test_sitl_supervisor` passed 16 tests. Tests cover fixture labeling,
missing PX4 path diagnostics, mocked tool inventory and fake-process
supervision; they do not establish native launch behavior. P0-01 still needs
a supported macOS 15 arm64 host, the exact pinned PX4 checkout and initialized
submodules, then captured process logs and actual camera and telemetry samples.

## Primary references

- [PX4 v1.16 macOS development setup](https://docs.px4.io/v1.16/en/dev_setup/dev_env_mac)
- [PX4 v1.16 Gazebo simulation guide](https://docs.px4.io/v1.16/en/sim_gazebo_gz/)
- [Gazebo Harmonic macOS binary support](https://gazebosim.org/docs/harmonic/install_osx/)

## Follow-up native checkout inspection

At 2027-01-01 17:12 UTC, inspected the task-supplied checkout at
`/Users/pcg/Projects/AeroTrace-ops/native/PX4-Autopilot` without modifying it.
`git describe --tags --exact-match` returned `v1.16.0`; `git rev-parse HEAD`
returned `6ea3539157ca358c70a515878b77077af7d4611d`. Recursive submodule status
reported 22 missing or non-pinned entries (including `Tools/simulation/gz`);
only three entries matched their recorded commits. The checkout is 1.0G and
has local submodule modifications, so it was not used as a build directory.
There is no prepared PX4 build under this worktree. Preflight observed Python
3.10.18, macOS 27.3.1 arm64, Gazebo `gz-sim 8.16.0`, Git 2.55.0, GNU Make
3.81, CMake 4.5.1 and Apple clang 21.0.0; Ninja was unavailable. The host is
outside the documented macOS 15 binary target.

Ran `gz topic -l` with Gazebo Transport available; it exited 0 with empty
stdout, so no runtime topics were advertised at inspection time. No SITL
process was launched: the supplied dependency tree is not a clean writable
build, no prepared build exists, and the supported host profile is not met.
Consequently there are no native process logs, camera messages, or odometry
messages from this attempt. P0-01 remains open. Preflight remediation now
explicitly installs `px4-sim` before invoking the pinned helper, consistent
with the helper's checked-in `px4-sim` branch behavior.

Focused verification: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v
tests.test_preflight tests.test_sitl_supervisor` passed all 17 tests. This
covers repository diagnostics and mocked supervision; it does not establish
native launch behavior.

## NATIVE-004 bounded acceptance attempt

At 2027-01-01 17:18:44 UTC, the task-supplied local smoke log shows that the
existing PX4 executable started and launched Gazebo with the `gz_x500_mono_cam`
model. PX4 reported `Gazebo world is ready`. This was only a startup smoke,
not a mission: the log reports that `libOpticalFlowSystem.dylib` could not load
and Gazebo failed to load that system plugin. PX4 then remained at its shell
prompt until `make px4_sitl` was terminated with signal 15. The preserved log
is 138 MB of repeated prompt output; it is outside this repository and is not
an evidence bundle. No mission completion, camera image, optical-flow sample,
or telemetry capture was preserved. A later `gz topic -l` returned no topics.

The required local preflight was run with the adjacent venv active and
`CMAKE_PREFIX_PATH=/opt/homebrew/opt/qt@5`. Python 3.10.18, Git, Make, CMake,
Ninja, Clang, Gazebo Harmonic 8.16.0, the PX4 v1.16.0 tag and camera SITL
target passed checks. Preflight failed the host profile (Darwin 27.3.1 arm64;
the documented target is macOS 15 Sequoia arm64) and recursive submodule
state (one missing/changed entry: FlightGear bridge). The newest preserved
PX4 build log also fails at `pxh.cpp:104` on Clang's variable-length-array
error; the cxx17 retry fails compiling generated Gazebo optical-flow protobuf
code on `-Wdouble-promotion`. The older executable used by the smoke does not
supersede those failed builds.

Reproduce the qualified preflight from this checkout after setting
`AEROTRACE_NATIVE_ROOT` to the supplied native dependency directory:

```sh
source "$AEROTRACE_NATIVE_ROOT/venv/bin/activate"
export CMAKE_PREFIX_PATH=/opt/homebrew/opt/qt@5
python scripts/preflight.py --px4-dir "$AEROTRACE_NATIVE_ROOT/PX4-Autopilot"
```

Do not treat the output as native acceptance. On a supported, writable host,
resolve the submodule and build failures first; then capture a bounded SITL
mission with actual policy input frame IDs, actions, camera and telemetry.
Validate its run manifest, replay from captured artifacts, browser camera/time
selection, failure behavior and process cleanup. This attempt closes no P0
gate. All ten P0 gates remain open as recorded in the [release readiness
trace](release-readiness.md#p0-acceptance-trace); in particular, it does not
produce evidence for a policy mission (P0-04), a native capture/manifest
(P0-05), or a recorded browser replay (P0-06).

## REPAIR-NATIVE-HOST calibration gate (2027-01-01)

The prepared operations environment is present at the configured native root:
PX4 is the exact `v1.16.0` tag, `build/px4_sitl_default/bin/px4` exists, and
the operations README records a prior read-only Gazebo camera and PX4 telemetry
smoke. Those observations include a camera simulation timestamp and
`LOCAL_POSITION_NED`; they do not establish an aligned clock or a world/body
transform. The README also records that the host falls outside the supported
macOS 15 qualification profile and that its build used local compatibility
workarounds.

No native calibration JSON was found in the supplied operations native
directory or this checkout. The available detector calibration and synthetic
camera calibration are unrelated fixture data. The available run manifest
example is explicitly synthetic. Neither is used here. The mission runner
validates calibration before starting SITL and requires a version 1
calibration that names the camera source clock, an evidenced integer offset in
nanoseconds, and a validated `body_frd` to `local_ned` transform with named
origins, rotation and translation in metres. The available smoke evidence
does not establish the offset or transform. Accordingly the simulated mission
was not launched: using an identity transform, an inferred offset, or the
fixture manifest would violate the acceptance contract. No native ACK,
Offboard observation, setpoint, takeoff, hold, landing, disarm, mission bundle
or replay is claimed.

Once an evidence-backed calibration and a host run manifest with the actual
PX4/Gazebo, scene and policy metadata are available, use this bounded command:

```sh
export AEROTRACE_NATIVE_ROOT="/path/to/AeroTrace-ops/native"
export AEROTRACE_ROOT="/path/to/REPAIR-NATIVE-HOST"
export PX4_DIR="$AEROTRACE_NATIVE_ROOT/PX4-Autopilot"
export AEROTRACE_CALIBRATION="/path/to/measured-native-calibration-v1.json"
export AEROTRACE_MANIFEST="/path/to/validated-native-run-manifest.json"
export AEROTRACE_OUTPUT="$AEROTRACE_ROOT/runs/native"
export AEROTRACE_CAMERA_TOPIC="/world/default/model/x500_mono_cam_0/link/camera_link/sensor/imager/image"
source "$AEROTRACE_NATIVE_ROOT/venv/bin/activate"
export CMAKE_PREFIX_PATH=/opt/homebrew/opt/qt@5
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$AEROTRACE_ROOT" python3 \
  "$AEROTRACE_ROOT/scripts/run_native_mission.py" \
  --px4-dir "$PX4_DIR" --calibration "$AEROTRACE_CALIBRATION" \
  --manifest "$AEROTRACE_MANIFEST" --output-root "$AEROTRACE_OUTPUT" \
  --camera-topic "$AEROTRACE_CAMERA_TOPIC" --dialect common \
  --simulation-only --mission-phase hold --readiness-timeout 30 \
  --stale-after 1 --takeoff-height-m 0.6 --middle-duration 2
```

For acceptance, retain the private raw bundle and verify durable mission
evidence with matching command ACKs and observed Offboard mode, fresh camera
and `LOCAL_POSITION_NED` samples, periodic setpoint sends, decisions linked to
recorded camera sample IDs, and observed takeoff/hold/landing/disarm. Verify
the closed manifest, replay that same captured run from its artifacts, and
confirm cleanup of only the invocation's owned SITL/Gazebo processes. A
read-only smoke or deterministic test does not establish these observations.

**Blocker:** measured clock/frame calibration and a non-synthetic native run
manifest are absent. Native mission acceptance and replay remain pending; no
mission command above was run in this attempt.

## REPAIR-NATIVE-ACCEPT attempt (2027-01-01)

At 2027-01-01 21:07 UTC, reran the prepared-environment preflight from this
checkout:

```sh
python3 scripts/preflight.py \
  --px4-dir /Users/pcg/Projects/AeroTrace-ops/native/PX4-Autopilot
```

PX4 v1.16.0 and the camera SITL make target were found. This initial command
failed the supported macOS 15 profile (host reports Darwin 27.3.1), could not
find Ninja outside the operations venv, and found one unresolved recursive
submodule, `Tools/simulation/flightgear/flightgear_bridge`. Repeating with
`source /Users/pcg/Projects/AeroTrace-ops/native/venv/bin/activate` made Ninja
1.13.2 visible; all other tool, Gazebo and PX4 target checks passed, while
the host-profile and submodule checks still failed. The prepared build used
local compatibility patches and remains unqualified for this profile.

The existing private `streams-20270101T172405Z` observation has a camera
message, a dynamic-pose message with no usable pose, and single MAVLink
`ATTITUDE`, `LOCAL_POSITION_NED` and `HEARTBEAT` values. It has no paired
Gazebo clock observations and no `ATTITUDE_QUATERNION`. The `smoke-*` and
`transport-*` reports likewise do not satisfy the preparation CLI's input
schema. They were not relabeled or converted into calibration. No native
manifest with current run metadata and declared file provenance was present.
Thus `prepare_native_calibration.py` could not validly emit calibration, and
`run_native_mission.py` was not started. No command ACK, Offboard observation,
setpoint, takeoff, hold, landing, disarm, closed run manifest, replay, or
mission process cleanup is claimed. Existing private raw artifacts were left
untouched; this attempt launched no processes.

The narrow missing piece is an owned observation capture that records at
least five genuinely paired camera-source/Gazebo simulation-clock samples,
one actual `ATTITUDE_QUATERNION`, and a contemporaneous `LOCAL_POSITION_NED`
with explicit acquisition uncertainty. Feed that private record to the
existing preparation CLI; separately write a validated manifest from the
actual scene, policy, versions and configuration. The current read-only smoke
does not record these fields. Do not infer clock offset from unlike sample
timestamps or synthesize the quaternion from the single Euler sample.

After those two real input files exist, the bounded simulated mission command
from this checkout is:

```sh
source /Users/pcg/Projects/AeroTrace-ops/native/venv/bin/activate
export CMAKE_PREFIX_PATH=/opt/homebrew/opt/qt@5
export AEROTRACE_ROOT=/Users/pcg/Projects/AeroTrace-ops/worktrees/REPAIR-NATIVE-ACCEPT
export AEROTRACE_NATIVE_ROOT=/Users/pcg/Projects/AeroTrace-ops/native
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$AEROTRACE_ROOT" python3 \
  "$AEROTRACE_ROOT/scripts/run_native_mission.py" \
  --px4-dir "$AEROTRACE_NATIVE_ROOT/PX4-Autopilot" \
  --calibration "$AEROTRACE_NATIVE_ROOT/private/native-calibration-v1.json" \
  --manifest "$AEROTRACE_NATIVE_ROOT/private/native-run-manifest.json" \
  --output-root "$AEROTRACE_NATIVE_ROOT/private/runs" \
  --camera-topic /world/default/model/x500_mono_cam_0/link/camera_link/sensor/imager/image \
  --dialect common --simulation-only --mission-phase hold \
  --readiness-timeout 30 --stale-after 1 --takeoff-height-m 0.6 \
  --middle-duration 2
```

This command is intentionally conditional: the two indicated private JSON
inputs do not exist yet. P0-04 through P0-06 acceptance remains pending.
