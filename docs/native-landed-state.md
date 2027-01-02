# Native PX4 landed-state confirmation

The simulated native mission requests MAVLink `EXTENDED_SYS_STATE` (message
245) using `MAV_CMD_SET_MESSAGE_INTERVAL` at 50,000 microseconds (20 Hz) and
requires an accepted command ACK. PX4 must then report `MAV_LANDED_STATE_ON_GROUND`
from system 1/component 1 in a sample received within the configured telemetry
freshness bound. An altitude at or below 0.15 m is recorded as a descent-control
threshold only. It does not authorize disarm. The controller continues bounded
NED descent setpoints until fresh on-ground state arrives or the landing timeout
expires. Missing, stale, unsupported or rejected state fails closed; disarm is
never forced and PX4's normal command checks remain in effect.

Evidence records the altitude-threshold transition separately from the PX4
on-ground transition and records the accepted disarm ACK. The implementation is
simulation-only and does not establish physical landing behavior.

Protocol basis:

- [MAVLink Common Message Set: `EXTENDED_SYS_STATE` and landed-state enum](https://mavlink.io/en/messages/common): `ON_GROUND` is value 1; `IN_AIR` is value 2.
- [MAVLink message rates](https://mavlink.io/en/guide/message_rates.html): `MAV_CMD_SET_MESSAGE_INTERVAL` changes an individual message's link rate.
- [PX4 v1.16 land detector](https://docs.px4.io/v1.16/en/advanced_config/land_detector): landed state is determined by PX4's land detector, with configured thresholds and delays.

## Verification record

- Focused checks: `python -m pytest -q tests/test_sitl_control.py tests/test_run_native_cli.py` — 39 passed, 13 subtests passed.
- Full Python suite: `PYTHONPATH=tests python -m pytest -q` — 468 passed, 6 skipped, 447 subtests passed, with one expected worker-thread warning from an interruption fixture.
- Browser check: `npm run test:replay-browser` built the public assets successfully, but its browser test could not launch because the Playwright Chromium executable is not installed; the second case is marked TODO.
- Hosted CI: not run for this uncommitted checkout. The latest visible hosted run is for the prior `main` revision and does not cover this change; the task prohibits pushing.
- SITL preflight: the configured PX4 v1.16.0 checkout and camera target are present, but preflight fails the host profile (macOS 27.3.1 vs required macOS 15), missing Ninja and one unresolved recursive submodule. No landing simulation was run.
- The focused mission test exercises an altitude-threshold crossing followed by delayed `ON_GROUND` and checks that disarm occurs afterward.
- The focused launcher test checks the requested message ID/rate, accepted interval ACK, on-ground parsing and the no-data result.
- Full repository tests, hosted CI and a local PX4/Gazebo mission are pending for this work block. Local unit tests do not establish simulator or physical flight behavior.
