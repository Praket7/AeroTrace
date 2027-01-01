# NATIVE-007 PX4 SITL mission acceptance

## Result

Partial: the project has a loopback-only periodic setpoint runner that keeps
streaming through priming, matching command ACK and independent reported
Offboard observation. It binds policy decisions to frame IDs and source clocks
and requires caller-provided clock and coordinate transforms. This repair
checkout does not contain a CLI that connects that runner to live capture,
policy decisions, run-manifest creation and browser replay. No mission run,
manifest or replay was captured. Live acceptance remains pending.

## REPAIR-E2E attempt (2027-01-01)

The native venv preflight was run against the local v1.16.0 checkout. It found
Python 3.10.18, Ninja 1.13.2, Gazebo Harmonic 8.16.0 and PX4 tag v1.16.0 at
`6ea3539157ca358c70a515878b77077af7d4611d`. It rejected the host profile
(Darwin 27.3.1 arm64; documented profile is macOS 15 Sequoia arm64) and found
one unresolved recursive submodule,
`Tools/simulation/flightgear/flightgear_bridge`. `gz topic -l` returned no
topics, so no PX4/Gazebo instance was running at the check. These results do
not establish that the simulator cannot launch after the host issues are
resolved; they do mean this attempt cannot provide live mission evidence.

Focused fixture tests passed: 18 tests across
`tests.test_sitl_control` and `tests.test_native_capture`. They do not establish
live ACKs, accepted setpoints or source-frame-linked policy actions. The
browser replay check failed before browser interaction because Playwright's
Chromium headless-shell executable was absent. The existing recorded-camera
selection case is also still a TODO. No run manifest was verified, no
stale/missing stream replay was exercised against native data, and no process
cleanup evidence was produced in this attempt.

Sanitized metadata only is recorded here. Raw logs and captured stream data
remain in the private operations directory and are not copied into git.

Host retry commands (run from the repository root; set `AEROTRACE_NATIVE_ROOT`
to the local native dependency directory):

```sh
source "$AEROTRACE_NATIVE_ROOT/venv/bin/activate"
python3 scripts/preflight.py --px4-dir "$AEROTRACE_NATIVE_ROOT/PX4-Autopilot" --live
git -C "$AEROTRACE_NATIVE_ROOT/PX4-Autopilot" submodule status --recursive
gz topic -l
```

After the profile and live topics pass, the missing integration runner must
start the supervised `make px4_sitl gz_x500_mono_cam` process, record camera
and `LOCAL_POSITION_NED`, stream and log setpoints through accepted mode ACK
and reported Offboard, and link each policy action to its source frame. It
must then verify a manifest against those artifacts, open that same bundle in
the browser, test stale and missing streams, and record process-group cleanup.
Do not mark this gate complete from the fixture tests or prior read-only smoke
capture.

## Evidence captured

At 2027-01-01 17:39:37 UTC, `python3 scripts/preflight.py --px4-dir
/Users/pcg/Projects/AeroTrace-ops/native/PX4-Autopilot` reported:

- PX4 tag `v1.16.0`, expected revision prefix `6ea3539`, and camera target
  `px4_sitl gz_x500_mono_cam` present.
- Host `Darwin 27.3.1 arm64`; the repository profile requires macOS 15 Sequoia
  arm64, the documented Gazebo binary target.
- `ninja` missing.
- Recursive PX4 submodules: 34 initialized, one missing/changed at
  `Tools/simulation/flightgear/flightgear_bridge`.
- Gazebo Harmonic `gz-sim 8.16.0` and Python 3.10.18 present.

At the same timestamp, `gz topic -l` exited 0 with empty stdout and stderr.
There was no advertised stream to inspect. In particular, no PX4 boot output
confirmed an actual MAVLink endpoint, so no control socket was opened.

`MissionLauncher.send_velocity_setpoint()` encodes
`SET_POSITION_TARGET_LOCAL_NED` with only velocity fields enabled, the LOCAL_NED
frame, and a per-axis 0.5 m/s bound. `wait_reported_offboard()` independently
waits for a PX4 system-1 HEARTBEAT whose custom main-mode field is Offboard.
Both methods use the existing fixed `127.0.0.1:14540` to
`127.0.0.1:14580` connected UDP transport; there is no alternate endpoint.
`SITLMissionRunner` owns bounded periodic scheduling, primes for more than one
second, and keeps the stream running while `MissionLauncher` waits for the mode
ACK and reported Offboard heartbeat. It requires an explicit clock mapper and
`body_frd`-to-`local_ned` transform, records the policy input frame ID and
source clock/time with each decision, and fails closed for stale frames,
missing IDs, missing mappings, stale telemetry reports, send errors, and
cleanup. The host caller still has to connect native capture to `update()` and
provide mapping/calibration evidence; `record_native_streams.py` currently
records streams separately and reports policy input unavailable.

The task supplied host context says PX4 was built and native camera,
`LOCAL_POSITION_NED`, and `HEARTBEAT` were observed in
`native/streams-20270101T172405Z/report.json`. That report and the referenced
`native/README.md` are not present in this isolated checkout, so their contents
could not be independently verified here. They establish useful prior host
observations only, not this increment's mode ACK, setpoint stream, policy
decisions, manifest verification, or replay acceptance.

## Missing acceptance evidence

- A supervised run proving explicit cleanup of the PX4/Gazebo process group.
- PX4's accepted mode-command ACK followed by a subsequent reported Offboard
  heartbeat, observed during the same run.
- A timestamped periodic setpoint stream delivered and accepted by that SITL
  instance (the new sender is tested with a MAVLink fixture only).
- Actual pose, camera frames, and policy decisions associated with their input
  frame IDs and timestamps.
- A run manifest verified against captured artifacts, plus browser replay
  evidence sourced from that run.

## Specific next step

On the host with the existing PX4 build, use the compatibility setup in its
native README and connect the new sender and heartbeat observer to the
supervised runner. Stream setpoints continuously through priming, mode ACK and
the active interval, while recording camera frame IDs/timestamps, NED pose,
policy inputs/outputs and mode observations. Then verify the run manifest and
open that exact captured bundle in browser replay. Do not claim acceptance
until those artifacts and observations exist.

## Focused check

`PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=tests python3 -m unittest -v
tests.test_sitl_control tests.test_sitl_visual_controller
tests.test_native_capture` passed 23 tests. Fixtures cover setpoint encoding,
ACK rejection/unrelated ACK handling, mode timeout and reporting, stale and
unmapped policy input, dropped sends, and cleanup. These are protocol-shape
tests, not evidence of delivery to a live PX4 process.

## References

- [PX4 v1.16.0 macOS setup](https://docs.px4.io/v1.16/en/dev_setup/dev_env_mac)
- [PX4 v1.16.0 Gazebo simulation](https://docs.px4.io/v1.16/en/sim_gazebo_gz/)
- [Gazebo Harmonic macOS installation](https://gazebosim.org/docs/harmonic/install_osx/)
- [PX4 Offboard mode requirements](https://docs.px4.io/main/en/flight_modes/offboard)
- [MAVLink SET_POSITION_TARGET_LOCAL_NED](https://mavlink.io/en/messages/common.html#SET_POSITION_TARGET_LOCAL_NED)
- [MAVLink HEARTBEAT](https://mavlink.io/en/messages/common.html#HEARTBEAT)
