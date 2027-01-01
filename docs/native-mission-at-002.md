# Bounded native SITL attempt (NATIVE-002)

## Attempt and result

At 2027-01-01 17:14 UTC, ran the pinned camera SITL profile from
[`environment.json`](../environment.json) with the existing bounded supervisor,
30-second startup window and loopback UDP port checks for 14540/udp and
14580/udp. The supplied PX4 checkout identified itself as v1.16.0 at
`6ea3539157ca358c70a515878b77077af7d4611d`; both `px4_sitl` and
`gz_x500_mono_cam` make targets resolved. One unrelated FlightGear submodule
was missing or changed. Preflight also reported macOS 27.3.1 arm64 outside the
profile's documented macOS 15 target and no `ninja` executable.

The port probes passed. The supervised `make px4_sitl gz_x500_mono_cam`
process exited with status 2 before PX4 or Gazebo started. Its captured output
reported `/bin/sh: /bin/ps: Operation not permitted`, followed by failure to
create PX4's `build/px4_sitl_default` directory in the supplied checkout
(`mkdir: ... Operation not permitted`) and `make: *** [px4_sitl] Error 1`.
Raw stdout/stderr remains in the task's temporary evidence directory outside
Git. No process remained under supervisor control after the observed early
exit.

Afterward, `gz topic -l` returned no topics and printed a sysmon service error.
No native message types or payloads were observed: no mode acknowledgement,
setpoint stream, pose/odometry, or camera image. Consequently there are no
native clock pairs, clock fit, or measured frame mapping. The repository's
existing launcher and clock bridge still have only unit-test coverage for
these paths; tests do not establish a live PX4 connection. Do not interpret
this attempt as a flight failure or as mode/setpoint/camera validation.

## Focused checks

`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_sitl_supervisor
tests.test_sitl_control tests.test_sitl_clock_bridge` passed all 17 tests.
They cover supervisor early-exit logging and cleanup, synthetic control ACK
handling/lifecycle, and caller-supplied clock pairs. They do not cover a live
transport or capture native timestamps.

## Acceptance still missing

P0-01 and P0-04 remain open. Retry from a writable, supported host/build
environment with the pinned PX4 checkout, then capture the actual MAVLink
mode ACK and reported mode, periodic setpoint sends, Gazebo topic inventory,
typed pose and camera messages with payload metadata, and identified paired
clock observations. State the Gazebo-world-to-PX4-local-NED transform and
camera/body frame mapping only after measuring or reading them from the live
configuration. Preserve raw timestamps and uncertainty; arrival-time
coincidence is not a clock mapping.

## Primary references

- [PX4 v1.16 Gazebo simulation guide](https://docs.px4.io/v1.16/en/sim_gazebo_gz/)
- [PX4 v1.16 Offboard mode](https://docs.px4.io/v1.16/en/flight_modes/offboard)
- [Gazebo Harmonic macOS binary support](https://gazebosim.org/docs/harmonic/install_osx/)
