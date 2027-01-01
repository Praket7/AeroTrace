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

There is not yet a complete mission CLI wiring process launch, MAVLink identity
discovery, calibrated camera delivery, policy execution, takeoff/hold/landing,
durable recorder close, and `verify_run_manifest` into one bounded lifecycle.
Consequently no command in this increment should be used to claim a flight, and
there is no successful live evidence bundle. The supplied
`streams-20270101T172405Z/report.json` is prior stream-only evidence: its camera
and PX4 messages were observed, but its clocks were not calibrated and it
contains no mode ACK, setpoints, arming, policy action, or mission.

The prepared host environment is documented in the operations-only
`/Users/pcg/Projects/AeroTrace-ops/native/README.md`: activate
`/Users/pcg/Projects/AeroTrace-ops/native/venv`, set its documented Qt/library
environment, and use its PX4 v1.16.0 checkout. The correct future acceptance
invocation must be the mission CLI (not `scripts/sitl_supervisor.py`, which
only supervises a launch). A complete host command is therefore still pending
until that CLI exists. Keep the PX4 checkout read-only from this worker.

## Focused verification

`PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 -m unittest -v
tests.test_native_mission tests.test_sitl_control tests.test_native_capture`
passed (22 tests). `git diff --check` passed.
Tests use constructed packets/processes and do not establish host simulator
behavior.
